# Tuttly

Practise German in a browser and see corrections alongside your messages.
The [React client](client) uses the [FastAPI server](server), which stores
sessions and corrections in PostgreSQL.

## Setup

Python 3.11+ recommended. From this folder:

```sh
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux instead:
source .venv/bin/activate
python -m pip install -r server/requirements.txt
```

## Local sessions API

Apply any unapplied SQL files in [server/migrations](server/migrations) in
numeric order. Migration 007 removes legacy chat transcripts. It preserves
Sessions and Corrections that meet the current constraints. Copy the root
[`.env.example`](.env.example) to `.env` and
configure the API:

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | Development PostgreSQL connection string |
| `CLERK_JWT_KEY` | Clerk instance's PEM public key from **API keys → Show JWT public key** |
| `CLERK_ISSUER` | Exact Clerk Frontend API URL, matching the token's `iss` claim |
| `CLERK_AUTHORIZED_PARTIES` | Comma-separated frontend origins. Include `http://localhost:5173` for the local client. |

```powershell
cd server
python -m uvicorn src.api:app --host 127.0.0.1 --env-file ../.env
```

Sign in to a Clerk frontend on an allowed origin and obtain a fresh session
token through its Clerk SDK. In the [interactive API docs](http://127.0.0.1:8000/docs),
choose **Authorize** and enter the token. Use `POST /sessions` (empty body),
`GET /sessions`, or `GET /sessions/{session_id}`. Refresh the token if it expires.
The API assigns each verified provider user ID a stable internal user UUID.
Sessions created under the old seeded user stay assigned to that original UUID.
Update the configured PEM key when Clerk rotates the signing key.

See the [Clerk authentication research notes](docs/clerk-auth-research.md).

## Standalone review API

Send authenticated `POST /review` requests with a UUID `request_id` and a
nonblank `text`. The response contains a `corrections` array. Use the same ID
and exact text when retrying. Reusing an ID with different text returns HTTP 409.
Set `REVIEW_PROVIDER` to `openai` (the default) or `ollama`. Configure
`OPENAI_MODEL` and `OPENAI_API_KEY` for OpenAI, or `OLLAMA_MODEL` and optionally
`OLLAMA_BASE_URL` for Ollama.

## Session chat API

Send authenticated `POST /chat` requests with a `session_id` and nonblank
`text`. The response contains the saved `user_message` and `assistant_message`.
The user message includes a `review` with its status and corrections. If review
generation fails, it includes the error code `review_generation_failed` and the
reply is still saved. Reply generation failure returns HTTP 502 and leaves the
transcript unchanged. Reopen the session with `GET /sessions/{session_id}` to
retrieve the same feedback. Chat uses the same provider settings as standalone
review.

## Browser client

Use Node.js 24+. Copy [`client/.env.example`](client/.env.example) to
`client/.env.local` and set `VITE_CLERK_PUBLISHABLE_KEY` to the publishable
key for the same Clerk instance used by the server.

```sh
cd client
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173), sign in, and select
**New session**. The browser calls FastAPI directly at `http://127.0.0.1:8000`.
For a different server, set `VITE_API_BASE_URL` in `client/.env.local` to its base URL.
FastAPI allows cross-origin requests from the frontend origins in
`CLERK_AUTHORIZED_PARTIES`. Restart the API after changing that list.
Run `npm run build` from `client` to type-check and build the frontend.

## Server tests and console

Set `TEST_DATABASE_URL` to a separate PostgreSQL database where your test
role can create schemas, then run `python -m unittest discover -s tests -v`
from `server`.
The API integration tests create and drop their own schemas. They are
skipped when `TEST_DATABASE_URL` is unset.

Run the console commands below from `server`.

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
The console reads configuration from the root `.env` and the shell.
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
