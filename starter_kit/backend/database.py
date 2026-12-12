from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from .models import Base

DATABASE_PATH = Path(__file__).resolve().with_name("starter.sqlite3")
engine = create_engine(URL.create("sqlite", database=str(DATABASE_PATH)))


def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)
    check_database()


def check_database() -> None:
    with engine.connect() as connection:
        connection.execute(text("SELECT name FROM sqlite_master LIMIT 1")).all()
