"""MOD-002 · Repeticiones en reserva (RIR) a partir de la velocidad (nivel 2, híbrido basado en datos).

Responde en cada repetición a «¿cuántas repeticiones me quedan antes del fallo?». Combina dos estimadores
calibrados para cada atleta con una sesión de calibración (series hasta el fallo a varias cargas):

1. **Relación velocidad–RIR individual** (como Jukic et al., 2024, pero con un único modelo para todas las
   cargas, de modo que interpola a cargas no ensayadas):

       MV = a0 + a1·p + (b0 + b1·p)·RIR          p = carga relativa (fracción de 1RM)

   y se invierte con la media de las dos últimas repeticiones: RIR_v = (MV − a(p)) / b(p).

2. **Capacidad de repeticiones** N(p): repeticiones hasta el fallo a la carga relativa p en la calibración
   (interpolación lineal entre cargas ensayadas). RIR_n = N(p) · f − i, con un factor adaptativo f que
   corrige N con lo observado hoy (guía 4.7.4, factores adaptativos).

Estimación final: RIR = w·RIR_v + (1 − w)·RIR_n, con w elegido en los atletas de desarrollo (ver
``gemelo.calibrate`` y docs/07_Fichas_de_modelo.md).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np

MODEL_ID = "MOD-002"
VERSION = "0.2"


@dataclass
class CalibrationSet:
    pct: float  # fracción de 1RM
    mvs: list[float]  # velocidad de cada repetición hasta el fallo


@dataclass
class RirModel:
    a0: float
    a1: float
    b0: float
    b1: float
    n_points: list[tuple[float, float]]  # (p, repeticiones hasta el fallo)
    mvt: float  # umbral mínimo de velocidad individual: media de las repeticiones con RIR 0
    weight_velocity: float = 0.5
    residual_sd: float = 0.0
    pct_range: tuple[float, float] = (0.0, 1.0)
    calibrated_on: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> RirModel:
        d = dict(d)
        d["n_points"] = [tuple(x) for x in d["n_points"]]
        d["pct_range"] = tuple(d["pct_range"])
        return cls(**d)

    def a(self, p: float) -> float:
        return self.a0 + self.a1 * p

    def b(self, p: float) -> float:
        return self.b0 + self.b1 * p

    def capacity(self, p: float) -> float:
        """Repeticiones hasta el fallo previstas a la carga relativa p (sin fatiga previa)."""
        by_p: dict[float, list[float]] = {}
        for pp, n in self.n_points:  # una misma carga relativa repetida cuenta como su media
            by_p.setdefault(float(pp), []).append(float(n))
        ps = sorted(by_p)
        ns = [float(np.mean(by_p[x])) for x in ps]
        if len(ps) == 1:
            return ns[0]
        if ps[0] <= p <= ps[-1]:
            return float(np.interp(p, ps, ns))
        i, j = (0, 1) if p < ps[0] else (-2, -1)
        slope = (ns[j] - ns[i]) / (ps[j] - ps[i])
        ref = i if p < ps[0] else j
        return max(1.0, ns[ref] + slope * (p - ps[ref]))

    def in_validated_range(self, p: float) -> bool:
        lo, hi = self.pct_range
        return lo - 0.05 <= p <= hi + 0.05

    def rir_from_velocity(self, p: float, mvs: list[float]) -> float:
        b = self.b(p)
        recent = float(np.mean(mvs[-2:]))
        return max(0.0, (recent - self.a(p)) / b) if b > 0 else 0.0

    def estimate(self, p: float, mvs: list[float], capacity_factor: float = 1.0, reps_done: int | None = None) -> float:
        """RIR estimado tras la repetición ``reps_done`` (por defecto ``len(mvs)``).

        ``mvs`` son solo las velocidades fiables (Q = 0, K = 0); ``reps_done`` cuenta todas las repeticiones hechas,
        también las que el sensor no midió bien: la parte de capacidad no debe olvidar una repetición perdida.
        """
        done = len(mvs) if reps_done is None else max(reps_done, len(mvs))
        rir_n = max(0.0, self.capacity(p) * capacity_factor - done)
        rir_v = self.rir_from_velocity(p, mvs)
        w = self.weight_velocity
        return w * rir_v + (1 - w) * rir_n


def fit(sets: list[CalibrationSet], label: str = "", weight_velocity: float = 0.5) -> RirModel:
    """Calibra con series llevadas hasta el fallo (el RIR de cada repetición se conoce a posteriori)."""
    if len({s.pct for s in sets}) < 2:
        raise ValueError("MOD-002 necesita series hasta el fallo a al menos dos cargas")
    rows, y, n_points, at_failure = [], [], [], []
    for s in sets:
        n = len(s.mvs)
        n_points.append((s.pct, float(n)))
        for i, mv in enumerate(s.mvs, start=1):
            rir = n - i
            rows.append([1.0, s.pct, rir, rir * s.pct])
            y.append(mv)
            if rir == 0:
                at_failure.append(mv)
    X = np.array(rows)
    coef, *_ = np.linalg.lstsq(X, np.array(y), rcond=None)
    resid = np.array(y) - X @ coef
    pcts = [s.pct for s in sets]
    return RirModel(*map(float, coef), n_points=n_points, mvt=float(np.mean(at_failure)),
                    weight_velocity=weight_velocity, residual_sd=float(np.sqrt(np.mean(resid**2))),
                    pct_range=(min(pcts), max(pcts)), calibrated_on=label)


@dataclass
class SetTracking:
    """Seguimiento en vivo de una serie: estimación de RIR tras cada repetición y consejo de parar."""

    model: RirModel
    pct: float
    target_rir: float = 2.0
    margin: float = 0.0
    capacity_factor: float = 1.0
    mvs: list[float] = field(default_factory=list)
    estimates: list[float] = field(default_factory=list)
    stop_at: int | None = None  # repetición tras la que el gemelo aconseja parar

    def add(self, mv: float, rep: int | None = None) -> float:
        """Añade una repetición fiable. ``rep`` es su número en la serie, que no coincide con ``len(mvs)`` si
        antes hubo repeticiones con dato no fiable (que no se usan para estimar, pero sí se hicieron)."""
        self.mvs.append(mv)
        done = rep if rep is not None else len(self.mvs)
        est = self.model.estimate(self.pct, self.mvs, self.capacity_factor, reps_done=done)
        self.estimates.append(est)
        if self.stop_at is None and est <= self.target_rir + self.margin:
            self.stop_at = done
        return est
