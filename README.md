# AgentTrace

AgentTrace records what an AI agent did to answer a question: the question, the
tools it called, the data they returned and the final answer. The goal is to
turn a wrong answer into a test that catches the same mistake next time.

## Status

| Part | What it does | State |
|---|---|---|
| `sdk/` | Python package that records runs | First version works |
| `backend/` | Stores runs, one key per project (FastAPI, PostgreSQL) | Not started |
| Checks | Compares the answer with the returned data | Not started |
| Replay and saved tests | Reruns a question with the saved data | Not started |
| `frontend/` | Website to browse runs (React) | Not started |

## Try it

In PowerShell, inside this folder:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e "./sdk[dev]"
.venv\Scripts\python examples\order_bot.py
.venv\Scripts\python -m pytest sdk
```

The example bot says order 512 "was delivered", but the recording shows that its
own data said `Delayed`. That gap is what AgentTrace is meant to catch.

## Use it in your agent

```python
import agenttrace

agenttrace.init(file="runs.jsonl", hide=["phone"])

@agenttrace.tool
def get_order(order_id):
    return db.find_order(order_id)

with agenttrace.trace("order-bot", question) as run:
    run.answer = my_agent(question)
```

Once the backend exists, `init(api_key=..., url=...)` will send runs there
instead of to a file. The package can already do this part.

## How the code works

Read the files in `sdk/src/agenttrace/` in this order:

1. **`__init__.py`** lists what developers can use: `init`, `tool`, `trace`, `flush`.
2. **`_recorder.py`** has the `@tool` decorator and `trace()`. `trace()` starts a
   run, and each `@tool` function called inside it adds one step.
3. **`_masking.py`** copies the data into plain JSON and hides private fields.
4. **`_sender.py`** has `init()` and the background thread that saves runs.

Two rules shape the package, because it runs inside someone else's app:

- **Never break their app.** Recording errors are logged, not raised.
- **Install nothing extra.** It uses only Python's standard library.

## Limits to know

- `hide` works on field names. It can't find a phone number written inside a
  sentence, such as in the question, the answer or an error message.
- A tool that runs in a thread you started yourself is not linked to the run.
- If the server is down, runs are dropped, not saved for later.
