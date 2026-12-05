"""Tests for the knowledge base: loading and retrieval.

Retrieval is deterministic and offline, so these tests need no
model and no network.
"""

from app.knowledge import ENTRIES, load_entries, retrieve


def test_all_entries_load() -> None:
    entries = load_entries()
    assert len(entries) == 12
    slugs = {entry.slug for entry in entries}
    assert slugs == {
        "kyc",
        "mainnet-checklist",
        "migration",
        "wallet-passphrase",
        "lockups",
        "security-circle",
        "mining",
        "pi-browser",
        "open-network",
        "scams",
        "pi-app-studio",
        "pi-node",
    }


def test_every_entry_has_title_source_keywords_and_body() -> None:
    for entry in ENTRIES:
        assert entry.title, entry.slug
        assert entry.source.startswith("https://"), entry.slug
        assert entry.keywords, entry.slug
        assert len(entry.body) > 100, entry.slug


def test_every_source_is_an_official_pi_domain() -> None:
    official = ("minepi.com", "pinet.com")
    for entry in ENTRIES:
        host = entry.source.split("://", 1)[1].split("/", 1)[0]
        assert any(host == d or host.endswith("." + d) for d in official), entry.slug


def test_kyc_question_retrieves_the_kyc_entry_first() -> None:
    found = retrieve("How do I complete KYC?", ENTRIES)
    assert found, "KYC question should match an entry"
    top, score = found[0]
    assert top.slug == "kyc"
    assert score >= 2


def test_wallet_question_retrieves_the_wallet_entry() -> None:
    found = retrieve("What is a Pi wallet passphrase?", ENTRIES)
    assert found
    assert found[0][0].slug == "wallet-passphrase"


def test_migration_question_retrieves_migration_or_checklist() -> None:
    found = retrieve("How do I migrate my Pi to Mainnet?", ENTRIES)
    assert found
    assert found[0][0].slug in ("migration", "mainnet-checklist")


def test_unrelated_question_retrieves_nothing() -> None:
    assert retrieve("Who won the 2026 World Cup?", ENTRIES) == []
    assert retrieve("What is the weather in Lagos today?", ENTRIES) == []
    assert retrieve("How do I bake bread?", ENTRIES) == []


def test_empty_question_retrieves_nothing() -> None:
    assert retrieve("???", ENTRIES) == []
    assert retrieve("", ENTRIES) == []
