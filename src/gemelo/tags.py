"""Catálogo de tags, códigos de calidad (Q) y coherencia (K) y formato de mensajes.

El catálogo vive en ``config/tags.json``; este módulo es la única forma en que el código lo lee, para que el
documento de interfaz y la implementación no puedan divergir.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

Q_OK = 0
Q_FAIL = 1

K_OK = 0
K_UNINITIALISED = 10
K_MARKER_LOST = 20
K_OVER_RANGE = 30
K_UNDER_RANGE = 40
K_INCOHERENT = 50
K_MANUAL_UNCONFIRMED = 60

RANGE_MARGIN = 0.10  # guía 4.5.1: fuera de rango con un 10 % de margen

TOPIC_ROOT = "gd/est1"


def config_dir() -> Path:
    env = os.environ.get("GEMELO_CONFIG_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "config"


@dataclass(frozen=True)
class TagDef:
    t: str
    elemento: str
    tipo: str
    unidad: str
    min: float | None
    max: float | None


@lru_cache(maxsize=1)
def catalog() -> dict[str, TagDef]:
    raw = json.loads((config_dir() / "tags.json").read_text(encoding="utf-8"))
    return {
        d["t"]: TagDef(d["t"], d["elemento"], d["tipo"], d["unidad"], d.get("min"), d.get("max"))
        for d in raw["tags"]
    }


def coherence(tag: str, value: Any) -> int:
    """Código K por rango físico del catálogo (0 si el tag no tiene rango numérico)."""
    d = catalog()[tag]
    if value is None:
        return K_UNINITIALISED
    if d.min is None or d.max is None or not isinstance(value, (int, float)):
        return K_OK
    span = d.max - d.min
    if value > d.max + RANGE_MARGIN * span:
        return K_OVER_RANGE
    if value < d.min - RANGE_MARGIN * span:
        return K_UNDER_RANGE
    return K_OK


def utc_now_iso() -> str:
    return iso(datetime.now(timezone.utc))


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def tag_value(tag: str, value: Any, q: int = Q_OK, k: int | None = None) -> dict[str, Any]:
    """Una muestra V/Q/K de un tag. K se calcula por rango si no se fuerza."""
    if tag not in catalog():
        raise KeyError(f"Tag no declarado en el catálogo: {tag}")
    if k is None:
        k = coherence(tag, value)
    if isinstance(value, float):
        value = round(value, 4)
    return {"t": tag, "v": value, "q": q, "k": k}


def topic_for(kind: str) -> str:
    """Temas MQTT jerárquicos: gd/est1/<tipo>."""
    return f"{TOPIC_ROOT}/{kind}"


def envelope(kind: str, body: dict[str, Any], ts: str | None = None) -> dict[str, Any]:
    """Envoltura común de todos los mensajes del bus (ver docs/05_Interfaces.md)."""
    return {"type": kind, "ts": ts or utc_now_iso(), "body": body}
