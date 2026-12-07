"""Simulador del activo por réplica (PLA-06, REQ-0052).

Reinyecta en el bus una sesión grabada en el lago, con el mismo formato que el conector de visión, a
velocidad real o acelerada y con marcas temporales nuevas. Las recomendaciones y alertas grabadas no se
reinyectan: el gemelo las vuelve a calcular.

Sin sesión grabada, ``--synthetic`` genera una sesión sintética marcada como tal (solo para demostración;
nunca se usa para calibrar ni validar).

    python -m gemelo.replay --list
    python -m gemelo.replay --session S20261209T181500Z --speed 10
    python -m gemelo.replay --synthetic --speed 5
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from gemelo.ingest import lake_dir
from gemelo.sim import squat_set
from gemelo.tags import envelope, iso, tag_value, topic_for
from gemelo.vision.pipeline import EdgePipeline

log = logging.getLogger("replay")
REPLAYED_TYPES = {"rep", "set", "input", "position", "heartbeat"}


def _ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def recorded(session: str, root: Path | None = None) -> list[tuple[str, dict]]:
    out = []
    for f in sorted((root or lake_dir()).glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            p = rec["payload"]
            if p.get("body", {}).get("session") == session and p.get("type") in REPLAYED_TYPES:
                out.append((rec["topic"], p))
    out.sort(key=lambda x: x[1]["ts"])
    return out


def list_sessions(root: Path | None = None) -> dict[str, int]:
    counts: dict[str, int] = {}
    for f in sorted((root or lake_dir()).glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            p = json.loads(line)["payload"]
            if p.get("type") == "rep":
                s = p["body"]["session"]
                counts[s] = counts.get(s, 0) + 1
    return counts


def synthetic_session(start: datetime | None = None) -> list[tuple[str, dict]]:
    """Sesión sintética: 3 series de aproximación y 4 de trabajo a 100 kg con descansos de 2 y 4 min."""
    start = start or datetime.now(timezone.utc)
    msgs: list[tuple[str, dict]] = []
    pipe = EdgePipeline(lambda t, m: msgs.append((t, m)), session="SYNTH-" + start.strftime("%Y%m%dT%H%M%SZ"),
                        clock_origin=start, heartbeat_period_s=5.0)
    plan = [  # (carga, tipo, velocidades, descanso después en s)
        (60, "aproximacion", [1.00, 0.98, 0.97], 120),
        (80, "aproximacion", [0.80, 0.79], 150),
        (95, "aproximacion", [0.66], 180),
        (100, "trabajo", [0.62, 0.60, 0.57, 0.55, 0.52], 120),
        (100, "trabajo", [0.57, 0.55, 0.52, 0.49, 0.45], 240),
        (100, "trabajo", [0.58, 0.56, 0.53, 0.50, 0.47], 120),
        (100, "trabajo", [0.53, 0.50, 0.46, 0.42, 0.37], 0),
    ]
    t = 0.0
    for i, (load, kind, vms, rest) in enumerate(plan, 1):
        msgs.append((topic_for("input"), envelope("input", {
            "session": pipe.session, "set": None, "set_type": kind, "goal_reps": 5, "synthetic": True,
            "tags": [tag_value("BAR1.set.load", float(load))]}, ts=pipe.ts(t))))
        samples = squat_set(vms, t0=t, seed=i, fps=30)
        for s in samples:
            pipe.on_sample(s)
        t = samples[-1].t
        t = _stand(pipe, t, 11.0)  # el atleta de pie: la cámara sigue enviando fotogramas y la serie se cierra
        msgs.append((topic_for("input"), envelope("input", {
            "session": pipe.session, "set": i, "synthetic": True,
            "tags": [tag_value("ATL1.set.rpe", 7 + (i > 5)), tag_value("ATL1.set.decision", "seguir")]},
            ts=pipe.ts(t))))
        t = _stand(pipe, t, max(rest - 11.0, 0))
    return msgs


def _stand(pipe: EdgePipeline, t: float, seconds: float, fps: float = 30.0) -> float:
    from gemelo.vision.reps import Sample

    end = t + seconds
    while t < end:
        t += 1 / fps
        pipe.on_sample(Sample(t, 0.0, 1.4))
    return t


def retimed(msgs: list[tuple[str, dict]], speed: float) -> Iterator[tuple[float, str, dict]]:
    """(segundos de espera desde el inicio, tema, mensaje con marcas temporales desplazadas a ahora)."""
    if not msgs:
        return
    t0 = _ts(msgs[0][1]["ts"])
    now = datetime.now(timezone.utc)
    for topic, m in msgs:
        offset = (_ts(m["ts"]) - t0).total_seconds()
        m = json.loads(json.dumps(m))
        m["ts"] = iso(now + timedelta(seconds=offset / speed))
        if "t_start" in m.get("body", {}):
            m["body"]["t_start"] = iso(now + timedelta(seconds=((_ts(m["body"]["t_start"]) - t0).total_seconds()) / speed))
        m.setdefault("body", {})["replay"] = True
        yield offset / speed, topic, m


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--session")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--no-position", action="store_true", help="no reinyectar la posición a 10 Hz")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    if args.list:
        for s, n in list_sessions().items():
            print(f"{s}\t{n} repeticiones")
        return
    if args.synthetic:
        msgs = synthetic_session()
    elif args.session:
        msgs = recorded(args.session)
    else:
        ap.error("indica --session, --synthetic o --list")
    if args.no_position:
        msgs = [x for x in msgs if x[1]["type"] != "position"]
    log.info("Reproduciendo %d mensajes a x%g", len(msgs), args.speed)

    from gemelo.bus import Bus

    bus = Bus("replay")
    while not bus.connected:
        time.sleep(0.2)
    start = time.monotonic()
    for wait, topic, m in retimed(msgs, args.speed):
        delay = wait - (time.monotonic() - start)
        if delay > 0:
            time.sleep(delay)
        bus.publish(topic, m, qos=0 if m["type"] == "position" else 1)
    time.sleep(1)
    bus.close()
    log.info("Réplica terminada")


if __name__ == "__main__":
    main()
