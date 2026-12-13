# AI Support Ticket Management Assistant

A Streamlit application for creating, retrieving, updating, and tracking support tickets through natural-language conversations. Ticket operations use real PostgreSQL records.

**[Open live application](https://ai-support-ticket-assistant-1xf1.onrender.com/)** · **[Deployment guide](docs/DEPLOYMENT.md)**

## Features

- Create tickets through chat or a form.
- Find tickets by reference and search by subject, requester, status, or priority.
- Update ticket details and track status changes.
- Ask follow-up questions when required information is missing.
- View ticket counts, status distribution, and recent requests in a dashboard.
- Review ticket activity and export queue records as CSV.

## Technology stack

| Component | Technology |
|---|---|
| Application | Python 3.12 and Streamlit |
| Language model | Groq-hosted `openai/gpt-oss-20b` with function calling |
| Database | PostgreSQL on Supabase |
| Database access | SQLAlchemy and Alembic |
| Hosting | Render |

## Run locally

### 1. Install prerequisites

You need Python 3.12, Git, and [uv](https://docs.astral.sh/uv/getting-started/installation/), plus a [Groq API key](https://console.groq.com/keys) and a Supabase PostgreSQL database.

### 2. Clone the repository and install dependencies

```powershell
git clone https://github.com/Yashrithasuresh/ai-support-ticket-assistant.git
cd ai-support-ticket-assistant
uv sync --frozen
Copy-Item .env.example .env
```

On macOS or Linux, replace the last command with `cp .env.example .env`. If `.env` already exists, edit it instead of overwriting it.

### 3. Configure the database and API key

In Supabase, create a project and open **Connect → Session pooler**. Copy the PostgreSQL connection string and replace its password placeholder with your database password.

Edit the local `.env` file:

```dotenv
APP_ENV=production
AUTH_MODE=demo
DATABASE_URL=postgresql://postgres.PROJECT_REF:ENCODED_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require
GROQ_API_KEY=YOUR_GROQ_API_KEY
LLM_MODEL=openai/gpt-oss-20b
```

Replace the placeholders with your project's values. URL-encode special password characters, such as `@` as `%40`. A Supabase API key is not required.

Keep `.env` private. It is excluded from Git; `.env.example` contains only placeholders.

### 4. Create the tables and start the app

```powershell
uv run alembic upgrade head
uv run streamlit run app.py
```

Open **http://localhost:8501**. Migrations create the required tables automatically.

## How to use

1. Open **Assistant** and describe your issue:

   > Create a ticket because the billing portal does not load.

2. Answer the follow-up question with your requester name and any missing details. The assistant saves the ticket and returns a reference.
3. Use that reference to retrieve or update the ticket:

   ```text
   Show the details of {ticket_reference}.
   Set {ticket_reference} to In progress.
   Set {ticket_reference} to Resolved.
   ```

4. Open **Ticket queue** to search, filter, edit, or export records. Select **Open ticket → Activity** to review changes.
5. Open **Overview** to see ticket counts and status distribution.

Replace `{ticket_reference}` with the reference returned by the app. You can also ask, **“Show my open High priority tickets.”**

The public demo isolates records by browser session. Keep the same session open while testing; a new private browser session receives a separate workspace. The free hosting service may take a moment to start on the first visit.

## Deploy on Render

1. Create a **Web Service** from this repository and select **Docker**, branch `main`, with the root directory left empty.
2. Add `APP_ENV=production`, `AUTH_MODE=demo`, `DATABASE_URL`, `GROQ_API_KEY`, and `LLM_MODEL=openai/gpt-oss-20b` under **Environment**. Use your actual credentials only in these private settings.
3. Leave the Docker command empty. The included Dockerfile applies migrations and starts Streamlit.
4. Set the health check path to `/_stcore/health`, deploy, and open the generated HTTPS URL.

A Render Blueprint is also available through `render.yaml`. See the [deployment guide](docs/DEPLOYMENT.md) for complete settings and troubleshooting.

## Tests

```powershell
uv run ruff check .
uv run pytest -q
```

The suite covers ticket operations, follow-ups, validation, workspace isolation, duplicate requests, conflicting updates, provider errors, and UI interactions. PostgreSQL integration tests run in GitHub Actions with a disposable database.

[View automated checks](https://github.com/Yashrithasuresh/ai-support-ticket-assistant/actions/workflows/ci.yml) · [Verification details](docs/VERIFICATION.md)

## Further documentation

- [Architecture and API efficiency](docs/ARCHITECTURE.md)
- [Supabase and Render setup](docs/DEPLOYMENT.md)
- [Assessment requirement checklist](docs/REQUIREMENTS.md)

## License

[MIT](LICENSE).
