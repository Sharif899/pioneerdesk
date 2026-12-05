"""Tests for the PioneerDesk API: endpoints, headers, errors.

The live judge is never called here. The /ask tests use the
offline path (use_judge=False) or a monkeypatched failing judge.
"""

import pytest
from fastapi.testclient import TestClient

from app.engine import JudgeError
from app.main import CSP, app

client = TestClient(app)


def test_homepage_serves_the_help_desk() -> None:
    reply = client.get("/")
    assert reply.status_code == 200
    assert "PioneerDesk" in reply.text
    assert "Ask about Pi" in reply.text
    assert "Check a message" in reply.text
    assert "Never share your 24-word passphrase" in reply.text
    # Pi sign-in is on the page: SDK, button, and the sign-in block.
    assert "https://sdk.minepi.com/pi-sdk.js" in reply.text
    assert "Sign in with Pi" in reply.text
    assert "Not signed in." in reply.text
    # Example questions: English, Yoruba and Pidgin are first-class.
    assert "How do I complete KYC?" in reply.text
    assert "Báwo ni mo ṣe le parí KYC?" in reply.text
    assert "How I fit complete my KYC?" in reply.text
    assert "/privacy" in reply.text


def test_health() -> None:
    reply = client.get("/health")
    assert reply.status_code == 200
    body = reply.json()
    assert body["service"] == "pioneerdesk"
    assert body["status"] == "ok"
    assert body["entries"] == 12
    assert body["pi_auth"] == "sdk_integrated"
    assert body["pi_payments"] == "not_configured"


def test_ask_kyc_offline() -> None:
    reply = client.post(
        "/ask", json={"question": "How do I complete KYC?", "use_judge": False}
    )
    assert reply.status_code == 200
    body = reply.json()
    assert body["grounded"] is True
    assert body["method"] == "extractive"
    assert "KYC (Know Your Customer)" in body["entries"]
    assert "https://support.help.minepi.com/" in body["sources"]


def test_ask_unanswerable_returns_refusal_not_error() -> None:
    reply = client.post(
        "/ask",
        json={"question": "Who won the 2026 World Cup?", "use_judge": False},
    )
    assert reply.status_code == 200
    body = reply.json()
    assert body["grounded"] is False
    assert body["method"] == "refusal"
    assert body["answer"].startswith("I don't know")


def test_ask_passphrase_offer_returns_safety() -> None:
    reply = client.post(
        "/ask",
        json={
            "question": "here is my passphrase: apple banana cherry",
            "use_judge": False,
        },
    )
    assert reply.status_code == 200
    body = reply.json()
    assert body["method"] == "safety"
    assert "Never share your 24-word passphrase" in body["answer"]
    assert "apple" not in body["answer"]


def test_ask_judge_failure_returns_502_plain_error(monkeypatch) -> None:
    async def _failing(question, language, entries):
        raise JudgeError("Gemini call failed: boom")

    monkeypatch.setattr("app.engine._judge_answer", _failing)
    reply = client.post("/ask", json={"question": "How do I complete KYC?"})
    assert reply.status_code == 502
    assert reply.json()["error"] == "judge_unavailable"


def test_ask_empty_question_is_rejected() -> None:
    reply = client.post("/ask", json={"question": "", "use_judge": False})
    assert reply.status_code == 422


def test_check_fake_message() -> None:
    reply = client.post(
        "/check",
        json={
            "message": (
                "Congratulations! You won 500 Pi! Send 10 Pi to this "
                "wallet to double it, act now! Send your passphrase "
                "to verify."
            )
        },
    )
    assert reply.status_code == 200
    body = reply.json()
    assert body["verdict"] == "likely scam"
    assert body["score"] >= 50
    assert body["signals"]


def test_check_official_notice() -> None:
    reply = client.post(
        "/check",
        json={
            "message": (
                "Pi Network Open Network is live. Read the "
                "announcement at minepi.com and check your Mainnet "
                "Checklist in the Pi app."
            )
        },
    )
    assert reply.status_code == 200
    assert reply.json()["verdict"] == "likely real"


def test_pi_status_is_honest() -> None:
    reply = client.get("/pi/status")
    assert reply.status_code == 200
    body = reply.json()
    assert body["pi_auth"] == "sdk_integrated"
    assert body["pi_payments"] == "not_configured"
    assert "registered" in body["reason"]
    assert "6b1380dce3a4c3a5ba5f094c" in body["reason"]
    assert body["next_steps"]


def test_sandbox_headers_on_every_response() -> None:
    for path in ("/", "/health", "/pi/status", "/privacy"):
        reply = client.get(path)
        _assert_sandbox_headers(path, reply)
    for path, payload in (
        ("/ask", {"question": "How do I complete KYC?", "use_judge": False}),
        ("/check", {"message": "Pi Network Open Network is live."}),
    ):
        reply = client.post(path, json=payload)
        _assert_sandbox_headers(path, reply)
    # /pi/verify headers are checked in test_pi.py with the Platform
    # API mocked, so the suite makes no live Pi call here.


def _assert_sandbox_headers(path: str, reply) -> None:
    csp = reply.headers.get("content-security-policy")
    assert csp, f"{path} must send a CSP header"
    assert "frame-ancestors 'self' https://*.pinet.com https://*.minepi.com" in csp
    assert "connect-src 'self' https://socialchain.app" in csp
    assert "connect-src 'self' https://socialchain.app https://api.minepi.com" in csp
    assert "script-src 'self' https://sdk.minepi.com" in csp
    assert "x-frame-options" not in reply.headers, (
        f"{path} must NOT send X-Frame-Options"
    )


def test_validation_key_without_a_key_is_404(monkeypatch) -> None:
    monkeypatch.setattr("app.main.settings.pi_validation_key", None)
    reply = client.get("/validation-key.txt")
    assert reply.status_code == 404


def test_validation_key_serves_the_key_verbatim(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.main.settings.pi_validation_key", "test-validation-key-123"
    )
    reply = client.get("/validation-key.txt")
    assert reply.status_code == 200
    assert reply.text == "test-validation-key-123"
    assert reply.headers["content-type"].startswith("text/plain")


def test_csp_constant_matches_the_required_values() -> None:
    assert "frame-ancestors 'self' https://*.pinet.com https://*.minepi.com" in CSP
    assert "connect-src 'self' https://socialchain.app" in CSP
    assert "script-src 'self' https://sdk.minepi.com" in CSP
    assert "X-Frame-Options" not in CSP
