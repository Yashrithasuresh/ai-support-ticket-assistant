"""Block public Data API access; server-side owner access remains available."""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLES = ("tickets", "ticket_events", "operation_requests", "conversations", "messages", "rate_buckets")


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in TABLES:
        # Tables are addressed by a fixed internal allowlist, never user input.
        op.execute(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'REVOKE ALL ON TABLE public."{table}" FROM PUBLIC')
        for role in ("anon", "authenticated"):
            op.execute(f"""DO $$ BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                    EXECUTE 'REVOKE ALL ON TABLE public.\"{table}\" FROM \"{role}\"';
                END IF;
            END $$;""")


def downgrade():
    # Do not re-grant public access automatically. A rollback must remain private.
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f'ALTER TABLE public."{table}" DISABLE ROW LEVEL SECURITY')
