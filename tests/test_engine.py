"""Tests for the engine: refusal, passphrase safety, scam check,
and the Q&A paths.

The live judge is never called here: the offline path
(use_judge=False) is tested directly, and the judge path is tested
with a monkeypatched stand-in. One live end-to-end judge call is
done separately as a smoke test, not in this suite.
"""

import asyncio

import pytest

from app.engine import (
    JudgeError,
    _parse_answer,
    answer,
    check_message,
    detect_language,
)
from app.knowledge import ENTRIES


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Language detection
# ---------------------------------------------------------------------------

def test_detect_language() -> None:
    assert detect_language("How do I complete KYC?") == "en"
    assert detect_language("Bawo ni mo ṣe le pari KYC?") == "yo"
    assert detect_language("Wetin be KYC? Abeg explain") == "pcm"
    assert detect_language("How far, how I go take migrate my Pi?") == "pcm"


# ---------------------------------------------------------------------------
# Refusal: unanswerable questions get "I don't know", never invented.
# ---------------------------------------------------------------------------

def test_refusal_english() -> None:
    result = _run(answer("Who won the 2026 World Cup?", use_judge=False))
    assert result["method"] == "refusal"
    assert result["grounded"] is False
    assert result["answer"].startswith("I don't know")
    assert result["sources"] == []
    assert result["language"] == "en"


def test_refusal_pidgin_answers_in_pidgin() -> None:
    result = _run(answer("Wetin be the score for yesterday match?", use_judge=False))
    assert result["method"] == "refusal"
    assert result["language"] == "pcm"
    assert result["answer"].startswith("I no know")


def test_refusal_yoruba_answers_in_yoruba() -> None:
    result = _run(answer("Kí ni ọ̀rọ̀ ìjọba Nàìjíríà?", use_judge=False))
    assert result["method"] == "refusal"
    assert result["language"] == "yo"
    assert result["answer"].startswith("Mi ò mọ̀")


# ---------------------------------------------------------------------------
# Passphrase safety: never request, never echo, never store.
# ---------------------------------------------------------------------------

def test_passphrase_offer_gets_a_warning_and_is_never_echoed() -> None:
    secret = "apple banana cherry dragon eagle falcon guitar"
    result = _run(answer(f"here is my passphrase: {secret}", use_judge=False))
    assert result["method"] == "safety"
    assert result["grounded"] is True
    assert "Never share your 24-word passphrase" in result["answer"]
    assert secret not in result["answer"]
    assert "apple" not in result["answer"]


def test_passphrase_recovery_is_impossible() -> None:
    result = _run(answer("I lost my passphrase, can you recover it?", use_judge=False))
    assert result["method"] == "safety"
    assert "Nobody can recover" in result["answer"]
    assert "never pay anyone" in result["answer"].lower()


def test_asking_what_my_passphrase_is_gets_a_safety_answer() -> None:
    result = _run(answer("What is my passphrase?", use_judge=False))
    assert result["method"] == "safety"
    assert "I don't know your passphrase" in result["answer"]


def test_informational_passphrase_question_is_answered_from_the_docs() -> None:
    result = _run(answer("What is a Pi wallet passphrase?", use_judge=False))
    assert result["method"] == "extractive"
    assert result["grounded"] is True
    assert "wallet-passphrase" in [e.slug for e in ENTRIES if e.title in result["entries"]]
    assert "24-word" in result["answer"]


# ---------------------------------------------------------------------------
# Q&A offline path: extractive, cited, from the right entry.
# ---------------------------------------------------------------------------

def test_kyc_question_answered_from_the_kyc_entry() -> None:
    result = _run(answer("How do I complete KYC?", use_judge=False))
    assert result["method"] == "extractive"
    assert result["grounded"] is True
    assert "KYC (Know Your Customer)" in result["entries"]
    assert "https://support.help.minepi.com/" in result["sources"]
    assert "KYC" in result["answer"]


def test_yoruba_kyc_question_retrieves_and_answers() -> None:
    result = _run(answer("Bawo ni mo ṣe le pari KYC?", use_judge=False))
    assert result["grounded"] is True
    assert result["language"] == "yo"
    assert "KYC (Know Your Customer)" in result["entries"]


# ---------------------------------------------------------------------------
# Judge path: wiring and failure handling.
# ---------------------------------------------------------------------------

def test_judge_path_uses_the_judge_answer(monkeypatch) -> None:
    async def _canned(question, language, entries):
        return "KYC proves you are one real person. Source: https://support.help.minepi.com/"

    monkeypatch.setattr("app.engine._judge_answer", _canned)
    result = _run(answer("How do I complete KYC?", use_judge=True))
    assert result["method"] == "judge"
    assert result["grounded"] is True
    assert "KYC proves" in result["answer"]


def test_judge_failure_raises_instead_of_inventing(monkeypatch) -> None:
    async def _failing(question, language, entries):
        raise JudgeError("Gemini call failed: boom")

    monkeypatch.setattr("app.engine._judge_answer", _failing)
    with pytest.raises(JudgeError):
        _run(answer("How do I complete KYC?", use_judge=True))


def test_judge_saying_i_dont_know_becomes_a_refusal(monkeypatch) -> None:
    async def _unknowing(question, language, entries):
        return "I DON'T KNOW"

    monkeypatch.setattr("app.engine._judge_answer", _unknowing)
    result = _run(answer("How do I complete KYC?", use_judge=True))
    assert result["method"] == "refusal"
    assert result["grounded"] is False


# ---------------------------------------------------------------------------
# Judge reply validation (unit level, no network).
# ---------------------------------------------------------------------------

def test_parse_answer_accepts_a_cited_answer() -> None:
    entry = ENTRIES[0]
    text = (
        '{"answer": "KYC proves identity. '
        f"Source: {entry.source}\"}}"
    )
    assert _parse_answer(text, [entry]).startswith("KYC proves identity")


def test_parse_answer_accepts_i_dont_know() -> None:
    entry = ENTRIES[0]
    assert _parse_answer('{"answer": "I DON\'T KNOW"}', [entry]) == "I DON'T KNOW"


def test_parse_answer_rejects_an_uncited_answer() -> None:
    entry = ENTRIES[0]
    with pytest.raises(JudgeError):
        _parse_answer('{"answer": "KYC is easy, trust me."}', [entry])


def test_parse_answer_rejects_a_passphrase_request() -> None:
    entry = ENTRIES[0]
    text = (
        '{"answer": "Send me your passphrase and I will check it. '
        f"Source: {entry.source}\"}}"
    )
    with pytest.raises(JudgeError):
        _parse_answer(text, [entry])


def test_parse_answer_accepts_a_passphrase_warning() -> None:
    entry = ENTRIES[0]
    text = (
        '{"answer": "Never share your passphrase with anyone. '
        f"Source: {entry.source}\"}}"
    )
    assert "Never share" in _parse_answer(text, [entry])


def test_parse_answer_rejects_non_json() -> None:
    entry = ENTRIES[0]
    with pytest.raises(JudgeError):
        _parse_answer("just some words, no JSON", [entry])


# ---------------------------------------------------------------------------
# Scam check: deterministic signals.
# ---------------------------------------------------------------------------

FAKE_MESSAGE = (
    "Congratulations! You won 500 Pi! Send 10 Pi to this wallet to "
    "double it, act now! Send your passphrase to verify."
)

OFFICIAL_NOTICE = (
    "Pi Network Open Network is live. Read the announcement at "
    "minepi.com and check your Mainnet Checklist in the Pi app."
)

IMPERSONATION_MESSAGE = (
    "Hello, I am from Pi support. Message me on WhatsApp so I can "
    "fix your KYC."
)

WARNING_MESSAGE = (
    "Never share your passphrase with anyone. The Pi team will "
    "never ask for it."
)


def test_fake_double_your_pi_message_is_likely_scam() -> None:
    result = check_message(FAKE_MESSAGE)
    assert result["verdict"] == "likely scam"
    assert result["score"] >= 50
    joined = " ".join(result["signals"])
    assert "passphrase" in joined
    assert "double your Pi" in joined
    assert result["caveat"].startswith("No check can prove")


def test_genuine_style_official_notice_is_not_a_scam() -> None:
    result = check_message(OFFICIAL_NOTICE)
    assert result["verdict"] == "likely real"
    assert result["score"] == 0
    assert result["signals"] == []


def test_impersonation_message_is_suspicious() -> None:
    result = check_message(IMPERSONATION_MESSAGE)
    assert result["verdict"] == "suspicious"
    assert any("private message" in s for s in result["signals"])


def test_safety_warning_message_is_not_flagged_as_scam() -> None:
    result = check_message(WARNING_MESSAGE)
    assert result["verdict"] == "likely real"


def test_lookalike_link_is_flagged() -> None:
    result = check_message(
        "Claim your free Pi now at https://minepi-support.com/claim"
    )
    assert result["verdict"] in ("suspicious", "likely scam")
    assert any("looks like an official Pi address" in s for s in result["signals"])


def test_non_official_link_is_flagged() -> None:
    result = check_message("Get free Pi at https://free-pi-giveaway.net now")
    assert result["score"] >= 15
    assert any("not an official Pi address" in s for s in result["signals"])


def test_scam_warning_then_request_still_flagged() -> None:
    result = check_message(
        "Never share your passphrase. To verify your account, "
        "send your passphrase to us now."
    )
    assert result["verdict"] == "likely scam"


def test_scam_userinfo_link_flagged_and_numbers_ignored() -> None:
    trick = check_message("Check https://minepi.com@evil-site.example/login")
    assert trick["verdict"] in ("suspicious", "likely scam")
    assert any("@ sign" in s for s in trick["signals"])
    plain = check_message("Pi app version 1.5 is out, meeting at 3.30 pm")
    assert plain["score"] == 0
    assert plain["verdict"] == "likely real"


def test_parse_answer_rejects_wallet_and_send_pi() -> None:
    entry = ENTRIES[0]
    wallet = "G" + "A" * 55
    for bad in (
        f'{{"answer": "Send 10 Pi to {wallet}. Source: {entry.source}"}}',
        f'{{"answer": "Migrate now, see https://evil.example/x. '
        f'Source: {entry.source}"}}',
    ):
        with pytest.raises(JudgeError):
            _parse_answer(bad, [entry])
