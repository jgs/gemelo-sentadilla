"""Casos límite corregidos en la revisión del 8-dic (no deben volver)."""

import json

from gemelo import replay
from gemelo.models.mod002 import RirModel
from gemelo.models.monitor import _parse_ts
from gemelo.models.recommender import Goal, recommend_load


def model(points=((0.7, 12.0), (0.8, 8.0), (0.9, 4.0))):
    return RirModel(0.9, -0.6, 0.05, 0.0, list(points), 0.3, pct_range=(0.7, 0.9))


def test_recommender_keeps_load_below_validated_range_instead_of_lowering_it():
    r = recommend_load(model(), one_rm=150, last_load=50, goal=Goal())
    assert r.action == "mantener" and r.load == 50
    assert any("rango validado" in b for b in r.blocked_increase)


def test_recommender_survives_a_non_positive_load():
    r = recommend_load(model(), one_rm=150, last_load=-50, goal=Goal())
    assert r.action == "mantener"


def test_capacity_with_repeated_relative_load():
    m = model(((0.7, 12.0), (0.7, 11.0), (0.9, 4.0)))
    assert m.capacity(0.6) > m.capacity(0.7) == 11.5


def test_timestamp_without_zone_is_read_as_utc():
    assert _parse_ts("2026-12-07T10:00:00").tzinfo is not None
    assert _parse_ts(None) is None


def test_replayed_copies_are_not_replayed_again(tmp_path):
    rep = {"type": "rep", "ts": "2026-12-07T10:00:00Z", "body": {"session": "S1", "set": 1, "rep": 1, "tags": []}}
    copy = json.loads(json.dumps(rep))
    copy["ts"], copy["body"]["replay"] = "2026-12-08T10:00:00Z", True
    (tmp_path / "2026-12-07.jsonl").write_text(
        "\n".join(json.dumps({"topic": "t", "payload": p}) for p in (rep, copy)) + "\n", encoding="utf-8")
    assert len(replay.recorded("S1", root=tmp_path)) == 1
    assert replay.list_sessions(root=tmp_path) == {"S1": 1}


def test_simulator_session_can_be_replayed(tmp_path):
    rep = {"type": "rep", "ts": "2026-12-07T10:00:00Z", "body": {"session": "A08-D2-X", "set": 1, "rep": 1, "tags": []}}
    sent = [m for _, _, m in replay.retimed([("t", rep)], 20)]  # así publica el simulador (--athlete y «Simular»)
    (tmp_path / "2026-12-07.jsonl").write_text(json.dumps({"topic": "t", "payload": sent[0]}) + "\n", encoding="utf-8")
    assert replay.list_sessions(root=tmp_path) == {"A08-D2-X": 1}
    assert len(replay.recorded("A08-D2-X", root=tmp_path)) == 1
    assert all(m["body"]["replay"] for _, _, m in replay.retimed([("t", rep)], 20, mark_replay=True))


def test_replaying_a_recorded_session_does_not_mix_with_the_original():
    rep = {"type": "rep", "ts": "2026-12-07T10:00:00Z", "body": {"session": "A08-D2-X", "set": 1, "rep": 1, "tags": []}}
    new = replay.replay_id("A08-D2-X")
    sent = [m for _, _, m in replay.retimed([("t", rep)], 20, mark_replay=True, new_session=new)]
    assert sent[0]["body"]["session"] == new != "A08-D2-X" and sent[0]["body"]["replay_of"] == "A08-D2-X"
    assert rep["body"]["session"] == "A08-D2-X"  # el original no se toca
