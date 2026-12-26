# AgentTrace

AgentTrace records what an AI agent did to answer a question: the question, the
tools it called, the data they returned and the final answer. The goal is to
turn a wrong answer into a test that catches the same mistake next time.

## Status

| Part | What it does | State |
|---|---|---|
| `sdk/` | Python package that records runs | First version works |
| `backend/` | Stores runs, one key per project (FastAPI, PostgreSQL) | First version works, not deployed |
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

Use `init(api_key=..., url=...)` to send runs to the backend instead of a file.

## Run the backend

You need Docker Desktop running, for the database. In PowerShell, inside this
folder:

```powershell
docker compose up -d --wait
.venv\Scripts\python -m pip install -r backend\requirements-dev.txt
cd backend
..\.venv\Scripts\python -m app.create_project "Order bot"
..\.venv\Scripts\python -m uvicorn app.main:app --reload
```

`create_project` prints a key once. In a second PowerShell window, inside this
folder, use it to send the example bot's runs:

```powershell
$env:AGENTTRACE_KEY="paste the key here"
.venv\Scripts\python examples\order_bot.py
```

To look at the saved runs, open http://localhost:8000/docs, press **Authorize**,
paste the key and try `GET /runs`. To run the backend's tests, run
`..\.venv\Scripts\python -m pytest` inside `backend`.

| Route | What it does |
|---|---|
| `POST /runs` | Saves one run |
| `GET /runs` | Lists the project's newest runs |
| `GET /runs/{id}` | Gives one run with its steps |
| `GET /health` | Says whether the backend and database work |

## How the code works

Read the files in `sdk/src/agenttrace/` in this order:

1. **`__init__.py`** lists what developers can use: `init`, `tool`, `trace`, `flush`.
2. **`_recorder.py`** has the `@tool` decorator and `trace()`. `trace()` starts a
   run, and each `@tool` function called inside it adds one step.
3. **`_masking.py`** copies the data into plain JSON and hides private fields.
4. **`_sender.py`** has `init()` and the background thread that saves runs.

Then the backend, in `backend/app/`:

1. **`schema.sql`** has the two tables, `projects` and `runs`.
2. **`keys.py`** makes a project's key and stores only its hash.
3. **`main.py`** has the routes. The key in the request decides which project's
   runs you can reach.
4. **`db.py`** opens the database connections.

Two rules shape the package, because it runs inside someone else's app:

- **Never break their app.** Recording errors are logged, not raised.
- **Install nothing extra.** It uses only Python's standard library.

## Limits to know

- `hide` works on field names. It can't find a phone number written inside a
  sentence, such as in the question, the answer or an error message.
- A tool that runs in a thread you started yourself is not linked to the run.
- There is no sign-up yet. Projects are created from the command line.
- A project's key can both save and read that project's runs, so keep it secret.
- If the server is down, runs are dropped, not saved for later.
