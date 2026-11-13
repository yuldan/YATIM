---
name: autonomous-bug-bounty-hunting
description: Use for continuous authorized Bugcrowd web/API hunting.
version: 1.0.0
author: YATIM-AGENT
license: MIT
metadata:
  hermes:
    tags: [bug-bounty, bugcrowd, autonomous-hunting, web-security, api-security, impact-validation]
    related_skills: [bug-bounty-web, bug-bounty-program-onboarding, no-auth-vuln-probing, security-bounty-impact-validation]
---

# Autonomous Bug Bounty Hunting

## Overview

This skill governs long-running, authorized Bugcrowd web/API research where the agent must keep moving without thrashing, learn from prior waves, and leave a verifiable trail. It is impact-first: public metadata, API catalogs, ordinary authentication errors, SPA shells, and service versions are reconnaissance—not findings. A candidate becomes PACK only when a meaningful security boundary is crossed and the evidence is reproducible.

The loop is autonomous but not reckless. It uses exact program scope, low-QPS read-first probes, synthetic identifiers, researcher-owned accounts when already provisioned, and honest blockers. It never guesses customer objects, performs destructive actions, claims cloud resources, tests mobile applications, or substitutes a plausible result for a failed live check.

## When to Use

Use when:

- hunting multiple Bugcrowd programs continuously;
- the user asks for autonomous, overnight, or continuous bug hunting;
- prior sessions contain MID, PACK, lock, duplicate, or known-issue history;
- a public web/API surface needs deeper classification before reporting;
- a recurring research engine or scheduler must retain lessons between runs.

Do not use for mobile/APK/iOS testing, customer-account access, destructive production testing, cloud-resource claims, or automatic report submission.

## Operating Contract

1. **Read before probing.** Load the live Bugcrowd inventory, target brief, local scope, locks, scorecards, prior MIDs, and submit queue. Completion means the selected target and exclusion reason are recorded.
2. **Bug-first, not recon-first.** Surface mapping is only a means to an exploit hypothesis. After extracting routes, immediately select one concrete impact path (BOLA/IDOR, auth bypass, sensitive-data exposure, meaningful write, SSRF, or ATO) and run a proof-oriented matrix. Do not spend successive waves merely enumerating endpoints or writing maps. If the path is auth-gated, record the exact missing session prerequisite and move to the next concrete sibling within the same target; write a MID only after the available unauthenticated impact paths have been tested.
2. **Select one deep target.** Prefer exact web/API targets with a public test tenant, researcher credentials, two-account authorization opportunity, or documented private-object surface. Deprioritize marketing-only, metadata-only, mobile/hardware-only, unavailable-OTP, and customer-tenant targets.
3. **Use exact scope only.** Probe URLs explicitly listed in the live brief or an existing human-readable scope pack. Never derive `api.<brand>`, `cloud.<brand>`, or arbitrary subdomains from a brand name.
4. **Start read-only.** Use GET/HEAD/OPTIONS, synthetic IDs, low request rate, and compact redacted response summaries. Escalate only when the program explicitly permits a researcher-owned test object and the next step is necessary to prove impact.
5. **Attribution header is mandatory.** Every in-scope request must carry the attribution header — Bugcrowd: `X-Bug-Bounty: Bugcrowd-[REDACTED]` (format resmi `X-Bug-Bounty: Bugcrowd-<username>`; this is a hard habit the user requires), H1: HackerOne handle when asked. No probe without it.
6. **Classify before claiming.** Separate public-by-design, edge block, auth wall, metadata, and real vulnerability. Require private data, cross-tenant access, authz bypass, meaningful unauthenticated write, SSRF, RCE, token/secret exposure, ATO, or equivalent business impact before PACK.
7. **Write the result.** Every completed wave gets evidence plus either a PACK or an honest MID explaining what was checked, what was blocked, and what must be available for the next depth level.
8. **Learn.** Add durable observations to the learning ledger: target aliases, endpoint families, false-positive classes, scope blockers, credential blockers, and the next high-signal test. Do not record secrets, cookies, tokens, customer data, or transient task chatter.

For Bugcrowd relay email → Gmail IMAP OTP polling, Camoufox stealth signup (SPA render-gate), and Meituan/Keeta Open Platform gateway/spec patterns, see `references/relay-imap-otp-camoufox.md`.

When Camoufox AND public proxy pools AND datacenter VPS Squid all hit a DataDome/bot-gate wall ("Access is temporarily restricted", e.g. www.etsy.com 2026-08-09), fall back to **real headed Chrome via CDP** with a fresh research profile — real fingerprint renders the actual form where stealth fails, and `Field.registerFlow`/`Network.enable` + HAR-style `responseReceived` capture reads the REAL server error instead of guessing DOM. Etsy register gotcha: `/register` 404s; register form lives in `#join-neu-form` on `/signin` but only after clicking a `Register` element (SSO-only buttons otherwise), and even a successful-looking click with zero captured POST = selector problem, not server rejection. Full recipe: `references/real-chrome-cdp-datadome.md`. When the unlock is a one-time human gesture (solve captcha / click Register in an interactive modal), run the background watcher `templates/cdp_session_watcher.py` (records HAR JSONL + poll-saves cookies, stops on session probe 200) and ask the user for the ONE manual step — worked 2026-08-09 Etsy: `Login_OK member=200 cookies=27`. Detail + endpoint map: `references/anti-bot-human-gesture-watcher.md`.

See `references/tencent-yuanbao-bug-first.md` for the bug-first deepening sequence and the Tencent Yuanbao route/auth-wall classification notes.

See `references/mcp-sse-probing.md` for the MCP-over-SSE server probing recipe (no MCP client required) and authenticated SIWE/scoped-token flow for programs whose frontend uses passwordless/OAuth — methods proved against OpenSea MCP and wallet APIs in Aug 2026.

## Target Selection and Legacy De-duplication

Bugcrowd slugs drift (`foo-mbb-og`, `foo-mbb-og2`, `foo-og`, hyphen/underscore variants) while local labs often use `bugbounty_foo`. Normalize all suffix variants before selection. Search both:

- `bugbounty_bugcrowd/programs/<slug>/reports/`
- `bugbounty_<legacy>/reports/`
- scorecards, submit queues, impact audits, and learning ledgers.

Skip a target when any normalized alias has a MID, SUBMIT_READY pack, filed submission, lock, known issue, or explicit OOS decision. A scheduler run with verdict `BRIEF_CAPTURED_NEEDS_TARGET_MAP` should also prevent immediate re-selection until the inventory changes or a scope map is added.

Do not confuse “no local folder” with “new target.” The Fivetran/Fireblocks class of failure is selecting an old target because its current Bugcrowd suffix did not match a legacy folder. The completion criterion is a de-dup decision backed by a path or ledger entry.

## Live Brief Extraction

Brief HTML contains boilerplate links that are not target assets. Extract explicit URLs, then filter at minimum:

- `bugcrowd.com` and `bugcrowdusercontent.com`;
- W3C namespaces such as `w3.org`;
- `disclose.io` and policy/VRT documentation;
- Atlassian/third-party Marketplace links unless the brief explicitly makes them the target;
- support portals, tracking URLs, and generic external documentation.

Only the remaining URLs may enter the probe queue. Preserve the original brief URL and the filtered target list in evidence. If no exact target remains, record `BRIEF_CAPTURED_NEEDS_TARGET_MAP` and move on; do not guess.

## Probe Depth Ladder

### Depth 0: Scope and reachability

- Fetch the live brief and exact target URLs.
- Record status, content type, redirect, DNS, TLS, and a short redacted body summary.
- Identify whether the asset is a real application, public documentation, SPA shell, edge block, or dead DNS.

### Depth 1: Application map

- Read `robots.txt`, sitemap, first-party HTML, public JavaScript bundles, API docs, and OpenAPI/Swagger only when exact target scope permits.
- Extract route families without mass enumeration.
- Classify auth boundaries and object identifiers.
- Treat public config, client IDs, installation IDs, API catalogs, OIDC discovery, JWKS, versions, and health checks as informational until chained to impact.

### Depth 2: Auth-negative object checks

- Probe exact documented GET routes with synthetic UUIDs or clearly nonexistent IDs.
- Compare `401`, `403`, `404`, method-gated responses, and response bodies.
- A synthetic `404` is not an IDOR. A uniform `401` is not a bypass.
- For CORS, require attacker-origin reflection plus credentialed access and a private response; wildcard public data is not enough.

### Depth 3: Researcher-owned authorization

Only when the program provides or already provisions credentials:

- use two researcher-owned identities or designated profile roles;
- create only harmless test objects if the brief allows it;
- test read/write/role isolation with object IDs from those accounts;
- capture before/after evidence and stop at the minimum proof;
- never access customer objects or use guessed IDs as a substitute for a test fixture.

### Depth 4: Impact validation

For a candidate, answer the attacker sentence: “As an unauthenticated or lower-privileged attacker, I can ___, affecting ___.” Verify the effect live. Do not claim conditional ATO, PII, session theft, CloudFront claimability, payment impact, or RCE unless that part was actually demonstrated.

## Learning Ledger Schema

Persist compact JSON or Markdown observations with:

- `target` and normalized `aliases`;
- `class` such as `public_api_catalog_auth_boundary`, `scope_blocker`, `legacy_pack`, or `cross_tenant_candidate`;
- `verified` facts from tools;
- `verdict`: `not_a_finding`, `skip_and_do_not_refile`, `blocked`, or `pack_candidate`;
- `next`: the exact missing prerequisite or next high-signal test.

Useful learned rules:

- Octopus: public `/api`, Swagger, OIDC, JWKS, installation UUID, and hypermedia shell can coexist with every data route returning `401`; metadata alone is not a finding.
- Fireblocks: a legacy Cloudinary candidate may already be packed or OOS; normalize aliases and read the impact audit before probing.
- Fivetran: progressive/PII/SAML/oracle packs are distinct historical work; do not refile the same root merely because the live slug changed.
- Brief URL extraction: W3C/disclose.io/VRT links are boilerplate, not scope.

See `references/continuous-hunt-ledger.md` for the compact schema and scheduler-safe run contract.

## Evidence and Reporting

Store compact evidence under the program folder:

- request URL, method, timestamp, status, content type, redirect;
- relevant security headers and redacted body sample;
- exact account/object fixture ownership when authenticated;
- reproduction steps in English for the report;
- explicit non-claims and scope limitations.

Use `reports/OTONOM_*_MID_*.md` for honest zero/blocked waves. Use `reports/SUBMIT_READY/` only when evidence is reproducible and impact is demonstrated. Folder presence does not mean submitted. Never auto-submit without explicit foreground authorization.

## Scheduler and Verification

A durable script must:

1. live under the scheduler’s accepted scripts directory;
2. discover the workspace root instead of assuming its copy path;
3. read the learning ledger and normalized aliases;
4. write one run ledger file per tick;
5. exit successfully when it records a blocker or MID;
6. avoid recursive scheduling.

Verify in this order:

```bash
python3 -m py_compile bugbounty_meta/scripts/autonomous_web_deep_engine.py
python3 -m py_compile scripts/autonomous_web_deep_engine.py
python3 tests/test_autonomous_engine.py
```

The project test command must run a real test suite. A placeholder such as `echo "Error: no test specified" && exit 1` is not a meaningful gate. If the project has no tests, add a focused test file covering root discovery, alias normalization, brief URL filtering, ledger skip behavior, and anti-repeat behavior, then run it through `npm test` or the project’s canonical command.

## Common Pitfalls

0. **Attribution header drift.** Bugcrowd header = `X-Bug-Bounty: Bugcrowd-<username>` (user = `X-Bug-Bounty: Bugcrowd-[REDACTED]`). NOT bare `[REDACTED]`, NOT `X-Bugcrowd-Ninja`. User corrected 2026-08-09; re-check the header line every new session. H1: `HackerOne-[REDACTED]` when asked.
1. **Hop thrash:** selecting a new brand every few minutes without writing a MID. Fix: one deep target, evidence, verdict, then pivot.
2. **Legacy alias miss:** selecting Fivetran/Fireblocks again under a changed Bugcrowd slug. Fix: normalize suffixes and consult scorecards.
3. **Boilerplate URL probe:** probing W3C/disclose.io/policy links extracted from brief HTML. Fix: apply the external-domain filter.
4. **Metadata inflation:** calling Swagger, OIDC, JWKS, version, API root, or installation UUID a vulnerability. Fix: follow the link graph and require private data or bypass.
5. **Credential fantasy:** claiming authenticated IDOR without two researcher-owned identities. Fix: record the exact credential blocker.
6. **Conditional-impact overclaim:** reporting “full takeover” from dangling DNS or a public config. Fix: label potential impact and state what attacker-side proof is missing.
7. **Test placebo:** treating a green wrapper or a failing placeholder as project verification. Fix: run a real deterministic test file and report the actual exit code.
8. **Scheduler path drift:** configuring an absolute workspace script where the scheduler expects a filename under its scripts directory. Fix: install/copy the script to the accepted directory and run one immediate verification tick.
9. **Legacy folder miss:** hub folder `mids=0` does NOT mean fresh. Bolt showed `mids=0` in `bugbounty_bugcrowd/programs/bolt-og/` but had a full DEEP1 MID+PACK under legacy `bugbounty_bolt/`. Fix: when a target has a legacy alias (`bugbounty_<name>`), grep it before selecting.
10. **Inactive-program thrash:** slug missing from ALL live `engagements.json?page=N&limit=100` pages = inactive/hidden — Skyscanner was probed for nothing. Fix: validate presence in live inventory BEFORE probing; brief page being an SPA shell proves nothing.
10b. **`?format=json` engagement scan = fast full inventory (2026-08-11):** `https://bugcrowd.com/engagements?category=bug_bounty&sort_by=rewards&sort_direction=desc&page=N&format=json` returns clean JSON (`{"engagements":[{name, tagline, briefUrl, rewardSummary:{summary,minReward,maxReward}, scopeRank, accessStatus, isDemo, isBanned, isPrivate, industryName}, …]}`) — 24/page, 241 total across 11 pages. Scrape all 11, filter `maxReward >= $10k && !isDemo && !isBanned && !isPrivate`, then diff slugs against local `bugbounty_bugcrowd/programs/` folders for the FRESH shortlist. Far faster and more reliable than HTML scraping (SPA shell returns zero links). Save to `bugbounty_meta/bc_lists/engagements_rewards_desc.json`.
11. **Windows `/tmp` path split:** curl (Windows binary) and bash (MSYS) resolve `/tmp` differently → `curl -o /tmp/x` then `head /tmp/x` fails "No such file". Fix: write probe output to `${TMPDIR}\` or workspace `cache/`, never `/tmp`.
12. **Typo-domain baseURL = config smell, not finding:** a prod SPA pointing at `lucky.<typo-domain>` (Felix `felixforus` vs `felixforyou`) is only a finding if the typo domain has a DIFFERENT registrant (check WHOIS registrar + DNS) AND there's evidence data actually reaches a claimable host. Same registrar + Cloudflare + infra subdomains = owner's own typo domain, do not pack.
13. **ReDoc embedded spec = free endpoint map:** `apidoc.*` ReDoc pages embed the full OpenAPI spec in `var __redoc_state = {...}` JSON; parse `spec.data.paths` for complete endpoint list (PlanetHoster: 97 endpoints) with zero auth. No `openapi.json` guesswork needed.
14. **Intra-target method-spiral (same blocker, endless variants):** when 2–3 documented attempts on ONE target hit the SAME wall (e.g. DataDome/bot-gate on www.etsy.com 2026-08-09: curl → Camoufox headless → public proxy pool → VPS Squid → real Chrome CDP → modal click), STOP spawning near-identical probes. The next evidence to gather is the blocker itself (`Network.enable` HAR shows ZERO register/login POST = form never submitted, or `modalCount:0` after clicking Register = interactive token gate). Write the honest MID stating the exact missing prerequisite (human gesture / un-flagged IP / valid session), then hand the user a binary decision (`gas manual` vs `gas pivot`) — do not mint `etsy_stealth_loginN.py` variants while the user re-pings.
15. **Bundle-only recon BEFORE browser (user hard 2026-08-11):** "kenapa sih lu ga pake nyari data script tanpa buka browser aja" — for SPA/Next.js/React apps, download JS chunks via HTTP (`requests.get(bundle_url)`) and regex-extract: GraphQL operation names (`query X(` / `mutation X(`), API base URLs (runtimeConfig / NEXT_DATA), hardcoded API keys (`X-Public-API-Key`, `api_code`, `siteKey`), route paths (`/api/...`, `/gateway/v1/...`), enum values from GraphQL validation errors. This maps the whole surface in seconds with ZERO browser; headed browser only for interactive form flows that bundles can't reveal. Blocklist heavy assets (staticimg, datadog, sentry, segment, analytics) when grepping.
15b. **GraphQL validation-error = free schema oracle:** send a mutation with wrong/empty variable types; the `extensions.problems` list leaks exact field names, enum values (`Expected "WEB" to be one of: INVALID, IOS_APP, ANDROID_APP...`), and required fields. Chain errors to build a valid payload without introspection. When an unauth mutation succeeds (e.g. Chime QA `UnauthenticatedRegisterDevice` → `registration_id`), classify by design (anti-fraud device flow) before celebrating — self-owned ID + status success is NOT a finding.
15c. **Captcha solver limits (Boterdrop on VPS):** solves Cloudflare Turnstile + reCAPTCHA v3 STANDARD (4–20s). reCAPTCHA **Enterprise** (e.g. Blockchain.com partner-gateway, sitekey `6LdVqior...`, action `EMAIL_REMINDER`) rejects standard v3 tokens server-side (`bcpay.auth.recaptcha`) — needs a dedicated enterprise solver. Request field name for BC send-code is `captcha` (NOT `recaptchaToken`) + `siteKey` + `api_code` — always read the actual request builder in the bundle before guessing field names. Boterdrop API: `GET /recaptchaV3?url=&sitekey=&action=` → 202 `{task_id}` → poll `GET /result?id=` → `{status:success, value:token}`; also `/turnstile`, `/clearance`, `/aws-token`.
15c2. **`/clearance` = full-session bypass recipe (2026-08-12, tried on Indeed):** result returns `cf_clearance` AND `cookies` (ALL cookies incl. CSRF/SURF) AND `user_agent` (Camoufox Firefox UA — NOT your curl UA). To use it: replay from the SAME IP the solver ran on (VPS), send ALL cookies joined `; `, and match the returned UA exactly — cf_clearance is IP/UA-bound. Carve-out: a 403 response with **no CF-RAY header and no challenge markers** is the target's OWN backend bot-detection (Indeed 403 body incl. `<html lang=en>` lightningcss styling = Indeed app block), and cf_clearance cannot fix it — the solver navigated fine but the page itself is 403. Distinguish: CF-managed-challenge 403 (has `cf-ray`, "Just a moment", turnstile/managed_check) vs backend 403 (no CF-RAY) before burning retries. Check: `grep -E 'cf-ray|challenge|managed_check|turnstile'` on the response, or absence thereof = target-level block, reroute to headed browser or another target.
15d. **User VPS proxy infra = OFF-LIMITS (user hard 2026-08-12):** "oii jangan atur proxy gw tai itu b=buat proxy lu" — the Squid proxy on the user's VPS (`95.111.195.219:8880/8443`, `proxyuser` auth) is USER infra. Do NOT inspect/rotate/reconfigure it, do not hunt for its credentials, do not "fix" it. Same class: don't rewire VansRouter/YatimRouter. The **Boterdrop solver service on that VPS IS fair game** to patch/restart (user explicitly directed it), but its squid sibling is not. If a target needs an egress proxy (e.g. KuCoin country-block from local IP), report the blocker and ask the user — never touch the VPS proxy config yourself.
15e. **API-key-gated gateways (Etsy/Indeed class):** documented REST gateways can 404 ALL paths until a valid key is supplied. A route flipping 404→403 with an error naming the key format (`"Invalid API key: should be in the format 'keystring:shared_secret'"` = Etsy v3, `https://api.etsy.com/v3/application/<resource>`) proves the route exists and the gate is the key — extract the real key from the client bundle (hardcoded `x-api-key`/`api_code`) or dev/partner portal before probing deeper. GraphQL gateways: `Authorization: Bearer <garbage>` flips "API Key is required" → "Invalid OAuth token" (Indeed `apis.indeed.com/graphql`) = OAuth-gated; adding `Origin: <same-site>` bypasses the CSRF 400 but the key stays mandatory. Docs Docusaurus sites expose base URLs (`/documentation/essentials/urlsyntax`) — read those before guessing paths.
15g. **Registrasi app-only = wall total; 429 + sensor-200 = anti-enum by design (2026-08-12):** Before investing in a post-auth surface, verify the web signup path exists. Afterpay verdict: `/en-AU/signup` → fill email → UI POSTs `/portal/consumers/emails/lookup` → 429 → UI shows "Need to create an account? Download the Afterpay app" — **registrasi Afterpay cuma via mobile app**, and user pref is web/API-only/no-app-install → STOP immediately, write MID with the surface map, pivot. Also: when Akamai KPSDK sensor round-trips are 200 (`fp`, `ips.js`, `tl` all 200 on `portalapi.afterpay.com`, KPSDK `j-1.2.661`) yet a pre-auth endpoint 429s from EVERY client (browser real on VPS, browser real on residential local IP, curl local, curl VPS, page.fetch manual, app-native UI submit) — that is **anti-enum by design**: the 429 IS the protection, not a solver failure, do not burn retries or patch solvers for it. Endpoint post-auth (account/tags/enabled-cards) returned clean 401 = normal auth wall, testable only with a real session. Capture the exact request headers for future replay (Afterpay lookup POST `{"email":...,"isFromRegistration":false}`, headers `x-requested-with: client:portal-redesign-v1`, `x-device-fingerprint: {...}`, `x-profiling-session-id: <uuid>`). New surfaces mapped the same night: MyFitnessPal (NextAuth `/api/auth/providers` → Credentials `bolt-admin`, `/api/auth/csrf` fine, creds login same `CredentialsSignin` error for valid vs invalid = no user enum; `window.__ENV` public config exposes RECAPTCHA_SITE_KEY_V3 + Stripe/community keys but `MFP_API_CLIENT_ID` is server-only; `/v2/foods/search`+`/v2/exercises`+`/v2/diary/weekly/*`+`/v2/reports/nutrition` routes live → `Missing HTTP header: Authorization`; any `mfp-client-id` value accepted → only Authorization gates; register page `/profile/register` is CF-challenged) and Okta free-trial (config in chunk `127-….js`: g-recaptcha **v2 checkbox** `RECAPTCHA_KEY: 6LeaS6UZ…` + `FREE_TRIAL_FORM_ID` + Marketo `pages.okta.com`; submit `POST /free-trial/api/free-trial/` 500 without token; `/free-trial/api/email-validation/?email_domain=` + `/meeting-request/?email_domain=` = public boolean oracles by design). Full detail + endpoint maps: `references/afterpay-mfp-okta-surfaces-2026-08.md`.

15f. **Captcha/bot-gate classification before patching solvers (user hard 2026-08-12):** "kenapa malah cari rechptha dll bangsat gw bilang hunting cari bug" — when a signup/auth wall needs a captcha class Boterdrop can't solve, write the honest MID and pivot to another bug surface. Do NOT keep patching solvers/forms for the same gate. Classify the gate FIRST (bundle grep + response headers), because each class has a different answer:
   - **reCAPTCHA v2 widget** → bundle shows `grecaptcha.render(el,{callback:…,sitekey:…})` (checkbox widget). NOT solvable by `/recaptchaV3` — the v3 solver HANGS forever on a v2 key (Okta free-trial 2026-08-12, sitekey `6LeaS6UZ...`, task stuck >300s). Detect via `grecaptcha.render` in the page chunk.
   - **Akamai KPSDK bot manager** → 429 response body starts `window.KPSDK={...}` (Afterpay `portalapi.afterpay.com` 2026-08-12 — 429 from BOTH local and VPS IP). Needs browser sensor data (akamai-bm cookie); CF `/clearance` cannot fix it.
   - **CF managed challenge** → response has `cf-ray` / "Just a moment" / turnstile markers → Boterdrop `/clearance` MAY work (see 15c2).
   - **reCAPTCHA Enterprise** → needs dedicated enterprise solver (see 15c).
   - **Backend self-built 403** → no CF-RAY, no challenge markers → cf_clearance useless (see 15c2).
   Surface maps from bundles REMAIN valuable even when the gate blocks: Afterpay 86 `/portal/consumers/*` endpoints (incl. `emails/lookup` user-enum candidate, `/auth/otp/send` OTP login without password = no-KYC signup path), MFP `window.__ENV` + NextAuth `bolt-admin` provider + `/v2/*` needing `mfp-client-id`+`Authorization`, Okta `/free-trial/api/email-validation`+`/meeting-request` public domain oracles (boolean-only, by design). Full maps: `references/bot-gate-classification-and-surface-maps-2026-08.md`.

See `references/recon-target-validation-2026-08.md` for the concrete recipes behind pitfalls 9–13 (legacy de-dup check, engagements.json validation, ReDoc extraction snippet).

See `references/bundle-recon-and-engagement-scan-2026-08.md` for: full-inventory `?format=json` scan (241 programs, reward-filtered fresh shortlist), bundle-only JS recon without a browser (GraphQL ops / runtimeConfig / hardcoded API keys / route paths), GraphQL validation-error schema oracle, Boterdrop captcha API (`/recaptchaV3` + `/turnstile` + `/clearance`), reCAPTCHA Enterprise vs v3 limits, and the VPS Boterdrop ubuntu26/camoufox-pool/tuple fixes.

See `references/boterdrop-solver-fixes-2026-08.md` for the Boterdrop service map (endpoints, `/openapi.json`, flow), the three applied fixes (Camoufox pool on ubuntu26, tuple unpack from `page_pool`, reCAPTCHA Enterprise patch), service ops (restart timing, verify, logs), and worked solve round-trips.

See `references/no-auth-recon-and-trial-signup-2026-08.md` for the login-walled recon flow: Bugcrowd `engagements.json` pagination (24/page), ReDoc `__redoc_state` spec extraction, hostsearch sharp-host filtering, bundled-JS baseURL typo-domain audit, and trial-signup orchestration for B2C/Entra programs (MFA "Action required", `@bugcrowdninja.com` Mailgun relay dropped by anti-fraud signup forms — try personal-domain/Gmail address class instead; user-validated 2026-08).

## Verification Checklist

- [ ] Live brief and current queue were read.
- [ ] Normalized aliases were checked against reports, locks, scorecards, and ledger.
- [ ] Exact target URLs were extracted and boilerplate filtered.
- [ ] Probes stayed within scope and low-QPS.
- [ ] No mobile/app/customer/destructive/cloud-claim activity occurred.
- [ ] Candidate impact was demonstrated, or an honest MID was written.
- [ ] Evidence is compact, redacted, and reproducible.
- [ ] Learning ledger was updated with verified facts and next step.
- [ ] Scheduler/runtime and focused tests passed.
- [ ] No report was auto-submitted.
