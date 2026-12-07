"""MOD-001 · Perfil carga–velocidad individual (nivel 3, analítico).

Relación lineal entre la carga y la velocidad media concéntrica de la repetición más rápida de una serie sin
fatiga previa relevante (series de aproximación):

    v(L) = a + b · L          (b < 0)

Se calibra por puntos de carga (guía 4.7.4) con mínimos cuadrados ponderados: los puntos del día pesan 1 y
los de sesiones anteriores se olvidan con semivida ``half_life_days``. El 1RM estimado es la carga a la que la
recta corta el umbral mínimo de velocidad (MVT).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np

MODEL_ID = "MOD-001"
VERSION = "0.1"
DEFAULT_MVT = 0.30  # m/s, sentadilla; TBD: calibrar con series test (ficha MOD-001)


@dataclass
class ProfilePoint:
    load: float  # kg
    v: float  # m/s, repetición más rápida de la serie
    age_days: float = 0.0


@dataclass
class LoadVelocityProfile:
    a: float
    b: float
    residual_sd: float
    load_min: float
    load_max: float
    n_points: int
    mvt: float = DEFAULT_MVT

    # Margen fuera del rango calibrado dentro del cual aún se acepta extrapolar (rango validado).
    EXTRAPOLATION = 0.05

    def predict(self, load: float) -> float:
        return self.a + self.b * load

    def in_validated_range(self, load: float) -> bool:
        lo = self.load_min * (1 - self.EXTRAPOLATION)
        hi = self.load_max * (1 + self.EXTRAPOLATION)
        return lo <= load <= hi

    def e1rm(self) -> float:
        return (self.mvt - self.a) / self.b

    def relative_load(self, load: float) -> float:
        return load / self.e1rm()

    def to_dict(self) -> dict:
        d = asdict(self)
        d["e1rm_kg"] = round(self.e1rm(), 1)
        return d


def fit(points: list[ProfilePoint], half_life_days: float = 14.0, mvt: float = DEFAULT_MVT) -> LoadVelocityProfile:
    if len({p.load for p in points}) < 2:
        raise ValueError("MOD-001 necesita al menos dos cargas distintas para calibrar")
    loads = np.array([p.load for p in points])
    vs = np.array([p.v for p in points])
    w = np.array([0.5 ** (p.age_days / half_life_days) for p in points])
    X = np.column_stack([np.ones_like(loads), loads])
    W = np.sqrt(w)
    coef, *_ = np.linalg.lstsq(X * W[:, None], vs * W, rcond=None)
    a, b = float(coef[0]), float(coef[1])
    if b >= 0:
        raise ValueError("Pendiente no negativa: datos incoherentes para un perfil carga–velocidad")
    resid = vs - (a + b * loads)
    dof = max(len(points) - 2, 1)
    sd = float(math.sqrt(np.sum(w * resid**2) / np.sum(w) * len(points) / dof))
    sd = max(sd, 0.02)  # suelo: la resolución de la medida por visión no permite afirmar menos incertidumbre
    return LoadVelocityProfile(a, b, sd, float(min(loads)), float(max(loads)), len(points), mvt)
