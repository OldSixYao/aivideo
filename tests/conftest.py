from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import Session, sessionmaker

from app.db import Base
from app import models  # noqa: F401


@pytest.fixture
def db() -> Iterator[Session]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    with session_factory() as session:
        yield session
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        for table_name in ("generation_jobs", "generation_batches", "assets", "provider_profiles", "provider_calls", "reviews", "job_events", "stage_executions", "shots", "products"):
            Base.metadata.tables[table_name].drop(connection, checkfirst=True)
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
