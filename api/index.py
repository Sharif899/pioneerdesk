"""Vercel serverless entrypoint for PioneerDesk.

Vercel's Python runtime turns every file under api/ into a
serverless function. This one re-exports the FastAPI app from
app/main.py; vercel.json rewrites every request to it, keeping
the original path in the destination (/api/index/$1), so the app
behaves exactly as it does under uvicorn locally: same routes,
same static files, same Sandbox headers, same Pi SDK in sandbox
mode. The path cleaning lives in the app itself (see main.py),
so this file is only the entrypoint. No behaviour changes here.
"""

from __future__ import annotations

import sys
from pathlib import Path

# The project root (one level above api/) holds the app/ package
# and the docs/ knowledge base. Put it on the import path so the
# import below works wherever Vercel runs the function from.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app  # noqa: E402,F401  (re-exported for Vercel)

__all__ = ["app"]
