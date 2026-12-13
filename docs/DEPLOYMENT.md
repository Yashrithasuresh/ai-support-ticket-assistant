# Deploy with Supabase and Render

Render runs the Streamlit interface and Python services in one web application. Supabase stores PostgreSQL records. Groq provides function calling. No separate frontend host or Supabase API key is required.

## Create the database

1. Sign in to [Supabase](https://supabase.com/dashboard) and select **New project**.
2. Choose an organization and a name such as `support-desk`. Create and privately save a strong **database password**.
3. Choose a region near your intended Render region and wait for provisioning.
4. Open **Connect** and choose the PostgreSQL **Session pooler** connection string. This suits a persistent Python service and supports IPv4-only hosts.
5. Replace the password placeholder with your database password. Preserve the project-provided username and hostname.

The URL has this general shape; use your project's actual values:

```text
postgresql://postgres.YOUR_PROJECT_REF:ENCODED_PASSWORD@aws-0-YOUR_REGION.pooler.supabase.com:5432/postgres?sslmode=require
```

Percent-encode special characters in the password: `@` becomes `%40`, `#` becomes `%23`, and so on. Your database password is different from your Supabase account password. The application selects the psycopg driver automatically for `postgres://` and `postgresql://` URLs.

You do not need `SUPABASE_URL`, an anon key, or a service-role API key. See [Supabase connection guidance](https://supabase.com/docs/guides/database/connecting-to-postgres).

## Configure and verify locally

Create `.env` from `.env.example` if it does not exist. Preserve any credentials already saved there. Set these private values:

```dotenv
APP_ENV=production
AUTH_MODE=demo
DATABASE_URL=YOUR_SUPABASE_POSTGRES_CONNECTION_STRING
GROQ_API_KEY=YOUR_PRIVATE_GROQ_KEY
LLM_MODEL=openai/gpt-oss-20b
LLM_DAILY_CALL_LIMIT=800
WORKSPACE_REQUESTS_PER_MINUTE=8
```

Use a valid key from [Groq API keys](https://console.groq.com/keys). Replace any key shared in a conversation before deploying publicly. The local `.env` file is ignored by Git.

Apply the schema and check connectivity:

```powershell
uv sync --frozen
uv run alembic upgrade head
uv run alembic check
uv run python -m scripts.check_integrations --database
uv run streamlit run app.py
```

No manual table creation is required. Migrations create:

| Table | Purpose |
|---|---|
| `tickets` | Current records and versions |
| `ticket_events` | Activity history |
| `operation_requests` | Duplicate-write protection |
| `conversations` | Scope and pending request fields |
| `messages` | Chat history and usage metadata |
| `rate_buckets` | Application chat budgets |
| `alembic_version` | Applied schema revision |

The current schema revision is `0002`.

### Supabase Data API protection

Migration `0002` enables Row Level Security and revokes application-table access from public Data API roles. No browser-facing policies are created: this application uses its private server connection. The database connection must retain owner access for migrations and runtime.

For a dedicated database-only project, you can disable the Data API. Otherwise, disable automatic exposure of new tables in Data API settings. Do not add public read/write policies simply to remove a dashboard warning. See [Supabase API security](https://supabase.com/docs/guides/api/securing-your-api).

You can verify the schema in Supabase's SQL Editor:

```sql
select version_num from public.alembic_version;

select tablename, rowsecurity
from pg_tables
where schemaname = 'public'
  and tablename in (
    'tickets', 'ticket_events', 'operation_requests',
    'conversations', 'messages', 'rate_buckets'
  );
```

All six application tables should show `rowsecurity = true` on PostgreSQL. These controls protect the public Data API; the owner connection relies on the Python service to enforce workspace scope.

## Publish the source

The target repository is `Yashrithasuresh/ai-support-ticket-assistant`. Authenticate as an account with write access. To select the owner account for this repository:

```powershell
git credential-manager github login --username Yashrithasuresh --device
git config --local credential.https://github.com.username Yashrithasuresh
git remote set-url origin https://github.com/Yashrithasuresh/ai-support-ticket-assistant.git
git push -u origin main
```

Complete device authorization in a browser. Do not share passwords or personal access tokens in chat. Before publishing, `git check-ignore .env` should report `.env`. Local databases, tools, and the assignment document are excluded as well.

## Deploy on Render

### Blueprint deployment

1. Sign in to [Render](https://dashboard.render.com) and connect the GitHub account with repository access.
2. Select **New → Blueprint** and choose `Yashrithasuresh/ai-support-ticket-assistant`.
3. Review the service described in `render.yaml` and choose the region and plan.
4. Enter `DATABASE_URL` and `GROQ_API_KEY` as private values. The optional `TEAM_ACCESS_KEY` can remain empty.
5. Deploy. The start command applies migrations before starting Streamlit.

### Manual Web Service settings

Select **New → Web Service**, connect the repository, and configure:

| Setting | Value |
|---|---|
| Name | `ai-support-ticket-assistant` |
| Branch | `main` |
| Runtime | Python |
| Root directory | Leave empty |
| Build command | `pip install -r requirements.txt` |
| Start command | `alembic upgrade head && streamlit run app.py --server.address 0.0.0.0 --server.port $PORT` |
| Health check | `/_stcore/health` |

Under **Environment**, set:

| Variable | Value |
|---|---|
| `PYTHON_VERSION` | `3.12.8` |
| `APP_ENV` | `production` |
| `AUTH_MODE` | `demo` |
| `DATABASE_URL` | Your private Supabase session-pooler URL with SSL |
| `GROQ_API_KEY` | Your private Groq key |
| `LLM_MODEL` | `openai/gpt-oss-20b` |
| `LLM_DAILY_CALL_LIMIT` | `800` |
| `WORKSPACE_REQUESTS_PER_MINUTE` | `8` |

Choose **Save, rebuild, and deploy** after changes. Never put real credentials into `render.yaml`. See [Render environment settings](https://render.com/docs/configure-environment-variables).

The blueprint selects a free web service for demos. Free instances can sleep, which delays a first visit. The external database preserves tickets across Render restarts. Choose a suitable paid compute plan for continuous availability. See [Render free-service limitations](https://render.com/docs/free).

## Verify the live application

Open the generated HTTPS URL after deployment succeeds:

1. Request a ticket without supplying your name and confirm a follow-up question appears.
2. Supply a requester name and confirm a saved ticket reference is returned.
3. Find the ticket in the queue and ask the assistant for its current status.
4. Change its status to `Resolved` and verify the queue and activity history.
5. Open a separate private browser session and confirm it cannot read the first session's ticket.
6. Confirm chat increases the API counter while manual operations consume no LLM calls.

Add the verified live URL to the GitHub About website field and assessment submission.

## Access configuration

- **Public demo:** `AUTH_MODE=demo`, with `TEAM_ACCESS_KEY` empty. Every Streamlit session receives an isolated workspace. New sessions cannot recover anonymous workspaces.
- **Shared team:** set a long random `TEAM_ACCESS_KEY` in Render. Holders share equal access after entering it in the sidebar. Keep it stable; changing it changes the derived workspace identity.
- **Account sign-in:** set `AUTH_MODE=oidc` and configure the provider through a private Streamlit secret file as described below. Stable personal workspaces derive from the verified issuer and subject.

### Optional OIDC sign-in

Register an OIDC client with Google, Microsoft, Auth0, or another supported provider. Create a private `.streamlit/secrets.toml` file:

```toml
[auth]
redirect_uri = "https://YOUR-APP.onrender.com/oauth2callback"
cookie_secret = "YOUR-LONG-RANDOM-COOKIE-SECRET"
client_id = "YOUR-CLIENT-ID"
client_secret = "YOUR-CLIENT-SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

On Render, upload it as a secret file named `secrets.toml` and set `STREAMLIT_SECRETS_FILES=/etc/secrets/secrets.toml`. Register the exact callback URL with the identity provider. For local development, use `http://localhost:8501/oauth2callback`.

Keep the secret file out of Git. See [Streamlit authentication](https://docs.streamlit.io/develop/concepts/connections/authentication) for provider configuration. Organization membership and customer/agent roles require additional authorization rules beyond identity sign-in.

## Troubleshooting

| Symptom | Check |
|---|---|
| GitHub returns 403 | The authenticated account needs write access to the target repository |
| Database timeout | Use the project-provided session pooler and check host, network access, and SSL |
| Password error | Use the database password, retain `postgres.PROJECT_REF`, and encode special password characters |
| Prepared statement errors | Confirm session pooling rather than transaction pooling |
| Database is not ready | Apply `alembic upgrade head` to the intended database |
| Chat unavailable | Check the key, model availability, and Groq quotas; redeploy after changing environment values |
| Slow first visit | A free Render instance may be starting after inactivity |
| Demo tickets seem missing | A new session has a different workspace; use team access or OIDC for stable access |

Local tests do not verify a newly created cloud database or deployment. Run the acceptance checks against your own environment. Before using real organizational data, define roles, membership, retention, backups, monitoring, and availability requirements.
