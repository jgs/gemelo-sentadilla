"""Repositorio de modelos: una instancia calibrada por atleta en ``data/models/athletes/<ID>.json``.

Los modelos solo se ejecutan en el backend y el usuario final no puede editarlos (guía 4.7.4). Los ficheros
los genera ``python -m gemelo.calibrate`` a partir del día 1 de cada atleta del conjunto público.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from gemelo.models import mod001
from gemelo.models.mod001 import LoadVelocityProfile
from gemelo.models.mod002 import RirModel


def models_dir() -> Path:
    d = Path(os.environ.get("GEMELO_MODELS_DIR", Path(__file__).resolve().parents[3] / "data" / "models"))
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclass
class AthleteModels:
    athlete: str
    one_rm: float
    profile: LoadVelocityProfile | None
    rir: RirModel
    margin: float
    calibrated: str
    source: str
    validation: dict | None = None

    @classmethod
    def from_dict(cls, d: dict) -> AthleteModels:
        prof = {k: v for k, v in (d["profile"] or {}).items() if k != "e1rm_kg"}
        rir = dict(d["mod002"])
        margin = float(rir.pop("margin", 0.0))
        return cls(d["athlete"], float(d["one_rm_kg"]), LoadVelocityProfile(**prof) if prof else None, RirModel.from_dict(rir),
                   margin, d.get("calibrated", ""), d.get("source", ""), d.get("validation_day2"))

    def to_dict(self) -> dict:
        rir = self.rir.to_dict()
        rir["margin"] = self.margin
        return {"athlete": self.athlete, "one_rm_kg": self.one_rm, "profile": self.profile.to_dict() if self.profile else None,
                "mod002": rir, "calibrated": self.calibrated, "source": self.source,
                "validation_day2": self.validation}


def athletes() -> list[str]:
    d = models_dir() / "athletes"
    return sorted(p.stem for p in d.glob("*.json")) if d.exists() else []


def load_athlete(athlete: str) -> AthleteModels:
    path = models_dir() / "athletes" / f"{athlete}.json"
    if not path.exists():
        raise FileNotFoundError(f"No hay modelos calibrados para {athlete}: ejecuta python -m gemelo.calibrate")
    return AthleteModels.from_dict(json.loads(path.read_text(encoding="utf-8")))


def save_athlete(m: AthleteModels) -> Path:
    d = models_dir() / "athletes"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{m.athlete}.json"
    path.write_text(json.dumps(m.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def validation() -> dict:
    path = models_dir() / "validation.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


__all__ = ["AthleteModels", "athletes", "load_athlete", "save_athlete", "validation", "models_dir", "mod001"]
