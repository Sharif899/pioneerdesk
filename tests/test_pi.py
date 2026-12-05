"""Tests for the PioneerDesk Pi integration and edge cases.

Pi sign-in: SDK config in the frontend, the /pi/verify endpoint
with the Platform API mocked (the suite makes no live Pi call),
the privacy page, and pi-onboard.json.

Edge cases: empty and very long inputs, non-Latin scripts,
passphrase attempts against every endpoint, judge timeouts and
invalid judge replies. The live judge and the live Pi API are
never called here.
"""

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.engine import JudgeError

client = TestClient(app)
_PROJECT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# pi-onboard.json
# ---------------------------------------------------------------------------


def test_pi_onboard_json_matches_the_registered_app() -> None:
    onboard = json.loads((_PROJECT / "pi-onboard.json").read_text(encoding="utf-8"))
    assert onboard["app_id"] == "6b1380dce3a4c3a5ba5f094c"
    assert onboard["app_name"] == "PioneerDesk"
    assert onboard["network"] == "Staging"
    assert onboard["status"] == "Draft"
    assert onboard["owner_pi_username"] == "@fatimat89"
    assert onboard["registered_for_pi_next"] is True
    assert onboard["console_url"] == (
        "https://developers.minepi.com/my-apps/6b1380dce3a4c3a5ba5f094c"
    )
    assert onboard["development_url"] is None
    assert onboard["sandbox_url"] is None


# ---------------------------------------------------------------------------
# Pi SDK in the frontend
# ---------------------------------------------------------------------------


def _frontend_js() -> str:
    return (_PROJECT / "app" / "static" / "app.js").read_text(encoding="utf-8")


def test_sdk_init_config() -> None:
    js = _frontend_js()
    assert 'Pi.init({ version: "2.0", sandbox: true })' in js
    assert '["username", "payments"]' in js
    assert "Pi.authenticate" in js
    assert "onIncompletePaymentFound" in js


def test_sdk_fallback_when_pi_is_absent() -> None:
    js = _frontend_js()
    assert "typeof window.Pi" in js
    assert "Pi sign-in is not available here" in js
    # The access token lives only in page memory: the code never
    # calls the storage APIs (the word appears in a comment only).
    assert "localStorage." not in js
    assert "sessionStorage." not in js


def test_signin_states_are_present_in_the_frontend() -> None:
    js = _frontend_js()
    for state in (
        "signed-out",
        "signing-in",
        "signed-in",
        "signed-in-unverified",
        "failed",
        "unavailable",
    ):
        assert f'"{state}"' in js, f"missing sign-in state {state}"
    assert "Sign out of this app" in js
    assert "Try signing in again" in js
    assert "Check again" in js


# ---------------------------------------------------------------------------
# Privacy page
# ---------------------------------------------------------------------------


def test_privacy_page() -> None:
    reply = client.get("/privacy")
    assert reply.status_code == 200
    assert "Privacy policy" in reply.text
    assert "NEVER collects" in reply.text
    assert "passphrase" in reply.text
    assert "Gemini" in reply.text
    assert "Pi Platform API" in reply.text
    assert 'href="/"' in reply.text
    assert "content-security-policy" in reply.headers


def test_terms_page() -> None:
    reply = client.get("/terms")
    assert reply.status_code == 200
    assert "terms of service" in reply.text
    assert "Your responsibilities" in reply.text
    assert "passphrase" in reply.text
    assert "never asks for your passphrase" in reply.text
    assert 'href="/"' in reply.text
    assert "content-security-policy" in reply.headers
    assert reply.headers["x-content-type-options"] == "nosniff"
    assert (
        reply.headers["referrer-policy"]
        == "strict-origin-when-cross-origin"
    )
    assert "x-frame-options" not in reply.headers


# ---------------------------------------------------------------------------
# POST /pi/verify, Platform API mocked
# ---------------------------------------------------------------------------


class _FakePiReply:
    def __init__(self, status_code: int, body: dict | None = None) -> None:
        self.status_code = status_code
        self._body = body or {}

    def json(self) -> dict:
        return self._body


def _fake_pi_get_ok(url: str, headers: dict, timeout: float) -> _FakePiReply:
    assert headers["Authorization"].startswith("Bearer ")
    assert url == "https://api.minepi.com/v2/me"
    return _FakePiReply(200, {"uid": "uid-test-1", "username": "testpioneer"})


def test_pi_verify_success(monkeypatch) -> None:
    monkeypatch.setattr("app.pi.httpx.get", _fake_pi_get_ok)
    reply = client.post("/pi/verify", json={"access_token": "good-token"})
    assert reply.status_code == 200
    body = reply.json()
    assert body["username"] == "testpioneer"
    assert body["uid"] == "uid-test-1"
    assert body["verified"] is True
    assert "content-security-policy" in reply.headers
    assert "x-frame-options" not in reply.headers


def test_pi_verify_bad_token_returns_401(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.pi.httpx.get", lambda *a, **k: _FakePiReply(401)
    )
    reply = client.post("/pi/verify", json={"access_token": "bad-token"})
    assert reply.status_code == 401
    assert reply.json()["error"] == "pi_verify_failed"
    assert "bad-token" not in reply.text


def test_pi_verify_platform_unreachable_returns_502(monkeypatch) -> None:
    def _boom(*args, **kwargs):
        raise httpx.HTTPError("boom")

    monkeypatch.setattr("app.pi.httpx.get", _boom)
    reply = client.post("/pi/verify", json={"access_token": "some-token"})
    assert reply.status_code == 502
    assert reply.json()["error"] == "pi_verify_failed"


def test_pi_verify_empty_token_is_rejected() -> None:
    reply = client.post("/pi/verify", json={"access_token": ""})
    assert reply.status_code == 422


def test_pi_verify_passphrase_as_token_is_never_echoed(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.pi.httpx.get", lambda *a, **k: _FakePiReply(401)
    )
    token = "apple banana cherry dog elephant frog grape horse"
    reply = client.post("/pi/verify", json={"access_token": token})
    assert reply.status_code == 401
    assert "apple" not in reply.text
    assert "banana" not in reply.text


# ---------------------------------------------------------------------------
# Edge cases: inputs
# ---------------------------------------------------------------------------


def test_ask_very_long_question_is_rejected() -> None:
    reply = client.post(
        "/ask", json={"question": "x" * 2001, "use_judge": False}
    )
    assert reply.status_code == 422


def test_check_very_long_message_is_rejected() -> None:
    reply = client.post("/check", json={"message": "x" * 4001})
    assert reply.status_code == 422


def test_ask_non_latin_scripts_do_not_crash() -> None:
    for question, language in (
        ("Báwo ni mo ṣe le parí KYC?", "yo"),
        ("How I fit complete my KYC?", "pcm"),
        ("如何完成KYC？", "en"),
        ("كيف أكمل KYC؟", "en"),
    ):
        reply = client.post(
            "/ask", json={"question": question, "use_judge": False}
        )
        assert reply.status_code == 200, question
        body = reply.json()
        assert body["language"] == language, question
        assert body["method"] in ("extractive", "refusal"), question


def test_check_pasted_passphrase_is_flagged_never_echoed() -> None:
    message = (
        "my passphrase is apple banana cherry dog elephant frog "
        "grape horse ice juice kite lemon mango"
    )
    reply = client.post("/check", json={"message": message})
    assert reply.status_code == 200
    body = reply.json()
    assert body["verdict"] == "suspicious"
    assert any("Never paste your passphrase" in s for s in body["signals"])
    assert "apple" not in reply.text
    assert "banana" not in reply.text


# ---------------------------------------------------------------------------
# Edge cases: judge failures must be 502, never 500
# ---------------------------------------------------------------------------


def test_judge_timeout_returns_502_not_500(monkeypatch) -> None:
    async def _timeout(question, language, entries):
        raise httpx.TimeoutException("timed out")

    monkeypatch.setattr("app.engine._judge_answer", _timeout)
    reply = client.post("/ask", json={"question": "How do I complete KYC?"})
    assert reply.status_code == 502
    assert reply.json()["error"] == "judge_unavailable"


class _FakeGeminiReply:
    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {"choices": [{"message": {"content": "this is not json"}}]}


class _FakeAsyncClient:
    """An httpx.AsyncClient that always returns an invalid reply."""

    calls = 0

    def __init__(self, *args, **kwargs) -> None:
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def post(self, *args, **kwargs):
        type(self).calls += 1
        return _FakeGeminiReply()


def test_judge_invalid_reply_twice_returns_502_and_retries(monkeypatch) -> None:
    """Regression test: the retry must run inside the client session.

    A request on a closed httpx client raises RuntimeError, which
    used to escape as a 500 instead of the honest 502. The retry
    must happen (two posts) and the answer must be a 502.
    """
    monkeypatch.setattr(
        "app.engine._auth_headers",
        lambda: {"Authorization": "Bearer test"},
    )
    monkeypatch.setattr("app.engine.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = 0
    reply = client.post("/ask", json={"question": "How do I complete KYC?"})
    assert reply.status_code == 502
    assert reply.json()["error"] == "judge_unavailable"
    assert _FakeAsyncClient.calls == 2
