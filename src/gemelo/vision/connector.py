"""Conector edge: cámara IP del móvil → repeticiones en el bus MQTT.

Uso:
    python -m gemelo.vision.connector --source http://192.168.1.50:8080/video
    python -m gemelo.vision.connector --source grabacion.mp4 --px-per-m 520   # vídeo grabado

``--source`` acepta la URL de IP Webcam o DroidCam, un índice de cámara local o un fichero de vídeo.
"""

from __future__ import annotations

import argparse
import logging
import os
import time

import cv2

from gemelo.bus import Bus
from gemelo.vision.pipeline import EdgePipeline
from gemelo.vision.reps import Sample
from gemelo.vision.tracker import MarkerTracker, TrackerConfig

log = logging.getLogger("edge_vision")


def open_source(src: str) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(int(src) if src.isdigit() else src)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # siempre el fotograma más reciente: prima la latencia
    return cap


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=os.environ.get("CAMERA_URL", "0"))
    ap.add_argument("--px-per-m", type=float, default=float(os.environ.get("PX_PER_M") or 0) or None)
    ap.add_argument("--set-gap", type=float, default=10.0, help="segundos sin repeticiones que cierran la serie")
    ap.add_argument("--file-clock", action="store_true",
                    help="usar el reloj del vídeo (para ficheros grabados) en vez del reloj real")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    bus = Bus("edge_vision")
    pipe = EdgePipeline(lambda topic, msg: bus.publish(topic, msg, qos=0 if msg["type"] == "position" else 1),
                        set_gap_s=args.set_gap)
    tracker = MarkerTracker(TrackerConfig(px_per_m=args.px_per_m))
    cap = open_source(args.source)
    log.info("Sesión %s, fuente %s", pipe.session, args.source)

    t0 = time.monotonic()
    while True:
        ok, frame = cap.read()
        now = time.monotonic() - t0
        if not ok:
            pipe.tick(now)
            if args.file_clock:
                break
            log.warning("Sin fotograma; reabriendo la cámara")
            time.sleep(0.5)
            cap.release()
            cap = open_source(args.source)
            continue
        if args.file_clock:
            now = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        if tracker.px_per_m is None and tracker.calibrate_from_plate(frame) is None:
            pipe.tick(now)  # sin escala no se publica posición (K=10)
            continue
        c = tracker.locate(frame)
        if c is None:
            pipe.on_sample(Sample(now, None, None))
        else:
            x, y = tracker.to_metres(c, frame.shape[0])
            pipe.on_sample(Sample(now, x, y))
    # Vídeo grabado: dejar pasar el tiempo de cierre de serie para publicar la última.
    pipe.tick(now + args.set_gap + 1)
    time.sleep(1)
    bus.close()


if __name__ == "__main__":
    main()
