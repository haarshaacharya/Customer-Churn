"""Backward-compatible adapter re-exporting the canonical backend database engine and session.

Do not define separate engines or sessions here. All database configuration lives in
`backend.app.database`.
"""

from backend.app.database import (  # noqa: F401
    DATABASE_URL,
    Base,
    SessionLocal,
    check_database_tables,
    engine,
    get_db,
    get_db_connection,
    test_database_connection,
)

__all__ = [
    "DATABASE_URL",
    "Base",
    "SessionLocal",
    "check_database_tables",
    "engine",
    "get_db",
    "get_db_connection",
    "test_database_connection",
]
