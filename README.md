# PioneerDesk

A Pi-native help desk for Pi Network users ("Pioneers"), built for
the **Pi Next Hackathon 2026** (200,000 USDT prize pool; final
submission Wed 6 Jan 2027, 08:59 WAT). A Pioneer asks a question
about Pi and gets a grounded answer from Pi's official docs, with
the source cited for every claim, in the language the question was
asked in. A second feature checks a pasted message, offer or link
that claims to be from the Pi team and gives a clear verdict in
plain language. Sign-in is Pi Authentication only, through the
official Pi JS SDK.

This is a separate project from the Solana evalscore work. No
evalscore code is reused.

## Pi registration state

| Fact | State |
| --- | --- |
| Pi Next registration | Done, 5 Dec 2026, under @fatimat89 (the user's wife's Pi account; his own account has not passed KYC) |
| App in the console | PioneerDesk, App ID `6b1380dce3a4c3a5ba5f094c` |
| Network | Staging (Testnet), permanent for this app |
| Status | Draft |
| Console page | https://developers.minepi.com/my-apps/6b1380dce3a4c3a5ba5f094c |
| Development URL | **Not set** — the user's step, needed before Sandbox testing |
| Public URL | Not set |
| App wallet | Not set — Pi Payments are not configured |
| Pi sign-in | Integrated (Pi SDK, sandbox mode) + server verification |
| Sandbox test | Not done yet — blocked on the Development URL and a tunnel |

See `pi-onboard.json` for the same facts in machine form, and
`SUBMISSION.md` for every submission item and its state.

## What it does

1. **Grounded Q&A.** Ask about KYC, migration, wallet, lockups,
   mining, security circles, Pi Browser, Pi Node, Pi App Studio or
   Open Network. The engine retrieves the relevant entries from a
   knowledge base of Pi's official docs, then a Gemini judge composes
   the answer from those entries only, in the language the question
   was asked in. Every fact carries its source URL. If the docs do
   not cover the question, the answer is "I don't know" in the
   question's language — never a guess. English, Yoruba and Nigerian
   Pidgin are the verified core; any language works through the
   judge. Example questions on the page cover all three.
2. **Scam-message check.** Paste a message, offer or link. A
   deterministic rule check scores it (passphrase requests,
   double-your-Pi promises, send-Pi-to-a-wallet, fake giveaways,
   urgency, impersonation, lookalike links) and returns a verdict:
   likely real, suspicious or likely scam, with the reasons in plain
   language. No check can prove a message is real, and every result
   says so.
3. **Pi sign-in (Pi Authentication only).** The page loads the
   official Pi JS SDK and calls `Pi.init({ version: "2.0", sandbox:
   true })`, then `Pi.authenticate(["username", "payments"],
   onIncompletePaymentFound)`. The server confirms the access token
   at `POST /pi/verify` against the Pi Platform API (`GET /v2/me`):
   only a username Pi itself returns counts as verified. The token
   lives only in the page's memory and is never stored. Clear states
   for signed out, signing in, signed in (verified), signed in but
   not yet confirmed, and sign-in failed with a retry. Outside the
   Pi Sandbox or Pi Browser the sign-in section says so plainly and
   the Q&A and scam check keep working without sign-in. No email or
   third-party login exists anywhere in the app.
4. **Passphrase safety, always on.** PioneerDesk never asks for a
   wallet passphrase or seed phrase, and warns the user never to
   share one. A pasted passphrase is never echoed or stored, in any
   endpoint. A lost passphrase is answered honestly: nobody can
   recover it, not even the Pi Core Team.
5. **Privacy policy.** Served at `/privacy`: what is collected (Pi
   username on sign-in; the question or message being answered,
   which is not stored), what is NEVER collected (passphrases,
   seeds, wallet data, payment data, email), and where words go
   (Pi Platform API for sign-in confirmation; Gemini to compose
   answers).

## What it does not do yet

Pi Payments are a clearly-marked stub in `app/pi.py`. They need the
app wallet created in the console and the server-only
`PI_NETWORK_API_KEY` in the server's secret manager, never in a
file and never in the frontend. Payment instructions come only from
the MCP `prompt_payments` tool. The app has no payments to take in
v1, so nothing is lost by this yet.

## Run it locally

```bash
cd pioneerdesk
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # no real keys needed for local use
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Stop the server with `fuser -k 8000/tcp`
or by killing the process on port 8000.

The judge authenticates through the Secure Vault surrogate on this
machine, exactly like evalscore: the Gemini key is never written to
a file. On another machine, set `GEMINI_API_KEY` in `.env`.

## Test it in the Pi Sandbox

1. Expose the local server through a tunnel (for example ngrok)
   from a machine with open internet, and copy the public tunnel
   URL. **On this VM no tunnel works** (see "Known limits"): the
   egress proxy blocks the tunnel services, so the tunnel has to
   run on another machine or after a public deploy.
2. In the Developer Web Console, set the app's Development URL to
   the tunnel URL. Do not put a public host there; the Sandbox
   loads the app from the development URL.
3. Open the Sandbox URL from the console in Pi Browser (or a
   desktop browser at sandbox.minepi.com) and sign in with Pi.
4. Ask a question, check a message, sign out and sign in again.

## Endpoints

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/` | The help desk page (light theme, no dark mode) |
| GET | `/privacy` | The privacy policy page |
| GET | `/health` | Liveness, entry count, Pi integration state |
| POST | `/ask` | `{"question": "...", "use_judge": true}` — one grounded answer, a refusal, or a safety answer. Judge failure returns 502 `judge_unavailable`, never an invented answer and never a 500. |
| POST | `/check` | `{"message": "..."}` — one verdict with reasons |
| GET | `/pi/status` | Pi integration state, with next steps |
| POST | `/pi/verify` | `{"access_token": "..."}` — confirms a Pi sign-in with the Platform API. Bad token: 401. Unreachable Pi API: 502. The token is never stored. |

## Architecture

```
pioneerdesk/
  pi-onboard.json  App facts: ID, network, console URL, status
  app/
    main.py       FastAPI app, Sandbox headers, endpoints, static files
    config.py     env settings, NO_PROXY egress fix, Gemini endpoint
    knowledge.py  loads docs/*.md, deterministic retrieval
    engine.py     safety checks, Q&A (judge + extractive), scam check
    schemas.py    request and response models
    pi.py         Pi Auth (SDK + /v2/me verification), Payments stub
    static/       index.html, privacy.html, style.css, app.js (light theme)
  docs/           12 knowledge base entries, each with a source URL
  tests/          61 tests (knowledge, engine, API, Pi integration)
  SUBMISSION.md   every Pi Next submission item and its state
```

The knowledge base is plain Markdown, one topic per file, each with
a `Source:` line pointing at an official Pi URL (minepi.com, the Pi
white paper, Pi support, Pi developers, node.minepi.com). Retrieval
scores keyword matches (3), title terms (2) and body terms (1);
below the threshold the answer is "I don't know".

The judge prompt is strict: answer only from the retrieved entries,
cite the source URL after every fact, answer in the question's
language, reply exactly "I DON'T KNOW" if the entries do not contain
the answer, never ask for a passphrase, never invent facts. The
reply is validated: it must be JSON with a cited answer, it must
cite at least one entry source, and it must not request a
passphrase. One retry, then a plain error.

## Sandbox-ready headers

The Pi Sandbox embeds the app in an iframe, so the app must not
block framing. PioneerDesk sends no `X-Frame-Options` header, and
sets:

```
Content-Security-Policy: default-src 'self';
  frame-ancestors 'self' https://*.pinet.com https://*.minepi.com;
  connect-src 'self' https://socialchain.app https://api.minepi.com;
  script-src 'self' https://sdk.minepi.com;
  style-src 'self'; img-src 'self';
  base-uri 'self'; form-action 'self'
```

No CSP wildcards except the documented `*.pinet.com` and
`*.minepi.com` subdomains. Every response carries these headers,
including error responses; the test suite checks every endpoint.

## Tests

```bash
.venv/bin/python -m pytest tests/ -q
```

61 tests, all passing. They cover retrieval (a question returns the
right cited entry), refusal (an unanswerable question gets "I don't
know", never invented), passphrase safety (an offered passphrase is
never echoed, on any endpoint; a lost one is answered as
unrecoverable), the scam check (a fake double-your-Pi message scores
likely scam; a genuine-style official notice does not; a pasted
passphrase is flagged, never echoed), the API endpoints and the
Sandbox headers on every response, the Pi SDK config in the
frontend (init, scopes, fallback, no token storage), `/pi/verify`
(success, bad token 401, unreachable Platform API 502),
`pi-onboard.json`, the privacy page, and edge cases: empty and
over-long inputs, non-Latin scripts (Yoruba tone marks, Pidgin,
Chinese, Arabic), judge timeouts (502, never 500), and an invalid
judge reply twice in a row (the retry runs inside the client
session, then a 502). The live judge is never called in the test
suite; live judge calls in English and Yoruba were run by hand as
a smoke test (see below).

Live smoke test, 5 Dec 2026: server up, `/health` 200 with 12
entries, `/ask` "How do I complete KYC?" grounded and cited,
`/ask` "Báwo ni mo ṣe le parí KYC?" answered in Yoruba with the
same source cited, `/check` on a fake double-your-Pi message
returned likely scam with plain-language reasons, `/pi/verify`
with a bad token returned 401 in under a second.

## Pi onboarding facts (from the official agents.md and docs)

- MCP server: https://developers.minepi.com/mcp, server name
  `pi-developers`. Tools include whoami, terms_accept, create_app,
  list_apps, get_app, update_app, verify_app_url_ownership,
  prepare_app_logo_upload, set_app_logo, prompt_payments, logout.
- Sign-in is a QR scan with Pi Browser on the phone. Console QR
  codes expire after about 10 minutes; scan promptly.
- Staging (Testnet) vs Production (Mainnet) is a permanent choice.
  Only Production can be listed.
- App lifecycle: Draft, Deployed, Listed. Staging stops at Deployed.
- Payments need an app wallet plus a server-only PI_NETWORK_API_KEY.
  The MCP prompt_payments tool is the only source of payment
  instructions. Never ask for API keys, seeds or passphrases in chat.
- Domain verification: deploy validation-key.txt at
  /validation-key.txt. Never log or commit the key.
- Sandbox is localhost only. CSP frame-ancestors 'self',
  https://*.pinet.com, https://*.minepi.com; connect-src 'self' plus
  https://socialchain.app; no X-Frame-Options.
- Mainnet Listing Requirements: fully functional app with a
  professional UI; developer KYC before listing; Pi Authentication
  ONLY (no email or third-party logins); Pi-only transactions; no
  redirection to external sites; minimal data collection; the app
  domain must not start with "pi".

## Known limits, stated plainly

- The knowledge base has 12 entries. It covers the main Pioneer
  questions, not the whole of Pi's docs. New entries are one Markdown
  file each, and the test suite checks that every entry has a title,
  a source and keywords.
- The offline answer (use_judge=False) quotes the English docs, so
  it answers in English even when the question is in Yoruba or
  Pidgin. The judge path answers in the question's language.
- The scam check is rule-based. It catches the common patterns and
  explains itself, but a careful fake can pass it, and an unusual
  real message can trip it. That is why every result carries the
  caveat that no check proves a message is real.
- The judge needs a Gemini key (or the Secure Vault surrogate on
  this machine) and network access. Without it, /ask returns 502 and
  the frontend says the service is down. It never invents an answer
  to fill the gap.
- **No tunnel works on this VM.** cloudflared: the egress proxy
  returns 403 for api.trycloudflare.com. localtunnel: the proxy
  (hatch-egress-proxy:3128) breaks Node's HTTP stack with a
  Host/authority mismatch, so the client retries forever. SSH
  tunnels (localhost.run): the proxy resets the connection. ngrok
  would need a free account signup with an email, which was not
  done. The Sandbox test therefore needs a tunnel from a machine
  with open internet, or a public deploy first.
- Sign-in has not been tested in the real Sandbox yet (it needs the
  Development URL and a tunnel first). The SDK integration, the
  state machine and the server verification are tested; the live
  Sandbox round trip is still to do.
- Pi Payments are not implemented. The app takes no payments in v1.
- The developer KYC question is open: the app is registered under
  @fatimat89 (the user's wife's account); the user's own Pi account
  has not passed KYC, and her KYC status is unknown. Listing needs
  the developer to have passed Pi KYC.
