"""Run explicitly on the integrated branch: python -m pytest tests/contract/scan_http.py -q."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from eval.scan_contract import assert_verdict, read_fixture


@pytest.fixture(scope="module")
def service():
    with pytest.MonkeyPatch.context() as env:
        env.setenv("TRUSTGATE_DATA_MODE", "demo")
        from backend import schemas, verifier
        from backend.main import app

        class DemoDate(date):
            @classmethod
            def today(cls):
                return cls(2026, 12, 12)

        # Use the demo policy's reference day. Route, extractor, QR and rules stay live.
        env.setattr(verifier, "date", DemoDate)
        model = getattr(schemas, "ScanResponse", None)
        if model is None:
            pytest.fail("Integrate Dev 1's backend.schemas.ScanResponse before running HTTP acceptance.")
        spec = app.openapi()
        operation = spec["paths"].get("/api/scan", {}).get("post")
        assert operation, "Missing POST /api/scan in the application"
        schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
        ref = schema.get("$ref", "").rsplit("/", 1)[-1]
        assert spec["components"]["schemas"].get(ref, {}).get("title") == model.model_json_schema()["title"], (
            "POST /api/scan must declare ScanResponse as its 200 response")
        with TestClient(app) as client:
            yield client, model


EXPECTED = read_fixture("expected")


@pytest.mark.parametrize("name", EXPECTED)
def test_scan_http(service, name):
    client, model = service
    request = read_fixture(name)
    response = client.post("/api/scan", json=request)
    assert response.status_code == 200, response.text[:1000]
    body = response.json()
    parsed = model.model_validate(body)
    # Test the wire first, so model defaults cannot hide a missing field.
    for data in (body, parsed.model_dump(mode="json", by_alias=True)):
        assert {"university", "domain", "extracted", "extraction_source", "processing_time_ms"} <= data.keys()
        assert data["domain"]["status"] in {"MATCH", "PASS"}
        assert data["domain"]["hostname"] == "school.localhost"
        elapsed = data["processing_time_ms"]
        assert type(elapsed) in (int, float) and elapsed >= 0
        if request["page_text"]:
            assert data["extraction_source"] and data["extraction_source"] not in {"mock", "fixture"}
        assert_verdict(data, request, EXPECTED[name])
