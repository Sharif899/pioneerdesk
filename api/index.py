"""Vercel serverless entrypoint for PioneerDesk.

Vercel's Python runtime turns every file under api/ into a
serverless function. This one re-exports the FastAPI app from
app/main.py; vercel.json rewrites every request to it.

Vercel invokes the function with the REWRITTEN path (the rewrite
destination /api/index, or /api/index plus the original path),
not the browser's original path, so the app on its own 404s every
route. This entrypoint therefore strips a leading /api/index (or
/api) prefix from the ASGI scope path before the app sees it, so
the app behaves exactly as it does under uvicorn locally: same
routes, same static files, same Sandbox headers, same Pi SDK in
sandbox mode.

A temporary /_echo diagnostic returns the raw scope path the
function received, so the routing can be verified live; it is
removed once the deploy is confirmed working.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# The project root (one level above api/) holds the app/ package
# and the docs/ knowledge base. Put it on the import path so the
# import below works wherever Vercel runs the function from.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app as _fastapi_app  # noqa: E402  (re-exported for Vercel)


def _clean_path(path: str) -> str:
    """Strip Vercel's rewrite prefix from a scope path."""
    for prefix in ("/api/index", "/api"):
        if path == prefix:
            return "/"
        if path.startswith(prefix + "/"):
            return path[len(prefix):]
    return path


class _VercelPathFix:
    """Strip Vercel's rewrite prefix; expose a path diagnostic."""

    def __init__(self, wrapped_app):  # type: ignore[no-untyped-def]
        self.wrapped_app = wrapped_app

    async def __call__(self, scope, receive, send):  # type: ignore[no-untyped-def]
        if scope["type"] == "http":
            raw_path = scope.get("path", "/")
            raw_root = scope.get("root_path", "")
            scope["path"] = _clean_path(raw_path)
            scope["root_path"] = ""
            if scope["path"] == "/_echo":
                body = json.dumps(
                    {
                        "raw_path": raw_path,
                        "raw_root_path": raw_root,
                        "cleaned_path": scope["path"],
                        "method": scope.get("method"),
                        "query_string": scope.get("query_string", b"").decode(
                            "utf-8", "replace"
                        ),
                    }
                ).encode("utf-8")
                await send(
                    {
                        "type": "http.response.start",
                        "status": 200,
                        "headers": [(b"content-type", b"application/json")],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return
        await self.wrapped_app(scope, receive, send)


app = _VercelPathFix(_fastapi_app)

__all__ = ["app"]
