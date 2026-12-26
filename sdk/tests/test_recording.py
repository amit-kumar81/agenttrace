import asyncio
import json
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import agenttrace


@pytest.fixture
def runs(tmp_path):
    """Record to a temporary file; call runs() to read back what was saved."""
    path = tmp_path / "runs.jsonl"
    agenttrace.init(file=path, hide=["phone"])

    def read():
        assert agenttrace.flush()
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    yield read
    agenttrace.flush()
    agenttrace.init()  # switch recording off again


def test_records_question_tool_call_and_answer(runs):
    @agenttrace.tool
    def get_order(order_id):
        return {"status": "Delayed"}

    with agenttrace.trace("order-bot", "Where is order 512?") as run:
        assert get_order(512) == {"status": "Delayed"}
        run.answer = "It is delayed."

    [saved] = runs()
    assert saved["agent"] == "order-bot"
    assert saved["question"] == "Where is order 512?"
    assert saved["answer"] == "It is delayed."
    assert saved["error"] is None
    [step] = saved["steps"]
    assert step["tool"] == "get_order"
    assert step["inputs"] == {"order_id": 512}
    assert step["result"] == {"status": "Delayed"}


def test_hides_private_fields_but_app_still_gets_them(runs):
    @dataclass
    class Customer:
        name: str
        phone: str

    @agenttrace.tool
    def find(phone):
        return {"nested": [{"Phone": phone}], "customer": Customer("Priya", phone)}

    with agenttrace.trace("bot", "q"):
        assert find("555-0100")["customer"].phone == "555-0100"

    [saved] = runs()
    assert "555-0100" not in json.dumps(saved)
    assert saved["steps"][0]["inputs"] == {"phone": "[hidden]"}
    assert saved["steps"][0]["result"]["customer"] == {"name": "Priya", "phone": "[hidden]"}


def test_tool_error_is_recorded_and_still_reaches_the_app(runs):
    @agenttrace.tool
    def broken():
        raise ValueError("no such order")

    with pytest.raises(ValueError):
        with agenttrace.trace("bot", "q"):
            broken()

    [saved] = runs()
    assert saved["error"] == "ValueError: no such order"
    assert saved["steps"][0]["error"] == "ValueError: no such order"


def test_recording_keeps_data_as_it_was_at_the_time(runs):
    @agenttrace.tool
    def get_items():
        return ["a"]

    with agenttrace.trace("bot", "q"):
        get_items().append("added later")

    assert runs()[0]["steps"][0]["result"] == ["a"]


def test_values_that_cannot_be_recorded_do_not_break_the_app(runs):
    loop = []
    loop.append(loop)  # a list that contains itself

    @agenttrace.tool
    def odd(thing):
        return loop

    with agenttrace.trace("bot", "q"):
        assert odd(object()) is loop

    step = runs()[0]["steps"][0]
    assert step["inputs"] == {"thing": "<object>"}
    assert step["result"] == "[could not record]"


def test_async_runs_at_the_same_time_do_not_mix(runs):
    @agenttrace.tool
    async def lookup(number):
        await asyncio.sleep(0.01)
        return number

    async def ask(number):
        with agenttrace.trace("bot", str(number)):
            await lookup(number)
            await lookup(number)

    async def ask_all():
        await asyncio.gather(*(ask(number) for number in range(5)))

    asyncio.run(ask_all())

    saved = runs()
    assert len(saved) == 5
    for run in saved:
        assert [step["result"] for step in run["steps"]] == [int(run["question"])] * 2


def test_tool_works_outside_a_trace(runs):
    @agenttrace.tool
    def add(a, b):
        return a + b

    assert add(2, 3) == 5
    assert runs() == []


def test_sends_run_with_key_to_server():
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            received.append((self.path, self.headers["Authorization"], json.loads(body)))
            self.send_response(201)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        agenttrace.init(api_key="test-key", url=f"http://127.0.0.1:{server.server_port}/")
        with agenttrace.trace("bot", "q") as run:
            run.answer = "a"
        assert agenttrace.flush()
    finally:
        agenttrace.init()
        server.shutdown()
        server.server_close()

    [(path, authorization, body)] = received
    assert path == "/runs"
    assert authorization == "Bearer test-key"
    assert body["answer"] == "a"


def test_app_keeps_working_and_does_not_wait_when_server_is_down():
    # Port 9 on this computer has nothing listening on it.
    agenttrace.init(api_key="test-key", url="http://127.0.0.1:9")
    try:
        start = time.perf_counter()
        with agenttrace.trace("bot", "q") as run:
            run.answer = "still works"
        assert time.perf_counter() - start < 0.5
        assert run.answer == "still works"
        agenttrace.flush(timeout=10)
    finally:
        agenttrace.init()
