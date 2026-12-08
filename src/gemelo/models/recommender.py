"""Recomendador (modelo de nivel 1 sobre MOD-001 y MOD-002).

Dos decisiones, ambas como recomendación a la persona, que es quien decide:

1. **Durante la serie:** seguir o parar cuando el RIR estimado alcanza el objetivo (por defecto, 2). Lo
   calcula ``mod002.SetTracking``.
2. **Antes de la siguiente serie:** la carga (en pasos de 2,5 kg) con la que se esperan hacer las repeticiones
   objetivo dejando el RIR objetivo, usando la capacidad de repeticiones de MOD-002 corregida con lo que el
   atleta ha rendido hoy.

Salvaguardas (REQ-0041, REQ-0042): nunca subir más de 5 kg respecto a la serie anterior; no subir con dolor,
con una repetición bajo el umbral mínimo de velocidad, con datos no fiables o fuera del rango validado.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from gemelo.models.mod002 import RirModel

MAX_INCREASE_KG = 5.0
STEP_KG = 2.5


@dataclass
class Goal:
    reps: int = 5
    target_rir: float = 2.0


@dataclass
class LoadOption:
    load: float
    pct: float
    expected_capacity: float
    expected_rir: float
    in_validated_range: bool


@dataclass
class Recommendation:
    action: str  # subir | mantener | bajar
    load: float
    reps: int
    expected_rir: float
    reasons: list[str]
    blocked_increase: list[str]
    alternatives: list[LoadOption] = field(default_factory=list)
    based_on: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["expected_rir"] = round(d["expected_rir"], 1)
        for o in d["alternatives"]:
            for k in ("pct", "expected_capacity", "expected_rir"):
                o[k] = round(o[k], 2)
        return d


def _n(v: float, d: int = 1) -> str:
    return f"{v:.{d}f}".replace(".", ",")


def recommend_load(model: RirModel, one_rm: float, last_load: float, goal: Goal, capacity_factor: float = 1.0,
                   pain: bool = False, last_set_slow: bool = False, data_invalid: bool = False,
                   based_on: dict | None = None) -> Recommendation:
    blocked = []
    if pain:
        blocked.append("el atleta ha marcado dolor")
    if last_set_slow:
        blocked.append("la serie anterior tuvo una repetición bajo el umbral mínimo de velocidad")
    if data_invalid:
        blocked.append("la serie anterior tiene datos no fiables (Q o K distintos de 0)")

    options: list[LoadOption] = []
    load = round(last_load * 0.80 / STEP_KG) * STEP_KG
    while load <= last_load + MAX_INCREASE_KG + 1e-9:
        p = load / one_rm
        cap = model.capacity(p) * capacity_factor
        options.append(LoadOption(float(load), float(p), float(cap), float(cap - goal.reps),
                                  bool(model.in_validated_range(p))))
        load += STEP_KG
    if not options:  # carga anterior no válida (<= 0): no hay nada que proponer
        cap = model.capacity(max(last_load, 0.0) / one_rm) * capacity_factor
        options = [LoadOption(float(last_load), float(last_load / one_rm), float(cap), float(cap - goal.reps), False)]
    allowed = [o for o in options if o.in_validated_range and (o.load <= last_load or not blocked)]
    if not allowed:
        # Fuera del rango validado no se extrapola un cambio: se propone mantener (la opción más cercana a la carga actual).
        allowed = [min(options, key=lambda o: abs(o.load - last_load))]
        blocked.append("ninguna carga cercana está dentro del rango validado del modelo")
    # La carga más alta que deja al menos el RIR objetivo; si ninguna, la que más reserva deja.
    ok = [o for o in allowed if o.expected_rir >= goal.target_rir]
    best = max(ok, key=lambda o: o.load) if ok else max(allowed, key=lambda o: o.expected_rir)
    # Menos de un paso de diferencia es redondeo a los discos (las cargas del estudio no van de 2,5 en 2,5), no un cambio.
    diff = best.load - last_load
    action = "mantener" if abs(diff) < STEP_KG - 1e-9 else "subir" if diff > 0 else "bajar"
    reasons = [
        f"Con {_n(best.load)} kg ({_n(100 * best.pct, 0)} % de 1RM) se esperan unas {_n(best.expected_capacity)} "
        f"repeticiones hasta el fallo: {goal.reps} repeticiones dejarían unas {_n(best.expected_rir)} en reserva.",
    ]
    if abs(capacity_factor - 1) >= 0.05:
        trend = "más" if capacity_factor > 1 else "menos"
        reasons.append(f"Hoy rindes un {_n(abs(capacity_factor - 1) * 100, 0)} % {trend} repeticiones de lo que "
                       "marca tu calibración, y la recomendación lo tiene en cuenta.")
    if not ok:
        reasons.append(f"Ninguna carga permitida deja {_n(goal.target_rir, 0)} repeticiones en reserva: "
                       f"considera hacer menos de {goal.reps}.")
    alternatives = sorted((o for o in options if o is not best and abs(o.load - best.load) <= 5),
                          key=lambda o: -o.load)
    return Recommendation(action, best.load, goal.reps, best.expected_rir, reasons, blocked, alternatives,
                          based_on or {})
