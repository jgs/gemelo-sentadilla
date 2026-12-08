"""Estado de la sesión en curso: asimila lo que llega del bus y produce consejos, recomendaciones y alertas.

Lazo de retorno (siempre a través de la persona, que decide):

- **Antes de la serie**, al conocer la carga: repeticiones previstas hasta el fallo y en qué repetición
  convendría parar para dejar el RIR objetivo (``advice`` con ``rep = 0``).
- **En cada repetición**: RIR estimado por MOD-002 y consejo «seguir» o «parar» (``advice``).
- **Al acabar la serie**: carga recomendada para la siguiente (``recommendation``) y alertas de MOD-003.

No depende de MQTT ni de HTTP, para poder probarlo con mensajes en memoria (los mismos que publica el
simulador). La sesión nunca recibe el RIR real: el simulador lo publica aparte (``truth``) solo para que la
interfaz y la verificación comparen.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from gemelo.models import mod003, repository
from gemelo.models.mod002 import SetTracking
from gemelo.models.recommender import Goal, recommend_load
from gemelo.models.repository import AthleteModels
from gemelo.tags import K_OK, envelope, tag_value, topic_for

Emit = Callable[[str, dict[str, Any]], None]
TARGET_RIR = 2.0
FACTOR_GAIN = 0.5  # peso de la última serie en el factor adaptativo de capacidad (el mismo que en la validación)


@dataclass
class SetState:
    number: int
    load: float | None = None
    start_ts: str | None = None
    end_ts: str | None = None
    reps: list[dict] = field(default_factory=list)
    vloss: dict | None = None
    rpe: int | None = None
    pain: int = 0
    decision: str | None = None
    stop_perceived: int | None = None
    tracking: SetTracking | None = None
    advice: list[dict] = field(default_factory=list)
    recommendation: dict | None = None  # la que se dio ANTES de esta serie

    def valid_vmeans(self) -> list[float]:
        out = []
        for r in self.reps:
            v = {t["t"]: t for t in r["tags"]}.get("BAR1.rep.vmean")
            if v and v["q"] == 0 and v["k"] == K_OK:
                out.append(v["v"])
        return out

    def rep_rows(self) -> list[dict]:
        """Todas las repeticiones por su número, también las no fiables (para redibujar sin desplazar las barras)."""
        out = []
        for r in self.reps:
            v = {t["t"]: t for t in r["tags"]}.get("BAR1.rep.vmean")
            if v:
                out.append({"rep": r.get("rep"), "v": v["v"], "bad": not (v["q"] == 0 and v["k"] == K_OK)})
        return out

    def all_valid(self) -> bool:
        return all(t["q"] == 0 and t["k"] == K_OK for r in self.reps for t in r["tags"])


def default_athlete() -> str | None:
    env = os.environ.get("GEMELO_ATHLETE")
    if env:
        return env
    ids = repository.athletes()
    return ids[0] if ids else None


class Session:
    def __init__(self, emit: Emit, goal: Goal | None = None, athlete: str | None = None,
                 models: AthleteModels | None = None) -> None:
        self.emit = emit
        self.goal = goal or Goal(target_rir=TARGET_RIR)
        self.models: AthleteModels | None = models
        if self.models is None:
            a = athlete or default_athlete()
            self.models = repository.load_athlete(a) if a else None
        self.session_id: str | None = None
        self.sets: dict[int, SetState] = {}
        self.pending_load: float | None = None
        self.capacity_factor = 1.0
        self.last_recommendation: dict | None = None
        self.last_forecast: dict | None = None
        self.forecasts: dict[int, float] = {}  # previsión de repeticiones hasta el fallo anunciada para cada serie
        self.alerts: list[dict] = []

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

    def select_athlete(self, athlete: str) -> None:
        if self.models is None or self.models.athlete != athlete:
            self.models = repository.load_athlete(athlete)
            self._reset()

    def _new_session(self, sid: str) -> None:
        self.session_id = sid
        self._reset()

    def _reset(self) -> None:
        self.sets.clear()
        self.pending_load = None
        self.capacity_factor = 1.0
        self.last_recommendation = None
        self.last_forecast = None
        self.forecasts.clear()
        self.alerts.clear()

    def _set(self, n: int) -> SetState:
        if n not in self.sets:
            st = SetState(n, self.pending_load, recommendation=self.last_recommendation)
            if st.load is not None and self.models is not None:
                st.tracking = SetTracking(self.models.rir, self.pct(st.load), self.goal.target_rir,
                                          self.models.margin, self.capacity_factor)
            self.sets[n] = st
        return self.sets[n]

    def pct(self, load: float) -> float:
        return load / self.models.one_rm

    def _on_input(self, body: dict) -> None:
        if body.get("athlete"):
            try:
                self.select_athlete(body["athlete"])
            except FileNotFoundError:
                self.models = None  # sin instancia calibrada: no hay consejo ni recomendación, solo MOD-003
                self._reset()
        tags = {t["t"]: t["v"] for t in body.get("tags", [])}
        if "goal_reps" in body:
            self.goal.reps = int(body["goal_reps"])
        target = self.sets.get(body["set"]) if body.get("set") else None
        if "BAR1.set.load" in tags:
            self.pending_load = float(tags["BAR1.set.load"])
            if target is None or target.end_ts is None:
                self._forecast(body.get("set"))
        if target is not None:
            if "ATL1.set.rpe" in tags:
                target.rpe = int(tags["ATL1.set.rpe"])
            if "ATL1.set.pain" in tags:
                target.pain = int(tags["ATL1.set.pain"])
                if target.pain:
                    self._publish_findings(mod003.check_set(None, target.pain), target.number)
                self._recommend_after(target)  # marcar o desmarcar el dolor cambia la propuesta
            if "ATL1.set.decision" in tags:
                target.decision = tags["ATL1.set.decision"]
            if "ATL1.set.stop_perceived" in tags:
                target.stop_perceived = int(tags["ATL1.set.stop_perceived"])

    def _on_rep(self, msg: dict) -> None:
        body = msg["body"]
        st = self._set(body["set"])
        st.reps.append(body)
        tags = {t["t"]: t for t in body["tags"]}
        mvt = self.models.rir.mvt if self.models else 0.3
        self._publish_findings(mod003.check_rep(tags, mvt), st.number, body["rep"])
        v = tags.get("BAR1.rep.vmean")
        if st.tracking is None or not v or v["q"] != 0 or v["k"] != K_OK:
            return  # sin carga conocida o dato no fiable: no se estima (MOD-003 ya lo ha señalado)
        est = st.tracking.add(v["v"], rep=body["rep"])
        stop = st.tracking.stop_at is not None
        self._advise(st, body["rep"], est, "parar" if stop else "seguir")

    def _on_set(self, msg: dict) -> None:
        body = msg["body"]
        tags = {t["t"]: t for t in body["tags"]}
        st = self._set(body["set"])
        if tags["BAR1.set.state"]["v"] == "in_set":
            st.start_ts = msg["ts"]
            return
        st.end_ts = msg["ts"]
        st.vloss = tags.get("BAR1.set.vloss")
        bad = [r["rep"] for r in st.reps if any(t["q"] != 0 or t["k"] != K_OK for t in r["tags"])]
        self._publish_findings(mod003.check_set(st.vloss, st.pain, bad), st.number)
        if st.load is not None and self.models is not None and st.reps:
            # Factor adaptativo: repeticiones hechas frente a las previstas. Solo informa si la serie fue hasta el
            # final previsto o más allá; si el atleta paró antes, no sabemos cuántas le quedaban.
            cap = max(self.models.rir.capacity(self.pct(st.load)), 1.0)
            done = len(st.reps)
            stopped_early = st.tracking is not None and st.tracking.stop_at is not None and done <= st.tracking.stop_at
            if not stopped_early:
                self.capacity_factor = (1 - FACTOR_GAIN) * self.capacity_factor + FACTOR_GAIN * done / cap
        self._recommend_after(st)

    # ---------------------------------------------------------------------------------------------- salida
    def _forecast(self, set_n: int | None) -> None:
        if self.models is None or self.pending_load is None:
            return
        p = self.pct(self.pending_load)
        cap = self.models.rir.capacity(p) * self.capacity_factor
        stop_rep = max(1, int(cap - self.goal.target_rir + 0.5))  # el margen solo compensa el retraso del consejo en vivo
        n = set_n or (max(self.sets) + 1 if self.sets else 1)
        self.last_forecast = {"set": n, "load": self.pending_load, "pct": round(p, 3), "capacity": round(cap, 1),
                              "suggested_stop_rep": stop_rep, "in_validated_range": self.models.rir.in_validated_range(p)}
        self.forecasts[n] = round(cap, 1)
        self.emit(topic_for("advice"), envelope("advice", {
            "session": self.session_id, "set": n, "rep": 0,
            "tags": [tag_value("GD.BAR1.capacity.forecast", round(cap, 1))],
            "detail": {"load": self.pending_load, "pct": round(p, 3), "capacity": round(cap, 1),
                       "suggested_stop_rep": stop_rep, "in_validated_range": self.models.rir.in_validated_range(p),
                       "capacity_factor": round(self.capacity_factor, 2),
            "e1rm_today": self.e1rm_today(), "athlete": self.models.athlete}}))

    def _advise(self, st: SetState, rep: int, est: float, action: str) -> None:
        d = {"rep": rep, "rir_estimate": round(est, 1), "action": action, "target_rir": self.goal.target_rir,
             "margin": self.models.margin}
        st.advice.append(d)
        self.emit(topic_for("advice"), envelope("advice", {
            "session": self.session_id, "set": st.number, "rep": rep,
            "tags": [tag_value("GD.BAR1.rir.estimate", round(est, 2)), tag_value("GD.BAR1.advice", action)],
            "detail": d}))

    def _recommend_after(self, st: SetState) -> None:
        if st.load is None or st.end_ts is None or self.models is None:
            return
        mvt = self.models.rir.mvt
        slow = any(t["t"] == "BAR1.rep.vmean" and t["v"] < mvt for r in st.reps for t in r["tags"])
        rec = recommend_load(self.models.rir, self.models.one_rm, st.load, self.goal, self.capacity_factor,
                             pain=bool(st.pain), last_set_slow=slow, data_invalid=not st.all_valid(),
                             based_on={"session": self.session_id, "after_set": st.number,
                                       "athlete": self.models.athlete, "calibrated": self.models.calibrated,
                                       "capacity_factor": round(self.capacity_factor, 2)})
        d = rec.to_dict()
        d["for_set"] = st.number + 1
        self.last_recommendation = d
        self.emit(topic_for("recommendation"), envelope("recommendation", {
            "session": self.session_id, "set": st.number + 1,
            "tags": [tag_value("GD.BAR1.recommendation", f"{d['action']} a {d['load']:g} kg × {d['reps']}")],
            "detail": d}))

    def _publish_findings(self, findings: list[mod003.Finding], set_n: int, rep_n: int | None = None) -> None:
        for f in findings:
            a = {"session": self.session_id, "set": set_n, "rep": rep_n, **f.to_dict()}
            self.alerts.append(a)
            self.emit(topic_for("alert"), envelope("alert", {
                **a, "tags": [tag_value("GD.BAR1.alert", f"{f.severity}: {f.message}")]}))

    def e1rm_today(self) -> float | None:
        """MOD-001 v0.2: 1RM de hoy con la velocidad de la primera repetición válida de cada serie (REQ-0037)."""
        prof = self.models.profile if self.models else None
        if prof is None:
            return None
        pts = [(s.load, v[0]) for s in self.sets.values() if s.load and (v := s.valid_vmeans())]
        est = prof.estimate_1rm(pts)
        return round(est, 1) if est else None

    def snapshot(self) -> dict:
        m = self.models
        return {
            "session": self.session_id,
            "athlete": m.athlete if m else None,
            "one_rm_kg": m.one_rm if m else None,
            "mvt": round(m.rir.mvt, 3) if m else None,
            "validation": m.validation if m else None,
            "capacity_factor": round(self.capacity_factor, 2),
            "e1rm_today": self.e1rm_today(),
            "pending_load": self.pending_load,
            "goal": self.goal.__dict__,
            "sets": [{"number": s.number, "load": s.load, "vmeans": s.valid_vmeans(), "reps": s.rep_rows(),
                      "vloss": s.vloss, "forecast": self.forecasts.get(s.number),
                      "advice": s.advice, "rpe": s.rpe, "pain": s.pain, "decision": s.decision,
                      "stop_perceived": s.stop_perceived,
                      "recommendation_before": s.recommendation} for s in self.sets.values()],
            "last_recommendation": self.last_recommendation,
            "last_forecast": self.last_forecast,
            "alerts": self.alerts[-10:],
        }
