import pytest

from support.database import initialize_development, make_engine, session_factory
from support.service import TicketService


@pytest.fixture
def service(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    initialize_development(engine)
    yield TicketService(session_factory(engine), "test-workspace")
    engine.dispose()
