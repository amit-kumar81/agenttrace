"""Routes for a project's rules: "after this tool, the answer must mention this field"."""

from fastapi import APIRouter, HTTPException
from psycopg.types.json import Jsonb

from .checks import check_run, run_status
from .deps import Db, Project
from .models import NewRule

router = APIRouter(prefix="/rules")


def get_rules(db, project_id):
    return db.execute(
        "SELECT id, tool, field FROM rules WHERE project_id = %s ORDER BY tool, field",
        (project_id,),
    ).fetchall()


@router.get("")
def list_rules(project: Project, db: Db):
    return get_rules(db, project["id"])


@router.post("", status_code=201)
def add_rule(rule: NewRule, project: Project, db: Db):
    db.execute(
        "INSERT INTO rules (project_id, tool, field) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
        (project["id"], rule.tool, rule.field),
    )
    _recheck_runs(db, project["id"], rule.tool)
    return get_rules(db, project["id"])


@router.delete("/{rule_id}", status_code=204)
def delete_rule(rule_id: int, project: Project, db: Db):
    rule = db.execute(
        "DELETE FROM rules WHERE project_id = %s AND id = %s RETURNING tool",
        (project["id"], rule_id),
    ).fetchone()
    if rule is None:
        raise HTTPException(404, "Rule not found")
    _recheck_runs(db, project["id"], rule["tool"])


def _recheck_runs(db, project_id, tool):
    """Check saved runs again after a rule changed, if they called its tool."""
    rules = get_rules(db, project_id)
    runs = db.execute(
        """
        SELECT id, question, steps, answer, error FROM runs
        WHERE project_id = %s AND steps @> %s  -- steps that contain this tool
        """,
        (project_id, Jsonb([{"tool": tool}])),
    ).fetchall()
    for run in runs:
        checks = check_run(run["question"], run["steps"], run["answer"], run["error"], rules)
        db.execute(
            "UPDATE runs SET status = %s, checks = %s WHERE project_id = %s AND id = %s",
            (run_status(checks), Jsonb(checks), project_id, run["id"]),
        )
