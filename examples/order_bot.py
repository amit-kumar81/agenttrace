"""A tiny order support bot that uses AgentTrace.

There is no real AI here yet. The answers are written by hand, and one is wrong
on purpose, so you can see what a recorded mistake looks like.

Runs go to a file, or to the AgentTrace backend if AGENTTRACE_KEY is set.
"""

import json
import os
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


def ask(question, order_id):
    with agenttrace.trace("order-bot", question) as run:
        get_order(order_id)
        # The mistake: the bot ignores the data and always says "delivered".
        run.answer = f"Your order {order_id} was delivered."
        return run.answer


if __name__ == "__main__":
    key = os.environ.get("AGENTTRACE_KEY")
    if key:
        url = os.environ.get("AGENTTRACE_URL", "http://localhost:8000")
        agenttrace.init(api_key=key, url=url, hide=["phone"])
    else:
        RUNS_FILE.unlink(missing_ok=True)  # start fresh each time
        agenttrace.init(file=RUNS_FILE, hide=["phone"])

    ask("Where is order 513?", 513)
    ask("Where is order 512?", 512)

    agenttrace.flush()  # wait for the background thread to finish
    if key:
        print("Sent 2 runs to", url, "(any problem is shown above)")
    else:
        for line in RUNS_FILE.read_text(encoding="utf-8").splitlines():
            print(json.dumps(json.loads(line), indent=2))
