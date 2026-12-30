# PioneerDesk

![PioneerDesk cover](assets/cover.svg)

[![CI](https://github.com/Sharif899/pioneerdesk/actions/workflows/ci.yml/badge.svg)](https://github.com/Sharif899/pioneerdesk/actions/workflows/ci.yml)
[![Licence MIT](https://img.shields.io/badge/licence-MIT-green.svg)](LICENSE)

**Ask about Pi in your own language and get an answer grounded in Pi official docs, with the source cited for every claim.**

PioneerDesk is a Pi native help desk for Pi Network users, called Pioneers. A Pioneer asks a question about Pi and gets a grounded answer from Pi official docs, in the language the question was asked in. A second feature checks a pasted message, offer or link that claims to be from the Pi team and gives a clear verdict in plain language. Sign in is Pi Authentication only, through the official Pi JS SDK. Built for the Pi Next Hackathon 2026 by Sherif Olabode.

## Try It In One Minute

1. Open the live app: https://pioneerdesk-phi.vercel.app
2. Ask a question, for example how to complete KYC. Asking works without signing in.
3. Read the answer and check the source link after every fact.
4. Paste a suspicious message into the check a message section and read the verdict with its reasons.
5. Sign in with Pi to show your verified Pi username. PioneerDesk never asks for your 24 word passphrase. Anyone who asks is trying to steal your Pi.

Demo video: https://www.youtube.com/watch?v=aJwrAKW9jYw

## Proof

| Proof | Verified value |
|---|---|
| Live app | https://pioneerdesk-phi.vercel.app, answering with sign in, ask and check sections |
| Demo | https://www.youtube.com/watch?v=aJwrAKW9jYw |
| Automated tests | 67 passed, rerun locally with `.venv/bin/python -m pytest tests/ -q` |
| Test split | 14 API tests, 28 engine tests, 8 knowledge tests and 17 Pi integration tests |
| Knowledge base | 12 entries in `docs/`, each one Markdown file with a title, an official source URL and keywords |
| Grounding rule | Retrieval first, then the judge composes from retrieved entries only. No entry means an honest refusal, never a guess |
| Scam check | Deterministic weighted rules, testable offline, with plain language reasons and a caveat on every result |
| Sign in | Pi Authentication only. The server confirms the token with the Pi Platform API before calling a username verified |
| Continuous integration | GitHub Actions workflow `.github/workflows/ci.yml` runs the suite on Python 3.12 |

## Contents

- [Problem](#problem)
- [Solution](#solution)
- [Features](#features)
- [How It Works](#how-it-works)
- [Architecture](#architecture)
- [Data Flow](#data-flow)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Setup](#setup)
- [Environment Variables](#environment-variables)
- [API Examples](#api-examples)
- [Security](#security)
- [Testing](#testing)
- [Judge Route](#judge-route)
- [Roadmap](#roadmap)
- [Limits](#limits)
- [Contributing](#contributing)
- [Licence](#licence)

## Problem

Pioneers have the same questions again and again. How do I complete KYC. Why has my Pi not migrated. What is a lockup. How does the security circle work. The answers exist in Pi official docs, but they are scattered, written in English, and hard to search from a phone inside Pi Browser.

At the same time, scammers fill the gap. Fake Pi team messages promise double Pi, free Pi and urgent verification, and they ask for the one thing that must never be shared: the 24 word wallet passphrase. A Pioneer who cannot tell a real notice from a fake one can lose everything in one paste.

A general chatbot makes both problems worse when it invents a confident answer. Help for Pioneers has to be grounded in official sources, honest about what it does not know, and safe around passphrases by design.

## Solution

PioneerDesk answers from a small, checked knowledge base built from Pi official docs, and it refuses rather than invents.

1. The question is checked for passphrase danger first. A pasted passphrase, a recovery request or a request for the user own passphrase gets a safety answer, and the pasted words are never echoed or stored.
2. Deterministic retrieval scores the 12 knowledge entries against the question. Keyword matches score 3, title terms score 2 and body terms score 1. Entries below the threshold do not count.
3. If nothing matches, the answer is I do not know, in the language of the question, with pointers to topics the desk can answer.
4. If entries match, a Gemini judge composes the answer from those entries only, in the question language, citing the source URL after every fact. The reply is validated before it is shown. It must be JSON, it must cite at least one entry source, and it must not request a passphrase. One retry, then a plain error.
5. Without the judge, the offline path quotes the top entry own words plus its source. It never fills a gap with invention.
6. The scam check scores a pasted message with weighted rules and explains every signal that fired, in plain language, with the caveat that no check can prove a message is real.

English, Yoruba and Nigerian Pidgin are the verified core languages, with example questions on the page covering all three. The judge answers in whatever language the question was asked in.

## Features

### Grounded Questions And Answers

- Topics covered by the 12 entries: KYC, lockups, the Mainnet checklist, migration, mining, Open Network, Pi App Studio, Pi Browser, Pi Node, scams, the security circle, and the wallet passphrase.
- Every entry is one Markdown file in `docs/` with a title line, a `Source:` line pointing at an official Pi URL, a `Keywords:` line and the body. The test suite checks that every entry has a title, a source and keywords.
- Retrieval is deterministic and offline. The question is tokenised, stopwords are removed, multi word keywords match when every word is present, and the top entries above the threshold are returned, 3 by default.
- Language detection is a light heuristic. Yoruba tone marked characters are decisive, then Yoruba words, then Pidgin words and word order such as how I fit. Anything else is treated as English and handed to the judge, which answers in the question own language.
- The refusal is templated in English, Yoruba and Nigerian Pidgin, so an unanswered question still gets a clear answer in the user language.
- Judge failure returns 502 with a `judge_unavailable` error. It never returns an invented answer and never returns a bare 500 for a judge problem.
- Question length is capped at 2000 characters by the request model.

### Scam Message Check

- Paste a message, offer or link of up to 4000 characters. The check is deterministic rules, not a model call, so it is testable offline and explains itself.
- Signals and weights include a passphrase request at 50, a double your Pi promise at 40, a request to send Pi to a wallet at 30, impersonation in a private message at 25, lookalike or hidden links at 25, free Pi claims at 20, requests for passwords, codes or ID documents at 20, urgency at 15, guaranteed returns at 15, and links to non official sites at 15.
- A message asking for a passphrase is decisive on its own and scores at least 50. A pasted passphrase of your own is flagged as dangerous at 25, because pasting it anywhere is the danger, and it is never echoed back.
- Link checks understand the trick where a real looking address hides before an at sign. The part before the at sign is decoration, and the verdict names the site you would really reach. Official domains are minepi.com and pinet.com and their subdomains.
- A safety warning such as never share your passphrase is not scored as a request, but only inside its own sentence. A scammer who opens with the warning and asks in the next sentence is still caught.
- Verdicts are likely real below 20, suspicious from 20, and likely scam from 50. Every result carries the caveat that no check can prove a message is real, and points back to the official Pi app and minepi.com.

### Pi Sign In

- The page loads the official Pi JS SDK, initialises version 2.0 in Sandbox aware mode, and calls `Pi.authenticate` with the username and payments scopes and an incomplete payment handler.
- The server confirms the access token at `POST /pi/verify` against the Pi Platform API `GET /v2/me`. Only a username Pi itself returns counts as verified.
- The token lives only in page memory and is never stored, on the page or on the server.
- Clear states for signed out, signing in, signed in and verified, signed in but not yet confirmed, and sign in failed with a retry.
- Outside Pi Sandbox or Pi Browser, the sign in section says so plainly and the questions and scam check keep working without sign in.
- No email or third party login exists anywhere in the app. Pi Authentication only, as Mainnet listing requires.
- `GET /pi/status` reports the honest Pi integration state with next steps.

### Passphrase Safety And Privacy

- PioneerDesk never asks for a wallet passphrase or seed phrase, and warns the user never to share one.
- A pasted passphrase is never echoed or stored, in any endpoint. The scam check response carries no part of the pasted message, only the verdict and the reasons.
- A lost passphrase is answered honestly. Nobody can recover it, not even the Pi Core Team, and anyone promising recovery for a fee is running a scam.
- The privacy policy at `/privacy` states what is collected, a Pi username on sign in and the question or message being answered, which is not stored, what is never collected, passphrases, seeds, wallet data, payment data and email, and where words go, the Pi Platform API for sign in confirmation and Gemini to compose answers.
- A terms page is served at `/terms`, and the domain ownership key is served at `/validation-key.txt` when configured, or 404 when it is not.

### Pi Registration State

| Fact | State |
|---|---|
| Pi Next submission | Submitted 5 Dec 2026 and in Mainnet listing review, under @fatimat89 |
| Production app | PioneerDesk, App ID `6b13c0e6213f550a70651890` |
| Public URL | https://pioneerdesk-phi.vercel.app |
| Demo | https://www.youtube.com/watch?v=aJwrAKW9jYw |
| Pi sign in | Integrated through the official Pi JS SDK with server verification |

See `SUBMISSION.md` for the submission record.

## How It Works

1. A Pioneer opens the page inside Pi Browser or any browser and asks a question in any language.
2. The engine detects the language, runs the passphrase safety check, and retrieves the matching knowledge entries with the deterministic scorer.
3. With no match, the Pioneer gets the refusal in their language. With a match and the judge on, Gemini composes a cited answer from the entries only and the server validates the citations before returning it.
4. With the judge off, the Pioneer gets the top entry own first sentences plus its source link.
5. For the scam check, the Pioneer pastes the message. Weighted rules and link checks score it, and the verdict returns with every reason in plain language.
6. For sign in, the Pi SDK returns an access token, the server confirms it with the Pi Platform API, and only then does the page show the verified username.

## Architecture

```mermaid
flowchart LR
  Pioneer[Pioneer in Pi Browser] --> Page[Help desk page in app/static]
  Page -->|POST /ask| API[FastAPI app in app/main.py]
  Page -->|POST /check| API
  Page -->|Pi authenticate| SDK[Official Pi JS SDK]
  SDK -->|Access token| Page
  Page -->|POST /pi/verify| API
  API --> Engine[Engine in app/engine.py]
  Engine --> Safety[Passphrase safety check]
  Engine --> Retrieval[Deterministic retrieval in app/knowledge.py]
  Retrieval --> Docs[12 entries in docs]
  Engine -->|Compose from entries only| Judge[Gemini judge]
  API --> PiAuth[Pi verification in app/pi.py]
  PiAuth -->|GET /v2/me| Platform[Pi Platform API]
```

Retrieval and the scam check never call a model. The only model call is the judge composing an answer from entries retrieval already chose, and its output is validated before a Pioneer sees it.

## Data Flow

```mermaid
sequenceDiagram
  participant Pioneer
  participant Page as Help desk page
  participant Server as PioneerDesk server
  participant Docs as Knowledge base
  participant Judge as Gemini judge
  participant Pi as Pi Platform API
  Pioneer->>Page: Ask a question in any language
  Page->>Server: POST /ask with the question
  Server->>Server: Detect language and run passphrase safety
  Server->>Docs: Score entries against the question
  Docs-->>Server: Top entries above the threshold, or none
  alt No entry matches
    Server-->>Page: I do not know, in the question language
  else Entries match
    Server->>Judge: Entries only, cite every fact, same language
    Judge-->>Server: JSON answer with source citations
    Server->>Server: Validate JSON, citations and no passphrase request
    Server-->>Page: Grounded answer with sources
  end
  Pioneer->>Page: Paste a suspicious message
  Page->>Server: POST /check with the message
  Server->>Server: Score weighted signals and links
  Server-->>Page: Verdict, score, reasons and caveat
  Pioneer->>Page: Sign in with Pi
  Page->>Server: POST /pi/verify with the access token
  Server->>Pi: GET /v2/me with the token
  Pi-->>Server: Verified uid and username
  Server-->>Page: Verified username, token never stored
```

## Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Web framework | FastAPI | Typed request and response models, clear error shapes, and a test client that exercises the real app |
| Server | Uvicorn | The standard ASGI server for FastAPI, locally and on Vercel |
| HTTP client | httpx | Calls to the Gemini endpoint and the Pi Platform API with explicit timeouts |
| Configuration | python dotenv plus environment variables | Local settings in `.env`, secrets in the server secret manager, never in git |
| Knowledge base | Plain Markdown in `docs/` | One topic per file, reviewable by a human, each entry carrying its official source |
| Retrieval | Deterministic keyword, title and body scoring | Fully testable offline, no model in the matching step, honest threshold for refusal |
| Answer composition | Gemini judge with a strict prompt and output validation | Fluent answers in the question language, grounded in retrieved entries only |
| Scam check | Weighted deterministic rules | Explainable verdicts a Pioneer can act on, testable without a model |
| Sign in | Official Pi JS SDK plus Pi Platform API verification | Pi Authentication only, as Mainnet listing requires |
| Frontend | Plain HTML, CSS and JavaScript in `app/static/` | No build step, light theme with no dark mode |
| Tests | pytest | 67 tests across knowledge, engine, API and Pi integration |
| Hosting | Vercel | The live app runs at https://pioneerdesk-phi.vercel.app |
| Continuous integration | GitHub Actions on Python 3.12 | Installs runtime and dev requirements and runs `python -m pytest tests -q` |

## Project Structure

```text
pioneerdesk/
  README.md            This file
  SUBMISSION.md        Pi Next submission record and item states
  LICENSE              MIT licence
  logo-1024.png        App logo
  pi-onboard.json      Pi app facts recorded at registration
  requirements.txt     Runtime dependencies
  requirements-dev.txt Test dependencies
  vercel.json          Vercel deployment configuration
  .env.example         Local configuration names, no real keys
  app/
    main.py            FastAPI app, Sandbox headers, endpoints, static files
    config.py          Environment settings and the Gemini endpoint
    knowledge.py       Loads docs entries, deterministic retrieval
    engine.py          Safety checks, grounded answers, scam check
    schemas.py         Request and response models
    pi.py              Pi Auth verification and the payments stub
    static/
      index.html       Help desk page, light theme
      privacy.html     Privacy policy page
      terms.html       Terms page
      style.css        Light theme styles
      app.js           Pi SDK sign in, ask and check behaviour
      logo.png         Logo used by the web page
  docs/                12 knowledge base entries, each with a source URL
  tests/
    test_knowledge.py  8 retrieval and entry tests
    test_engine.py     28 safety, answer and scam check tests
    test_api.py        14 endpoint and header tests
    test_pi.py         17 Pi integration tests
  assets/
    cover.svg          Cover image at the top of this README
  .github/workflows/ci.yml  Test workflow
```

## Setup

```bash
git clone https://github.com/Sharif899/pioneerdesk.git
cd pioneerdesk
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. No real keys are needed for local use of the page, the offline extractive answers and the scam check. The judge path needs a Gemini key. Set `GEMINI_API_KEY` in `.env` on your own machine and never commit it. Without a working judge, `POST /ask` with the judge on returns 502 and the page says the service is down. It never invents an answer to fill the gap. Use the offline path with `use_judge` set to false to see the extractive answer.

To test sign in in the Pi Sandbox, expose the local server through a tunnel from a machine with open internet, set the app Development URL in the Developer Web Console to the tunnel URL, then open the Sandbox URL in Pi Browser and sign in with Pi. Do not put a public host in the Development URL. The Sandbox loads the app from the development URL.

## Environment Variables

Names only. Copy `.env.example` to `.env` for local use and never commit a real key.

| Variable | Purpose |
|---|---|
| `HOST` | Bind host. Default `127.0.0.1` |
| `PORT` | Bind port. Default `8000` |
| `GEMINI_MODEL` | Judge model name. The example file carries the current default |
| `GEMINI_API_KEY` | Optional Gemini key for deploys outside the development machine. Server only, never committed |
| `GEMINI_ENDPOINT` | Gemini chat completions endpoint override |
| `RETRIEVAL_THRESHOLD` | Minimum retrieval score for an entry to count. Default 2 |
| `MAX_ENTRIES` | Maximum entries handed to the judge. Default 3 |
| `PI_VALIDATION_KEY` | Pi domain ownership key served at `/validation-key.txt`. Lives in the server secret manager |
| `PI_NETWORK_API_KEY` | Pi Platform API key for payments. Created in the Developer Web Console and kept in the server secret manager, never in a file and never in the frontend |

## API Examples

Ask a grounded question:

```bash
curl -X POST https://pioneerdesk-phi.vercel.app/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"How do I complete KYC?","use_judge":true}'
```

Response shape:

```json
{
  "answer": "Grounded answer text with the source URL after every fact.",
  "sources": ["https://support.help.minepi.com/"],
  "grounded": true,
  "method": "judge",
  "language": "en",
  "entries": ["KYC (Know Your Customer)"]
}
```

The `method` field is one of judge, extractive, refusal or safety. The `grounded` field is false only when the answer is the refusal. Judge failure returns 502 with a `judge_unavailable` error, never an invented answer.

Check a suspicious message:

```bash
curl -X POST https://pioneerdesk-phi.vercel.app/check \
  -H "Content-Type: application/json" \
  -d '{"message":"Send your passphrase now and we will double your Pi"}'
```

Response shape:

```json
{
  "verdict": "likely scam",
  "score": 90,
  "signals": [
    "It asks for your wallet passphrase or seed phrase. The real Pi team never asks for this. Anyone with your passphrase can take your Pi.",
    "It promises to double your Pi. The Pi team never runs giveaways that ask you to send Pi first."
  ],
  "caveat": "No check can prove a message is real. If you are unsure, check the official Pi app and minepi.com first, and never share your passphrase with anyone."
}
```

All routes:

| Method | Path | What it does |
|---|---|---|
| GET | `/` | The help desk page, light theme |
| GET | `/privacy` | The privacy policy page |
| GET | `/terms` | The terms page |
| GET | `/validation-key.txt` | Pi domain ownership key, or 404 when not set |
| GET | `/health` | Liveness, knowledge entry count and Pi integration state |
| POST | `/ask` | One grounded answer, a refusal, or a safety answer |
| POST | `/check` | One scam verdict with reasons |
| GET | `/pi/status` | Pi integration state with next steps |
| POST | `/pi/verify` | Confirm a Pi sign in with the Platform API. Bad token returns 401, unreachable Pi API returns 502, and the token is never stored |

## Security

- **Passphrase safety first.** Safety checks run before retrieval on every question and every checked message. A pasted passphrase is never echoed and never stored, in any endpoint.
- **Grounded or silent.** The judge prompt allows only the retrieved entries, requires a source citation after every fact, requires the question language, requires an exact refusal when the entries do not contain the answer, and forbids passphrase requests and invented facts. The reply is validated for JSON shape, at least one entry source citation, and no passphrase request.
- **Judge host allowlist.** Judge calls go to the Gemini host only, so a misconfigured endpoint cannot send questions somewhere else.
- **Verified sign in.** Only a username the Pi Platform API returns for the access token counts as verified. The token is held in page memory only and never stored.
- **No other login.** No email or third party login exists anywhere in the app.
- **Sandbox ready headers.** The Pi Sandbox embeds the app in a frame, so the app sends no `X-Frame-Options` header and sets a Content Security Policy with frame ancestors limited to Pi domains, connect sources limited to the app itself and Pi hosts, scripts limited to the app itself and the Pi SDK host, and no wildcards beyond the documented Pi subdomains. Every response carries these headers, including errors, and the test suite checks every endpoint.
- **Input caps.** Questions are capped at 2000 characters, checked messages at 4000, and access tokens at 2000 by the request models.
- **Secrets stay server side.** The Gemini key, the Pi validation key and the Pi network API key live in environment variables or the server secret manager. None belongs in git or in the frontend.
- **Honest errors.** A judge failure is a plain 502. An unreachable Pi API during verification is a 502. A bad token is a 401. Nothing fails into a made up answer.

## Testing

```bash
.venv/bin/python -m pytest tests/ -q
```

67 tests passed on the latest local rerun, with 2 library deprecation warnings and no failures. The live judge is never called in the test suite.

Coverage by area:

- Retrieval returns the right cited entry, and an unanswerable question gets the refusal, never an invented answer.
- Passphrase safety on every endpoint. An offered passphrase is never echoed, and a lost one is answered as unrecoverable.
- The scam check scores a fake double your Pi message as likely scam, does not score a genuine style official notice the same way, and flags a pasted passphrase without echoing it.
- API endpoints and the Sandbox headers on every response, including errors.
- The Pi SDK configuration in the frontend: initialisation, scopes, fallback behaviour and no token storage.
- Pi verification success, bad token 401, and unreachable Platform API 502.
- The privacy page, the registration facts file, and edge cases: empty and over long inputs, Yoruba tone marks, Pidgin, Chinese and Arabic scripts, judge timeouts returning 502, and an invalid judge reply twice in a row after one retry.

Live smoke test recorded on 5 Dec 2026: the server answered `/health` with 12 entries, an English KYC question returned a grounded cited answer, the same question in Yoruba was answered in Yoruba with the same source cited, a fake double your Pi message returned likely scam with plain language reasons, and a bad token to `/pi/verify` returned 401 in under a second.

## Judge Route

A two minute route through the live app and the code:

1. Open https://pioneerdesk-phi.vercel.app and ask how to complete KYC. Check the source link after every fact.
2. Ask the same question in Yoruba or Nigerian Pidgin using the example questions, and read the answer in that language.
3. Ask something the docs do not cover and read the honest refusal.
4. Paste a fake double your Pi message into the check section and read the likely scam verdict with its reasons and caveat.
5. Sign in with Pi and see the verified username state. Note the passphrase warning.
6. Read `docs/kyc.md` to see the entry format, `app/knowledge.py` for retrieval scoring, and `app/engine.py` for the safety check, judge validation and scam signals.
7. Run `.venv/bin/python -m pytest tests/ -q` and check the 67 passing tests.

## Roadmap

- Grow the knowledge base beyond the current 12 entries, one checked Markdown file per topic, each with an official source.
- Complete the live Sandbox sign in round trip with the Development URL and a tunnel, then record the result in `SUBMISSION.md`.
- Implement Pi Payments only when the app has something to charge for, with the app wallet created in the console and the server only network API key in the secret manager. Payment instructions come only from the Pi developer tooling.
- Keep the verified language core growing from real Pioneer questions, with refusal templates checked by fluent speakers.

## Limits

- The knowledge base has 12 entries. It covers the main Pioneer questions, not the whole of Pi docs.
- The offline extractive answer quotes the English docs, so it answers in English even when the question is in Yoruba or Pidgin. The judge path answers in the question language.
- The scam check is rule based. It catches the common patterns and explains itself, but a careful fake can pass it and an unusual real message can trip it. That is why every result carries the caveat that no check proves a message is real.
- The judge needs a Gemini key and network access. Without it, the judge path returns 502 and the page says the service is down. It never invents an answer to fill the gap.
- Sign in integration, the state machine and server verification are tested. The live Sandbox round trip still needs the Development URL and a tunnel from a machine with open internet.
- Pi Payments are a clearly marked stub in `app/pi.py`. The app takes no payments in version 1, so nothing is lost by this yet. Payments need the app wallet and the server only network API key first.
- The developer KYC question is open. The app is registered under @fatimat89, and listing needs the developer to have passed Pi KYC.

## Contributing

Issues and pull requests are welcome. The grounding bar does not move:

1. A new knowledge entry is one Markdown file in `docs/` with a title, an official Pi source URL, keywords and facts that come from that source. No entry invents facts.
2. A new scam signal needs a weight, a plain language reason and a test. A genuine style official notice must still pass.
3. Never weaken the passphrase safety check, the judge validation or the refusal path to make an answer appear.
4. Never commit a Gemini key, Pi API key, validation key, passphrase or access token.
5. Run `.venv/bin/python -m pytest tests/ -q` before opening a pull request and report the exact pass count.

## Licence

MIT. See [LICENSE](LICENSE). Copyright 2026 Sherif Olabode.
