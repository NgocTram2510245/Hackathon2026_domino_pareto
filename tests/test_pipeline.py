"""Automated tests for clean ingest, deduplication, invalid row isolation, and AI cache/fallback."""

from __future__ import annotations

import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from backend import database  # noqa: E402
from backend.database import Base, get_db  # noqa: E402
from backend.main import app  # noqa: E402


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    engine.dispose()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_starter_dashboard_initializes_its_database_on_first_request(tmp_path, monkeypatch):
    db_file = tmp_path / "starter.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
    monkeypatch.setattr(database, "_initialized", False)
    try:
        with TestClient(app) as running_app:
            assert not db_file.exists()
            response = running_app.get("/api/dashboard/summary")
            assert response.status_code == 200
            assert response.json()["total_items"] == 0
            assert db_file.exists()
    finally:
        engine.dispose()


def test_ingest_valid_duplicate_and_invalid_rows(client):
    payload = {
        "source_name": "pytest_batch",
        "records": [
            {"source_key": "K1", "title": "Bản ghi tốt", "category": "A", "metric_a": 90, "metric_b": 10, "raw_note": ""},
            {"source_key": "K2", "title": "Bản ghi nguy cơ", "category": "B", "metric_a": 25, "metric_b": 85, "raw_note": "Nguy cơ khẩn"},
            {"source_key": "K1", "title": "Trùng K1", "category": "A", "metric_a": 90, "metric_b": 10, "raw_note": ""},
            {"source_key": "K3", "title": "Sai điểm vượt 100", "category": "A", "metric_a": 150, "metric_b": 10, "raw_note": ""},
        ],
    }
    r = client.post("/api/ingest", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["total_rows"] == 4
    assert body["valid_rows"] == 2
    assert body["duplicate_rows"] == 1
    assert body["invalid_rows"] == 1
    assert len(body["errors"]) == 2

    # Check dashboard summary and ranking
    s = client.get("/api/dashboard/summary").json()
    assert s["total_items"] == 2
    assert s["high_risk_count"] == 1
    assert s["total_rejected_or_dup_rows"] == 2

    # Check AI cache hit on identical semantic record with new source_key
    r2 = client.post(
        "/api/ingest",
        json={
            "source_name": "cache_test",
            "records": [
                {"source_key": "K2-COPY", "title": "Bản ghi nguy cơ", "category": "B", "metric_a": 25, "metric_b": 85, "raw_note": "Nguy cơ khẩn"}
            ],
        },
    )
    assert r2.status_code == 200
    items = client.get("/api/items").json()
    cached_item = next(i for i in items if i["source_key"] == "K2-COPY")
    assert cached_item["ai_source"] == "cache"
