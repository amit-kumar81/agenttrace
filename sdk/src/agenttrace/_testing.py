"""Runs the tests saved on the AgentTrace website against your agent."""

import asyncio
import inspect

from . import _replay, _sender


def run_tests(agent):
    """Replay every saved test and return True if they all pass.

    agent is your function that takes a question and uses trace() inside. It
    really runs, including any AI model it calls. Only its @tool functions are
    replaced, by the data saved with the test.

    Unlike recording, this raises an error if the server can't be reached: a
    test run that silently did nothing would look like a success.
    """
    tests = _sender.request("GET", "/tests")
    if not tests:
        print("No saved tests yet. Open a run on the website and save it as a test.")
        return True

    passed = 0
    for test in tests:
        replayed = _replay_test(agent, test)
        outcome = _sender.request("POST", f"/tests/{test['run_id']}/result", replayed)
        passed += outcome["status"] == "passed"
        print(f"{outcome['status'].upper()}  {test['question']}")
        for check in outcome["checks"]:
            if check["result"] != "pass":
                print(f"    {check['name']}: {check['message']}")
    print(f"{passed} of {len(tests)} passed")
    return passed == len(tests)


def _replay_test(agent, test):
    replay = _replay.Replay(test["steps"])
    crash = None
    _replay.current = replay
    try:
        result = agent(test["question"])
        if inspect.isawaitable(result):  # an "async def" agent
            asyncio.run(_wait_for(result))
    except Exception as error:
        crash = f"{type(error).__name__}: {error}"
    finally:
        _replay.current = None

    if replay.runs:
        run = replay.runs[-1]
    else:
        run = {"steps": [], "answer": None, "error": "The agent didn't use agenttrace.trace()"}
    return {
        "steps": run["steps"],
        "answer": run["answer"],
        "error": replay.problem or crash or run["error"],
    }


async def _wait_for(result):
    return await result
