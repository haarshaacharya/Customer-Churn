
import os

from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# Load environment variables
_BACKEND_DIR = Path(__file__).resolve().parents[1]
_ENV_FILE = _BACKEND_DIR / ".env"
load_dotenv(_ENV_FILE if _ENV_FILE.exists() else _BACKEND_DIR.parent / ".env")

# Database configuration
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg2",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", 5432)),
    database=os.getenv("DB_NAME")
)

# Create database engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)


# Get database connection
def get_db_connection():
    return engine.connect()


# Check database tables
def check_database_tables():
    with engine.connect() as connection:
        result = connection.execute(
            text("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                ORDER BY table_name;
            """)
        )

        return [row[0] for row in result.fetchall()]


# Test database connection
def test_database_connection():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            print("PostgreSQL Connection Successful!")

            tables = check_database_tables()

            print("\nAvailable Database Tables:")
            for table in tables:
                print("-", table)

    except Exception as error:
        print("Database Connection Failed:", error)


if __name__ == "__main__":
    test_database_connection()

# SQLAlchemy ORM session support
from sqlalchemy.orm import sessionmaker
from backend.app.db_models.base import Base


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False
)


def get_db():
    """Provide a database session and always close it after use."""

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()

