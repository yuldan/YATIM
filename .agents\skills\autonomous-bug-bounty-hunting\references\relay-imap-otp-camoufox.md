# Bugcrowd Relay Email → Gmail IMAP OTP + Stealth Signup (2026-08)

## Relay flow (source of truth)
Bugcrowd's managed email (`@bugcrowdninja.com`) does NOT have a public webmail/IMAP endpoint.
MX = Mailgun. Relay delivers forwarded mail into the researcher's linked inbox (user's Gmail).
Observed from: `Bugcrowd Relay <forward-bot@bugcrowdninja.com>` → `to: <user-gmail>`,
subject `[Relayed on behalf of <vendor>@... to [REDACTED]@redacted]`.

### Verify relay is alive (cheap, non-target)
1. SMTP from the researcher Gmail to `[REDACTED]+<alias>@bugcrowdninja.com` (app password works for SMTP too).
2. IMAP-poll Gmail; hit shows `from: Bugcrowd Relay <forward-bot@bugcrowdninja.com>`.
- Keeps working even when signup forms reject the relay domain (Sophos Central example: `@bugcrowdninja.com` gets flagged by their anti-fraud scoring because MX=Mailgun is a relay/anon fingerprint; Gmail passes).

## IMAP OTP poll pattern (skip mail.tm / disposable)
Poll recently appended UIDs for 6-digit OTP; filter by recipient alias OR `bugcrowdninja` in headers.
```python
import imaplib, email, re
m = imaplib.IMAP4_SSL("imap.gmail.com", 993, timeout=30)
m.login(USER, APP_PASS.replace(" ",""))
m.select("INBOX")
typ, data = m.uid("search", None, "ALL")
for uid in data[0].split()[-25:]:
    typ, msg = m.uid("fetch", uid, "(RFC822)")
    em = email.message_from_bytes(msg[0][1])
    hdr = (em.get("To","")+" "+em.get("Subject","")).lower()
    if "bugcrowdninja" not in hdr: continue
    body = extract_text(em)
    m6 = re.search(r"\b(\d{6})\b", body)
    if m6: otp = m6.group(1)
```
Pitfall: filter MUST match the exact alias (`[REDACTED]+devabc12`) or you'll pick up a stale earlier relay test (observed: script swallowed 482913 from an old SMTP test instead of the fresh Keeta OTP).
Pitfall: **filter the SUBJECT, never plain `From`** — every relayed message has
`From: Bugcrowd Relay <forward-bot@bugcrowdninja.com>`, so matching the vendor in
`From` silently finds ZERO messages. The real sender appears only in the subject
prefix `[Relayed on behalf of hello@notification.superhuman.com …]` (observed
2026-08-11: Superhuman signup code 966925 from relay msg 3042 — the first IMAP
poll failed because it checked `From` for "superhuman").
Pitfall: add a **freshness window** (`parsedate_to_datetime(Date)` within ~5 min
of the signup POST); otherwise a verified-but-unused code from hours ago
(Superhuman 966925, 9h old) gets re-selected and auto-fill fails against an
expired/consumed code.

## Playwright signup-flow pitfalls (id.superhuman.com class, 2026-08-11)
- **Reject/accept cookie banner FIRST**, before any click: the cookie dialog can
  appear AFTER first navigation and its buttons overlay the form, causing
  `Locator.click: Timeout` on a visibly-enabled submit button.
- **Single-submit guard**: clicking `button[type=submit]` can fire the POST 2–4×
  (observed 4× `POST /auth/v3/api/signup`). Disable submit buttons via JS right
  after first click, or use the text locator (`button:has-text('Continue with email')`)
  which fired exactly once.
- **Capture the network, not just the DOM**: attach `pg.on("response")` —
  `POST /auth/v5/api/userinfo/bridge/info {"email":…}` → 200
  `{"action":"SIGNUP","emailValid":true}` / `POST /auth/v3/api/signup` → **500
  `{"error_msg":"Internal Server Error"}`** when the account is already in a
  pending-verification state (previous code never consumed). 500 here is a backend
  state, NOT a captcha/CSRF issue — re-submitting the same email keeps failing;
  the unlock is a FRESH alias or consuming the existing pending code.
- Browser-native form submit via plain `curl` to the signup API also returns 500 —
  the endpoint needs the SPA session context (captchaTokenV3 + cookies), so
  reproduce in-browser.

## SPA render-gate on signup pages
Many Meituan/Keeta-family SPAs (`passport.mykeeta.com`, `developers.mykeeta.com`) return ZERO visible inputs to
plain Playwright (`inputs: []`) — form only renders after JS/anti-bot init. Plain Chromium headless/headed both fail.
Camoufox (stealth Firefox) renders them. Usage:
```
pip install camoufox && python -m camoufox fetch
from camoufox.async_api import AsyncCamoufox
async with AsyncCamoufox(humanize=True) as b:
    ctx = await b.new_context(locale="en-US", viewport={"width":1440,"height":900})
    pg = await ctx.new_page()
```
Pitfall: `humanize=True` belongs on `AsyncCamoufox(...)`, NOT `new_context()` (TypeError).
Set `PLAYWRIGHT_BROWSERS_PATH` if a downloaded chromium bundle is expected; Camoufox ships its own Firefox.

## Managed engagement briefs are login-walled SPA
Bugcrowd brief pages (`/engagements/<slug>`) render via `researcher-engagement-brief` JS app; curl gets an SPA shell.
- Exact scope itself may require login → use user-paste (authoritative) or `engagements.json?page=N&limit=100` for status/reward/rank.
- `hostsearch` (api.hackertarget.com) + docs `llms.txt`/`llms-full.txt` still work for recon.

## Keeta Open Platform surface (worked example)
- Gateway hosts all `com.keetapp.apigw.sailor.*` / `com.sankuai.apigw.sailor.*`; unknown paths → JSON `{"code":50001,"message":"no matched api config found"}` (HTTP 200).
- OpenAPI docs at `api-docs.mykeeta.com/llms.txt`; spec YAMLs at `_bundle/apis/@<tag>/<name>.yaml`.
- OAuth authorization URL endpoint (`GET …/api/open/opendelivery/oauth/authorization/url?clientId=<ANY>&redirectUri=<attacker>`) reflects attacker redirectUri unvalidated and DROPS the `state` param — candidate OAuth misconfig → ATO (Keeta VRT amends OAuth ATO to P1); still needs a real merchant login to prove code is delivered to attacker URI.
- `POST /base/*` (including PII-decrypt `base/batchDecrypt`) is spec-marked `security: []` but live gateway still enforces a valid integer appId (`code 115000000`) — appId from a registered developer app is the unlock.