# No-auth probe param + endpoint classes

## Open-redirect query params to try (GET)
- `?redirect_to=` `?return=` `?url=` `?redirect=` `?next=` `?returnUrl=`
  `?target=` `?r=` `?dest=` `?continue=` `?callback=`
- Values: `https://attacker.invalid`, `//attacker.invalid`, `%2f%2fattacker.invalid`
- Effective redirect MUST land on attacker-controlled host to be a finding.
  302 to a regional app subdomain (e.g. `?redirect_to=https://evil...` → 302
  `www.example.com/sg?...`) = NOT open redirect.

## Host-header probes (observe only, no auth touch)
- `X-Forwarded-Host: attacker.invalid`, `Host: attacker.invalid`,
  put both `?` variants, `Origin` mismatch.
- A 403 on bad host is expected behavior — not a finding alone.

## Exposed files (GET, public asset, not CDN wildcard)
- `/.git/config`, `/.env`, `.env.production`, `/config.json`,
  `/swagger`, `/swagger-ui.html`, `/openapi.json`, `/api-docs`,
  `/robots.txt`, `/actuator`, `/actuator/env`, `/debug`, `/console`.
- Only flag if real sensitive content (not a 404/403).

## Host-profile heuristic for subdomain enum
- Giant domains (shopify.com, crypto.com) return all-CDN wildcards from
  hostsearch (1cdn, 252fcdn, same CDN IP). Those are structure, not vulns.
- Filter for UNIQUE/sharp hosts: `*-api`, `*-dashboard`, `*-gateway`,
  `*-docsh`, `*-dev/stage/test`, `*audit*`.

## Public-data API endpoints (hit-by-design → not a finding by itself)
- Market data: `get-instruments`, `get-book`, `get-ticker` (Crypto); etc.
- History: EXPOSING data that is SUPPOSED public is normal. Only flag if you
  can show it should be restricted AND you can prove impact without a session.