-- Runs every time the backend starts. "IF NOT EXISTS" makes that safe.

CREATE TABLE IF NOT EXISTS projects (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name       TEXT NOT NULL,
    key_hash   TEXT NOT NULL UNIQUE,  -- never the key itself, see keys.py
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS runs (
    project_id  BIGINT NOT NULL REFERENCES projects (id),
    id          UUID NOT NULL,         -- made by the Python package
    agent       TEXT NOT NULL,
    question    JSONB,                 -- JSONB holds any JSON value, so a question
    answer      JSONB,                 -- or answer can be text, a list and so on
    steps       JSONB NOT NULL,        -- the tool calls, always read together
    error       TEXT,
    started_at  TIMESTAMPTZ NOT NULL,
    duration_ms DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (project_id, id)
);

-- Lets PostgreSQL find a project's newest runs without reading the whole table.
CREATE INDEX IF NOT EXISTS runs_newest ON runs (project_id, started_at DESC, id);

-- Added after the first version. ALTER adds the columns to a table that
-- already exists, so saved runs are kept.
ALTER TABLE runs ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'not_checked';
ALTER TABLE runs ADD COLUMN IF NOT EXISTS checks JSONB NOT NULL DEFAULT '[]';

-- "When the agent calls this tool, its answer must mention this field."
CREATE TABLE IF NOT EXISTS rules (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_id BIGINT NOT NULL REFERENCES projects (id),
    tool       TEXT NOT NULL,
    field      TEXT NOT NULL,
    UNIQUE (project_id, tool, field)
);

-- A run saved as a test. The question and data stay in the runs table.
CREATE TABLE IF NOT EXISTS tests (
    project_id  BIGINT NOT NULL,
    run_id      UUID NOT NULL,
    expected    JSONB NOT NULL,        -- texts a correct answer must include
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_status TEXT,                  -- these stay empty until the first replay
    last_answer JSONB,
    last_checks JSONB,
    last_run_at TIMESTAMPTZ,
    PRIMARY KEY (project_id, run_id),
    FOREIGN KEY (project_id, run_id) REFERENCES runs (project_id, id)
);
