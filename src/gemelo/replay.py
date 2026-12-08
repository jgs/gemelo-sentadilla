"""Simulador del activo (PLA-06, REQ-0052).

Dos modos, ambos con el mismo formato de mensajes que el conector de visión:

- ``--athlete A07 --day 2``: reproduce un día real de un atleta del conjunto público (velocidad de cada
  repetición medida en el estudio, trayectoria generada) con descansos de 10 min, comprimibles con
  ``--speed``.
- ``--session ID``: reinyecta una sesión grabada en el lago. Las recomendaciones y alertas grabadas no se
  reinyectan: el gemelo las vuelve a calcular.

    python -m gemelo.replay --athletes
    python -m gemelo.replay --athlete A07 --day 2 --speed 20
    python -m gemelo.replay --list
    python -m gemelo.replay --session A07-D2-20261207T160000Z --speed 10
    python -m gemelo.replay --athlete A08 --day 2 --speed 20 --fallo 2:3   # tapa la cámara en la rep. 3 de la serie 2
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

from gemelo import dataset
from gemelo.dataset import AthleteDay
from gemelo.ingest import lake_dir
from gemelo.sim import squat_set
from gemelo.tags import envelope, iso, tag_value, topic_for
from gemelo.vision.pipeline import EdgePipeline

log = logging.getLogger("replay")
SOURCE = "Jukic et al. (2024), doi 10.14814/phy2.15955"
REPLAYED_TYPES = {"rep", "set", "input", "position", "heartbeat", "truth"}


def _ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def recorded(session: str, root: Path | None = None) -> list[tuple[str, dict]]:
    out = []
    for f in sorted((root or lake_dir()).glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            p = rec["payload"]
            body = p.get("body") or {}
            # Las copias de una reproducción anterior también están en el lago: no se vuelven a enviar.
            if body.get("session") == session and p.get("type") in REPLAYED_TYPES and not body.get("replay"):
                out.append((rec["topic"], p))
    out.sort(key=lambda x: x[1]["ts"])
    return out


def list_sessions(root: Path | None = None) -> dict[str, int]:
    counts: dict[str, int] = {}
    for f in sorted((root or lake_dir()).glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            p = json.loads(line)["payload"]
            if p.get("type") == "rep" and not (p.get("body") or {}).get("replay"):
                s = p["body"]["session"]
                counts[s] = counts.get(s, 0) + 1
    return counts


def dataset_session(day: AthleteDay, rest_s: float = 600.0, start: datetime | None = None,
                    rom: float = 0.55, fps: float = 60.0, publish_truth: bool = True,
                    faults: dict[int, tuple[int, ...]] | None = None) -> list[tuple[str, dict]]:
    """Sesión del simulador a partir de un día real de un atleta del conjunto público.

    Las velocidades medias de cada repetición son las medidas con el transductor (GymAware) en el estudio; la
    trayectoria de la barra que las produce es sintética (perfil sinusoidal, ``gemelo.sim``) y pasa por el
    mismo conector edge que usaría la cámara. El gemelo recibe la carga y las repeticiones, nunca el RIR real:
    este se publica aparte, al cerrar cada serie, en ``gd/est1/truth`` para la interfaz y la verificación.

    ``faults`` ({serie: (repeticiones,)}) provoca el modo de fallo «marcador perdido» en esas repeticiones: el
    conector las publica con K = 20, MOD-003 las señala (DATO_NO_VALIDO) y MOD-002 no las usa para estimar.
    """
    start = start or datetime.now(timezone.utc)
    msgs: list[tuple[str, dict]] = []
    sid = f"{day.athlete}-D{day.day}-" + start.strftime("%Y%m%dT%H%M%SZ")
    pipe = EdgePipeline(lambda t, m: msgs.append((t, m)), session=sid, clock_origin=start, heartbeat_period_s=5.0)
    meta = {"session": sid, "source": SOURCE, "athlete": day.athlete, "day": day.day}
    t = 0.0
    pipe.ts(t)
    for i, s in enumerate(day.sets, 1):
        msgs.append((topic_for("input"), envelope("input", {
            **meta, "set": None, "tags": [tag_value("BAR1.set.load", float(s.load))]}, ts=pipe.ts(t))))
        t = _stand(pipe, t, 5.0, fps)
        samples = squat_set([r.mv for r in s.reps], rom=rom, t0=t, seed=i, fps=fps, exact=True,
                            occlude=tuple((faults or {}).get(i, ())))
        for smp in samples:
            pipe.on_sample(smp)
        t = _stand(pipe, samples[-1].t, 11.0, fps)  # el atleta de pie: la serie se cierra tras 10 s sin repeticiones
        if publish_truth:
            msgs.append((topic_for("truth"), envelope("truth", {
                **meta, "set": i, "pct_1rm": round(s.pct, 3), "n_reps": s.n_reps,
                "mv": [round(r.mv, 3) for r in s.reps], "rir": [r.rir for r in s.reps]}, ts=pipe.ts(t))))
        if i < len(day.sets):
            t = _stand(pipe, t, max(rest_s - 16.0, 0.0), fps)
    return msgs


def parse_faults(spec: str | None) -> dict[int, tuple[int, ...]]:
    """``"2:3"`` o ``"2:3,2:4,3:1"`` → {2: (3, 4), 3: (1,)} (serie:repetición, desde 1)."""
    out: dict[int, list[int]] = {}
    for part in filter(None, (spec or "").replace(" ", "").split(",")):
        s, _, r = part.partition(":")
        if not (s.isdigit() and r.isdigit()) or int(s) < 1 or int(r) < 1:
            raise ValueError(f"Fallo mal escrito: {part!r} (formato SERIE:REPETICIÓN, p. ej. 2:3)")
        out.setdefault(int(s), []).append(int(r))
    return {k: tuple(v) for k, v in out.items()}


def _stand(pipe: EdgePipeline, t: float, seconds: float, fps: float = 30.0) -> float:
    from gemelo.vision.reps import Sample

    end = t + seconds
    while t < end:
        t += 1 / fps
        pipe.on_sample(Sample(t, 0.0, 1.4))
    return t


def replay_id(session: str, now: datetime | None = None) -> str:
    """Identificador propio de cada reproducción de una sesión grabada: no se mezcla con el original."""
    return f"{session}-R{(now or datetime.now(timezone.utc)):%Y%m%dT%H%M%SZ}"


def retimed(msgs: list[tuple[str, dict]], speed: float,
            mark_replay: bool = False, new_session: str | None = None) -> Iterator[tuple[float, str, dict]]:
    """(segundos de espera desde el inicio, tema, mensaje con marcas temporales desplazadas a ahora).

    ``mark_replay`` marca las copias de una sesión grabada para que no se vuelvan a reproducir; las sesiones nuevas
    del simulador no se marcan, porque son sesiones propias que luego se pueden reproducir con ``--session``.
    """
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
        if mark_replay:
            m.setdefault("body", {})["replay"] = True
        if new_session and m.get("body", {}).get("session"):
            m["body"]["replay_of"] = m["body"]["session"]  # trazabilidad con la sesión grabada
            m["body"]["session"] = new_session
        yield offset / speed, topic, m


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--session")
    ap.add_argument("--athlete", help="ID del atleta del conjunto público (p. ej. A07)")
    ap.add_argument("--day", type=int, default=2, help="día del estudio (1 = calibración, 2 = validación)")
    ap.add_argument("--rest", type=float, default=600.0, help="descanso entre series en s (estudio: 600)")
    ap.add_argument("--athletes", action="store_true", help="lista los atletas del conjunto")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--no-position", action="store_true", help="no reinyectar la posición a 10 Hz")
    ap.add_argument("--fallo", metavar="SERIE:REP[,...]",
                    help="anomalía provocada: tapa el marcador en esas repeticiones (modo de fallo K = 20)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    if args.list:
        for s, n in list_sessions().items():
            print(f"{s}\t{n} repeticiones")
        return
    if args.athletes:
        for a, days in dataset.by_athlete(dataset.load()).items():
            d = next(iter(days.values()))
            print(f"{a}\t1RM {d.one_rm:g} kg\tdías {sorted(days)}")
        return
    if args.athlete:
        days = dataset.by_athlete(dataset.load())
        if args.athlete not in days or args.day not in days[args.athlete]:
            ap.error(f"no hay datos de {args.athlete} día {args.day}")
        try:
            faults = parse_faults(args.fallo)
        except ValueError as e:
            ap.error(str(e))
        msgs = dataset_session(days[args.athlete][args.day], rest_s=args.rest, faults=faults)
    elif args.session:
        msgs = recorded(args.session)
        if not msgs:
            ap.error(f"la sesión {args.session} no está en el lago (consulta --list)")
    else:
        ap.error("indica --athlete, --session, --athletes o --list")
    if args.no_position:
        msgs = [x for x in msgs if x[1]["type"] != "position"]
    log.info("Reproduciendo %d mensajes a x%g", len(msgs), args.speed)

    from gemelo.bus import Bus

    bus = Bus("replay")
    while not bus.connected:
        time.sleep(0.2)
    start = time.monotonic()
    new_session = replay_id(args.session) if args.session else None
    if new_session:
        log.info("La reproducción de %s se publica como la sesión %s", args.session, new_session)
    for wait, topic, m in retimed(msgs, args.speed, mark_replay=bool(args.session), new_session=new_session):
        delay = wait - (time.monotonic() - start)
        if delay > 0:
            time.sleep(delay)
        bus.publish(topic, m, qos=0 if m["type"] == "position" else 1)
    time.sleep(1)
    bus.close()
    log.info("Réplica terminada")


if __name__ == "__main__":
    main()
