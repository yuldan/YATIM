# No-Auth Recon + Trial Signup — 2026-08 (PlanetHoster/Felix/Blofin/Sophos wave)

Condensed, session-proven techniques for the "public wall first, authenticated next"
recon flow. Pair with the main SKILL Operating Contract.

## 1) Live Bugcrowd inventory WITHOUT session (login wall workaround)
The engagement detail page (`bugcrowd.com/engagements/<slug>`) is an SPA shell
behind Login — curl gets an HTML loader, no scope. Do NOT trust it as a source
of exclusions. Use the public JSON inventory instead:

- `https://bugcrowd.com/engagements.json?page=N&limit=100` — returns 24 items
  per page in practice (keep paginating; search all pages).
- Fields available: `name`, `briefUrl`, `rewardSummary.summary/min/max`,
  `scopeRank`, `accessStatus` (open/private), `industryName`. No per-target
  scope table — scope still needs user paste or an archived brief.
- Normalize slugs before picking (`foo-og`, `foo-mbb-og`, `foo-mbb-og2` are
  the same program family; check legacy `bugbounty_<slug>` folders + local
  `programs/<slug>/reports` for MID/SUBMIT_READY BEFORE probing).
- A slug absent from pages 1..N usually means the program went inactive/paused
  (example: `skyscanner` present in old local snapshots but gone from live JSON
  in Aug 2026 — skip, don't waste probes).

## 2) ReDoc spec extraction WITHOUT a client
Many API doc pages are ReDoc (redoc.standalone.js). The full OpenAPI spec is
embedded in the page as a JS string:

```python
import re, json
raw = open('page.html', encoding='utf-8', errors='ignore').read()
i = raw.find('__redoc_state')
s = raw.find('{', i)
k = raw.find('var container', i)
chunk = raw[s:k].strip().rstrip(';')
spec = json.loads(chunk)['spec']['data']
for p, ops in spec['paths'].items():
    print(','.join(m.upper() for m in ops if m in ('get','post','put','patch','delete')), p)
```

Example: PlanetHoster `apidoc.planethoster.com` → 97 endpoints under
`api.planethoster.net/v4`, all requiring `X-API-KEY` + `X-API-USER` (walled —
record as MID, do not call it a vulnerability).

## 3) Passive host discovery + filter
`https://api.hackertarget.com/hostsearch/?q=<domain>` is the fastest no-account
enum. Filter aggressively:
- discard `www.` / `mail.` / wildcard CDN aliases (`1ccdn`, `assets.<x>`).
- keep sharp hosts that imply real apps: `api`, `apidoc`, `developer`,
  `admin`, `portal`, `cms`, `phoenix-*`, `orderrouter-*`, `grafana`,
  `redash`, `s-api`, `prosync`, `lucky`, `my`, `copilot`.
- Many of these come back CF/Akamai 401/403 even from a home IP — that is an
  edge block, NOT a finding. Note "region/EBC/CSO blocked" in the MID.

## 4) Bundled JS → hardcoded baseURL audit (possible config-smell)
During bundle harvesting look for:
```js
baseURL:"https://lucky.<brand><typo>.com"
```
(felixforus vs felixforyou, i.e. baseURL points at a DIFFERENT registered
domain). This is a strong lead; confirm before reporting:
- both domains on same registrar? (Gandi / Route53) → likely defensive typos
  registration by the same owner = config smell, NOT a finding.
- a domain registered by a 3rd party that the app posts cookies/tokens to =
  real data-exfiltration surface.
- 403 on attacker-supplied host + cannot claim DNS → not pwnedable, do not
  pack.

## 5) Trial signup orchestration (Sophos-class B2C/Entra)
- `central.sophos.com/*` all redirect to `/login` when sessionless (all paths
  behind the B2C flow). Proceed with browser-assisted signup using a
  researcher-owned address.
- `@bugcrowdninja.com` emails transit **Mailgun** (`mxa/mxb.mailgun.org`,
  SPF `include:mailgun.org`). High anti-fraud products (security-vendor
  signups) often silently block/drop relay-typed addresses → signup emails
  never reach Gmail. User-validated: try another address class (personal
  domain catch-all or plain Gmail).
- B2C/Azure flows: "Something went wrong ... reset your MFA" usually means MFA
  was never set up for the account; the first successful id.sophos.com sign-in
  leaves "Action required" banner on profile page. Complete e-mail
  verification + MFA there BEFORE central.sophos.com login will work.
- After user logs in in their own browser: ask for Network-tab "Copy as
  cURL" saved to `${TMPDIR}\<prog>_curl.txt` so the agent can reuse the
  exact session cookie. Never print/echo the cookie contents to chat.

## 6) MSYS/curl+Python /tmp path pitfall (Windows)
On git-Bash, `curl -o /tmp/what.txt` writes to MSYS's `/tmp` which the Windows
Python interpreter does NOT see. Use `cache/...` or `${TMPDIR}\...`
relative to the workspace for anything that will be read back by Python, or
dl raw bytes then parse from the same directory. Check `wc -c` for 0-byte
downloads before parsing.

## 7) Long wave hygiene
Write one MID per target (path `programs/<slug>/reports/OTONOM_<slug>_MID_<date>.md`),
append the same row to `bugbounty_meta/evidence/otonom_run_*/RUN_LEDGER.md`,
re-verify still-live packs each wave (e.g. a previously verified newsletter /
OTP submission), and keep one high-value "needs user signup" target at the
top of next-hunting, not thrash all 8 candidates in one day.