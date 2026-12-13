# Architecture decisions

## One deployable Python application

Streamlit supplies the required interface and executes Python server-side. Business logic lives in `support/service.py` and does not import Streamlit. A separate HTTP backend would add another service, authentication boundary, and network hop without helping the assessment workflow. An API can wrap the same service if a future client requires one.

## PostgreSQL as the source of truth

Ticket results always come from committed database operations. SQLAlchemy parameterizes queries. The service scopes every ticket operation to a server-supplied workspace. Audit records and idempotency receipts commit in the same transaction as writes. Updates compare an expected version and fail rather than overwrite a newer edit. PostgreSQL is mandatory in production; SQLite is an explicit local development convenience.

Alembic owns production schema changes. The initial revision is a fixed snapshot rather than an import of mutable application metadata. Start one migration job per release if running multiple replicas; the included single-service Render start command is intended for one application instance.

## LLM as a bounded tool selector

The model interprets language; it cannot choose a workspace, run SQL, or access credentials through a tool. Tool arguments are validated before entering the service layer. One operation is accepted per turn. Missing fields are retained as structured pending data, and a follow-up supplies them. Operation results use local formatting, avoiding a second provider call.

This choice limits automatic multi-step reasoning: a request that needs several dependent operations should be split across turns. The provider boundary supports the OpenAI-compatible Chat Completions shape, not every provider's native API. Adding a provider requires contract tests and a live tool-call evaluation.

Live validation showed that a model can invent a required requester name even when prompted to ask. Creation now checks proposed names against human-supplied conversation text before validation. An ungrounded name is removed and a follow-up is required; prompt instructions alone do not authorize a write.

## Identity and scope

The assessment demo uses a random session workspace, which isolates visitor records without requiring the recruiter to create an account. Data is persisted, but anonymous session access is not recoverable after the session ends. Optional OIDC creates stable personal workspace IDs from the verified issuer and subject. The optional team key grants equal access to its shared workspace; it is not an RBAC system.

For customer/agent roles, add organization membership and scoped authorization to the service layer before exposing real organizational data. Direct database credentials remain on the server. Supabase's Data API and service-role key are not needed for the SQLAlchemy connection. Configure least-privilege database access according to the deployment's operational requirements.

## Resource limits and observability

Chat attempts reserve atomic database counters before making network calls. The global daily budget protects the shared provider account; workspace minute limits provide basic fairness. Anonymous users can create new sessions, so this is not a substitute for upstream abuse protection or authenticated rate limits.

Logs include operation-independent provider metadata and sanitized failure categories. Visible chat history records returned token usage and latency. No invented cost is displayed, because provider pricing and free-tier eligibility vary. History and result counts are bounded per request; database retention and rate-bucket cleanup should be scheduled according to the service's data policy.

## Verification boundaries

Offline service, controller, adapter, concurrency, migration, and Streamlit UI checks can run without secrets. The PostgreSQL test needs a disposable database and is configured in GitHub Actions. Provider quality, OIDC callbacks, cloud network connectivity, backups, and load targets require the actual deployment environment. A green offline suite cannot establish those properties.
