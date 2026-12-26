import json
import uuid

import agenttrace
import pytest

from app.main import app


def make_run(**changes):
    run = {
        "id": str(uuid.uuid4()),
        "agent": "order-bot",
        "question": "Where is order 512?",
        "steps": [
            {
                "tool": "get_order",
                "inputs": {"order_id": 512},
                "result": {"status": "Delayed"},
                "error": None,
                "duration_ms": 1.5,
            }
        ],
        "answer": "Your order 512 was delivered.",
        "error": None,
        "started_at": "2026-12-26T10:00:00+00:00",
        "duration_ms": 12.5,
    }
    return run | changes


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_saves_a_run_and_gives_it_back(client, new_headers):
    headers, run = new_headers(), make_run()
    assert client.post("/runs", json=run, headers=headers).status_code == 201

    saved = client.get(f"/runs/{run['id']}", headers=headers).json()
    for name in ("agent", "question", "steps", "answer", "error", "duration_ms"):
        assert saved[name] == run[name]


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": "x"}])
def test_refuses_a_missing_or_wrong_key(client, headers):
    assert client.post("/runs", json=make_run(), headers=headers).status_code == 401
    assert client.get("/runs", headers=headers).status_code == 401
    assert client.get(f"/runs/{uuid.uuid4()}", headers=headers).status_code == 401


def test_one_project_cannot_see_another_projects_runs(client, new_headers):
    priya, other, run = new_headers("Priya"), new_headers("Other"), make_run()
    client.post("/runs", json=run, headers=priya)

    assert client.get("/runs", headers=other).json() == []
    assert client.get(f"/runs/{run['id']}", headers=other).status_code == 404

    # Reusing the same id in another project must not change the first run.
    client.post("/runs", json=run | {"answer": "changed"}, headers=other)
    assert client.get(f"/runs/{run['id']}", headers=priya).json()["answer"] == run["answer"]


def test_lists_newest_first_in_pages(client, new_headers):
    headers = new_headers()
    for hour in (10, 12, 11):
        run = make_run(question=hour, started_at=f"2026-12-26T{hour}:00:00Z")
        client.post("/runs", json=run, headers=headers)

    first = client.get("/runs?limit=2", headers=headers).json()
    second = client.get("/runs?limit=2&offset=2", headers=headers).json()
    assert [run["question"] for run in first] == [12, 11]
    assert [run["question"] for run in second] == [10]
    assert first[0]["step_count"] == 1
    assert client.get("/runs?limit=101", headers=headers).status_code == 422


def test_same_run_sent_twice_is_saved_once(client, new_headers):
    headers, run = new_headers(), make_run()
    for _ in range(2):
        assert client.post("/runs", json=run, headers=headers).status_code == 201
    assert len(client.get("/runs", headers=headers).json()) == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"id": "not-an-id"},
        {"agent": None},
        {"started_at": "2026-12-26T10:00:00"},  # no time zone
        {"duration_ms": -1},
        {"answer": "bad \x00 character"},
        {"agent": "bad \x00 character"},
    ],
)
def test_refuses_runs_it_cannot_store(client, new_headers, changes):
    headers = new_headers()
    assert client.post("/runs", json=make_run(**changes), headers=headers).status_code == 422
    assert client.get("/runs", headers=headers).json() == []


def test_the_key_itself_is_not_in_the_database(client, new_headers):
    key = new_headers()["Authorization"].removeprefix("Bearer ")
    with app.state.pool.connection() as db:
        rows = db.execute("SELECT * FROM projects").fetchall()
    assert rows
    assert key not in str(rows)


def test_accepts_what_the_python_package_sends(client, new_headers, tmp_path):
    """Fails if the package and the backend ever disagree about a run's shape."""

    @agenttrace.tool
    def get_order(order_id):
        return {"status": "Delayed"}

    agenttrace.init(file=tmp_path / "runs.jsonl")
    try:
        with agenttrace.trace("order-bot", "Where is order 512?") as run:
            get_order(512)
            run.answer = "It is delayed."
        assert agenttrace.flush()
    finally:
        agenttrace.init()
    recorded = json.loads((tmp_path / "runs.jsonl").read_text(encoding="utf-8"))

    headers = new_headers()
    assert client.post("/runs", json=recorded, headers=headers).status_code == 201
    saved = client.get(f"/runs/{recorded['id']}", headers=headers).json()
    assert saved["steps"] == recorded["steps"]
    assert saved["answer"] == "It is delayed."


def test_refuses_a_huge_request(client, new_headers):
    headers = new_headers()
    run = make_run(answer="x" * 2_000_001)
    assert client.post("/runs", json=run, headers=headers).status_code == 413
    # Also when the sender doesn't say the size in advance.
    chunks = (b"x" * 500_000 for _ in range(5))
    assert client.post("/runs", content=chunks, headers=headers).status_code == 413
    assert client.get("/runs", headers=headers).json() == []
