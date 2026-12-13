import os
from uuid import uuid4

import pytest

from support.database import make_engine, session_factory
from support.models import Base
from support.schemas import CreateTicket, UpdateTicket
from support.service import TicketService


@pytest.mark.skipif(not os.getenv("TEST_POSTGRES_URL"), reason="Requires a disposable PostgreSQL database")
def test_postgres_transactions_and_json_receipts():
    # Disposable test database only: this test removes its tables on completion.
    engine = make_engine(os.environ["TEST_POSTGRES_URL"])
    Base.metadata.create_all(engine)
    try:
        service = TicketService(session_factory(engine), uuid4().hex)
        data = CreateTicket(title="PostgreSQL check", description="Verify a real database transaction.", requester="CI")
        ticket = service.create(data, "create")
        assert service.create(data, "create") == ticket
        updated = service.update(ticket["reference"], UpdateTicket(status="Resolved"), "update", 1)
        assert updated["version"] == 2 and len(service.events(ticket["reference"])) == 2
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()
