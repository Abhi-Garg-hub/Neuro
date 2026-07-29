from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.config import settings

# Engine construction
connect_args = {}
if "sqlite" in settings.DATABASE_URL:
    connect_args["check_same_thread"] = False

# SQLite does not need connection pre-pinging (pool_pre_ping=True is for network-bound DBs)
pool_pre_ping = "sqlite" not in settings.DATABASE_URL
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=pool_pre_ping,
    connect_args=connect_args
)

# Enable WAL (Write-Ahead Logging) mode for SQLite to improve write concurrency
if "sqlite" in settings.DATABASE_URL:
    from sqlalchemy import event
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    """FastAPI request-bound session dependency generator."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
