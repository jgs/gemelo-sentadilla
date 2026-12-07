"""MOD-002 · Fatiga intra-sesión y efecto del descanso (nivel 2, semifísico basado en datos).

Estado: fatiga residual C (fracción de velocidad perdida respecto al perfil fresco) que se acumula con cada
serie y se recupera exponencialmente durante el descanso:

    C_k       = (C_{k-1} + λ · D_{k-1}) · exp(−R_k / τ)            fatiga al empezar la serie k
    v_start,k = P(L_k) · (1 − C_k)                                  P = perfil de MOD-001
    r_k       = r0 + r1 · I_k + r2 · C_k                            pérdida por repetición (I = L / 1RM)
    v_i,k     = v_start,k · (1 − r_k · (i − 1))                     repetición i de la serie k
    D_k       = r_k · (n_k − 1)                                     fatiga generada por la serie k

Parámetros a calibrar: r0, r1, r2, λ, τ. Se ajustan por mínimos cuadrados sobre la velocidad de cada
repetición, con una prior débil que estabiliza el ajuste cuando hay pocas sesiones.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import numpy as np
from scipy.optimize import least_squares

from gemelo.models.mod001 import LoadVelocityProfile

MODEL_ID = "MOD-002"
VERSION = "0.1"

PARAM_NAMES = ("r0", "r1", "r2", "lam", "tau")
PRIOR = np.array([0.01, 0.04, 0.10, 0.5, 120.0])
PRIOR_SD = np.array([0.02, 0.05, 0.20, 0.5, 120.0])
LOWER = np.array([0.0, 0.0, 0.0, 0.0, 20.0])
UPPER = np.array([0.10, 0.30, 1.0, 2.0, 900.0])


@dataclass
class SetRecord:
    load: float  # kg
    rest_before_s: float  # descanso desde el final de la serie anterior (s); grande si es la primera
    vmeans: list[float]  # velocidad media de cada repetición


@dataclass
class SessionData:
    profile: LoadVelocityProfile
    sets: list[SetRecord]


@dataclass
class FatigueParams:
    r0: float = float(PRIOR[0])
    r1: float = float(PRIOR[1])
    r2: float = float(PRIOR[2])
    lam: float = float(PRIOR[3])
    tau: float = float(PRIOR[4])
    residual_sd: float = 0.05
    n_reps: int = 0
    n_sessions: int = 0

    def vector(self) -> np.ndarray:
        return np.array([self.r0, self.r1, self.r2, self.lam, self.tau])

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SetPrediction:
    v_first: float
    v_last: float
    vmeans: list[float]
    velocity_loss_pct: float
    carry: float
    reps_to_mvt: int
    risk_below_mvt: float


@dataclass
class FatigueState:
    """Fatiga residual de la sesión en curso, tras las series ya hechas."""

    carry: float = 0.0
    last_generated: float = 0.0
    rate_factor: float = 1.0  # factor adaptativo (guía 4.7.4): pérdida por repetición observada / prevista hoy
    history: list[float] = field(default_factory=list)


def _rate(p: np.ndarray, rel: float, carry: float) -> float:
    return max(0.0, p[0] + p[1] * rel + p[2] * carry)


def simulate_session(p: np.ndarray, data: SessionData) -> list[list[float]]:
    """Velocidad prevista de cada repetición de cada serie de la sesión."""
    carry, generated = 0.0, 0.0
    out = []
    for s in data.sets:
        carry = (carry + p[3] * generated) * math.exp(-s.rest_before_s / p[4])
        v0 = data.profile.predict(s.load) * (1 - carry)
        r = _rate(p, data.profile.relative_load(s.load), carry)
        n = len(s.vmeans)
        out.append([v0 * (1 - r * i) for i in range(n)])
        generated = r * (n - 1)
    return out


def fit(sessions: list[SessionData], prior_weight: float = 1.0) -> FatigueParams:
    observed = [v for d in sessions for s in d.sets for v in s.vmeans]
    if not observed:
        raise ValueError("MOD-002 necesita al menos una sesión con repeticiones")

    def residuals(p: np.ndarray) -> np.ndarray:
        pred = [v for d in sessions for s in simulate_session(p, d) for v in s]
        data_res = np.array(observed) - np.array(pred)
        prior_res = prior_weight * (p - PRIOR) / PRIOR_SD * 0.05  # en «unidades» de 0,05 m/s
        return np.concatenate([data_res, prior_res])

    res = least_squares(residuals, PRIOR.copy(), bounds=(LOWER, UPPER))
    data_part = res.fun[: len(observed)]
    sd = float(np.sqrt(np.mean(data_part**2)))
    return FatigueParams(*map(float, res.x), residual_sd=sd, n_reps=len(observed), n_sessions=len(sessions))


def advance(state: FatigueState, params: FatigueParams, profile: LoadVelocityProfile, s: SetRecord) -> FatigueState:
    """Actualiza el estado con una serie realizada (asimilación de lo observado)."""
    p = params.vector()
    carry = (state.carry + p[3] * state.last_generated) * math.exp(-s.rest_before_s / p[4])
    # Corrección con lo observado: la primera repetición real revela la fatiga real al empezar.
    if s.vmeans:
        expected_fresh = profile.predict(s.load)
        observed_carry = 1 - max(s.vmeans[:2]) / expected_fresh
        carry = 0.5 * carry + 0.5 * max(0.0, observed_carry)
    n = len(s.vmeans)
    predicted_rate = _rate(p, profile.relative_load(s.load), carry) * state.rate_factor
    factor = state.rate_factor
    if n >= 2:
        best = max(s.vmeans)
        generated = max(0.0, (best - s.vmeans[-1]) / best)
        if predicted_rate > 0:
            observed_rate = generated / (n - 1)
            factor = min(3.0, max(0.5, 0.5 * factor + 0.5 * factor * observed_rate / predicted_rate))
    else:
        generated = predicted_rate * max(n - 1, 0)
    return FatigueState(carry=carry, last_generated=generated, rate_factor=factor, history=state.history + [carry])


def predict_next(state: FatigueState, params: FatigueParams, profile: LoadVelocityProfile, load: float,
                 rest_s: float, reps: int) -> SetPrediction:
    p = params.vector()
    carry = (state.carry + p[3] * state.last_generated) * math.exp(-rest_s / p[4])
    v0 = profile.predict(load) * (1 - carry)
    r = _rate(p, profile.relative_load(load), carry) * state.rate_factor
    vm = [v0 * (1 - r * i) for i in range(reps)]
    vl = (vm[0] - vm[-1]) / vm[0] * 100 if reps > 1 and vm[0] > 0 else 0.0
    mvt = profile.mvt
    to_mvt = 0
    while to_mvt < 50 and v0 * (1 - r * to_mvt) >= mvt:
        to_mvt += 1
    sd = math.hypot(params.residual_sd, profile.residual_sd)
    z = (mvt - vm[-1]) / sd
    risk = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return SetPrediction(vm[0], vm[-1], vm, vl, carry, to_mvt, risk)
