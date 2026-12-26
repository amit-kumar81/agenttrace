"""Routes for saving and reading runs.

Every query includes project_id, so a key only reaches its own project's runs.
"""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from psycopg.types.json import Jsonb

from .checks import check_run, run_status
from .deps import Db, Project
from .models import Run
from .rules import get_rules

router = APIRouter(prefix="/runs")


@router.post("", status_code=201)
def save_run(run: Run, project: Project, db: Db):
    steps = [step.model_dump() for step in run.steps]
    rules = get_rules(db, project["id"])
    checks = check_run(run.question, steps, run.answer, run.error, rules)
    db.execute(
        """
        INSERT INTO runs (project_id, id, agent, question, answer, steps,
                          error, started_at, duration_ms, status, checks)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (project_id, id) DO NOTHING  -- the same run sent twice
        """,
        (
            project["id"],
            run.id,
            run.agent,
            Jsonb(run.question),
            Jsonb(run.answer),
            Jsonb(steps),
            run.error,
            run.started_at,
            run.duration_ms,
            run_status(checks),
            Jsonb(checks),
        ),
    )
    return {"id": run.id}


@router.get("")
def list_runs(
    project: Project,
    db: Db,
    status: Literal["failed", "warning", "passed", "not_checked"] | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
):
    """The newest runs first, without their steps, to keep the list small."""
    return db.execute(
        """
        SELECT id, agent, question, answer, error, started_at, duration_ms, status,
               jsonb_array_length(steps) AS step_count
        FROM runs
        WHERE project_id = %s AND (%s::text IS NULL OR status = %s)
        ORDER BY started_at DESC, id
        LIMIT %s OFFSET %s
        """,
        (project["id"], status, status, limit, offset),
    ).fetchall()


@router.get("/{run_id}")
def get_run(run_id: UUID, project: Project, db: Db):
    run = db.execute(
        """
        SELECT runs.id, agent, question, steps, answer, error, started_at, duration_ms,
               status, checks, tests.expected  -- expected is null if it isn't a test
        FROM runs
        LEFT JOIN tests ON tests.project_id = runs.project_id AND tests.run_id = runs.id
        WHERE runs.project_id = %s AND runs.id = %s
        """,
        (project["id"], run_id),
    ).fetchone()
    if run is None:
        raise HTTPException(404, "Run not found")
    return run
