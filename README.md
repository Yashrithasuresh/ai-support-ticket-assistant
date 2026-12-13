# AI Support Ticket Assistant

[![Quality checks](https://github.com/Yashrithasuresh/ai-support-ticket-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/Yashrithasuresh/ai-support-ticket-assistant/actions/workflows/ci.yml)

A support ticket workspace built with Python and Streamlit. Create, retrieve, update, and track real database tickets through a conversational assistant or a conventional ticket queue.

[**Open the live application →**](https://ai-support-ticket-assistant-1xf1.onrender.com/)

The public demo gives each browser session its own workspace. The first visit may take a moment while the free hosting service starts.

**Deployment:** Render hosts the Streamlit interface and Python services. Supabase provides PostgreSQL. Groq supplies the language model.

For complete database provisioning, connection-string examples, migration steps, and deployment configuration, see the [Supabase and Render deployment guide](docs/DEPLOYMENT.md).

## Features

- Conversational ticket creation, retrieval, search, updates, and status tracking using LLM function calling.
- Follow-up questions and persisted pending request fields when required information is missing.
- Searchable, paginated ticket queue with status and priority filters.
- Ticket detail editor, optimistic concurrency checks, and an activity timeline.
- Dashboard, per-conversation API usage, and safe CSV export of the current page.
- PostgreSQL production storage, migrations, connection pooling, and transactional writes.
- Isolated public demo sessions, optional team workspace, and optional OpenID Connect sign-in.
- Request idempotency, workspace-scoped queries, database-backed chat limits, timeouts, and safe error messages.
- Groq by default, with a small configurable OpenAI-compatible LLM adapter.
- Render deployment blueprint, Docker image, locked dependencies, tests, and GitHub Actions.

## Run locally

Install Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```powershell
git clone https://github.com/Yashrithasuresh/ai-support-ticket-assistant.git
cd ai-support-ticket-assistant
Copy-Item .env.example .env
uv sync --frozen
uv run streamlit run app.py
```

Open `http://localhost:8501`. On macOS/Linux, use `cp .env.example .env` instead of `Copy-Item`.

Local development defaults to a real SQLite database in `data/support.db`; this lets you try forms and dashboards before provisioning PostgreSQL. Production explicitly requires PostgreSQL. Chat remains disabled until an API key is configured; manual ticket operations remain usable.

Without uv:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run app.py
```

## Configure the assistant

Create an API key in the [Groq console](https://console.groq.com/keys). Add it to your local `.env`, or the deployment's environment settings:

```dotenv
GROQ_API_KEY=your-private-key
LLM_MODEL=openai/gpt-oss-20b
```

The default model supports local function calling through Groq. Model availability and account quotas can change; check your provider dashboard before submitting the live demo. Free access is rate limited and has no availability guarantee. This project makes no claim that a free tier is suitable for uninterrupted production traffic.

For another OpenAI-compatible API, set `LLM_API_KEY`, `LLM_BASE_URL` (HTTPS), and `LLM_MODEL`. The chosen endpoint must accept Chat Completions function tools, `parallel_tool_calls`, and `max_completion_tokens`. Other API formats need a new adapter in `support/llm.py`.

## Deploy on Render with Supabase PostgreSQL

1. Create a Supabase project and copy its PostgreSQL connection string from **Connect**. Use the **session pooler** connection string when the host requires IPv4. Preserve the connection string's username and hostname; URL-encode special characters in the password. Use SSL, for example `?sslmode=require`.
2. Push this source to GitHub. Do not push `.env`, local databases, or `.streamlit/secrets.toml`.
3. In Render, create a **Blueprint** from this repository. The included `render.yaml` configures the Python service, build, migration, startup command, and health check.
4. Enter `DATABASE_URL` and `GROQ_API_KEY` as private environment variables. `TEAM_ACCESS_KEY` is optional; leave it empty for isolated visitor demos. Use a strong random value if enabling the shared team workspace.
5. Deploy. Render runs `alembic upgrade head` before starting Streamlit. Open the generated HTTPS URL and create a ticket, retrieve it in chat, update its status, and verify the activity timeline.
6. Verify the deployed workflow, then add the live URL to the repository's About website field and your assessment submission.

You do not need a Supabase anon key or service-role API key. This app connects to PostgreSQL using the private database connection string. Migration `0002` enables Row Level Security and revokes public Data API access to application tables; workspace access for the owner connection is enforced by the Python service.

For a manual Render Web Service:

| Setting | Value |
|---|---|
| Runtime | Python |
| Build command | `pip install -r requirements.txt` |
| Start command | `alembic upgrade head && streamlit run app.py --server.address 0.0.0.0 --server.port $PORT` |
| Health check | `/_stcore/health` |
| `APP_ENV` | `production` |
| `AUTH_MODE` | `demo` for the public assessment, `oidc` for account sign-in |

The blueprint selects Render's free plan for a demo. Free hosting may sleep and is not an uptime commitment. Select a suitable paid plan for a service that must remain available. Use a nearby Render and Supabase region to reduce database latency. Keep a small application connection pool to respect database limits.

### Other deployment options

- **Docker:** `docker build -t support-desk .` then `docker run --env-file .env -p 8501:8501 support-desk`. Use PostgreSQL and `APP_ENV=production` for a deployed service.
- **Streamlit Community Cloud:** deploy `app.py` from GitHub. Configure environment values through secrets; root-level Streamlit secrets become environment variables. Apply PostgreSQL migrations from a trusted local environment before starting the app, since Community Cloud does not run the Render start command.

## Secrets

Only `.env.example`, which contains placeholders, belongs in Git. Real API keys and database credentials belong in local `.env` files or Render's Environment settings. Python reads these server-side; the browser never needs the provider key. GitHub Actions uses a disposable test database and no real LLM credential.

Never put a real key in `render.yaml`, code, screenshots, or issue descriptions. If a key is committed, revoke it immediately and replace it; removing the current file does not erase Git history.

## Access modes

### Public assessment demo

`AUTH_MODE=demo` creates an unguessable server-side workspace for each Streamlit session. All ticket, history, and chat queries enforce this workspace scope. Visitors cannot request a different workspace through LLM tools. Demo workspaces contain real database records but have no account recovery; a new browser session gets a new workspace. Use synthetic support issues for a public demonstration.

`TEAM_ACCESS_KEY` optionally opens a persistent shared workspace after entering the key. All holders have the same access. This is a demo/team access mechanism, not individual identity or role-based authorization. Changing the key changes its workspace identity; keep the value stable if you want continued access to existing team tickets.

### Account sign-in

For persistent personal workspaces, set `AUTH_MODE=oidc` and configure Streamlit's native OpenID Connect integration. The gate stops before database operations when the visitor is not signed in. Workspace identity derives from the verified issuer and subject, not an editable email or chat argument.

Create an OIDC client with Google, Microsoft, Auth0, or another supported provider. Add this private `.streamlit/secrets.toml` (never commit it):

```toml
[auth]
redirect_uri = "https://YOUR-APP.onrender.com/oauth2callback"
cookie_secret = "A-LONG-RANDOM-SECRET"
client_id = "YOUR-CLIENT-ID"
client_secret = "YOUR-CLIENT-SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

On Render, upload it as a secret file named `secrets.toml` and set `STREAMLIT_SECRETS_FILES` to `/etc/secrets/secrets.toml`. Register the exact callback URL with your identity provider. For local development, the redirect URI is `http://localhost:8501/oauth2callback`. See [Streamlit authentication](https://docs.streamlit.io/develop/concepts/connections/authentication).

OIDC configuration and a live login callback require your provider credentials and are not exercised by offline tests. An enterprise rollout should additionally define organization membership, agent/customer roles, retention policies, backups, centralized monitoring, and its availability targets. This project implements the assessment workflow and deployment foundation; it does not claim enterprise certification or completed production load testing.

## API efficiency and reliability

- **Zero LLM calls** for dashboard views, ticket forms, filters, exports, cancellation, and new conversations.
- **One provider request per chat turn**. The model chooses one function; validated Python code executes it. Tool results are rendered deterministically, saving a second model call.
- The last eight visible messages and pending request fields provide bounded context. There is no separate classification, summarization, embedding, or vector database call.
- Maximum output is 700 tokens, input messages are limited to 2,000 characters, and provider timeouts are bounded. No automatic provider retry can silently multiply quota usage.
- API call count, returned token count, and latency are recorded without logging chat contents or credentials. Failed requests count as calls, but may have no returned token usage.
- Database-backed limits default to eight chat attempts per workspace per minute and 800 global attempts per UTC day. They are application limits, not a mirror of provider quotas. Multiple visitors still share the provider's token budget.
- Validation failures never write tickets. Each write and its receipt commit together. Repeated request IDs return the committed result. Expected ticket versions prevent lost updates.
- A proposed requester name must appear in the user's conversation. An invented name triggers a follow-up question before a ticket can be created.
- Every database operation is scoped to the current workspace, including LLM tools. The model never receives a SQL execution tool or workspace selector.
- Streamlit reruns do not call the model unless a message is submitted. Query results are not globally cached, preventing cross-user cache leakage and stale post-update views.

## Architecture

```mermaid
flowchart TD
  UI[Streamlit interface] --> CC[Conversation controller]
  CC --> LLM[Groq / compatible LLM adapter]
  LLM --> VALID[Pydantic tool validation]
  VALID --> TS[Ticket service]
  UI --> TS
  TS --> DB[(PostgreSQL)]
  DB --> TS
  TS --> CC
  CC --> UI
```

```text
app.py                 UI composition, dialogs, navigation, access gate
support/
  config.py            Environment settings
  models.py            Database entities
  database.py          Engine and connection/session setup
  schemas.py           Ticket and tool validation
  service.py           Scoped queries, writes, audit, limits, idempotency
  llm.py               Provider boundary and safe error handling
  chat.py              Conversation state, tool dispatch, result formatting
  ui.py                Visual system and reusable display components
migrations/            Versioned database schema
tests/                 Service, chat, provider, UI, PostgreSQL checks
docs/                  Architecture decisions and verification notes
```

A separately deployed API server is unnecessary for this Streamlit assessment. The service layer can be exposed through FastAPI later without moving domain logic out of the UI.

## Test and maintain

```powershell
uv sync --frozen
uv run ruff check .
uv run pytest -q
```

The suite covers ticket lifecycle, workspace isolation, idempotency, concurrent limits, conflicting updates, follow-ups, unsupported tools, provider failures, and actual Streamlit form interactions. LLM tests use controlled responses and do not establish live model quality.

Explicit integration checks are available separately:

```powershell
# Read-only connectivity and migrated-schema check.
uv run python -m scripts.check_integrations --database

# Six real model requests against an isolated temporary local database.
uv run python -m scripts.check_integrations --live-groq
```

The live Groq workflow has passed missing-information handling, ticket creation, retrieval, search, updates, and cross-workspace rejection. See [verification notes](docs/VERIFICATION.md) for the recorded results and remaining environment checks.

Set `TEST_POSTGRES_URL` to a **disposable** PostgreSQL database to run the integration test; it creates and drops tables. GitHub Actions provisions PostgreSQL for this test and checks migrations. Never point this variable at your application database.

For schema changes:

```powershell
uv run alembic revision --autogenerate -m "describe change"
uv run alembic upgrade head
uv run alembic check
```

Review migration scripts before deployment. Local auto-creation only creates missing tables; it does not migrate an existing database.

## License

MIT. See [LICENSE](LICENSE).
