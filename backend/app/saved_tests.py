"""Routes for saved tests: a run plus what a correct answer must include.

The backend can't run a developer's agent, because the agent lives in the
developer's own code. So the Python package fetches the tests, replays them
there, and sends back what the agent did. The checking happens here.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException
from psycopg.types.json import Jsonb

from .checks import check_run, run_status
from .deps import Db, Project
from .models import NewTest, Replay
from .rules import get_rules

router = APIRouter(prefix="/tests")


@router.get("")
def list_tests(project: Project, db: Db):
    return db.execute(
        """
        SELECT run_id, agent, question, steps, answer AS first_answer, expected,
               last_status, last_answer, last_checks, last_run_at
        FROM tests
        JOIN runs ON runs.project_id = tests.project_id AND runs.id = tests.run_id
        WHERE tests.project_id = %s
        ORDER BY tests.created_at, run_id
        """,
        (project["id"],),
    ).fetchall()


@router.put("/{run_id}")
def save_test(run_id: UUID, test: NewTest, project: Project, db: Db):
    """Save a run as a test, or change what its answer must include."""
    saved = db.execute(
        """
        INSERT INTO tests (project_id, run_id, expected)
        SELECT project_id, id, %s FROM runs WHERE project_id = %s AND id = %s
        ON CONFLICT (project_id, run_id) DO UPDATE
        SET expected = EXCLUDED.expected,  -- the old result no longer applies
            last_status = NULL, last_answer = NULL, last_checks = NULL, last_run_at = NULL
        RETURNING run_id, expected
        """,
        (Jsonb(test.expected), project["id"], run_id),
    ).fetchone()
    if saved is None:
        raise HTTPException(404, "Run not found")
    return saved


@router.delete("/{run_id}", status_code=204)
def delete_test(run_id: UUID, project: Project, db: Db):
    deleted = db.execute(
        "DELETE FROM tests WHERE project_id = %s AND run_id = %s", (project["id"], run_id)
    )
    if deleted.rowcount == 0:
        raise HTTPException(404, "Test not found")


@router.post("/{run_id}/result")
def save_result(run_id: UUID, replay: Replay, project: Project, db: Db):
    """Check a replayed answer, remember the result and return it."""
    test = db.execute(
        """
        SELECT question, expected FROM tests
        JOIN runs ON runs.project_id = tests.project_id AND runs.id = tests.run_id
        WHERE tests.project_id = %s AND run_id = %s
        """,
        (project["id"], run_id),
    ).fetchone()
    if test is None:
        raise HTTPException(404, "Test not found")

    steps = [step.model_dump() for step in replay.steps]
    checks = check_run(
        test["question"],
        steps,
        replay.answer,
        replay.error,
        get_rules(db, project["id"]),
        test["expected"],
    )
    # Warnings are shown but don't fail a test.
    status = "failed" if run_status(checks) == "failed" else "passed"
    db.execute(
        """
        UPDATE tests SET last_status = %s, last_answer = %s, last_checks = %s, last_run_at = now()
        WHERE project_id = %s AND run_id = %s
        """,
        (status, Jsonb(replay.answer), Jsonb(checks), project["id"], run_id),
    )
    return {"status": status, "checks": checks}
