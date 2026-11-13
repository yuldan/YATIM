# Anti-bot human-gesture session watcher (DataDome/Cloudflare class)

Worked 2026-08-09 on Etsy (Bugcrowd). Applies to any target whose auth/signup is
gated by DataDome/Cloudflare interactive blocks where every pure-automation
egress fails (curl, headless, Camoufox, public proxy, datacenter squig).

## Decision rule (don't loop)
When login/signup from curl/headless/stealth/proxies gives the SAME block
("Access is temporarily restricted", "Please enable JS", captcha-delivery) on
multiple egresses including the user's real IP → STOP pure-automation attempts.
Do NOT grind proxy rotation or DOM-click the SSO form. The known-good path is:

1. Launch the user's REAL Chrome headed with a dedicated research profile + CDP.
2. Run a CDP watcher that records auth-relevant HAR and polls cookies.
3. Ask the user to perform the ONE human gesture (click Register/Tab, fill form,
   solve captcha) in the now-visible Chrome.
4. Watcher auto-saves fresh cookies + the real register/login request flow.

## Working steps (Etsy verified)

### 1. Launch real Chrome headed with CDP
```
"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" \
  --remote-debugging-port=9223 --remote-allow-origins=* \
  --user-data-dir=<pack>\chrome_profiles\research \
  --no-first-run --no-default-browser-check about:blank
```
Verify: `GET http://127.0.0.1:9223/json/version` → Browser + version JSON.

### 2. Run the watcher (see `templates/cdp_session_watcher.py`)
- `Network.enable`; record `Network.responseReceived` / `requestWillBeSent` /
  `loadingFailed` for URLs matching `signin|register|join|member|neu|captcha|account|login`.
- Every ~5s: `Network.getAllCookies` → save `*etsy.com*` cookies; poll
  `fetch('/api/v3/ajax/member',{credentials:'include'})` → **200 = logged in**.
- Break on 200; saved cookies go to `secrets/cookies_A_fresh.json`.

### 3. Validation without a browser
`GET /api/v3/ajax/member` with fresh cookie jar:
- `200 {"user_id":...}` → session LIVE
- `401 {"error":"Not logged in"}` → session stale, repeat gesture
- Rejecting mix: `GET /api/v3/ajax/public/listings/{id}` stays 200 for everyone.

## Etsy-specific map (session detail)
| URL | Meaning |
|-----|---------|
| `/signin?ref_login_action=register-header` | register header = the human opens Register modal |
| `/api/v3/ajax/bespoke/member/neu/specs/Join_Neu_Controller?submit_attempt=handle_email_conf` | join controller spec fetched when register modal rendered — key HAR signal that the REAL form appeared |
| `/api/v3/ajax/member` `{"user_id":1275184302,...}` | live session probe |
| site-chrome favicon / evergreenVendor JS | render gate passed |

## Pitfalls
- **SSO-only first form**: on `/signin` the FIRST visible form may only expose
  "Continue with Google/Facebook/Apple" while email+password live behind the
  Register modal. Clicking Register is mandatory. Don't `requestSubmit()` the
  SSO form — nothing reaches the server and HAR shows zero auth requests.
- **Synthetic clicks are not trusted**: React inputs ignore CDP/Playwright
  value-set unless you use the HTMLInputElement prototype setter + input/change
  events, and even then the modal often needs a REAL human click. The user
  gesture is the legitimate unlock.
- **DataDome blocks ALL egresses**: home IP, public proxy.txt list, Squid VPS —
  all 403 with same captcha. Do not rotate more than ~2; go straight to watcher.
- **Login ≠ signup**: the dual-register flow of a marketplace may need account B
  created separately; the watcher runs per-account.
- **HAR sleuthing first**: when the user says "baca pake HAR" — replay the
  captured `events.jsonl` and only then touch the DOM. Response codes/URLs
  (e.g. `submit_attempt=handle_email_conf`, `ref_login_action=register-header`)
  tell you which form actually rendered.

## Credits
- Pack: `bugbounty_etsy/` — scripts `etsy_watch.py`, `etsy_auth_probe.py`
- Evidence: `evidence/manual_har/events.jsonl`