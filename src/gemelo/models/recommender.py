"""Recomendador de carga y descanso (modelo de nivel 1: optimización sobre MOD-001 y MOD-002).

Para cada opción de carga (±2,5 y ±5 kg respecto a la última) y de descanso (2, 3 y 4 min) predice la serie
siguiente y elige la de mayor carga que cumple los objetivos de calidad; a igual carga, el descanso más corto.
Salvaguardas (REQ-0036, REQ-0041, REQ-0042): nunca más de ±5 kg, nunca subir con dolor, con una repetición bajo
el umbral, con datos no fiables o fuera del rango validado. La decisión final es siempre de la persona.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from gemelo.models.mod001 import LoadVelocityProfile
from gemelo.models.mod002 import FatigueParams, FatigueState, predict_next

LOAD_STEPS = (-5.0, -2.5, 0.0, 2.5, 5.0)
REST_OPTIONS_S = (120.0, 180.0, 240.0)


@dataclass
class Goal:
    reps: int = 5
    vl_target_pct: float = 20.0
    mvt_margin: float = 0.05  # la última repetición prevista debe quedar al menos esto por encima del MVT
    max_risk: float = 0.10
    planned_load: float | None = None  # carga programada; no se recomienda superarla en más de 5 kg


@dataclass
class Option:
    load: float
    rest_s: float
    v_first: float
    v_last: float
    velocity_loss_pct: float
    risk_below_mvt: float
    reps_to_mvt: int
    feasible: bool
    in_validated_range: bool


@dataclass
class Recommendation:
    action: str  # subir | mantener | bajar
    load: float
    rest_s: float
    prediction: Option
    reasons: list[str]
    blocked_increase: list[str]
    alternatives: list[Option] = field(default_factory=list)
    based_on: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        for o in [d["prediction"], *d["alternatives"]]:
            for k in ("v_first", "v_last", "velocity_loss_pct", "risk_below_mvt"):
                o[k] = round(o[k], 3)
        return d


def _n(v: float, d: int = 2) -> str:
    return f"{v:.{d}f}".replace(".", ",")


def recommend(profile: LoadVelocityProfile, params: FatigueParams, state: FatigueState, last_load: float,
              goal: Goal, pain: bool = False, last_set_slow: bool = False, data_invalid: bool = False,
              last_set_vl: float | None = None, based_on: dict | None = None) -> Recommendation:
    blocked = []
    if pain:
        blocked.append("el atleta ha marcado dolor")
    if last_set_slow:
        blocked.append("la serie anterior tuvo una repetición bajo el umbral mínimo de velocidad")
    if data_invalid:
        blocked.append("la serie anterior tiene datos no fiables (Q o K distintos de 0)")
    if last_set_vl is not None and last_set_vl > goal.vl_target_pct:
        blocked.append(f"la serie anterior perdió un {last_set_vl:.0f} % de velocidad, por encima del objetivo")

    options: list[Option] = []
    for step in LOAD_STEPS:
        load = last_load + step
        if load < 20:
            continue
        if goal.planned_load is not None and load > goal.planned_load + 5:
            continue
        in_range = profile.in_validated_range(load)
        for rest in REST_OPTIONS_S:
            pr = predict_next(state, params, profile, load, rest, goal.reps)
            ok = (pr.velocity_loss_pct <= goal.vl_target_pct
                  and pr.v_last >= profile.mvt + goal.mvt_margin
                  and pr.risk_below_mvt <= goal.max_risk
                  and in_range)
            if step > 0 and blocked:
                ok = False
            options.append(Option(float(load), float(rest), float(pr.v_first), float(pr.v_last),
                                  float(pr.velocity_loss_pct), float(pr.risk_below_mvt), int(pr.reps_to_mvt),
                                  bool(ok), bool(in_range)))

    if any(o.load > last_load and not o.in_validated_range for o in options):
        blocked.append("las cargas superiores salen del rango validado del perfil")
        for o in options:
            if o.load > last_load and not o.in_validated_range:
                o.feasible = False

    feasible = [o for o in options if o.feasible]
    reasons: list[str] = []
    if feasible:
        best = max(feasible, key=lambda o: (o.load, -o.rest_s))
        reasons.append(f"Es la mayor carga que mantiene la pérdida prevista bajo el {goal.vl_target_pct:.0f} % "
                       f"y la última repetición por encima de {_n(profile.mvt + goal.mvt_margin)} m/s.")
    else:
        # Nada cumple: la opción más conservadora disponible (menor carga, mayor descanso).
        best = min(options, key=lambda o: (o.load, -o.rest_s))
        reasons.append("Ninguna opción cumple todos los objetivos; se propone la más conservadora. "
                       f"Considera hacer menos de {goal.reps} repeticiones.")
    reasons.append(f"Velocidad prevista {_n(best.v_first)} → {_n(best.v_last)} m/s, pérdida "
                   f"{best.velocity_loss_pct:.0f} %, riesgo de bajar del umbral {100 * best.risk_below_mvt:.0f} %.")
    if state.carry > 0.02:
        reasons.append(f"Fatiga residual estimada: {100 * state.carry:.0f} % de velocidad perdida respecto a fresco.")
    action = "subir" if best.load > last_load else "bajar" if best.load < last_load else "mantener"
    alternatives = sorted((o for o in options if o is not best and o.rest_s == best.rest_s),
                          key=lambda o: -o.load)
    return Recommendation(action, best.load, best.rest_s, best, reasons, blocked, alternatives, based_on or {})
