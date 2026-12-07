"""Lógica del conector edge, independiente de la cámara y del bus.

Recibe muestras de posición de la barra y produce los mensajes del bus (repeticiones, series, posición y
latidos) con estructura V/Q/K. La separación permite probar el conector entero sin cámara ni broker, y que el
simulador de réplica use exactamente el mismo formato.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

from gemelo.tags import (
    K_OK,
    Q_FAIL,
    Q_OK,
    envelope,
    iso,
    tag_value,
    topic_for,
)
from gemelo.vision.reps import DetectorConfig, Rep, RepDetector, Sample, SetTracker, velocity_loss

Emit = Callable[[str, dict[str, Any]], None]


class EdgePipeline:
    def __init__(self, emit: Emit, session: str | None = None, set_gap_s: float = 10.0,
                 detector: DetectorConfig | None = None, position_period_s: float = 0.1,
                 heartbeat_period_s: float = 5.0, clock_origin: datetime | None = None) -> None:
        self.emit = emit
        self.detector = RepDetector(detector)
        self.sets = SetTracker(gap_s=set_gap_s)
        origin = clock_origin or datetime.now(timezone.utc)
        self.session = session or origin.strftime("S%Y%m%dT%H%M%SZ")
        self._origin_wall = origin
        self._origin_t: float | None = None
        self.position_period_s = position_period_s
        self.heartbeat_period_s = heartbeat_period_s
        self._last_pos = -1e9
        self._last_hb = -1e9
        self._last_frame_t: float | None = None
        self._frames: list[float] = []
        self.q = Q_OK
        self._set_q = Q_OK

    # -- reloj: tiempo monotónico del conector → marca UTC ------------------------------------------------
    def ts(self, t: float) -> str:
        if self._origin_t is None:
            self._origin_t = t
        return iso(self._origin_wall + timedelta(seconds=t - self._origin_t))

    # -- entrada -----------------------------------------------------------------------------------------
    def on_sample(self, s: Sample) -> None:
        self.ts(s.t)
        self._last_frame_t = s.t
        self._frames.append(s.t)
        self._frames = [f for f in self._frames if s.t - f <= 1.0]
        self.q = Q_OK if len(self._frames) >= 20 else Q_FAIL
        if self.q != Q_OK and self.sets.reps:
            self._set_q = Q_FAIL

        rep = self.detector.update(s)
        if rep is not None:
            self._publish_rep(rep)
        if s.valid and s.t - self._last_pos >= self.position_period_s:
            self._last_pos = s.t
            self.emit(topic_for("position"), envelope("position", {
                "session": self.session, "tags": [tag_value("BAR1.position.vertical", s.y, self.q)]},
                ts=self.ts(s.t)))
        self.tick(s.t)

    def tick(self, now: float) -> None:
        """Llamar también sin fotogramas: cierra series y emite latidos aunque la cámara se caiga."""
        if self._last_frame_t is None or now - self._last_frame_t > 1.0:
            self.q = Q_FAIL
            if self.sets.reps:
                self._set_q = Q_FAIL
        done = self.sets.check_end(now)
        if done:
            self._publish_set_end(done, now)
        if now - self._last_hb >= self.heartbeat_period_s:
            self._last_hb = now
            fps = len([f for f in self._frames if now - f <= 1.0])
            on = 1 if self.q == Q_OK else 0
            self.emit(topic_for("heartbeat"), envelope("heartbeat", {
                "source": "edge_vision", "session": self.session,
                "tags": [tag_value("CAM1.status.on", on, k=K_OK), tag_value("CAM1.fps", float(fps))]},
                ts=self.ts(now)))

    # -- salida ------------------------------------------------------------------------------------------
    def _publish_rep(self, rep: Rep) -> None:
        if self.sets.add_rep(rep):
            self._set_q = self.q
            self.emit(topic_for("set"), envelope("set", {
                "session": self.session, "set": self.sets.set_index,
                "tags": [tag_value("BAR1.set.state", "in_set", self.q)]}, ts=self.ts(rep.t_start)))
        q = self.q
        tags = [
            tag_value("BAR1.rep.vmean", rep.vmean, q),
            tag_value("BAR1.rep.vpeak", rep.vpeak, q),
            tag_value("BAR1.rep.rom", rep.rom, q),
            tag_value("BAR1.rep.duration", rep.duration, q),
            tag_value("BAR1.rep.xdev", rep.xdev, q),
        ]
        if rep.k != K_OK:  # la calidad de la repetición prevalece sobre el rango de cada valor
            for tg in tags:
                tg["k"] = rep.k
        self.emit(topic_for("rep"), envelope("rep", {
            "session": self.session, "set": self.sets.set_index, "rep": len(self.sets.reps),
            "t_start": self.ts(rep.t_start), "lost_fraction": round(rep.lost_fraction, 3), "tags": tags},
            ts=self.ts(rep.t_end)))

    def _publish_set_end(self, reps: list[Rep], now: float) -> None:
        valid = [r.vmean for r in reps if r.k == K_OK]
        all_ok = len(valid) == len(reps)
        vl_tag = tag_value("BAR1.set.vloss", velocity_loss(valid), self._set_q)
        if not all_ok:
            vl_tag["k"] = next(r.k for r in reps if r.k != K_OK)
        self.emit(topic_for("set"), envelope("set", {
            "session": self.session, "set": self.sets.set_index, "n_reps": len(reps),
            "vmeans": [round(r.vmean, 4) for r in reps],
            "tags": [tag_value("BAR1.set.state", "ended", self._set_q), vl_tag]}, ts=self.ts(now)))
