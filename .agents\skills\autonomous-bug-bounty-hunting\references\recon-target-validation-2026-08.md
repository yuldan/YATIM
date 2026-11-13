# Recon Target Validation — 2026-08 recipes

Concrete, verified recipes from the 2026-08-09 autonomous wave. These prevent
thrashing dead/inactive targets and extract endpoint maps for free.

## 1. Legacy de-dup check (Bolt class failure)

A hub folder with `mids=0` does NOT mean fresh. Bolt Technology:
- `bugbounty_bugcrowd/programs/bolt-og/` → mids=0
- `bugbounty_bolt/` (legacy) → full DEEP1 MID + P4 PACK from 2026-08-04

Run before selecting any target:

```bash
find bugbounty_<name> -type f 2>/dev/null | head -30   # legacy alias
```

Normalized alias search must cover BOTH hub and legacy trees, plus scorecards
and submit queues.

## 2. Inactive-program validation (Skyscanner)

Bugcrowd brief pages are login-gated SPA shells (~106 KB, only boilerplate hrefs:
favicon, assets, login links) — they prove the program page exists, nothing else.
A slug absent from ALL live inventory pages = inactive/hidden; do not probe.

```bash
for p in 1 2 3 4 5 6 7 8; do
  curl -s "https://bugcrowd.com/engagements.json?page=$p&limit=100" -o /d/opencode/tmp/eng_$p.json
done
# then grep each file for the slug; python JSON parse (see note 11 below)
```

`engagements.json` page entries are ~24 per page in this wave; `accessStatus=open`,
`rewardSummary.summary`, `scopeRank` are the useful fields.

## 3. ReDoc embedded spec extraction (PlanetHoster, 97 endpoints)

`apidoc.<vendor>/` ReDoc pages embed the whole OpenAPI spec client-side. No
`openapi.json`/`/swagger` guesswork needed — digest the page itself:

```python
import re, json
raw = open('apidoc.html', encoding='utf-8', errors='ignore').read()
s = raw.find('{', raw.find('__redoc_state'))
k = raw.find('var container', raw.find('__redoc_state'))
chunk = raw[s:k].strip().rstrip(';')
d = json.loads(chunk)            # keys: menu, spec, searchIndex, options
spec = d['spec']['data']          # NOT d['spec'] at top level
for p, ops in sorted(spec['paths'].items()):
    print(','.join(m.upper() for m in ops if m in ('get','post','put','delete','patch')), p)
# spec['security'] and components.securitySchemes → which endpoints need X-API-KEY etc.
```

Then probe a handful: uniform `Missing required parameter(s) api_key, api_user`
= whole API walled behind reseller key → honest MID, no guessing.

## 4. Windows path discipline for curl/bash

curl (Windows binary) and bash (MSYS) resolve `/tmp` differently: `curl -o /tmp/x`
writes where bash `head /tmp/x` cannot see. Always write curl output to
`${TMPDIR}\` or the workspace `cache/` dir. Also: typo the workspace root
carefully (`[REDACTED]` not `Pamukkas`) — one wrong letter breaks every relative cd.

## 5. Typo-domain baseURL classification (Felix `felixforus` vs `felixforyou`)

- Prod SPA bundle contained `baseURL:"https://lucky.felixforus.ca"` for
  `/api/analytics/track`.
- `felixforus.ca` registered at Gandi (same registrar as `felixforyou.ca`),
  NS Route53, Cloudflare-proxied, infra subdomains (grafana/redash/otel).
- Verdict: owner's own typo-domain = config smell, NOT a finding. To pack you'd
  need a different registrant AND live evidence of data reaching a claimable host.