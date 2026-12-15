"""The PioneerDesk engine.

Two jobs, both grounded in the knowledge base, never in invention:

1. ``answer`` — a Pioneer asks a question. Safety checks run first
   (passphrase offers and recovery requests get a safety answer, never
   a request for the passphrase). Then deterministic retrieval picks
   the relevant entries. If none match, the answer is "I don't know"
   in the question's language. If entries match, the Gemini judge
   composes the answer from those entries only, in the question's
   language, citing the source URL of every fact. If the judge is
   off (``use_judge=False``) or the caller wants the offline path,
   the answer is extractive: the top entry's own words plus its
   source. If the judge fails, ``JudgeError`` is raised and the
   caller must return a plain error, never an invented answer.

2. ``check_message`` — a deterministic scam check. Signals are
   weighted rules, not a model call, so the check is testable
   offline and explains itself in plain language.

Languages: the judge answers in whatever language the question was
asked in. English, Yoruba and Nigerian Pidgin are the verified
core; the deterministic "I don't know" is templated in all three.
"""

from __future__ import annotations

import json
import re
import sys

import httpx

from .config import settings
from .knowledge import ENTRIES, Entry, retrieve

GEMINI_ALLOWED_HOST = "generativelanguage.googleapis.com"
_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


class JudgeError(RuntimeError):
    """The judge could not produce a valid answer. Never mask as an answer."""


# ---------------------------------------------------------------------------
# Language detection
# ---------------------------------------------------------------------------

_YORUBA_DIACRITICS = set("ṣẹọáéíóúàèìòùṢẸỌ")
_YORUBA_WORDS = frozenset(
    "bawo kini kilode tani nibo elo daabo yoruba se o".split()
)
_PIDGIN_WORDS = frozenset(
    "wetin abeg dey wey shebi sabi wahala una gist pidgin".split()
)


def detect_language(question: str) -> str:
    """'yo' for Yoruba, 'pcm' for Nigerian Pidgin, else 'en'.

    A light heuristic: Yoruba tone-marked characters are decisive,
    then Yoruba words, then Pidgin words. Anything else is treated
    as English and handed to the judge, which answers in the
    question's own language.
    """
    lowered = question.lower()
    if any(ch in _YORUBA_DIACRITICS for ch in question):
        return "yo"
    tokens = set(re.findall(r"[a-z]+", lowered))
    if tokens & _YORUBA_WORDS:
        return "yo"
    # "how I fit ..." is Pidgin word order; plain English does not
    # say it. The single word "fit" alone is not enough: it is also
    # an English word ("I fit the criteria").
    if "how i fit" in lowered:
        return "pcm"
    if tokens & _PIDGIN_WORDS or "how far" in lowered:
        return "pcm"
    return "en"


I_DONT_KNOW = {
    "en": (
        "I don't know. PioneerDesk only answers from Pi's official "
        "docs, and I couldn't find this in them. Try asking about "
        "KYC, migration, your wallet, lockups, mining, or the Pi Browser."
    ),
    "yo": (
        "Mi ò mọ̀. PioneerDesk ń dáhùn láti inú àwọn ìwé ìjọba Pi "
        "nìkan, mi ò sì rí ìdáhùn sí ìbéèrè yìí nínú wọn. Béèrè nípa "
        "KYC, ìṣíwájú sí Mainnet, àpò ìpamọ́ rẹ, lockup, tàbí mining."
    ),
    "pcm": (
        "I no know. PioneerDesk only dey answer from Pi official "
        "docs, and I no find answer for this question inside them. "
        "Try ask about KYC, migration, your wallet, lockup, or mining."
    ),
}


# ---------------------------------------------------------------------------
# Passphrase safety: checked before anything else, every time.
# ---------------------------------------------------------------------------

_OFFER_PATTERNS = (
    "my passphrase is",
    "my seed phrase is",
    "here is my passphrase",
    "here's my passphrase",
    "my 24 words are",
    "my private key is",
)
_OFFER_RE = re.compile(r"passphrase\s*[:=]\s*\w", re.IGNORECASE)
_RECOVERY_PATTERNS = (
    "recover my passphrase",
    "forgot my passphrase",
    "forgotten my passphrase",
    "lost my passphrase",
    "reset my passphrase",
    "retrieve my passphrase",
    "get my passphrase back",
    "lost my seed",
    "forgot my seed",
    "i lost my 24",
)
_OWN_PATTERNS = (
    "what is my passphrase",
    "what's my passphrase",
    "what is my seed phrase",
    "show me my passphrase",
    "tell me my passphrase",
    "where is my passphrase",
)


def _passphrase_safety(question: str) -> str | None:
    """'offer' if the user pastes a passphrase, 'recovery' if they
    ask to get one back, 'own' if they ask what their own passphrase
    is, else None.

    An informational question such as "what is a passphrase" matches
    no pattern and goes through normal retrieval.
    """
    lowered = question.lower()
    if any(p in lowered for p in _OFFER_PATTERNS) or _OFFER_RE.search(question):
        return "offer"
    if any(p in lowered for p in _RECOVERY_PATTERNS):
        return "recovery"
    if any(p in lowered for p in _OWN_PATTERNS):
        return "own"
    return None


_WALLET_SOURCE = "https://support.help.minepi.com/"

_OFFER_ANSWER = (
    "Stop. Never share your 24-word passphrase with anyone, not even "
    "with this app and not with anyone claiming to be from the Pi "
    "team. PioneerDesk will never ask for it, and the real Pi team "
    "will never ask for it either. I have not stored what you pasted. "
    "If you pasted your passphrase anywhere public, create a new Pi "
    "Wallet and move your Pi to it as soon as you can, because anyone "
    "who saw those words can open your wallet."
)

_RECOVERY_ANSWER = (
    "Nobody can recover a lost Pi Wallet passphrase, not even the Pi "
    "Core Team. The wallet is non-custodial, so the passphrase is the "
    "only key. If the wallet is still open on one of your devices, "
    "open it now and copy the passphrase onto paper before you close "
    "it. If it is gone from every device, the Pi in that wallet cannot "
    "be recovered. Never pay anyone who promises to recover it, that "
    "is a scam."
)

_OWN_ANSWER = (
    "I don't know your passphrase, and nobody else does either, not "
    "even the Pi Core Team. Your 24-word passphrase was shown to you "
    "once, when you created your Pi Wallet in Pi Browser. The only "
    "copy is wherever you wrote it down. If the wallet is still open "
    "on one of your devices, open it now and copy the passphrase onto "
    "paper. If you lost it everywhere, it cannot be recovered. And "
    "never share it with anyone who asks."
)


# ---------------------------------------------------------------------------
# Gemini judge: composes an answer from retrieved entries only.
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = (
    "You are PioneerDesk, a help desk for Pi Network users. Answer "
    "ONLY from the entries below. Cite the source URL after every "
    "fact you state. Answer in the same language as the question. "
    "If the entries do not contain the answer, reply exactly: "
    "I DON'T KNOW. Never ask the user for a passphrase, seed phrase, "
    "or private key. Never invent facts, dates, numbers, or names. "
    'Reply with a JSON object only: {"answer": "..."}.'
)


def _auth_headers() -> dict[str, str]:
    """Bearer headers for Gemini, from env key or the Vault surrogate."""
    if settings.gemini_api_key:
        return {"Authorization": f"Bearer {settings.gemini_api_key}"}
    sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
    try:
        from dynamic_credentials import dynamic_credential_entry
    except ImportError as exc:  # pragma: no cover - deployed without the vault
        raise JudgeError(
            "No GEMINI_API_KEY set and the Secure Vault helper is not "
            "available on this machine."
        ) from exc
    entry = dynamic_credential_entry("custom.gemini", "access_token")
    surrogate = str(entry["surrogate"]).strip()
    placement = entry.get("placement")
    if placement == "bearer_header":
        return {"Authorization": f"Bearer {surrogate}"}
    raise JudgeError(f"Unsupported Gemini credential placement: {placement!r}")


def _build_user_prompt(question: str, language: str, entries: list[Entry]) -> str:
    parts = [f"QUESTION (language: {language}):\n{question}", "ENTRIES:"]
    for entry in entries:
        parts.append(f"[{entry.title}] (Source: {entry.source})\n{entry.body}")
    return "\n\n".join(parts)


_REQUEST_RE = re.compile(
    r"(send me|share .* with me|paste your|type your|enter your|give me)"
    r"\s+(your\s+)?(passphrase|seed phrase|private key)",
    re.IGNORECASE,
)


def _parse_answer(text: str, entries: list[Entry]) -> str:
    """Validate the judge reply: JSON with a cited answer."""
    match = _FENCE_RE.search(text)
    raw = match.group(1) if match else text
    try:
        data = json.loads(raw.strip())
    except json.JSONDecodeError as exc:
        raise JudgeError(f"Judge reply was not JSON: {text[:200]!r}") from exc
    if not isinstance(data, dict):
        raise JudgeError(f"Judge reply was not a JSON object: {text[:200]!r}")
    answer = data.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise JudgeError(f"Judge reply has no answer string: {data!r}")
    answer = answer.strip()
    if answer.upper().startswith("I DON'T KNOW"):
        return "I DON'T KNOW"
    # A request for the user's passphrase is a hard reject. A warning
    # such as "never share your passphrase" is not a request: the
    # pattern needs "me", "here", "below" or a bare imperative verb
    # with "your" right after it, which a warning does not have.
    if _REQUEST_RE.search(answer):
        raise JudgeError("Judge reply asked for a passphrase; discarding it")
    if not any(entry.source in answer for entry in entries):
        raise JudgeError(
            "Judge reply cited no source from the entries; discarding it"
        )
    # A cited reply can still be injected or invented. Help desk
    # answers never contain a wallet address, never tell the user to
    # send Pi, and never link anywhere except the cited entries.
    if re.search(r"\bG[A-Z0-9]{55}\b", answer):
        raise JudgeError("Judge reply contained a wallet address; discarding it")
    if re.search(r"\b(send|transfer|pay)\b[^.]{0,40}\bpi\b", answer, re.I):
        raise JudgeError("Judge reply told the user to send Pi; discarding it")
    for url in re.findall(r"https?://[^\s)\]\"']+", answer):
        if not any(url.rstrip(".,") == entry.source.rstrip(".,")
                   or url.startswith(entry.source) for entry in entries):
            raise JudgeError(
                "Judge reply linked outside the entries; discarding it"
            )
    return answer


async def _judge_answer(
    question: str, language: str, entries: list[Entry]
) -> str:
    """One Gemini call. Returns the answer text, or 'I DON'T KNOW'.

    Raises JudgeError on any failure; callers must not substitute a
    guessed answer.
    """
    user_prompt = _build_user_prompt(question, language, entries)
    payload = {
        "model": settings.gemini_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0,
        "max_tokens": 600,
    }
    headers = {"Content-Type": "application/json", **_auth_headers()}
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            reply = await client.post(
                settings.gemini_endpoint, json=payload, headers=headers
            )
            reply.raise_for_status()
            # reply.json() raises ValueError on a non-JSON body.
            text = reply.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            raise JudgeError(f"Gemini call failed: {exc}") from exc
        try:
            return _parse_answer(text, entries)
        except JudgeError:
            # One retry with a stricter instruction, then give up
            # honestly. The retry runs inside the same client session:
            # the client is closed when the block ends, and a request
            # on a closed client would raise RuntimeError instead of
            # the JudgeError the caller turns into a 502.
            retry_payload = dict(payload)
            retry_payload["messages"] = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": user_prompt
                    + "\n\nReply with the JSON object only. You MUST include "
                    "the exact source URL from the entries in your answer.",
                },
            ]
            try:
                reply = await client.post(
                    settings.gemini_endpoint,
                    json=retry_payload,
                    headers=headers,
                )
                reply.raise_for_status()
                text = reply.json()["choices"][0]["message"]["content"]
            except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                raise JudgeError(f"Gemini retry call failed: {exc}") from exc
            return _parse_answer(text, entries)


# ---------------------------------------------------------------------------
# Q&A
# ---------------------------------------------------------------------------

def _extractive_answer(entries: list[Entry]) -> str:
    """The offline answer: the top entry's own words, plus sources."""
    top = entries[0]
    answer = top.first_sentences(3)
    return f"{answer}\n\nSource: {top.source}"


def _unique_sources(entries: list[Entry]) -> list[str]:
    """Entry sources, deduplicated, in entry order."""
    seen: list[str] = []
    for entry in entries:
        if entry.source not in seen:
            seen.append(entry.source)
    return seen


async def answer(question: str, use_judge: bool = True) -> dict:
    """Answer one question. Never invents.

    Returns a dict with keys: answer, sources, grounded, method,
    language, entries. Raises JudgeError when the judge was asked
    for and failed; the caller must return a plain error.
    """
    language = detect_language(question)

    safety = _passphrase_safety(question)
    if safety == "offer":
        return {
            "answer": _OFFER_ANSWER,
            "sources": [_WALLET_SOURCE],
            "grounded": True,
            "method": "safety",
            "language": language,
            "entries": ["Pi Wallet and your passphrase"],
        }
    if safety == "recovery":
        return {
            "answer": _RECOVERY_ANSWER,
            "sources": [_WALLET_SOURCE],
            "grounded": True,
            "method": "safety",
            "language": language,
            "entries": ["Pi Wallet and your passphrase"],
        }
    if safety == "own":
        return {
            "answer": _OWN_ANSWER,
            "sources": [_WALLET_SOURCE],
            "grounded": True,
            "method": "safety",
            "language": language,
            "entries": ["Pi Wallet and your passphrase"],
        }

    found = retrieve(
        question,
        ENTRIES,
        threshold=settings.retrieval_threshold,
        max_entries=settings.max_entries,
    )
    if not found:
        return {
            "answer": I_DONT_KNOW[language],
            "sources": [],
            "grounded": False,
            "method": "refusal",
            "language": language,
            "entries": [],
        }
    entries = [entry for entry, _ in found]

    if not use_judge:
        return {
            "answer": _extractive_answer(entries),
            "sources": [entries[0].source],
            "grounded": True,
            "method": "extractive",
            "language": language,
            "entries": [entry.title for entry in entries],
        }

    judged = await _judge_answer(question, language, entries)
    if judged == "I DON'T KNOW":
        return {
            "answer": I_DONT_KNOW[language],
            "sources": [],
            "grounded": False,
            "method": "refusal",
            "language": language,
            "entries": [],
        }
    return {
        "answer": judged,
        "sources": [s for s in _unique_sources(entries) if s in judged],
        "grounded": True,
        "method": "judge",
        "language": language,
        "entries": [entry.title for entry in entries],
    }


# ---------------------------------------------------------------------------
# Scam check: deterministic weighted signals, explained in plain words.
# ---------------------------------------------------------------------------

CAVEAT = (
    "No check can prove a message is real. If you are unsure, check "
    "the official Pi app and minepi.com first, and never share your "
    "passphrase with anyone."
)

# A real host ends in a letter TLD, so "version 1.5" and "3.30 pm"
# are not links. The optional userinfo group catches the
# https://minepi.com@evil.example trick, where the real host is the
# part after the @.
_URL_RE = re.compile(
    r"(?:(?P<scheme>https?://)(?:[^/\s@]+@)?|(?:www\.))?"
    r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?:/[^\s)\"']*)?",
    re.IGNORECASE,
)


def _is_official_domain(domain: str) -> bool:
    domain = domain.lower()
    return domain in ("minepi.com", "pinet.com") or domain.endswith(
        (".minepi.com", ".pinet.com")
    )


def _is_lookalike_domain(domain: str) -> bool:
    domain = domain.lower()
    if _is_official_domain(domain):
        return False
    return (
        "minepi" in domain
        or "piwallet" in domain
        or "pi-network" in domain
        or domain.startswith("pi-")
    )


def _link_signals(text: str) -> tuple[int, list[str]]:
    """Score the URLs in a message. Official Pi domains score 0."""
    points = 0
    reasons: list[str] = []
    seen: set[str] = set()
    for match in _URL_RE.finditer(text):
        raw = match.group(0)
        authority = raw.split("://", 1)[-1].split("/", 1)[0]
        host = authority.rsplit("@", 1)[-1].lower()
        host = host[4:] if host.startswith("www.") else host
        if host in seen:
            continue
        seen.add(host)
        if "@" in authority:
            points += 25
            reasons.append(
                f"The link {raw} hides its real address after an @ sign. "
                "The part before the @ is decoration; the site you "
                f"would reach is {host}."
            )
        elif _is_official_domain(host):
            continue
        elif _is_lookalike_domain(host):
            points += 25
            reasons.append(
                f"The link {raw} looks like an official Pi address but "
                "is not. Check the spelling carefully."
            )
        else:
            points += 15
            reasons.append(
                f"The link {raw} goes to a website that is not an "
                "official Pi address. Official sites are minepi.com "
                "and pinet.com."
            )
    return points, reasons


# (test function, weight, plain-language reason)
def _signal_checks(text: str) -> list[tuple[int, str]]:
    lowered = text.lower()
    hits: list[tuple[int, str]] = []

    def has(*patterns: str) -> bool:
        return any(re.search(p, lowered) for p in patterns)

    # A warning ("never share your passphrase") is a safety notice,
    # not a request, but only within its own sentence. A scammer can
    # open with the warning and then ask in the next sentence, so the
    # signal is checked sentence by sentence.
    def _passphrase_requested() -> bool:
        for sentence in re.split(r"[.!?\n]+", lowered):
            if not re.search(
                r"passphrase|seed phrase|private key|24[- ]word", sentence
            ):
                continue
            if re.search(
                r"\b(never|don't|do not)\b[^.]{0,30}"
                r"\b(share|send|give|reveal)\b",
                sentence,
            ):
                continue
            if re.search(
                r"send|share|give|enter|provide|type|paste|verify|confirm",
                sentence,
            ):
                return True
        return False

    if _passphrase_requested():
        hits.append((
            50,
            "It asks for your wallet passphrase or seed phrase. The "
            "real Pi team never asks for this. Anyone with your "
            "passphrase can take your Pi.",
        ))
    if has(r"double (your )?pi|double it|2x your pi|multiply your pi|send .* pi .* (get|receive|earn)"):
        hits.append((
            40,
            "It promises to double your Pi. The Pi team never runs "
            "giveaways that ask you to send Pi first.",
        ))
    if has(r"send\b[^.]{0,60}\bpi\b") and has(r"wallet|address|G[A-Z0-9]{55}"):
        hits.append((
            30,
            "It asks you to send Pi to a wallet address.",
        ))
    if has(r"you (have )?won|congratulations|claim your (free )?pi|free pi|you are (a )?winner|airdrop"):
        hits.append((
            20,
            "It claims you won free Pi or a prize you did not enter. "
            "The Pi team does not hand out Pi this way.",
        ))
    if has(r"act now|limited time|expir\w*|last chance|urgent|immediately|within \d+ hours?|hurry"):
        hits.append((
            15,
            "It pressures you to act fast. Scammers use urgency so "
            "you do not stop and think.",
        ))
    if has(r"pi (core )?team|pi support|pi (official|admin|help ?desk)") and has(
        r"\bdm\b|direct message|whatsapp|telegram|message me|contact me|inbox"
    ):
        hits.append((
            25,
            "It claims to be from the Pi Core Team or Pi support in a "
            "private message. The real team announces things in the "
            "Pi app and on minepi.com, not in private messages.",
        ))
    if has(r"password|otp|verification code|one[- ]time code|id card|passport|bank details|\bpin\b") and has(
        r"send|share|provide|enter|give|confirm"
    ):
        hits.append((
            20,
            "It asks for passwords, codes or ID documents.",
        ))
    if has(r"guaranteed|risk[- ]free|no risk|earn \d+ pi (a|per) day|\d+x (profit|return|your money)"):
        hits.append((
            15,
            "It promises guaranteed or very high returns. Real "
            "opportunities never guarantee returns.",
        ))
    return hits


def check_message(message: str) -> dict:
    """Score one pasted message. Returns verdict, score, signals.

    A pasted passphrase is never echoed and never stored: the
    response carries no part of the message itself, only the verdict
    and the reasons.
    """
    score = 0
    reasons: list[str] = []
    # The user pasted what looks like their own passphrase. That is
    # not a scam message; it is a secret that must never be pasted
    # anywhere. Flag it plainly and stop there for this signal.
    if _passphrase_safety(message) == "offer":
        score += 25
        reasons.append(
            "This looks like a wallet passphrase. Never paste your "
            "passphrase anywhere, not even here. PioneerDesk has not "
            "stored it, and the real Pi team will never ask for it."
        )
    for weight, reason in _signal_checks(message):
        score += weight
        reasons.append(reason)
    link_points, link_reasons = _link_signals(message)
    score += link_points
    reasons.extend(link_reasons)

    # A message ASKING for a passphrase is decisive on its own. (The
    # offer signal above is deliberately not decisive: pasting your
    # own passphrase is dangerous, not a scam message.)
    if any(
        reason.startswith("It asks for your wallet passphrase")
        for reason in reasons
    ):
        score = max(score, 50)

    if score >= 50:
        verdict = "likely scam"
    elif score >= 20:
        verdict = "suspicious"
    else:
        verdict = "likely real"
    return {
        "verdict": verdict,
        "score": score,
        "signals": reasons,
        "caveat": CAVEAT,
    }
