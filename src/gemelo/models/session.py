"""Estado de la sesión en curso: asimila lo que llega del bus y produce alertas y recomendaciones.

No depende de MQTT ni de HTTP, para poder probarlo con mensajes en memoria (los mismos que publica el
conector o el simulador de réplica).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from gemelo.models import mod003, repository
from gemelo.models.mod001 import ProfilePoint
from gemelo.models.mod002 import FatigueState, SetRecord, advance
from gemelo.models.recommender import Goal, recommend
from gemelo.tags import K_OK, envelope, tag_value, topic_for

Emit = Callable[[str, dict[str, Any]], None]


def _ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


@dataclass
class SetState:
    number: int
    load: float | None = None
    set_type: str = "trabajo"
    start_ts: str | None = None
    end_ts: str | None = None
    reps: list[dict] = field(default_factory=list)
    vloss: dict | None = None
    rpe: int | None = None
    pain: int = 0
    decision: str | None = None
    recommendation: dict | None = None  # la que se dio ANTES de esta serie

    def valid_vmeans(self) -> list[float]:
        out = []
        for r in self.reps:
            tags = {t["t"]: t for t in r["tags"]}
            v = tags["BAR1.rep.vmean"]
            if v["q"] == 0 and v["k"] == K_OK:
                out.append(v["v"])
        return out

    def all_valid(self) -> bool:
        return all(t["q"] == 0 and t["k"] == K_OK for r in self.reps for t in r["tags"])


class Session:
    def __init__(self, emit: Emit, goal: Goal | None = None, models: dict | None = None) -> None:
        self.emit = emit
        self.goal = goal or Goal()
        self.models = models or repository.load_current()
        self.params = repository.params_from(self.models)
        self.day_points: list[ProfilePoint] = []
        self.profile = repository.profile_from(self.models)
        self.fatigue = FatigueState()
        self.session_id: str | None = None
        self.sets: dict[int, SetState] = {}
        self.pending = {"load": None, "set_type": "trabajo"}
        self.last_recommendation: dict | None = None
        self.alerts: list[dict] = []
        self.xdev_history: list[float] = []

    # ---------------------------------------------------------------------------------------------- entrada
    def handle(self, topic: str, msg: dict[str, Any]) -> None:
        kind = msg.get("type")
        body = msg.get("body", {})
        sid = body.get("session")
        if sid and sid != self.session_id:
            self._new_session(sid)
        if kind == "input":
            self._on_input(body)
        elif kind == "set":
            self._on_set(msg)
        elif kind == "rep":
            self._on_rep(msg)

    def _new_session(self, sid: str) -> None:
        self.session_id = sid
        self.sets.clear()
        self.day_points.clear()
        self.fatigue = FatigueState()
        self.last_recommendation = None
        self.alerts.clear()
        self.profile = repository.profile_from(self.models)

    def _set(self, n: int) -> SetState:
        if n not in self.sets:
            self.sets[n] = SetState(n, self.pending["load"], self.pending["set_type"],
                                    recommendation=self.last_recommendation)
        return self.sets[n]

    def _on_input(self, body: dict) -> None:
        tags = {t["t"]: t["v"] for t in body.get("tags", [])}
        target = self.sets.get(body["set"]) if body.get("set") else None
        if "BAR1.set.load" in tags:
            self.pending["load"] = float(tags["BAR1.set.load"])
        if "set_type" in body:
            self.pending["set_type"] = body["set_type"]
        if "goal_reps" in body:
            self.goal.reps = int(body["goal_reps"])
        if target is not None:
            if "ATL1.set.rpe" in tags:
                target.rpe = int(tags["ATL1.set.rpe"])
            if "ATL1.set.pain" in tags:
                target.pain = int(tags["ATL1.set.pain"])
                if target.pain:
                    self._publish_findings(mod003.check_set(None, target.pain), target.number)
                    self._recommend_after(target)
            if "ATL1.set.decision" in tags:
                target.decision = tags["ATL1.set.decision"]

    def _on_rep(self, msg: dict) -> None:
        body = msg["body"]
        st = self._set(body["set"])
        st.reps.append(body)
        tags = {t["t"]: t for t in body["tags"]}
        mean_x = sum(self.xdev_history) / len(self.xdev_history) if len(self.xdev_history) >= 5 else None
        self._publish_findings(mod003.check_rep(tags, self.profile.mvt, mean_x), st.number, body["rep"])
        x = tags.get("BAR1.rep.xdev")
        if x and x["q"] == 0 and x["k"] == 0:
            self.xdev_history.append(x["v"])

    def _on_set(self, msg: dict) -> None:
        body = msg["body"]
        tags = {t["t"]: t for t in body["tags"]}
        st = self._set(body["set"])
        state = tags["BAR1.set.state"]["v"]
        if state == "in_set":
            st.start_ts = msg["ts"]
            return
        st.end_ts = msg["ts"]
        st.vloss = tags.get("BAR1.set.vloss")
        self._publish_findings(mod003.check_set(st.vloss, st.pain), st.number)
        vms = st.valid_vmeans()
        if st.load is not None and vms:
            if st.set_type == "aproximacion":
                self.day_points.append(ProfilePoint(st.load, max(vms), 0.0))
                if len({p.load for p in self.day_points}) >= 2:
                    self.profile = repository.profile_from(self.models, self.day_points)
            else:
                prev = self._previous_work_set(st.number)
                rest = (_ts(st.start_ts) - _ts(prev.end_ts)).total_seconds() if prev and st.start_ts and prev.end_ts else 1e4
                self.fatigue = advance(self.fatigue, self.params, self.profile, SetRecord(st.load, rest, vms))
        self._recommend_after(st)

    def _previous_work_set(self, n: int) -> SetState | None:
        prev = [s for k, s in self.sets.items() if k < n and s.end_ts]
        return prev[-1] if prev else None

    # ---------------------------------------------------------------------------------------------- salida
    def _recommend_after(self, st: SetState) -> None:
        if st.load is None or st.end_ts is None:
            return
        slow = any(t["t"] == "BAR1.rep.vmean" and t["v"] < self.profile.mvt for r in st.reps for t in r["tags"])
        rec = recommend(self.profile, self.params, self.fatigue, st.load, self.goal, pain=bool(st.pain),
                        last_set_slow=slow, data_invalid=not st.all_valid(),
                        last_set_vl=st.vloss["v"] if st.vloss and st.set_type == "trabajo" else None,
                        based_on={"session": self.session_id, "after_set": st.number,
                                  "models_version": self.models.get("version"),
                                  "models_validated": self.models.get("validated", False),
                                  "profile_e1rm_kg": round(self.profile.e1rm(), 1),
                                  "day_points": len(self.day_points)})
        d = rec.to_dict()
        d["for_set"] = st.number + 1
        self.last_recommendation = d
        self.emit(topic_for("recommendation"), envelope("recommendation", {
            "session": self.session_id, "set": st.number + 1,
            "tags": [tag_value("GD.BAR1.recommendation", f"{d['action']} a {d['load']:g} kg, descanso {d['rest_s'] / 60:g} min")],
            "detail": d}))

    def _publish_findings(self, findings: list[mod003.Finding], set_n: int, rep_n: int | None = None) -> None:
        for f in findings:
            a = {"session": self.session_id, "set": set_n, "rep": rep_n, **f.to_dict()}
            self.alerts.append(a)
            self.emit(topic_for("alert"), envelope("alert", {
                **a, "tags": [tag_value("GD.BAR1.alert", f"{f.severity}: {f.message}")]}))

    def snapshot(self) -> dict:
        return {
            "session": self.session_id,
            "profile": self.profile.to_dict(),
            "fatigue_carry": round(self.fatigue.carry, 3),
            "fatigue_rate_factor": round(self.fatigue.rate_factor, 2),
            "pending": self.pending,
            "goal": self.goal.__dict__,
            "sets": [{"number": s.number, "load": s.load, "type": s.set_type, "vmeans": s.valid_vmeans(),
                      "vloss": s.vloss, "rpe": s.rpe, "pain": s.pain, "decision": s.decision}
                     for s in self.sets.values()],
            "last_recommendation": self.last_recommendation,
            "alerts": self.alerts[-10:],
            "models_version": self.models.get("version"),
            "models_validated": self.models.get("validated", False),
        }
