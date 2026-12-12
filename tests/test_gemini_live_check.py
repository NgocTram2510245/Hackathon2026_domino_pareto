"""The live diagnostic shares product validation and never prints provider bodies."""

import os

import httpx

from backend import llm_provider
from eval import check_gemini_live


def test_probe_filters_provider_errors_and_restores_environment(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "original-model")
    monkeypatch.setenv("GEMINI_API_KEY", "original-key")
    monkeypatch.setattr(llm_provider.httpx, "post", lambda url, **kwargs: httpx.Response(
        403, request=httpx.Request("POST", url), text="fixture-secret-should-never-be-shown",
    ))
    assert check_gemini_live._probe_model("test-key", "test-model") == (False, 403, "GEMINI_AUTH")
    assert os.environ["GEMINI_MODEL"] == "original-model"
    assert os.environ["GEMINI_API_KEY"] == "original-key"


def test_probe_rejects_json_that_product_cannot_use(monkeypatch):
    monkeypatch.setattr(llm_provider.httpx, "post", lambda url, **kwargs: httpx.Response(
        200, request=httpx.Request("POST", url), json={"candidates": [{
            "finishReason": "STOP", "content": {"parts": [{"text": '{"verdict":"GREEN"}'}]},
        }]},
    ))
    assert check_gemini_live._probe_model("test-key", "test-model") == (False, None, "GEMINI_INVALID_SCHEMA")
