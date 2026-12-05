"""Configuration for PioneerDesk.

All values come from the environment (``.env`` in the project root).
No secrets live here. ``GEMINI_API_KEY`` is optional and only used
for deploys outside this machine. On this machine the judge
authenticates through the Secure Vault surrogate (see ``engine.py``),
so the key is never written to disk.

Pi credentials do NOT belong here. ``PI_NETWORK_API_KEY`` is created
in the Pi Developer Web Console after registration and goes in the
server's secret manager, never in a file. See ``pi.py``.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Egress proxy fix (this VM only).
#
# This machine routes outbound traffic through an egress proxy, and its
# NO_PROXY list contains bracketed IPv6 entries such as ``[::1]``.
# httpx parses NO_PROXY as URL patterns when a client is built, and the
# bracketed entries make that parse fail with
# ``httpx.InvalidURL: Invalid port: ':1]'``.
#
# Fix: drop bracketed entries from NO_PROXY/no_proxy before any httpx
# client is constructed. ``localhost`` and ``127.0.0.1`` stay listed,
# so local traffic still bypasses the proxy. The proxy credentials
# themselves are untouched.
# ---------------------------------------------------------------------------
for _var in ("NO_PROXY", "no_proxy"):
    _value = os.environ.get(_var)
    if _value:
        _kept = [part for part in _value.split(",") if not part.strip().startswith("[")]
        os.environ[_var] = ",".join(_kept)

load_dotenv()


class Settings:
    """Runtime settings, read once at import time."""

    def __init__(self) -> None:
        self.host: str = os.environ.get("HOST", "127.0.0.1")
        self.port: int = int(os.environ.get("PORT", "8000"))
        # Optional. When set, the judge uses it as a Bearer token against
        # the Gemini API. When unset, the judge uses the Secure Vault
        # surrogate (local dev path). Never commit a real key.
        self.gemini_api_key: str | None = os.environ.get("GEMINI_API_KEY") or None
        # Pi domain ownership. The Pi Developer Web Console issues one
        # validation key per app; the app serves it verbatim at
        # /validation-key.txt so Pi can verify the domain. The key
        # lives in the server's secret manager (Vercel env var), never
        # in a file or in git. When unset, the route answers 404.
        self.pi_validation_key: str | None = (
            os.environ.get("PI_VALIDATION_KEY") or None
        )
        self.gemini_model: str = os.environ.get(
            "GEMINI_MODEL", "gemini-3.5-flash-lite"
        )
        self.gemini_endpoint: str = os.environ.get(
            "GEMINI_ENDPOINT",
            "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        )
        # Retrieval: an entry must score at least this to count as
        # relevant. Below it, PioneerDesk says "I don't know".
        self.retrieval_threshold: int = int(
            os.environ.get("RETRIEVAL_THRESHOLD", "2")
        )
        self.max_entries: int = int(os.environ.get("MAX_ENTRIES", "3"))


settings = Settings()
