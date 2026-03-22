from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import inspect
from sqlmodel import SQLModel


@dataclass(frozen=True)
class Migration:
    version: str
    description: str


MIGRATIONS = (
    Migration("0001_baseline", "Initial schema bootstrap"),
    Migration("0002_github_sync_metadata", "Add GitHub sync metadata columns"),
    Migration("0003_validation_factory_tables", "Add validation sprint, work item, and agent run tables"),
    Migration("0004_founder_cockpit_tables", "Add market decision, launch readiness, storefront brief, and site build spec tables"),
    Migration("0005_evidence_inbox_tables", "Add evidence inbox tables and structured agent run columns"),
)


def _ensure_migration_table(connection) -> None:
    connection.exec_driver_sql(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version TEXT PRIMARY KEY,
            description TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )
        """
    )


def _applied_versions(connection) -> set[str]:
    rows = connection.exec_driver_sql("SELECT version FROM schema_migrations").fetchall()
    return {row[0] for row in rows}


def _record_migration(connection, migration: Migration) -> None:
    connection.exec_driver_sql(
        """
        INSERT INTO schema_migrations (version, description, applied_at)
        VALUES (?, ?, ?)
        """,
        (migration.version, migration.description, datetime.now(UTC).isoformat()),
    )


def _column_exists(connection, table_name: str, column_name: str) -> bool:
    result = connection.exec_driver_sql(f"PRAGMA table_info('{table_name}')").fetchall()
    return any(row[1] == column_name for row in result)


def _add_column_if_missing(connection, table_name: str, column_name: str, column_sql: str) -> None:
    if not _column_exists(connection, table_name, column_name):
        connection.exec_driver_sql(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_sql}")


def _apply_baseline(connection) -> None:
    SQLModel.metadata.create_all(connection)


def _apply_github_sync_metadata(connection) -> None:
    issue_tables = ("product_opportunities", "experiments", "approval_gates")
    file_tables = ("market_studies", "suppliers", "decisions")

    for table in issue_tables + file_tables:
        _add_column_if_missing(connection, table, "sync_status", "TEXT NOT NULL DEFAULT 'pending'")
        _add_column_if_missing(connection, table, "last_synced_at", "TEXT")
        _add_column_if_missing(connection, table, "last_sync_error", "TEXT")

    for table in issue_tables:
        _add_column_if_missing(connection, table, "github_issue_number", "INTEGER")
        _add_column_if_missing(connection, table, "github_issue_url", "TEXT")

    for table in file_tables:
        _add_column_if_missing(connection, table, "github_path", "TEXT")
        _add_column_if_missing(connection, table, "github_blob_sha", "TEXT")


def _apply_validation_factory_tables(connection) -> None:
    SQLModel.metadata.create_all(connection)


def _apply_founder_cockpit_tables(connection) -> None:
    SQLModel.metadata.create_all(connection)


def _apply_evidence_inbox_tables(connection) -> None:
    SQLModel.metadata.create_all(connection)
    for column_name, column_sql in (
        ("conclusion", "TEXT"),
        ("key_evidence_bullets", "TEXT"),
        ("tradeoffs", "TEXT"),
        ("confidence_score", "REAL"),
        ("freshness_warning", "TEXT"),
        ("recommended_next_action", "TEXT"),
    ):
        _add_column_if_missing(connection, "agent_runs", column_name, column_sql)


def run_migrations(engine) -> None:
    with engine.begin() as connection:
        _ensure_migration_table(connection)
        applied = _applied_versions(connection)

        if MIGRATIONS[0].version not in applied:
            _apply_baseline(connection)
            _record_migration(connection, MIGRATIONS[0])
            applied.add(MIGRATIONS[0].version)

        if MIGRATIONS[1].version not in applied:
            inspector = inspect(connection)
            if inspector.get_table_names():
                _apply_github_sync_metadata(connection)
            _record_migration(connection, MIGRATIONS[1])
            applied.add(MIGRATIONS[1].version)

        if MIGRATIONS[2].version not in applied:
            _apply_validation_factory_tables(connection)
            _record_migration(connection, MIGRATIONS[2])
            applied.add(MIGRATIONS[2].version)

        if MIGRATIONS[3].version not in applied:
            _apply_founder_cockpit_tables(connection)
            _record_migration(connection, MIGRATIONS[3])
            applied.add(MIGRATIONS[3].version)

        if MIGRATIONS[4].version not in applied:
            _apply_evidence_inbox_tables(connection)
            _record_migration(connection, MIGRATIONS[4])
            applied.add(MIGRATIONS[4].version)
