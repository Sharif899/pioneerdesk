"""Pi integration: sign-in (wired up) and payments (still a stub).

The app is registered in the Pi Developer Web Console under
@fatimat89, network Staging (Testnet), status Draft. App ID
6b1380dce3a4c3a5ba5f094c. See pi-onboard.json in the project root.

Pi Authentication works like this (per the official Pi docs):

1. The frontend loads the Pi JS SDK from
   https://sdk.minepi.com/pi-sdk.js and calls
   ``Pi.init({ version: "2.0", sandbox: true })`` (sandbox mode,
   because this app is Staging). The SDK is not injected by Pi
   Browser; the script tag must be on the page.
2. The frontend calls ``Pi.authenticate(["username", "payments"],
   onIncompletePaymentFound)``. The result carries an access token
   and a user object. The user object is for presentation ONLY: a
   malicious client can tamper with it.
3. The frontend sends the access token to POST /pi/verify here.
   This module calls the Pi Platform API ``GET /v2/me`` with the
   token as a Bearer token. The Platform API is the source of
   truth: only a username it returns counts as verified.
4. Pi Authentication ONLY: email and third-party logins are
   prohibited by the Mainnet Listing Requirements.

Pi Payments are NOT wired up yet. They need the app wallet created
in the console and the server-only PI_NETWORK_API_KEY in the
server's secret manager, never in a file and never in the frontend.
Payment instructions come only from the MCP prompt_payments tool.
Never put the key or a wallet seed on the server in a file, and
never ask the user for a wallet passphrase.

App lifecycle: Draft -> Deployed -> Listed. Staging apps stop at
Deployed; only Production apps can be Listed. Staging is permanent
for this app; listing needs a separate Production app.
"""

from __future__ import annotations

import httpx

PI_API_BASE = "https://api.minepi.com/v2"

# App facts, kept in sync with pi-onboard.json. The Development URL
# is not set in the console yet; that is the user's step, and the
# Sandbox cannot load the app until it is.
PI_APP_ID = "6b1380dce3a4c3a5ba5f094c"
PI_NETWORK = "Staging"
PI_STATUS = {
    "pi_auth": "sdk_integrated",
    "pi_payments": "not_configured",
    "reason": (
        "PioneerDesk is registered in the Pi Developer Web Console "
        "(Staging, Draft, app 6b1380dce3a4c3a5ba5f094c). Pi sign-in "
        "is integrated in the frontend (Pi SDK, sandbox mode) and "
        "the server verifies the access token at POST /pi/verify. "
        "It has not been tested in the Pi Sandbox yet: the "
        "Development URL is not set in the console."
    ),
    "next_steps": [
        "Set the Development URL in the console (the user's step), then test sign-in in the Pi Sandbox.",
        "Create the app wallet and set PI_NETWORK_API_KEY in the secret manager for Pi Payments.",
        "Create a Production app when the app is ready to list (Staging cannot be listed).",
        "Deploy at a public HTTPS URL with validation-key.txt and the 1024x1024 logo.",
    ],
}


class PiVerifyError(Exception):
    """The Platform API could not confirm the access token."""

    def __init__(self, message: str, *, status: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


def verify_pi_login(access_token: str) -> dict:
    """Verify a Pi Login access token against the Platform API.

    Calls ``GET /v2/me`` with the token as a Bearer token and
    returns ``{"uid": ..., "username": ...}``. Raises PiVerifyError
    when the token is invalid (401), the Platform API cannot be
    reached, or it answers with anything unexpected. The token
    itself is never logged or stored.
    """
    try:
        reply = httpx.get(
            f"{PI_API_BASE}/me",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
    except httpx.HTTPError as exc:
        raise PiVerifyError(
            "The Pi Platform API could not be reached. Sign-in could "
            "not be confirmed; please try again.",
            status=502,
        ) from exc
    if reply.status_code == 401:
        raise PiVerifyError(
            "This Pi sign-in could not be confirmed. Please sign in "
            "again.",
            status=401,
        )
    if reply.status_code != 200:
        raise PiVerifyError(
            "The Pi Platform API answered unexpectedly. Sign-in could "
            "not be confirmed; please try again.",
            status=502,
        )
    try:
        body = reply.json()
    except ValueError as exc:
        raise PiVerifyError(
            "The Pi Platform API answered unexpectedly. Sign-in could "
            "not be confirmed; please try again.",
            status=502,
        ) from exc
    if not isinstance(body, dict):
        raise PiVerifyError(
            "The Pi Platform API answered unexpectedly. Sign-in could "
            "not be confirmed; please try again.",
            status=502,
        )
    username = body.get("username")
    uid = body.get("uid")
    if not username or not uid:
        raise PiVerifyError(
            "The Pi Platform API did not return a username. Sign-in "
            "could not be confirmed; please try again.",
            status=502,
        )
    return {"uid": uid, "username": username}


# TODO (Pi Payments): create the app wallet, set PI_NETWORK_API_KEY
# in the server's secret manager, and take the payment instructions
# only from the MCP prompt_payments tool. Never put the key or a
# wallet seed on the server in a file, and never ask the user for a
# wallet passphrase.
def create_pi_payment(amount_pi: float, memo: str) -> dict:
    """Create a user-to-app Pi payment. Not wired up yet."""
    raise NotImplementedError(
        "Pi Payments are not wired up yet: no app wallet and no "
        "PI_NETWORK_API_KEY exist. See pi.py and the README."
    )
