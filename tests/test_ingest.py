"""REQ-0023: una caída de la base de datos no pierde datos, ni aunque la ingesta se reinicie."""

import psycopg

from gemelo.ingest import Store


class FakeCursor:
    def __init__(self, sink):
        self.sink = sink

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def executemany(self, sql, rows):
        self.sink.extend(rows)

    def execute(self, sql, row):
        self.sink.append(row)


class FakeConn:
    closed = False

    def __init__(self, sink):
        self.sink = sink

    def cursor(self):
        return FakeCursor(self.sink)

    def close(self):
        self.closed = True


def msg(i):
    return {"type": "rep", "ts": f"2026-12-07T10:00:0{i}Z", "body": {"session": "S", "set": 1, "rep": i,
                                                                   "tags": [{"t": "BAR1.rep.vmean", "v": 0.5}]}}


def test_pending_survives_restart(tmp_path, monkeypatch):
    spool = tmp_path / "pendiente_bd.jsonl"

    def down(*a, **k):
        raise psycopg.OperationalError("caída")

    monkeypatch.setattr(psycopg, "connect", down)
    s = Store("dsn", spool)
    for i in range(1, 4):
        s.write(msg(i))
    assert len(s.pending) == 3 and len(spool.read_text(encoding="utf-8").splitlines()) == 3

    sink = []  # la ingesta se reinicia y la base vuelve
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: FakeConn(sink))
    s2 = Store("dsn", spool)
    assert len(s2.pending) == 3
    s2.flush()
    assert [r[3] for r in sink] == [1, 2, 3]
    assert not spool.exists() and not s2.pending


def test_malformed_message_is_set_aside_and_does_not_block_the_queue(tmp_path):
    sink = []
    store = Store("postgresql://x", spool=tmp_path / "pendiente_bd.jsonl")
    store.conn = FakeConn(sink)
    bad = {"type": "rep", "ts": "2026-12-07T10:00:00Z", "body": {"session": "S", "tags": [{"v": 1}]}}  # sin "t"
    store.write(bad)
    store.write(msg(1))
    assert not store.pending and len(sink) == 1
    assert (tmp_path / "descartados_bd.jsonl").exists()


def test_db_down_does_not_retry_on_every_message(tmp_path, monkeypatch):
    calls = []

    def down(*a, **k):
        calls.append(1)
        raise psycopg.OperationalError("caída")

    monkeypatch.setattr(psycopg, "connect", down)
    s = Store("dsn", tmp_path / "pendiente_bd.jsonl")
    for i in range(1, 51):
        s.write(msg(i))
    assert len(calls) == 1 and len(s.pending) == 50  # todo en cola, un solo intento mientras dura la espera


def test_deferred_writes_are_grouped_and_flushed_together(tmp_path):
    sink = []
    store = Store("postgresql://x", spool=tmp_path / "pendiente_bd.jsonl")
    store.conn = FakeConn(sink)
    for i in range(1, 6):
        store.write(msg(i), defer=True)
    assert not sink and len(store.pending) == 5  # agrupados hasta el próximo volcado
    assert store.flush() == 5
    assert [r[3] for r in sink] == [1, 2, 3, 4, 5] and not store.pending


def test_deferred_writes_go_to_disk_when_the_db_is_down(tmp_path, monkeypatch):
    def down(*a, **k):
        raise psycopg.OperationalError("caída")

    monkeypatch.setattr(psycopg, "connect", down)
    spool = tmp_path / "pendiente_bd.jsonl"
    store = Store("dsn", spool)
    for i in range(1, 4):
        store.write(msg(i), defer=True)  # sin conexión no se agrupa en memoria: cada mensaje va a la cola en disco
    assert len(spool.read_text(encoding="utf-8").splitlines()) == 3
