# Verification record

Verified locally on 13 December 2026 with Python 3.12 and the committed dependency lock.

| Check | Observed result |
|---|---|
| Ruff | Passed |
| Pytest | 26 passed, 1 skipped |
| Alembic upgrade and model comparison | Passed on a disposable SQLite database; no schema differences |
| Application HTTP health | `200`, `ok` |
| Browser workflow | Created a real ticket, opened populated overview and queue, and opened ticket details |
| Browser JavaScript errors | None observed during the checked workflow |
| Visual inspection | Desktop overview, assistant, ticket details, and 390 px mobile overview inspected |
| Git exclusions | Local secret paths, local database, toolchain, and assignment document excluded |

The skipped test requires disposable PostgreSQL. GitHub Actions is configured to provision PostgreSQL and execute that test plus the production migration checks. This file records local observations; it does not assert a CI result before the workflow runs.

Provider integration tests use controlled HTTP responses and tool calls. A live Groq key and Supabase connection were not available during the build. Live function-calling quality, deployed PostgreSQL connectivity, OIDC callbacks, and cloud availability still need environment-specific verification after entering secrets.

Screenshots used for local visual inspection are intentionally excluded from source control. They contain only synthetic local test tickets.
