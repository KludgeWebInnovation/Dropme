from collections.abc import Generator
from pathlib import Path

from sqlmodel import SQLModel, Session, create_engine

from app.config import get_settings
from app.migrations import run_migrations


def build_engine(database_url: str):
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    if database_url.startswith("sqlite:///./"):
        relative_path = database_url.removeprefix("sqlite:///./")
        Path(relative_path).parent.mkdir(parents=True, exist_ok=True)
    return create_engine(database_url, echo=False, connect_args=connect_args)


settings = get_settings()
engine = build_engine(settings.database_url)


def create_db_and_tables() -> None:
    run_migrations(engine)


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
