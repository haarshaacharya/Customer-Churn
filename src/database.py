
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# Load environment variables
load_dotenv()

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
