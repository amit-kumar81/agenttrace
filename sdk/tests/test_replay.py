import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import agenttrace

STEP = {"tool": "get_order", "inputs": {"order_id": 512}, "result": {"status": "Delayed"}, "error": None}


@pytest.fixture
def server():
    """A pretend AgentTrace server. Set .steps, then look at .results."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            test = {"run_id": "test-1", "question": "Where is order 512?", "steps": http.steps}
            self.answer([test])

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            http.results.append((self.path, body))
            good = not body["error"] and "Delayed" in (body["answer"] or "")
            self.answer({"status": "passed" if good else "failed", "checks": []})

        def answer(self, data):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())

        def log_message(self, *args):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    http.steps, http.results = [STEP], []
    threading.Thread(target=http.serve_forever, daemon=True).start()
    agenttrace.init(api_key="test-key", url=f"http://127.0.0.1:{http.server_port}")
    yield http
    agenttrace.init()
    http.shutdown()
    http.server_close()


@agenttrace.tool
def get_order(order_id):
    raise AssertionError("a replay must never call the real function")


def good_agent(question):
    with agenttrace.trace("bot", question) as run:
        run.answer = "It is " + get_order(512)["status"]


def test_replays_saved_data_without_calling_the_real_tool(server):
    assert agenttrace.run_tests(good_agent) is True
    assert agenttrace.flush()
    [(path, body)] = server.results  # and the replay wasn't also sent as a new run
    assert path == "/tests/test-1/result"
    assert body["answer"] == "It is Delayed"
    assert body["steps"][0]["result"] == {"status": "Delayed"}


def test_wrong_answer_fails(server):
    def agent(question):
        with agenttrace.trace("bot", question) as run:
            run.answer = "It was delivered"

    assert agenttrace.run_tests(agent) is False


def test_async_agent(server):
    @agenttrace.tool
    async def get_order(order_id):
        raise AssertionError("a replay must never call the real function")

    async def agent(question):
        with agenttrace.trace("bot", question) as run:
            run.answer = "It is " + (await get_order(512))["status"]

    assert agenttrace.run_tests(agent) is True


def test_a_call_that_was_not_saved_fails_even_if_the_agent_hides_it(server):
    def agent(question):
        with agenttrace.trace("bot", question) as run:
            try:
                get_order(999)
            except Exception:
                pass
            run.answer = "Delayed"

    assert agenttrace.run_tests(agent) is False
    assert "999" in server.results[0][1]["error"]


def test_tool_in_another_thread_still_gets_saved_data(server):
    def agent(question):
        found = []
        with agenttrace.trace("bot", question) as run:
            thread = threading.Thread(target=lambda: found.append(get_order(512)))
            thread.start()
            thread.join()
            run.answer = found[0]["status"]

    assert agenttrace.run_tests(agent) is True


def test_repeated_calls_get_their_results_in_order(server):
    server.steps = [STEP | {"result": "first"}, STEP | {"result": "second"}]
    seen = []

    def agent(question):
        with agenttrace.trace("bot", question):
            seen.extend(get_order(512) for _ in range(3))

    agenttrace.run_tests(agent)
    assert seen == ["first", "second", "second"]


def test_a_saved_tool_error_happens_again(server):
    server.steps = [STEP | {"result": None, "error": "KeyError: 512"}]
    assert agenttrace.run_tests(good_agent) is False
    assert "KeyError: 512" in server.results[0][1]["error"]


def test_agent_without_trace_gets_a_clear_message(server):
    assert agenttrace.run_tests(lambda question: "Delayed") is False
    assert "trace()" in server.results[0][1]["error"]


def test_real_tools_work_again_after_a_replay(server):
    agenttrace.run_tests(good_agent)
    with pytest.raises(AssertionError):
        get_order(512)


def test_an_unreachable_server_is_an_error_not_a_pass():
    agenttrace.init(api_key="test-key", url="http://127.0.0.1:9")
    try:
        with pytest.raises(OSError):
            agenttrace.run_tests(good_agent)
    finally:
        agenttrace.init()
