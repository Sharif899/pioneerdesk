"""PioneerDesk: a Pi-native help desk for Pioneers.

Grounded Q&A about Pi (KYC, migration, wallet, lockups, mining),
answered only from the official docs in ``docs/``, with a source
cited for every claim, plus a scam-message check.

Pi Authentication is wired up: the app is registered in the Pi
Developer Web Console (Staging, Draft, app
6b1380dce3a4c3a5ba5f094c) under @fatimat89, the frontend loads the
Pi JS SDK and calls Pi.authenticate, and the server verifies the
access token at POST /pi/verify. Pi Payments are still a stub
(see ``pi.py``): no app wallet and no PI_NETWORK_API_KEY yet.

Run:  uvicorn app.main:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .engine import JudgeError, answer, check_message
from .knowledge import ENTRIES
from .pi import PI_STATUS, PiVerifyError, verify_pi_login
from .schemas import (
    AskRequest,
    AskResponse,
    CheckRequest,
    CheckResponse,
    PiStatusResponse,
    PiVerifyRequest,
    PiVerifyResponse,
)

logger = logging.getLogger("pioneerdesk")

app = FastAPI(
    title="PioneerDesk",
    description=(
        "A Pi-native help desk for Pioneers. Grounded answers about "
        "Pi, cited from the official docs, and a check for scam "
        "messages. Never asks for a passphrase."
    ),
    version="0.1.0",
    # FastAPI 0.165's native telemetry is on by default and crashes
    # every request in this environment (its get_logger call does not
    # match the installed OpenTelemetry API). The service has no use
    # for it, so it is off.
    telemetry={"tracing": False, "metrics": False, "logs": False},
)


# ---------------------------------------------------------------------------
# Sandbox-ready headers (Pi Sandbox embeds the app in an iframe).
#
# Do NOT send X-Frame-Options: it would block the Pi Sandbox iframe.
# frame-ancestors allows only this app, PiNet and minepi.com.
# connect-src allows this app plus socialchain.app (Pi SDK calls)
# and api.minepi.com (the Pi Platform API, used only server-side).
# script-src allows the official Pi JS SDK at sdk.minepi.com.
# No wildcards anywhere except the documented *.pinet.com / *.minepi.com
# subdomains.
# ---------------------------------------------------------------------------
CSP = (
    "default-src 'self'; "
    "frame-ancestors 'self' https://*.pinet.com https://*.minepi.com; "
    "connect-src 'self' https://socialchain.app https://api.minepi.com; "
    "script-src 'self' https://sdk.minepi.com; "
    "style-src 'self'; img-src 'self'; "
    "base-uri 'self'; form-action 'self'"
)


def _clean_path(path: str) -> str:
    """Strip Vercel's rewrite prefix from a scope path.

    Vercel invokes the function with the rewritten path (the rewrite
    destination /api/index, or that plus the original path), not the
    browser's original path. Without this the router 404s every
    route, so the prefix is stripped here, inside the app itself,
    where it runs no matter how the function entrypoint is invoked.
    """
    for prefix in ("/api/index.py", "/api/index", "/api"):
        if path == prefix:
            return "/"
        if path.startswith(prefix + "/"):
            return path[len(prefix):]
    return path


class _SandboxMiddleware:
    """Clean Vercel's rewritten path, then apply Sandbox headers.

    A temporary diagnostic returns the raw scope the function
    received, so the routing can be verified live; it is removed
    once the deploy is confirmed working. It fires on the /_echo
    path or on any request whose query string contains echo=1.
    """

    def __init__(self, wrapped_app):  # type: ignore[no-untyped-def]
        self.wrapped_app = wrapped_app

    async def __call__(self, scope, receive, send):  # type: ignore[no-untyped-def]
        if scope["type"] == "http":
            raw_path = scope.get("path", "/")
            raw_root = scope.get("root_path", "")
            query = scope.get("query_string", b"").decode("utf-8", "replace")
            scope["path"] = _clean_path(raw_path)
            scope["root_path"] = ""
            if scope["path"] == "/_echo" or "echo=1" in query:
                headers = {
                    name.decode("latin-1"): value.decode("latin-1")
                    for name, value in scope.get("headers", [])
                }
                body = json.dumps(
                    {
                        "raw_path": raw_path,
                        "raw_root_path": raw_root,
                        "cleaned_path": scope["path"],
                        "method": scope.get("method"),
                        "query_string": query,
                        "headers": headers,
                    }
                ).encode("utf-8")
                await send(
                    {
                        "type": "http.response.start",
                        "status": 200,
                        "headers": [
                            (b"content-type", b"application/json"),
                            (b"content-security-policy", CSP.encode("latin-1")),
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return

        async def send_with_csp(message):  # type: ignore[no-untyped-def]
            if message["type"] == "http.response.start":
                kept = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if name.lower() != b"x-frame-options"
                ]
                kept.append(
                    (b"content-security-policy", CSP.encode("latin-1"))
                )
                message["headers"] = kept
            await send(message)

        await self.wrapped_app(scope, receive, send_with_csp)


app.add_middleware(_SandboxMiddleware)


_STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    """The help desk page."""
    return HTMLResponse((_STATIC_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/privacy", response_class=HTMLResponse)
async def privacy() -> HTMLResponse:
    """The privacy policy page."""
    return HTMLResponse((_STATIC_DIR / "privacy.html").read_text(encoding="utf-8"))


@app.get("/health")
async def health() -> dict:
    """Liveness only."""
    return {
        "service": "pioneerdesk",
        "status": "ok",
        "entries": len(ENTRIES),
        "pi_auth": PI_STATUS["pi_auth"],
        "pi_payments": PI_STATUS["pi_payments"],
    }


@app.post("/ask", response_model=AskResponse)
async def ask(payload: AskRequest) -> AskResponse | JSONResponse:
    """Answer one question, grounded in the knowledge base only.

    Any failure in the answer path returns a plain 502, never an
    invented answer and never a 500 with internals.
    """
    try:
        result = await answer(payload.question, use_judge=payload.use_judge)
    except JudgeError as exc:
        logger.exception("Judge failed; returning a plain error")
        return JSONResponse(
            status_code=502,
            content={"error": "judge_unavailable", "detail": str(exc)},
        )
    except Exception:  # pragma: no cover - last-resort guard
        logger.exception("Unexpected failure in /ask; returning a plain error")
        return JSONResponse(
            status_code=502,
            content={
                "error": "judge_unavailable",
                "detail": "The answer service failed. Please try again.",
            },
        )
    return AskResponse(**result)


@app.post("/check", response_model=CheckResponse)
async def check(payload: CheckRequest) -> CheckResponse:
    """Check one pasted message, offer or link."""
    return CheckResponse(**check_message(payload.message))


@app.get("/pi/status", response_model=PiStatusResponse)
async def pi_status() -> PiStatusResponse:
    """Honest Pi integration state."""
    return PiStatusResponse(**PI_STATUS)


@app.post("/pi/verify", response_model=PiVerifyResponse)
async def pi_verify(payload: PiVerifyRequest) -> PiVerifyResponse | JSONResponse:
    """Confirm a Pi sign-in with the Pi Platform API.

    The frontend sends the access token from Pi.authenticate. The
    token is checked against GET /v2/me and never stored. A bad
    token gets 401; an unreachable Platform API gets 502. The
    username returned is the one Pi itself confirmed, never a
    client-supplied name. The blocking Platform API call runs in a
    thread so a slow Pi service never stalls the other endpoints.
    """
    try:
        verified = await asyncio.to_thread(
            verify_pi_login, payload.access_token
        )
    except PiVerifyError as exc:
        logger.warning("Pi token verification failed: %s", exc.message)
        return JSONResponse(
            status_code=exc.status,
            content={"error": "pi_verify_failed", "detail": exc.message},
        )
    return PiVerifyResponse(**verified)


if __name__ == "__main__":  # pragma: no cover - manual run helper
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port)
