"""Repositorio de modelos: parámetros calibrados y versionados en ``data/models``.

Los modelos solo se ejecutan en el backend y el usuario final no puede editarlos (guía 4.7.4). Cada
recalibración escribe un fichero nuevo con fecha y deja ``current.json`` apuntando a él.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from gemelo.models import mod001, mod002
from gemelo.models.mod001 import LoadVelocityProfile, ProfilePoint
from gemelo.models.mod002 import FatigueParams


def models_dir() -> Path:
    d = Path(os.environ.get("GEMELO_MODELS_DIR", Path(__file__).resolve().parents[3] / "data" / "models"))
    d.mkdir(parents=True, exist_ok=True)
    return d


# Perfil de partida mientras no haya datos propios: valores típicos de sentadilla (TBD, se sustituye en la
# primera sesión con series de aproximación). Marcado como no validado.
DEFAULT_PROFILE_POINTS = [{"load": 60.0, "v": 1.00, "date": "2000-01-01"},
                          {"load": 100.0, "v": 0.60, "date": "2000-01-01"}]


def load_current() -> dict:
    cur = models_dir() / "current.json"
    if cur.exists():
        return json.loads(cur.read_text(encoding="utf-8"))
    return {
        "version": "default",
        "validated": False,
        "profile_points": DEFAULT_PROFILE_POINTS,
        "mod002": asdict(FatigueParams()),
        "mvt": mod001.DEFAULT_MVT,
    }


def save(profile_points: list[dict], params: FatigueParams, mvt: float, validation: dict | None) -> str:
    version = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    doc = {
        "version": version,
        "validated": bool(validation and validation.get("passed")),
        "profile_points": profile_points,
        "mod002": asdict(params),
        "mvt": mvt,
        "validation": validation or {},
        "models": {mod001.MODEL_ID: mod001.VERSION, mod002.MODEL_ID: mod002.VERSION},
    }
    d = models_dir()
    (d / f"params_{version}.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    (d / "current.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    return version


def profile_from(doc: dict, extra_points: list[ProfilePoint] | None = None,
                 today: datetime | None = None) -> LoadVelocityProfile:
    """Perfil con los puntos históricos (envejecidos según su fecha) más los del día (edad 0)."""
    today = today or datetime.now(timezone.utc)
    pts = []
    for p in doc["profile_points"]:
        age = (today.date() - datetime.fromisoformat(p["date"]).date()).days
        pts.append(ProfilePoint(p["load"], p["v"], max(age, 0)))
    pts += extra_points or []
    return mod001.fit(pts, mvt=doc.get("mvt", mod001.DEFAULT_MVT))


def params_from(doc: dict) -> FatigueParams:
    return FatigueParams(**doc["mod002"])
