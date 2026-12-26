# AgentTrace

AgentTrace records what an AI agent did to answer a question, catches answers
that don't match the agent's own data, and turns each mistake into a test.

| Part | What it is |
|---|---|
| `sdk/` | A Python package that developers add to their agent |
| `backend/` | An API that stores and checks runs (FastAPI, PostgreSQL) |
| `frontend/` | A website to look at runs and tests (React) |
| `examples/` | A small order bot with a mistake on purpose |

## Try it

You need Docker Desktop and Python. Run each command in PowerShell, inside this
folder.

1. Start the website, backend and database:

   ```powershell
   docker compose up -d --build --wait
   ```

2. Install the Python package:

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -e "./sdk[dev]"
   ```

3. Open http://localhost:8000, create a project and copy its key.
4. Send the example bot's runs:

   ```powershell
   $env:AGENTTRACE_KEY="paste the key here"
   .venv\Scripts\python examples\order_bot.py
   ```

5. On the website, add a rule: after `get_order`, the answer must mention
   `status`. Order 512 becomes **Failed**, because its data says Delayed and the
   bot said delivered.
6. Open that run and save it as a test that must include `Delayed`.
7. Replay the test. It fails, because the bot still has the mistake:

   ```powershell
   .venv\Scripts\python examples\order_bot.py test
   ```

8. In `examples/order_bot.py`, follow the comment above `run.answer` to fix the
   bot. Run the test again and it passes.

To stop everything, run `docker compose down`. Your saved runs are kept.

## Use it in your agent

```python
import os
import agenttrace

agenttrace.init(
    api_key=os.environ["AGENTTRACE_KEY"],
    url="http://localhost:8000",
    hide=["phone"],  # fields to hide before anything is sent
)

@agenttrace.tool
def get_order(order_id):
    return db.find_order(order_id)

def ask(question):
    with agenttrace.trace("order-bot", question) as run:
        run.answer = my_agent(question)
        return run.answer
```

`agenttrace.run_tests(ask)` replays the saved tests and returns `True` if they
all pass. To catch mistakes before a change goes live, run it in GitHub Actions
and exit with code 1 when it returns `False`, as the example bot does.

## How it decides

| Status | Meaning |
|---|---|
| Failed | The agent crashed, or the answer broke one of your rules |
| Warning | Something odd: a tool failed, the same call was repeated, or a number in the answer isn't in the data |
| Passed | A rule matched and nothing looked odd |
| Not checked | Nothing looked odd, but no rule says what a right answer is |

These checks are ordinary code, not AI.

## How the code works

**The package**, in `sdk/src/agenttrace/`:

1. `__init__.py` lists what developers can use.
2. `_recorder.py` has `trace()`, which starts a run, and `@tool`, which adds one
   step to it for each call.
3. `_masking.py` copies the data into plain JSON and hides private fields.
4. `_sender.py` has `init()` and the background thread that sends runs.
5. `_replay.py` gives tools their saved results during a test.
6. `_testing.py` has `run_tests()`.

It runs inside other people's apps, so recording never breaks the app and the
package installs nothing extra.

**The backend**, in `backend/app/`:

1. `main.py` starts the app.
2. `schema.sql` has the tables, and `db.py` connects to them.
3. `keys.py` makes project keys and stores only their hashes. `deps.py` uses the
   key in each request to find the project.
4. `checks.py` compares answers with data.
5. `projects.py`, `runs.py`, `rules.py` and `saved_tests.py` have the routes.
   See them all at http://localhost:8000/docs.

**The website**, in `frontend/src/`: `App.jsx` chooses the page, `api.js` talks
to the backend, and each page has its own file.

## Put it online

It runs free on Render, with the database on Neon.

1. On [Neon](https://console.neon.tech), create a project in AWS US West
   (Oregon). Press **Connect** and copy the connection string.
2. On [Render](https://dashboard.render.com), press **New**, then **Blueprint**,
   and choose this repository. Render reads `render.yaml` and asks for
   `DATABASE_URL`: paste the connection string.
3. When the deploy is done, open the address Render shows and create your
   project.
4. In Render, open the service's **Environment** page and add
   `ALLOW_NEW_PROJECTS` with the value `false`, so strangers can't create
   projects on your server.

Treat the connection string like a password. A free Render service sleeps after
15 minutes without visitors and takes about a minute to wake up.

## Work on the code

```powershell
.venv\Scripts\python -m pip install -r backend\requirements-dev.txt
docker compose up -d --wait db
.venv\Scripts\python -m pytest sdk
cd backend; ..\.venv\Scripts\python -m pytest
```

For the website, start everything as above, then run `npm install` and
`npm run dev` inside `frontend`. Changes show at once at the address it prints.

## Limits to know

- A check can't know the truth. If a tool returns wrong data and the answer
  repeats it, the run passes.
- Rules look for words. "It is not delayed" still mentions "delayed".
- `hide` works on field names. It can't find a phone number inside a sentence,
  such as in a question, an answer or an error message.
- A replay gives tools' results back as plain JSON, with hidden fields still
  hidden. An agent that needs a hidden field, or a tool that returns custom
  objects, may not replay correctly.
- A replay fails if the agent makes a tool call that the saved run doesn't have.
- A tool that runs in a thread you started yourself isn't linked to the run.
- If the server is down, runs are dropped, not saved for later.
- When an app closes, runs still being sent get only 3 seconds. A short script
  should end with `agenttrace.flush(timeout=90)`.
- There are no user accounts. Anyone with a project's key can read and change
  that project, and anyone who can open the website can create one. On a public
  server, set `ALLOW_NEW_PROJECTS=false`.
