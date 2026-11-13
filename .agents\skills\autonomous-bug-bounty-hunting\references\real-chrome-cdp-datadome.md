# Real Chrome CDP vs DataDome/bot-gate walls (Etsy-class, 2026-08-09)

## When to use
Stealth proxies (Camoufox), public proxy pools, and the datacenter Squid VPS all return a
bot-wall (`Access is temporarily restricted ... unusual activity from your device or network`,
DataDome on `www.etsy.com`) — but the program still needs a REAL authenticated session
(register + login) before any object-IDOR depth is reachable.

## Key finding
On Etsy (2026-08-09), a **real headed Chrome launched with a fresh user-data-dir and
`--remote-debugging-port` rendered the actual signin/register form** (visible email+password
inputs) where Camoufox, public HTTP proxies, and the VPS Squid all hit the 403 captcha wall.
Rule of thumb: DataDome/fingerprinting walls that defeat every stealth browser are frequently
defeated by a plain real Chrome instance on the user's own machine (real GPU, real
fingerprint), as long as you use a dedicated research profile and port.

## Launch recipe (Windows)
```bash
"/c/Program Files (x86)/Google/Chrome/Application/chrome.exe" \
  --remote-debugging-port=9223 --remote-allow-origins='*' \
  --user-data-dir="<workspace>/<target>/chrome_profiles/research" \
  --no-first-run --no-default-browser-check about:blank
```
- background=true in Hermes terminal; verify with `curl http://127.0.0.1:9223/json/version`.
- Never reuse the user's personal Chrome profile; dedicated dir under the target pack.

## Drive it without Playwright (std lib + websocket-client)
Pick page WS: `GET /json/list` → any `type=="page"` → `webSocketDebuggerUrl`.
Then send CDP messages and read DOM / network directly:

```python
from websocket import create_connection
c = create_connection(ws_url, timeout=40)
def send(method, params=None):
    c.send(json.dumps({"id": N, "method": method, "params": params or {}}))
    # loop c.recv() until msg["id"] == N
send("Runtime.enable"); send("Page.enable"); send("Page.navigate", {"url": ...})
```

## Reading the REAL error instead of guessing (user-demanded workflow)
User correction: *"makanya kamu pake sistem HAR dan baca sendiri apa kesalahannya"* —
do not keep replaying state guesses; enable `Network.enable` BEFORE the submit and dump
`Network.responseReceived` for login/register/signin/join URLs (status + mime), plus
`Network.loadingFailed` entries, then read `Runtime.evaluate` body text after the click.
A click that shows NO matching request = the form never submitted (selector/button problem,
NOT server rejection). An empty SSO-only form proves you are on the wrong tab/mode.

## Etsy register-mode specifics (gotcha)
- `/register` 404s. The email/password form lives inside `#join-neu-form` on `/signin`,
  but in the DEFAULT sign-in mode the visible submit buttons are the SSO row
  (Continue with Google/Facebook/Apple); the email/password fields are hidden.
- To get the real register form, click the `Register` ELEMENT first (a nav/link/button;
  there are two Renderable Register elements on the page) — afterwards
  `input[type=email]` / `input[type=password]` / first-name inputs become renderable.
- Prefer `Playwright connect_over_cdp("http://127.0.0.1:9223")` when doing real clicks+fill;
  `:visible` filters matter. Submit via the Register button, then immediately HAR-check the
  next request; if none is captured the click/selectors were wrong — re-inspect button list
  inside `#joinin-form`, do not loop retries.
- Etsy register usually wants email + password first; first_name appears later. Register
  new ninja (`+etsyc<ts>@bugcrowdninja.com`) even if old dual_creds exist — old cookies
  expire (`/api/v3/ajax/member` → 401 Not logged in).

## When even real Chrome stays gated (2026-08-09 stop-condition)
- After clicking the Register element, check for the modal/overlay:
  `[role=dialog], .wt-modal, [aria-modal="true"]` with `offsetParent !== null`. On Etsy
  this session even real Chrome CDP showed `modalCount:0 / visInputs:[]` and the HAR
  captured only analytics + `Join_Neu_Controller` specs (200), **zero register POST** —
  DataDome silently gates interactive elements for automated CDP, or the Register handler
  needs a trusted human click.
- Stop-condition: if after 2–3 launch styles and a network-clean HAR you still get no
  register request + no visible modal fields, that is an **interactive blocker**, not a
  selector bug. Record the exact evidence (`modalCount`, HAR request list), write MID with
  the missing prerequisite (human solve / un-flagged egress), and hand the user
  `gas manual` vs `gas pivot`. Do not keep minting try_N.py variants — re-pings without
  new signal (see SKILL.md pitfall 14).