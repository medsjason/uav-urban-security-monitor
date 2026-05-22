from __future__ import annotations

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    pass


engine_kwargs = {}
if settings.database_url.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(settings.database_url, future=True, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_alert_columns()


def _ensure_sqlite_alert_columns() -> None:
    if not settings.database_url.startswith("sqlite"):
        return
    columns = {
        "track_id": "INTEGER",
        "class_name": "VARCHAR(50)",
        "zone": "VARCHAR(120)",
        "confidence": "FLOAT",
        "snapshot_path": "VARCHAR(512)",
        "analysis_text": "TEXT",
        "recommended_action": "TEXT",
        "status": "VARCHAR(50) DEFAULT 'active' NOT NULL",
        "rule_key": "VARCHAR(120)",
    }
    with engine.begin() as connection:
        existing = {row[1] for row in connection.execute(text("PRAGMA table_info(alerts)")).all()}
        for name, ddl in columns.items():
            if name not in existing:
                connection.execute(text(f"ALTER TABLE alerts ADD COLUMN {name} {ddl}"))
        connection.execute(text("UPDATE alerts SET status='active' WHERE status IS NULL"))
