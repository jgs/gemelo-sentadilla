"""Prueba de extremo a extremo del conector sin cámara ni broker: fotogramas sintéticos → mensajes."""

from datetime import datetime, timezone

import cv2
import numpy as np
import pytest

from gemelo.sim import squat_set
from gemelo.tags import K_OK, Q_FAIL, Q_OK
from gemelo.vision.pipeline import EdgePipeline
from gemelo.vision.reps import Sample
from gemelo.vision.tracker import MarkerTracker, TrackerConfig

PX_PER_M = 400.0
H, W = 720, 720


def render(sample: Sample) -> np.ndarray:
    frame = np.full((H, W, 3), 40, np.uint8)
    cx = int(round(200 + sample.x * PX_PER_M))
    cy = int(round(H - sample.y * PX_PER_M))
    cv2.circle(frame, (cx, cy), 90, (90, 90, 90), -1)  # disco
    cv2.circle(frame, (cx, cy), 10, (60, 255, 60), -1)  # marcador verde
    return frame


def collect():
    msgs = []
    pipe = EdgePipeline(lambda topic, m: msgs.append((topic, m)),
                        clock_origin=datetime(2026, 12, 7, 18, 0, tzinfo=timezone.utc))
    return pipe, msgs


def test_tracker_and_pipeline_publish_reps_with_vqk():
    truth: list[float] = []
    samples = squat_set([0.6, 0.55, 0.5], fps=30, noise_m=0.0, seed=1, truth=truth)
    tracker = MarkerTracker(TrackerConfig(px_per_m=PX_PER_M))
    pipe, msgs = collect()
    for s in samples:
        c = tracker.locate(render(s))
        assert c is not None
        x, y = tracker.to_metres(c, H)
        pipe.on_sample(Sample(s.t, x - 200 / PX_PER_M, y))
    pipe.tick(samples[-1].t + 11)

    reps = [m for t, m in msgs if m["type"] == "rep"]
    assert [m["body"]["rep"] for m in reps] == [1, 2, 3]
    for m, v in zip(reps, truth):
        tags = {tg["t"]: tg for tg in m["body"]["tags"]}
        assert tags["BAR1.rep.vmean"]["v"] == pytest.approx(v, abs=0.03)
        assert all(tg["q"] == Q_OK and tg["k"] == K_OK for tg in tags.values())
        assert m["ts"].endswith("Z") and m["ts"].startswith("2026-12-07T18:")

    sets = [m for t, m in msgs if m["type"] == "set"]
    assert [s["body"]["tags"][0]["v"] for s in sets] == ["in_set", "ended"]
    vloss = sets[-1]["body"]["tags"][1]
    assert vloss["t"] == "BAR1.set.vloss" and vloss["v"] == pytest.approx(100 * (0.6 - 0.5) / 0.6, abs=6)
    assert any(t == "gd/est1/heartbeat" for t, _ in msgs)


def test_camera_dropout_sets_q1_on_the_set():
    samples = squat_set([0.6, 0.55], fps=30, seed=2)
    pipe, msgs = collect()
    cut_from = samples[len(samples) // 2].t
    for s in samples:
        if cut_from <= s.t < cut_from + 2.0:  # 2 s sin fotogramas en mitad de la serie
            pipe.tick(s.t)
            continue
        pipe.on_sample(s)
    pipe.tick(samples[-1].t + 11)
    end = [m for t, m in msgs if m["type"] == "set"][-1]
    assert end["body"]["tags"][0]["q"] == Q_FAIL
    hb = [m for t, m in msgs if m["type"] == "heartbeat"]
    assert any(m["body"]["tags"][0]["v"] == 0 for m in hb)
