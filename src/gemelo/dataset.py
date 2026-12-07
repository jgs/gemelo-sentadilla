"""Adaptador del conjunto de datos público usado como activo real del gemelo.

Fuente: Jukic, I., Prnjak, K., Helms, E. R. y McGuigan, M. R. (2024). Modeling the repetitions-in-reserve-velocity
relationship: a valid method for resistance training monitoring and prescription, and fatigue management.
*Physiological Reports*, 12(5), e15955. https://doi.org/10.14814/phy2.15955
Datos: https://osf.io/5ejcp/ (fichero ``Dataset.xlsx``).

46 personas entrenadas, sentadilla trasera con barra libre, dos días (test–retest, 72 h entre ellos). Cada día,
una serie hasta el fallo al 90 %, al 80 % y al 70 % de 1RM, en ese orden y con 10 min de descanso. Velocidad
media de cada repetición medida con un transductor lineal (GymAware), y RIR de cada repetición conocido a
posteriori (repeticiones hasta el fallo).

El fichero no se incluye en el repositorio (no declara licencia de redistribución); se descarga una vez y se
coloca en ``data/publico/Dataset.xlsx``. Su SHA-256 se comprueba al cargarlo.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path

SHA256 = "262432a7d38ff314c45f7120b02d585093f7c41a19e6ec454f0a7ddd214f880e"
SOURCE_URL = "https://osf.io/download/ehvq8/"


def default_path() -> Path:
    return Path(os.environ.get("GEMELO_DATASET",
                               Path(__file__).resolve().parents[2] / "data" / "publico" / "Dataset.xlsx"))


@dataclass
class RepObs:
    rep: int
    mv: float  # velocidad media concéntrica, m/s
    pv: float | None
    rir: int  # repeticiones en reserva reales (solo para calibrar y validar, nunca se envían al gemelo)


@dataclass
class SetObs:
    order: int  # 1, 2, 3 dentro del día
    load: float  # kg
    pct: float  # fracción de 1RM del día (0–1)
    reps: list[RepObs] = field(default_factory=list)

    @property
    def n_reps(self) -> int:
        return len(self.reps)


@dataclass
class AthleteDay:
    athlete: str  # "A02"
    day: int  # 1 o 2
    sex: str
    body_mass: float
    one_rm: float  # 1RM medido ese día (kg)
    sets: list[SetObs] = field(default_factory=list)


def check_file(path: Path) -> None:
    h = hashlib.sha256(path.read_bytes()).hexdigest()
    if h != SHA256:
        raise ValueError(f"{path} no coincide con el fichero publicado (SHA-256 {h[:12]}…). Descárgalo de {SOURCE_URL}")


def from_frame(df) -> list[AthleteDay]:  # noqa: ANN001 (pandas opcional en tiempo de importación)
    out: list[AthleteDay] = []
    for (aid, day), g in df.groupby(["ID", "Day"], sort=True):
        first = g.iloc[0]
        ad = AthleteDay(f"A{int(aid):02d}", int(str(day).split()[-1]), str(first["Sex"]), float(first["BM"]),
                        float(first["Day.1RM"]))
        for order, (_, s) in enumerate(sorted(g.groupby("Set"), key=lambda x: x[0]), start=1):
            s = s.sort_values("Rep")
            so = SetObs(order, float(s["Weight"].iloc[0]), float(s["Day.Perc.1RM"].iloc[0]) / 100.0)
            for _, r in s.iterrows():
                pv = r.get("RIGHT.GYM.PV")
                so.reps.append(RepObs(int(r["Rep"]), float(r["RIGHT.GYM.MV"]),
                                      None if pv != pv else float(pv), int(r["RIR"])))
            ad.sets.append(so)
        out.append(ad)
    return out


def load(path: Path | None = None, verify: bool = True) -> list[AthleteDay]:
    import pandas as pd

    path = path or default_path()
    if not path.exists():
        raise FileNotFoundError(f"Falta {path}. Descárgalo de {SOURCE_URL} (ver README).")
    if verify:
        check_file(path)
    return from_frame(pd.read_excel(path))


def by_athlete(days: list[AthleteDay]) -> dict[str, dict[int, AthleteDay]]:
    out: dict[str, dict[int, AthleteDay]] = {}
    for d in days:
        out.setdefault(d.athlete, {})[d.day] = d
    return out
