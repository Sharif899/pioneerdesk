# Pi Next Hackathon 2026 — PioneerDesk submission tracker

Deadline: **Tue 5 Jan 2027, 23:59 PST = Wed 6 Jan 2027, 08:59 WAT.**
Prize pool: 200,000 USDT (Judges' Pick 50,000; Community Engagement
Awards 150,000 to up to 2 teams; plus up to 20M Pi App Growth
Initiative). Up to 3 apps may be entered. Judges score uniqueness,
UI/UX and accessibility, technical completeness and innovation, and
long-term utility on Pi Mainnet.

App: **PioneerDesk**, App ID `6b1380dce3a4c3a5ba5f094c`, network
**Staging (Testnet)**, status **Draft**, owner **@fatimat89**.
Console: https://developers.minepi.com/my-apps/6b1380dce3a4c3a5ba5f094c

## Item tracker

| # | Item | State | Notes |
| --- | --- | --- | --- |
| 1 | Pi Next registration | Done | 5 Dec 2026, @fatimat89, Region Nigeria, rules agreed. "You're registered for Pi Next!" No confirmation number was shown. |
| 2 | App created in the console | Done | 5 Dec 2026. PioneerDesk, Staging, Draft. Description set: "A Pi-native help desk for Pioneers: grounded answers about Pi in any language, with scam-message checks." |
| 3 | App name (English) | Done | PioneerDesk. Single word, no hyphen. Shown to Pi users. |
| 4 | English description | Done | Text below. It is the console description and the base for the submission description. |
| 5 | Grounded Q&A | Done | 12 entries, judge + citations + refusal, English/Yoruba/Pidgin verified live. 61 tests green. |
| 6 | Scam-message check | Done | Rule-based verdicts with plain-language reasons and the caveat. |
| 7 | Pi sign-in (Pi SDK + server verification) | Done, Sandbox test pending | SDK integrated, sandbox mode, `POST /pi/verify` live. Not yet tested inside the real Sandbox. |
| 8 | PiNet integration | In progress | SDK integrated. Sandbox test needs the Development URL + a tunnel (see 12). |
| 9 | Privacy policy | Done | Drafted and served by the app at `/privacy`. |
| 10 | Demo video (3 minutes or less, public) | To do | Script and shot list below. Needs a human: screen recording in Pi Browser/Sandbox plus voiceover or captions. |
| 11 | Preview images | To do | Screenshots of the app in Pi Browser/Sandbox: home, a cited answer, a scam verdict, the signed-in state. No phone-frame mockups, real screens only. |
| 12 | Tunnel so the Sandbox can load the app | Blocked | No tunnel works on this VM (see below). Needs a machine with open internet, or a public deploy first. |
| 13 | Development URL in the console | To do | User's step, after 12. Must be the tunnel URL, never a public host. |
| 14 | Logo (1024x1024 PNG/JPG) | Done | Compass mark in deep teal with coral pivot, trademark-safe (no Pi logo, no Pi purple/gold). File logo-1024.png, also the app favicon at app/static/logo.png. App recolored to the same teal (#0F766E) to stay clear of Pi brand colours. PNGs uploaded to GitHub via web UI 5 Dec 2026. |
| 15 | App wallet + PI_NETWORK_API_KEY | To do | User's step in the console. Needed only for Pi Payments, which v1 does not take. |
| 16 | Public HTTPS URL + validation-key.txt | To do | Needs a deploy (Render free or HF Spaces, as with evalforgeservice). The domain must not start with "pi". |
| 17 | Production app + Mainnet listing | To do | Only after Staging tests pass. Listing needs the developer to have passed Pi KYC — open question, see below. |
| 18 | Midpoint submission | To do | Optional. Details are emailed to registrants; watch the Pi profile email (aderinsoyefatimoh@gmail.com). |
| 19 | Final submission in the console | To do | Demo video, description, preview images, privacy policy, PiNet integration. Before Wed 6 Jan 2027, 08:59 WAT. |

## Open question: developer KYC

Mainnet listing requires the developer to have completed Pi KYC.
The app is registered under @fatimat89, the user's wife's Pi
account. The user's own Pi account has not passed KYC, and her KYC
status is unknown. Before listing, one of these must be true:

- @fatimat89 has passed Pi KYC (check the Mainnet Checklist in
  the Pi app), and the entry runs under her account with her
  agreement; or
- the user passes KYC on his own Pi account and the app is moved
  or re-created under it.

This does not block building, Sandbox testing, or submitting to the
hackathon. It blocks listing only. Resolve it before item 17.

## Tunnel: why it is blocked on this VM

Three tunnel routes were tried on 5 Dec 2026 and all failed at the
egress proxy, not in the app:

- **cloudflared quick tunnel:** the proxy returns 403 for
  `api.trycloudflare.com` (blocked host).
- **localtunnel:** the proxy (`hatch-egress-proxy:3128`) breaks
  Node's HTTP stack — the client fails with a Host/authority
  mismatch and retries forever. Plain `curl` reaches
  `localtunnel.me` fine; the Node client cannot complete the
  handshake through this proxy.
- **SSH tunnels (localhost.run):** the proxy resets the connection.

**ngrok** was not tried: it needs a free account signup with an
email, which needs the user's say-so. ngrok's client honours the
proxy, so it is the most likely route on a machine where an
account exists.

What unblocks item 12: run the app on a machine with open internet
(the user's own computer, or a free public host) and start a tunnel
there, or deploy the app publicly first and test in Pi Browser
against the public URL instead of the Sandbox.

## English description (submission text)

> PioneerDesk is the help desk every Pioneer wishes they had. Ask
> anything about Pi — KYC, migration, wallet, lockups, mining —
> and get a clear answer taken only from Pi's official docs, with
> the source cited so you can check it yourself. Ask in your own
> language: English, Yoruba, Nigerian Pidgin, or any language you
> speak. Paste a message that claims to be from the Pi team and
> get a plain verdict — likely real, suspicious, or likely scam —
> with the reasons in plain words. PioneerDesk never asks for your
> passphrase and never will. Sign in with Pi, ask, and know before
> you tap.

## Demo video: script (2 minutes 55 seconds)

Recorded in Pi Browser (Sandbox while Staging; Pi Browser on the
public URL once deployed). Screen recording with captions; voiceover
optional, same words as the captions. No music that drowns the
words. Every screen shown is the real app, nothing mocked.

| Time | What is on screen | Words / captions |
| --- | --- | --- |
| 0:00–0:12 | The Pi app: Mainnet Checklist, KYC step. | "Every Pioneer has the same questions. Am I doing KYC right? Is my Pi safe? Is this message really from the Pi team?" |
| 0:12–0:25 | A scam message on screen: "Double your Pi! Send your passphrase to verify!" | "And the scams never stop. They ask for your passphrase. The real Pi team never does." |
| 0:25–0:40 | PioneerDesk home in Pi Browser. | "This is PioneerDesk. A help desk for Pioneers, built for Pi Next." |
| 0:40–1:00 | Tap "Sign in with Pi". The Pi username appears. | "Sign in with Pi. Nothing else. No email, no password." |
| 1:00–1:30 | Type "How do I complete KYC?" Tap Ask. The answer appears with its source link. | "Ask about KYC. The answer comes only from Pi's own docs, and every fact shows its source." |
| 1:30–1:55 | Type "Báwo ni mo ṣe le parí KYC?" The answer appears in Yoruba. Then "How I fit complete my KYC?" in Pidgin. | "Ask in your own language. Yoruba. Nigerian Pidgin. Any language you speak." |
| 1:55–2:25 | Paste the scam message. Tap Check it. Verdict: likely scam, with the reasons. Then paste a genuine Pi notice: likely real. | "Paste a message and get a verdict, with the reasons in plain words. Likely scam. Likely real. No guessing." |
| 2:25–2:45 | The warning box: "Never share your 24-word passphrase." The privacy policy page. | "PioneerDesk will never ask for your passphrase. It never stores your questions. That is the whole point." |
| 2:45–2:55 | PioneerDesk home, logo on screen. | "PioneerDesk. Ask about Pi. Get the real answer." |

## Demo video: shot list

1. Pi app, Mainnet Checklist screen (phone recording, 12s).
2. Scam message full screen, readable (12s).
3. PioneerDesk home loading in Pi Browser (15s).
4. Sign-in tap, username appearing (20s).
5. KYC question asked and answered, source link visible (30s).
6. Yoruba question asked and answered (15s).
7. Pidgin question asked and answered (10s).
8. Scam message pasted, verdict likely scam with reasons (20s).
9. Genuine notice pasted, verdict likely real (10s).
10. Passphrase warning box and privacy policy scroll (20s).
11. Closing shot, app name on screen (10s).

Total: 2 minutes 55 seconds. Keep each shot steady; re-record any
shot with a typo, a flicker, or a wrong verdict instead of keeping
it. Export at 1080p, upload as public (unlisted is not public),
and keep the link ready for the submission form.

## Final submission checklist (for the day it is submitted)

- [ ] App works end to end in the Sandbox (or Pi Browser on the public URL): sign-in, a cited answer in two languages, both scam verdicts.
- [ ] Demo video uploaded, public, 3 minutes or less, link works from a signed-out browser.
- [ ] Description pasted (text above).
- [ ] Preview images uploaded (real screens, no mockups).
- [ ] Privacy policy linked (served at `/privacy`).
- [ ] Logo 1024x1024 uploaded per trademark guidelines.
- [ ] App entered into Pi Next and submitted for review before Wed 6 Jan 2027, 08:59 WAT.
