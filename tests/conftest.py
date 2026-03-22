import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from app.database import get_session
from app.main import create_app
from app.migrations import run_migrations
from app.seed import seed_reference_data


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    run_migrations(engine)
    with Session(engine) as session:
        seed_reference_data(session, mode="demo")
        yield session


@pytest.fixture
def client(session):
    app = create_app(run_startup=False)

    def override_get_session():
        yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as test_client:
        yield test_client
