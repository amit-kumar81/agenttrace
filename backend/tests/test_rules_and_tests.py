import uuid

import pytest
from test_api import make_run

RULE = {"tool": "get_order", "field": "status"}


@pytest.fixture
def saved(client, new_headers):
    """A project with one run where the answer contradicts the data."""
    headers, run = new_headers(), make_run()
    client.post("/runs", json=run, headers=headers)
    return headers, run


def status_of(client, headers, run):
    return client.get(f"/runs/{run['id']}", headers=headers).json()["status"]


def test_rule_checks_old_and_new_runs(client, saved):
    headers, old = saved
    assert status_of(client, headers, old) == "not_checked"

    [rule] = client.post("/rules", json=RULE, headers=headers).json()
    client.post("/rules", json=RULE, headers=headers)  # adding it twice changes nothing
    assert len(client.get("/rules", headers=headers).json()) == 1
    assert status_of(client, headers, old) == "failed"

    right = make_run(answer="Order 512 is delayed.")
    client.post("/runs", json=right, headers=headers)
    assert status_of(client, headers, right) == "passed"

    failed = client.get("/runs?status=failed", headers=headers).json()
    assert [run["id"] for run in failed] == [old["id"]]

    assert client.delete(f"/rules/{rule['id']}", headers=headers).status_code == 204
    assert status_of(client, headers, old) == "not_checked"


def test_save_replay_and_delete_a_test(client, saved):
    headers, run = saved
    url = f"/tests/{run['id']}"
    body = {"expected": [" Delayed "]}
    assert client.put(url, json=body, headers=headers).json()["expected"] == ["Delayed"]
    assert client.get(f"/runs/{run['id']}", headers=headers).json()["expected"] == ["Delayed"]

    [test] = client.get("/tests", headers=headers).json()
    assert test["question"] == run["question"]
    assert test["steps"] == run["steps"]
    assert test["last_status"] is None

    wrong = {"steps": run["steps"], "answer": run["answer"], "error": None}
    assert client.post(url + "/result", json=wrong, headers=headers).json()["status"] == "failed"
    right = wrong | {"answer": "Order 512 is delayed."}
    assert client.post(url + "/result", json=right, headers=headers).json()["status"] == "passed"
    crashed = right | {"error": "ValueError: x"}
    assert client.post(url + "/result", json=crashed, headers=headers).json()["status"] == "failed"
    assert client.get("/tests", headers=headers).json()[0]["last_status"] == "failed"

    # Changing the expected answer clears the old result.
    client.put(url, json={"expected": ["Friday"]}, headers=headers)
    assert client.get("/tests", headers=headers).json()[0]["last_status"] is None

    assert client.delete(url, headers=headers).status_code == 204
    assert client.get("/tests", headers=headers).json() == []


@pytest.mark.parametrize("expected", [[], [""], ["  "]])
def test_a_test_needs_something_to_expect(client, saved, expected):
    headers, run = saved
    response = client.put(f"/tests/{run['id']}", json={"expected": expected}, headers=headers)
    assert response.status_code == 422


def test_other_projects_cannot_touch_rules_or_tests(client, new_headers, saved):
    owner, run = saved
    other = new_headers("Other")
    [rule] = client.post("/rules", json=RULE, headers=owner).json()
    url = f"/tests/{run['id']}"
    body = {"expected": ["Delayed"]}
    client.put(url, json=body, headers=owner)

    assert client.get("/rules", headers=other).json() == []
    assert client.get("/tests", headers=other).json() == []
    assert client.delete(f"/rules/{rule['id']}", headers=other).status_code == 404
    assert client.put(url, json=body, headers=other).status_code == 404
    assert client.delete(url, headers=other).status_code == 404
    assert client.post(url + "/result", json={"answer": "x"}, headers=other).status_code == 404

    client.post("/rules", json=RULE, headers=other)
    assert len(client.get("/tests", headers=owner).json()) == 1
    assert status_of(client, owner, run) == "failed"


def test_every_new_route_needs_a_key(client):
    run_id = uuid.uuid4()
    for method, url, body in [
        ("GET", "/project", None),
        ("GET", "/rules", None),
        ("POST", "/rules", RULE),
        ("DELETE", "/rules/1", None),
        ("GET", "/tests", None),
        ("PUT", f"/tests/{run_id}", {"expected": ["x"]}),
        ("DELETE", f"/tests/{run_id}", None),
        ("POST", f"/tests/{run_id}/result", {}),
    ]:
        assert client.request(method, url, json=body).status_code == 401, (method, url)


def test_create_project_from_the_website(client, monkeypatch):
    made = client.post("/projects", json={"name": " My bot "}).json()
    headers = {"Authorization": "Bearer " + made["key"]}
    assert client.get("/project", headers=headers).json() == {"name": "My bot"}

    monkeypatch.setenv("ALLOW_NEW_PROJECTS", "false")
    assert client.post("/projects", json={"name": "x"}).status_code == 403
