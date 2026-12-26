"""A tiny order support bot that uses AgentTrace.

There is no real AI here. The answers are written by hand, and there is a
mistake on purpose, so you can see how AgentTrace catches one.

    python examples/order_bot.py          ask two questions and record them
    python examples/order_bot.py test     replay the tests saved on the website

Runs go to the AgentTrace backend if AGENTTRACE_KEY is set, otherwise to a file.
"""

import json
import os
import re
import sys
from pathlib import Path

import agenttrace

RUNS_FILE = Path(__file__).with_name("runs.jsonl")

ORDERS = {
    512: {"id": 512, "status": "Delayed", "phone": "555-0100"},
    513: {"id": 513, "status": "Delivered", "phone": "555-0101"},
}


@agenttrace.tool
def get_order(order_id):
    return ORDERS[order_id]


def ask(question):
    with agenttrace.trace("order-bot", question) as run:
        order_id = int(re.search(r"\d+", question).group())
        order = get_order(order_id)
        # The mistake: it ignores the order's status. To fix it, change
        # "delivered" to {order['status']} in the next line.
        run.answer = f"Your order {order['id']} is delivered."
        return run.answer


def main():
    key = os.environ.get("AGENTTRACE_KEY")
    url = os.environ.get("AGENTTRACE_URL", "http://localhost:8000")
    if key:
        agenttrace.init(api_key=key, url=url, hide=["phone"])
    else:
        RUNS_FILE.unlink(missing_ok=True)  # start fresh each time
        agenttrace.init(file=RUNS_FILE, hide=["phone"])

    if sys.argv[1:] == ["test"]:
        if not key:
            sys.exit("Set AGENTTRACE_KEY first: the tests are saved in your project.")
        # Exit code 1 tells GitHub Actions, or any other tool, that a test failed.
        sys.exit(0 if agenttrace.run_tests(ask) else 1)

    ask("Where is order 513?")
    ask("Where is order 512?")
    # Wait for the background thread to finish. A sleeping server needs a while.
    if not agenttrace.flush(timeout=90):
        sys.exit("The server took too long. Open it in your browser, then try again.")
    if key:
        print("Sent 2 runs to", url, "(any problem is shown above)")
    else:
        for line in RUNS_FILE.read_text(encoding="utf-8").splitlines():
            print(json.dumps(json.loads(line), indent=2))


if __name__ == "__main__":
    main()
