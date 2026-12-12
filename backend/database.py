"""Database configuration (SQLite by default, swap DATABASE_URL for PostgreSQL anytime)."""

from __future__ import annotations

import os
from pathlib import Path
from threading import Lock
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'app.db').as_posix()}")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
_init_lock = Lock()
_initialized = False


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    global _initialized
    with _init_lock:
        if not _initialized:
            from backend import models  # noqa: F401

            Base.metadata.create_all(bind=engine)
            _initialized = True


def get_db():
    # Only the starter ingestion endpoints require this database.
    init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
