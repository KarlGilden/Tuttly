# Tuttly console tutor

Minimal Python/LangChain experiment: one German input, one natural German reply,
and a separate list of corrections with English explanations. The console
prototype prints corrections for inspection. The local FastAPI service stores
German sessions in PostgreSQL.

## Setup

Python 3.11+ recommended. From this folder:

```sh
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux instead:
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Local sessions API

Run [the sessions migration](migrations/001_sessions.sql) once in the Neon SQL
Editor for your development database. Set `DATABASE_URL` in your shell to the
Neon PostgreSQL connection string, then start the API on loopback:

```powershell
python -m uvicorn src.api:app --host 127.0.0.1
```

Open [the interactive API docs](http://127.0.0.1:8000/docs) to create a
session with `POST /sessions` (empty body), list recent sessions with
`GET /sessions`, or reopen a transcript with `GET /sessions/{session_id}`.
The local server resolves every request to the learner seeded by the
migration. Keep it bound to loopback while using this shared local identity.

Set `TEST_DATABASE_URL` to a separate PostgreSQL database where your test
role can create schemas, then run `python -m unittest discover -s tests -v`.
The session integration tests create and drop their own schemas. They are
skipped when `TEST_DATABASE_URL` is unset.

## Local Ollama

Install/start Ollama separately and pull a model. Example candidate (not a
validated German tutor):

```sh
ollama pull qwen3:4b
python main.py --provider ollama --model qwen3:4b
```

Default server: http://localhost:11434. Override with OLLAMA_BASE_URL.
The model must support Ollama structured outputs. Local speed/quality depend on
hardware. The prototype uses a 4096-token context and 2048 output-token limit;
long inputs or thinking-heavy models may need larger limits in tutor.py.

## Hosted OpenAI

Set OPENAI_API_KEY in your shell (not in source code). Select a model available
to your account that supports native structured outputs. No model is chosen
automatically and no cloud fallback happens on local failures.

```powershell
# Windows PowerShell
$env:OPENAI_API_KEY = "your-key"
python main.py --provider openai --model YOUR_MODEL_ID
```

```sh
# macOS/Linux
export OPENAI_API_KEY="your-key"
python main.py --provider openai --model YOUR_MODEL_ID
```

Hosted requests incur provider charges. Automatic OpenAI retries are disabled.
The language experiment uses the same prompt/output schema with either provider;
model capabilities and quality are not interchangeable. No live provider tests
or paid requests were made while preparing this project.

## Repeatable input

```sh
python main.py --provider ollama --model qwen3:4b --text "Gestern ich habe einen Film gesehen." --json
```

Without --text, enter one message interactively; the program then exits.
Use --timeout to change the request timeout (default 120 seconds).
OLLAMA_MODEL or OPENAI_MODEL can supply a default name; --model overrides it.
No .env loader is included: environment variables come from the shell.
--debug prints error details, which may contain submitted text; don't share
them without checking. Invalid/refused/truncated output results in a nonzero exit.

## Files

- main.py: terminal input/output and provider selection.
- tutor.py: model construction and one invocation.
- prompt.py: instructions to iterate on.
- schema.py: Pydantic schema and exact-source validation.
- tests/test_tutor.py: offline workflow checks using mocks.

## Evaluate before expanding

Run `python -m unittest discover -s tests -v` for free offline tests. These test
application behaviour, not German correctness.

Manually try: correct German, clear word-order errors, spelling errors, valid
informal speech, quoted errors, ambiguous text, and questions containing errors.
Score conversational relevance, false corrections, missed errors and explanation
quality separately. Exact-source validation cannot prove linguistic accuracy.

Next: add an in-memory message history, storing assistant replies separately
from correction observations. Then consider persistence and a FastAPI wrapper.

References:
- https://reference.langchain.com/python/langchain-ollama/chat_models/ChatOllama/with_structured_output
- https://reference.langchain.com/python/langchain-openai/chat_models/base/ChatOpenAI/with_structured_output

Dependency ranges are bounded by major version, not a reproducible lockfile.
After installing successfully, capture versions for your deployment environment.
