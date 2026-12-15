"""The PioneerDesk knowledge base.

Entries live as plain Markdown files in ``docs/`` at the project
root, one topic per file:

    # Title
    Source: https://official-pi-url
    Keywords: word, another word

    Body paragraphs with the facts. Every fact in the body comes
    from the Source URL. No entry invents facts.

Retrieval is deterministic: the question is tokenised, entries are
scored on keyword matches plus title and body term matches, and the
top entries above the threshold are returned. Nothing here calls a
model, so retrieval is fully testable offline.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

# Words that carry no meaning for matching. Kept small on purpose;
# the keyword line on each entry does the heavy lifting.
STOPWORDS = frozenset(
    """
    a an the and or of to in on for with is are was were be been do does
    did can could will would should i me my you your he she it its we
    they them this that what how when where why which who whom whose
    please tell me about give show explain know want need help get got
    has have had am are isn t don doesn didn won won t pi
    """.split()
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_SOURCE_RE = re.compile(r"^Source:\s*(\S+)\s*$", re.MULTILINE)
_KEYWORDS_RE = re.compile(r"^Keywords:\s*(.+?)\s*$", re.MULTILINE)
_TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)


@dataclass
class Entry:
    """One knowledge base entry."""

    slug: str
    title: str
    source: str
    keywords: list[str] = field(default_factory=list)
    body: str = ""

    def first_sentences(self, count: int = 3) -> str:
        """The first ``count`` sentences of the body, for extractive answers."""
        sentences = re.split(r"(?<=[.!?])\s+", self.body.strip())
        return " ".join(s for s in sentences if s)[:2000] if sentences else ""


def _parse_entry(path: Path) -> Entry:
    text = path.read_text(encoding="utf-8")
    title_match = _TITLE_RE.search(text)
    source_match = _SOURCE_RE.search(text)
    keywords_match = _KEYWORDS_RE.search(text)
    if not title_match or not source_match:
        raise ValueError(
            f"{path}: every entry needs a '# Title' line and a "
            f"'Source: <url>' line"
        )
    # The body is everything after the Keywords line.
    body = text
    if keywords_match:
        body = text[keywords_match.end():].strip()
    keywords = []
    if keywords_match:
        keywords = [
            kw.strip().lower()
            for kw in keywords_match.group(1).split(",")
            if kw.strip()
        ]
    return Entry(
        slug=path.stem,
        title=title_match.group(1).strip(),
        source=source_match.group(1).strip(),
        keywords=keywords,
        body=body,
    )


def load_entries(docs_dir: Path | str | None = None) -> list[Entry]:
    """Load every ``*.md`` file in ``docs/``, sorted by filename."""
    if docs_dir is None:
        docs_dir = Path(__file__).resolve().parent.parent / "docs"
    docs_dir = Path(docs_dir)
    if not docs_dir.is_dir():
        raise FileNotFoundError(f"knowledge base directory not found: {docs_dir}")
    entries = [_parse_entry(p) for p in sorted(docs_dir.glob("*.md"))]
    if not entries:
        raise FileNotFoundError(f"no knowledge base entries in {docs_dir}")
    return entries


def tokenise(text: str) -> list[str]:
    """Lowercase word tokens, minus stopwords."""
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


def score_entry(entry: Entry, question_tokens: list[str]) -> int:
    """Deterministic relevance score for one entry.

    A keyword match is worth 3, a title term match 2, a body term
    match 1. A keyword that appears in the question counts once,
    however many times it appears.
    """
    tokens = set(question_tokens)
    score = 0
    for keyword in entry.keywords:
        # Multi-word keywords match when every word is present.
        parts = [part for part in keyword.split() if part not in STOPWORDS]
        if parts and all(part in tokens for part in parts):
            score += 3
    title_tokens = set(tokenise(entry.title))
    score += 2 * len(tokens & title_tokens)
    body_tokens = set(tokenise(entry.body))
    score += len(tokens & body_tokens)
    return score


def retrieve(
    question: str,
    entries: list[Entry],
    threshold: int = 2,
    max_entries: int = 3,
) -> list[tuple[Entry, int]]:
    """Top matching entries for a question, best first.

    Returns ``(entry, score)`` pairs with score >= ``threshold``,
    at most ``max_entries`` of them. An empty list means the question
    is not covered by the knowledge base.
    """
    tokens = tokenise(question)
    if not tokens:
        return []
    scored = [(entry, score_entry(entry, tokens)) for entry in entries]
    scored = [(e, s) for e, s in scored if s >= threshold]
    scored.sort(key=lambda pair: (-pair[1], pair[0].slug))
    return scored[:max_entries]


# Loaded once at import time; the docs are part of the app.
ENTRIES: list[Entry] = load_entries()
