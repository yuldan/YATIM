---
name: no-auth-vuln-probing
description: Hunt without account creds — probe no-auth vuln classes.
triggers:
  - no account
  - no auth
  - tanpa akun
  - no-account hunting
  - open redirect
  - host header
  - exposed files
  - pre-credential recon
  - kyc gated program
---

# No-Auth Vuln Probing (no account/creds available)

Use when a bug bounty target is reachable but testing WITHOUT an account/creds
is the only option (KYC-gated apps, own-account-only programs, or you have no
token). Big-brand H1 programs (Box, Crypto.com, Shopify, Reddit, HackerOne) all
gate their DU iT surface behind own-account auth — so no-auth probing is the ONLY
legitimate depth available until a token/account arrives. Do NOT fabricate a bug
to claim "found"; report POOR vs 0 truthfully.

## What no-auth probes CAN reach (valid classes)
1. **Open redirect** via query params apps pass through: `redirect_to`, `return`,
   `redirect`, `url`, `next`, `returnUrl`, `?target=`.
2. **Host-header / X-Forwarded-Host confusion**: supply `Host`/`X-Forwarded-Host`
   = attacker.invalid, observe if Location/cache-key reflects it (without touching
   auth/session). Normal app returns 403 on bad host — not a bug by itself.
3. **Exposed files**: `/.git/config`, `/.env`, `/config.json`, `/actuator`,
   `/swagger`, `/openapi.json`, `robots.txt` on PUBLIC assets (not CDN wildcards).
4. Public API where hit-by-design returns public data (market data, sitemaps).

## Pitfall — open-redirect FALSE POSITIVE (the big trap)
A 2xx/3xx `Location: https://<same-domain>/<region>?...echoed` is NOT an open
redirect. Shopify marketing root 302s geo-regionally to `www.shopify.com/sg`
while echoing `https://evil.example` in the query — that is a regional redirect
that STILL lands on the app's own domain. Flag a candidate ONLY if the effective
`Location` points to an attacker-controlled host (off app domain). Naively flagging
as open-redirect = sameor false positive = wasted report + signa hit.

## Confirmed technique (this pattern works)
Low-QPS sequential probe script (curl via subprocess, one request each) vs the
PUBLIC host, header `X-Bug-Bounty: Bugcrowd-[REDACTED]` on Bugcrowd (user's Bugcrowd
username — hard habit; format resmi `X-Bug-Bounty: Bugcrowd-<username>`; on H1 use
the HackerOne handle when asked). Heuristic: flag only
when redirect_url contains attacker host AND does not contain app domain.
Script shape: `probe_noauth.py` under `bugbounty_<target>/`.
Profile: no account needed, in-scope public asset.

## Bundle-first endpoint + GraphQL op discovery (no browser — user hard rule 2026-08-11)
When the target is a Next.js/Remix SPA, the JS bundles ARE the endpoint map.
Do NOT open a headed browser to "watch network" for API discovery — the user
explicitly corrected this ("kenapa sih lu ga pake nyari data script tanpa buka
browser aja"). Download chunks with requests, regex-extract, then probe:

1. List chunks from HTML: `re.findall(r'(?:src|href)="([^"]+\.js[^"]*)"', html)`.
2. Per chunk, extract:
   - GraphQL ops: `re.findall(r'(?:query|mutation)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(', js)` → you get the whole mutation/query inventory (e.g. Chime QA: `UnauthenticatedRegisterDevice`, `UnauthenticatedAddVendorData`, `UnauthenticatedBuildDeviceIntelligence`).
   - API paths: `re.findall(r'["\'](/[a-zA-Z0-9_/.-]*(?:api|gateway|graphql|auth|user)[a-zA-Z0-9_/.-]*)["\']', js)`.
   - Hosts + gateway bases (axios `create()` instances, e.g. `explorer-gateway-kt`).
3. `__NEXT_DATA__` runtimeConfig is gold: API_URL, EXPLORER_GATEWAY, CACHE_SERVER, NODE_API_MGW, hardcoded `X-Public-API-Key` / `api_code` / `siteKey`.
4. Call the extracted GraphQL ops at `/graphql` with deliberately **incomplete/wrong-typed variables** — the validation error leaks the schema (required fields, enum values) with zero credentials: `"Expected \"WEB\" to be one of: INVALID, IOS_APP, ANDROID_APP, BROWSER, IOS_WEBVIEW, ANDROID_WEBVIEW"`. Iterate until the op executes; read IDs from the response for the next probe.
5. Hardcoded partner-gateway public keys often unlock a set of GET endpoints (pairs, settings, partner info) — public key alone is by-design, but it widens the unauth probe surface (and an endpoint that only checks the client key is a real authz bug).
6. Bugcrowd program scan shortcut: `https://bugcrowd.com/engagements?category=bug_bounty&sort_by=rewards&sort_direction=desc&page=N&format=json` returns full engagement JSON (name, briefUrl, rewardSummary, scopeRank, accessStatus) — 24/page, ~241 programs in ~20s. Filter `maxReward >= $10k` + open + not demo/private, diff slugs vs existing folders. No HTML scraping.

Anti-browser recon verdict examples from 2026-08-11: Chime QA GraphQL device flow = unauth-by-design anti-fraud (register_device → registration_id, build_device_intelligence → KMS blob; not findings); Blockchain.com partner-gateway public key opens pairs/settings only, all sensitive routes 401; eToro/entain/partypoker all CF-gated (signup needs human gesture or recaptcha-enterprise solver that standard v3 solvers can't pass — see autonomous-bug-bounty-hunting `references/anti-bot-human-gesture-watcher.md`).

## ORDER of depth when account-less
1. Public host open-redirect / host-header / exposed-file probes (this skill).
2. If public docs reveal REAL surface (e.g. Box AI/MCP, Crypto.com AI-agent API,
   Shopify Storefront/Admin API) — map endpoints in `references/`, prep a browser
   harness that user runs in their OWN session (auth-aligned), verify syntax locally.
3. Report 0 until a real proof exists.

## Autonomous Bugcrowd batch mode
When the user says to hunt autonomously or continue while they sleep:

1. Pull the live Bugcrowd engagement inventory from `https://bugcrowd.com/engagements.json?page=N&limit=100`; do not rely only on stale local folders or memory.
2. Normalize each `briefUrl` into a slug, record state/reward/scope rank, and exclude private/invite-only, paused, mobile-only, hardware-only, and already-MID/locked targets before probing.
3. Select one web/API/browser target at a time. Fetch its live brief first; scope text and exclusions beat generic recon assumptions.
4. Use only exact in-scope hosts, the required Bugcrowd attribution header, sequential low-QPS GET/OPTIONS-first requests, and no customer/third-party objects.
5. Harvest first-party JS/OpenAPI/llms.txt routes before guessing endpoints. For object routes, use synthetic UUIDs/IDs unless a researcher-owned test object exists.
6. Regrade every candidate before packing: public catalog/health/config, 401/403/404/405, generic CORS, client payment IDs, OIDC metadata, and email/user oracles are not impact findings by themselves.
7. Keep a class-level MID for each exhausted target with evidence paths and the exact missing prerequisite (for example, researcher-owned credentials, mailbox, or hardware). Hop to the next eligible target in the same autonomous run; never loop the same 0 result.
8. A pack requires demonstrated impact: private data, cross-tenant authorization failure, account takeover, meaningful state change, SSRF/RCE, or attacker-controlled content with verified claimability. “Potential” must be labeled as potential.

## User execution boundary
The preferred hunt mode is **web/API/browser-only**. Do not install apps, APKs, Android/iOS packages, SDKs, or hardware for a hunt unless the user explicitly changes that constraint. Do not create cloud resources or submit a report automatically when the action can cause cost or external side effects; write a paste-ready pack and state the blocker.
**User infra is off-limits (P0, 2026-08-11):** never edit/restart the user's own proxy, Squid, VPS routing (wg/route), or gateway config during BB work — that infra belongs to the boss ("jangan atur proxy gw tai itu b=buat proxy lu"). Ask before touching anything outside the workspace + target scope; a country-IP-blocked signup (KuCoin class) is a blocker to state, not an invitation to reconfigure the user's proxies.

## Pitfalls
- Scanner/volume bans: keep probes sequential, <1/s, non-disruptive, avoid
  mass enumeration. Big programs (Box "no scanners") refund such usage.
- Never target other users/tenants/live merchants — disqualification.
- Subdomain enumeration WiLD: `hostsearch` on giant domains returns pure CDN
  wildcards (`1cdn`, `2fcdn`, all same IP) = structure, not vuln. Filter to
  unique/sharp hosts (API dashboards, vaults-versions).
- npm test is a stub (`echo error && exit 1`) — NEVER fits `.py` artifact
  correctness; verify Python with `python3 -m py_compile`, then run + read output.
- Ubuntu xfer too-big batch → git wooden `~8K token` limit; split.

## Support
- `references/no-auth-probe-list.md` — param names + endpoint classes + chars.
- `templates/probe_noauth.py` — copy-to-modify sequential curl prober w/ FLAG
  heuristic (flags only attacker-host redirects).