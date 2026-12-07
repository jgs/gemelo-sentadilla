-- Esquema del historian del gemelo (REQ-0021, REQ-0022).
CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE IF NOT EXISTS tag_values (
    ts        TIMESTAMPTZ NOT NULL,
    session   TEXT,
    set_n     INT,
    rep_n     INT,
    tag       TEXT NOT NULL,
    v_num     DOUBLE PRECISION,
    v_text    TEXT,
    q         SMALLINT NOT NULL DEFAULT 0,
    k         SMALLINT NOT NULL DEFAULT 0,
    msg_type  TEXT
);
SELECT create_hypertable('tag_values', 'ts', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS tag_values_tag_ts ON tag_values (tag, ts DESC);
CREATE INDEX IF NOT EXISTS tag_values_session ON tag_values (session, set_n, rep_n);

CREATE TABLE IF NOT EXISTS events (
    ts      TIMESTAMPTZ NOT NULL,
    session TEXT,
    set_n   INT,
    type    TEXT NOT NULL,
    body    JSONB NOT NULL
);
SELECT create_hypertable('events', 'ts', if_not_exists => TRUE);

-- Retención mínima de 12 meses (REQ-0022): no se programa borrado; la posición a 10 Hz se puede podar a 90 días.

-- Vistas para el panel.
CREATE OR REPLACE VIEW reps AS
SELECT ts, session, set_n, rep_n,
       max(v_num) FILTER (WHERE tag = 'BAR1.rep.vmean') AS vmean,
       max(v_num) FILTER (WHERE tag = 'BAR1.rep.vpeak') AS vpeak,
       max(v_num) FILTER (WHERE tag = 'BAR1.rep.rom')   AS rom,
       max(v_num) FILTER (WHERE tag = 'BAR1.rep.xdev')  AS xdev,
       bool_and(q = 0 AND k = 0) AS valid
FROM tag_values WHERE msg_type = 'rep'
GROUP BY ts, session, set_n, rep_n;
