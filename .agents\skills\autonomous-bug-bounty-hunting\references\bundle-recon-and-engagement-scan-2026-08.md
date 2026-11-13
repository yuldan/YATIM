## 6. Using `/clearance` properly (tested on Indeed 2026-08-12)

`GET /clearance?url=<target>&timeout=90` → 202 `{task_id}` → poll `/result?id=` → success JSON:
`{status, elapsed_time, cf_clearance, user_agent, cookies}`.

**Replay recipe (IMPORTANT — incomplete replay gets 403):**
- The solver runs from the VPS IP using a Camoufox browser (returns a **Firefox UA**, not your
  curl UA). cf_clearance is IP- and UA-bound.
- Replay the request **from the VPS itself** (ssh → python urllib/requests), send **ALL cookies**
  exactly as `cookies` joined by `; ` (includes `pt`, `_cfuvid`, CSRF tokens, app cookies —
  grabbing only `cf_clearance` is not enough), and use the returned `user_agent` verbatim.

**403 triage — don't burn retries on the wrong wall:**
- **Cloudflare managed challenge 403:** response has `cf-ray` header, body shows
  "Just a moment…", turnstile, or `managed_check`. `/clearance` is the right tool.
- **Target's own backend bot-detection 403:** response has **NO `cf-ray`**, no challenge
  markers (Indeed 403 body is the app's own HTML with lightningcss CSS vars). cf_clearance
  cannot fix this; the solver navigated but the app returns 403 server-side. Reroute to a
  real headed browser (fingerprint + JS rendering) or another target.
- Quick check: `curl -sI` and grep for `cf-ray` presence; then grep body for
  `just a moment|managed_check|turnstile|challenge`.