from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from support.models import Base


def make_engine(url: str) -> Engine:
    options = {"pool_pre_ping": True, "hide_parameters": True}
    if url.startswith("sqlite"):
        if url.startswith("sqlite:///data/"):
            Path("data").mkdir(exist_ok=True)
        options["connect_args"] = {"check_same_thread": False, "timeout": 20}
    else:
        options.update(pool_size=3, max_overflow=2, pool_recycle=300)
        options["connect_args"] = {"connect_timeout": 10}
    engine = create_engine(url, **options)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def configure_sqlite(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA journal_mode=WAL")
    return engine


def session_factory(engine: Engine):
    return sessionmaker(engine, expire_on_commit=False)


def initialize_development(engine: Engine):
    """Production schema changes go through Alembic, never UI startup."""
    Base.metadata.create_all(engine)
