## Boterdrop Solver (user's VPS) — API + fixes (2026-08-11/12)

User-owned captcha/WAF solver on `95.111.195.219`, service `boterdrop.service`
(WorkingDirectory `/opt/Boterdrop-Solver`, runs `api_server.py`, port 8000),
public at `https://boter.[REDACTED]` (FastAPI). The service itself is
FAIR GAME to patch/restart when the user points at it. The VPS Squid proxy is
NOT (see SKILL.md pitfall 15d).

FastAPI spec: `GET /openapi.json` (paths list). Flow: submit → 202
`{"task_id": ...}` → poll `GET /result?id=<task_id>`.

Endpoints:
- `/turnstile?url=&sitekey=&action=` — CF Turnstile solve (~4–10s)
- `/clearance?url=&timeout=` — cf_clearance: returns `{cf_clearance, user_agent, cookies}` (see `references/bundle-recon-and-engagement-scan-2026-08.md` section 6)
- `/recaptchaV3?url=&sitekey=&action=` — reCAPTCHA v3 STANDARD (4–20s). NOT Enterprise.
- `/aws-token?url=&timeout=` — AWS WAF token
- `/result?id=` — poll result

### Three fixes applied 2026-08-11 (recaptcha was broken "Executable doesn't exist")
1. **Playwright chromium → Camoufox pool (ubuntu26 unsupported).** `playwright install chromium`
   fails on Ubuntu 26.04 ("Playwright does not support chromium on ubuntu26.04-x64").
   Recaptcha solver was patched in `_solve_recaptcha` to take a page from the existing
   `self.page_pool` instead of `playwright.chromium.launch(...)`. Camoufox browser itself
   is installed at `/root/.cache/camoufox/browsers/official/<ver>/` (config in
   `/root/.cache/camoufox/config.json`).
2. **Pool returns tuple.** `_build_page_pool` does `page_pool.put((page, context))` — a
   `page = await self.page_pool.get()` then `page.route(...)` throws
   `'tuple' object has no attribute 'route'`. Unpack with
   `page, context = await self.page_pool.get()`, or handle both shapes.
3. **reCAPTCHA Enterprise vs standard (Blockchain.com wall).** Solver injected
   `https://www.google.com/recaptcha/api.js?render=` (STANDARD), but targets like
   Blockchain.com use `enterprise.js` and reject standard v3 tokens server-side
   (`{"ux":{"id":"bcpay.auth.recaptcha","title":"Recaptcha Failed"}}`). Patch:
   inject `enterprise.js`, and in solve_js prefer
   `grecaptcha.enterprise.execute(key, {action})` when present, fall back to
   `grecaptcha.execute`. Enterprise solve was still rejected on Blockchain.com —
   likely needs a dedicated enterprise solver (2captcha-class) or score/context
   binding; don't over-promise the community solver for enterprise.

### Service ops
- Restart: `systemctl restart boterdrop` (takes ~35–50s to rebuild the 64-page pool
  after a code change; RAM ~19GB estimate on the 16GB VPS with 8 threads × 8 pages).
- Verify: `curl -s http://127.0.0.1:8000/openapi.json -o /dev/null -w '%{http_code}'`
  and `journalctl -u boterdrop --no-pager -n 50` for solve logs.
- Worker scripts live at `/opt/Boterdrop-Solver/` (`api_server.py`, `config.json`,
  `proxies.txt`, `venv/`).

### Worked solve round-trips (2026-08-12)
- Blockchain.com recaptchaV3 sitekey `6LdVqiorAAAAALyxShziFr9IupsKUpPCMdBubTEW`,
  action `EMAIL_REMINDER`: standard solver returned a 2.2KB `0cAFcWeA...` token in
  ~20s (pre-patch) / ~5s (post-patch), but partner-gateway send-code still rejected
  (`captcha` field, NOT `recaptchaToken` — read the bundle request builder).
- Indeed `/clearance`: success in 1.6s with full cookies incl. CSRF + SURF, but
  Indeed's backend 403 (no cf-ray) is a target-level bot-detection; the solver is
  fine but the tool is the wrong one for that wall.