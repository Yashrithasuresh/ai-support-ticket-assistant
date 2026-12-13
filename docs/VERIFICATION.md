# Verification record

Verified locally on 13 December 2026 with Python 3.12 and the committed dependency lock.

| Check | Observed result |
|---|---|
| Ruff | Passed |
| Pytest | 27 passed, 1 skipped |
| Alembic upgrade and model comparison | Passed on a disposable SQLite database; no schema differences |
| Application HTTP health | `200`, `ok` |
| Browser workflow | Created a real ticket, opened populated overview and queue, and opened ticket details |
| Browser JavaScript errors | None observed during the checked workflow |
| Visual inspection | Desktop overview, assistant, ticket details, and 390 px mobile overview inspected |
| Git exclusions | Local secret paths, local database, toolchain, and assignment document excluded |
| Live Groq workflow | Passed missing-information follow-up, create, retrieve, search, update, cross-workspace rejection, and local cancellation |
| Live workflow usage | Six provider calls; 5,963 returned tokens using `openai/gpt-oss-20b` |
| Live browser workflow | Actual Groq ticket creation and resolution passed; no browser JavaScript errors |
| GitHub Actions | Passed lint, the test suite with PostgreSQL 16, and production migrations |

The locally skipped test requires disposable PostgreSQL. [GitHub Actions run 1](https://github.com/Yashrithasuresh/ai-support-ticket-assistant/actions/runs/49072043530) provisioned PostgreSQL 16 and passed the full test suite plus production migration checks for application commit `a7119ae`.

Provider unit tests use controlled HTTP responses. The separate live Groq workflow exercised the actual API against a temporary local SQLite database. It revealed an invented requester name; application-side validation was added and the workflow then passed. The private API key is stored only in the ignored local environment.

The deployed Supabase connection was subsequently verified with read-only queries: schema revision `0002`, two saved tickets, two activity records, and RLS enabled on all six application tables at audit time. The Render health endpoint returned HTTP `200` with `ok`. [The latest application workflow](https://github.com/Yashrithasuresh/ai-support-ticket-assistant/actions/runs/49074280458) also passed.

OIDC callbacks and production load targets have not been verified; neither is required by the assessment. The passing Groq workflow establishes the checked scenarios, not universal model accuracy.

Screenshots used for local visual inspection are intentionally excluded from source control. They contain only synthetic local test tickets.
