# Debug Guide

Minimal steps to debug the AI Learning Assistant in VS Code on Windows.

## 1. Prerequisites (one-time)

Install these VS Code extensions (when you open the project, VS Code prompts
you because of [.vscode/extensions.json](../.vscode/extensions.json) &mdash;
click **Install All**):

| Extension | ID |
|---|---|
| Python | `ms-python.python` |
| Pylance | `ms-python.vscode-pylance` |
| Python Debugger | `ms-python.debugpy` |
| Ruff | `charliermarsh.ruff` |

Make sure the venv is created and deps installed:

```bash
source .venv/Scripts/activate          # Git Bash
python -m pip install -e ".[dev]"
python -m cli.ingest                   # build the index once
```

## 2. Pick the venv as the interpreter

1. `Ctrl+Shift+P` &rarr; **Python: Select Interpreter**
2. Pick `.\.venv\Scripts\python.exe`
3. Bottom status bar should show **Python 3.14.5 ('.venv')**

## 3. Debug the API (FastAPI)

1. Open [app/services/ask_service.py](../app/services/ask_service.py)
   (or any file you want to inspect).
2. Click the gutter to the left of a line number &rarr; **red dot appears** = breakpoint.
3. `Ctrl+Shift+D` (Run and Debug) &rarr; pick **FastAPI: uvicorn (reload, debug)**
   from the dropdown &rarr; press the green play arrow (`F5`).
4. In another terminal, hit the endpoint:

   ```bash
   curl -X POST http://localhost:8000/ask \
     -H 'Content-Type: application/json' \
     -d '{"student_id":"s1","question":"How do I solve 4x - 7 = 21?"}'
   ```

5. Execution pauses at your breakpoint. Use the toolbar:
   - **F10** &mdash; Step Over
   - **F11** &mdash; Step Into
   - **Shift+F11** &mdash; Step Out
   - **F5** &mdash; Continue
   - Inspect variables in the left **Variables** panel.

## 4. Debug a single test

1. Open the test file (e.g. `tests/unit/test_ask_service.py`).
2. Set a breakpoint inside the `def test_*` function.
3. Two ways to launch:
   - **Easiest:** click the small bug icon that appears next to the test
     name in the gutter (provided by the Python extension).
   - **Or:** `Ctrl+Shift+D` &rarr; **Pytest: current file** &rarr; `F5`.

## 5. Debug the ingestion CLI

1. Open [cli/ingest.py](../cli/ingest.py) and set a breakpoint anywhere.
2. `Ctrl+Shift+D` &rarr; **CLI: python -m cli.ingest** &rarr; `F5`.

## 6. Available debug profiles

All six are pre-wired in [.vscode/launch.json](../.vscode/launch.json):

| Name | What it debugs |
|---|---|
| FastAPI: uvicorn (reload, debug) | The running API on `:8000` |
| Pytest: current file | The test file in the active editor |
| Pytest: all tests | The full suite |
| Pytest: tests/unit only | Unit tests only |
| CLI: python -m cli.ingest | The ingestion CLI |
| Eval: python -m eval.run_eval | The eval script |

All configs auto-load `.env`, so `AZURE_OPENAI_*`, `LLM_PROVIDER`, and
`ENABLE_LLM_OVERRIDE` are visible to the debugger.

## 7. Useful keyboard shortcuts

| Action | Shortcut |
|---|---|
| Toggle breakpoint on current line | `F9` |
| Start debugging (last selected config) | `F5` |
| Stop debugging | `Shift+F5` |
| Restart debugging | `Ctrl+Shift+F5` |
| Open Run and Debug view | `Ctrl+Shift+D` |
| Debug Console (run expressions in current frame) | `Ctrl+Shift+Y` |
| Step Over / Into / Out | `F10` / `F11` / `Shift+F11` |

## 8. Common gotchas

| Symptom | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: pydantic` | VS Code picked the global Python, not the venv | `Ctrl+Shift+P` &rarr; **Python: Select Interpreter** &rarr; pick `.\.venv\Scripts\python.exe` |
| Breakpoints show as hollow circles ("unbound") | Source file isn't the one being executed (e.g. installed instead of editable) | Re-run `pip install -e ".[dev]"` |
| Debugger doesn't stop at breakpoint | `justMyCode: true` is set | Already `false` in our `launch.json`; if you changed it, set it back |
| `.env` values not picked up | Started uvicorn outside of the debug config | Use the **FastAPI: uvicorn** debug profile, not `make run` |
| Port 8000 already in use | Another instance (or Docker container) is running | `docker compose down` or kill the other process |

## 9. Debug a running Docker container

Direct in-container debugging needs `debugpy` exposed on a port. For routine
work, prefer running the app locally with the **FastAPI: uvicorn** profile
&mdash; same code, full breakpoint support, no extra plumbing. Use Docker for
final smoke tests:

```bash
docker compose up -d api
docker compose logs -f api    # tail logs
docker compose down           # stop
```
