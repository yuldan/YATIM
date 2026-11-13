# Recon Report — `ywh.fichiers.zecible.fr`

## Meta

| Field | Value |
|-------|-------|
| Target | https://ywh.fichiers.zecible.fr |
| Host | ywh.fichiers.zecible.fr |
| Domain | ywh.fichiers.zecible.fr |
| Mode | **fast** |
| Started | 2026-11-07 09:01:07 UTC |
| Finished | 2026-11-07 09:05:03 UTC |
| Duration | 235.8s |
| Stages | http, dns, robots, js, wayback, methods, quick, api, report |
| Threads | 4 |
| Caps | subs=150 paths=40 wayback=2500 js=12 ports=20 |

## AI AGENT BRIEF

> Machine-oriented summary. Full lists follow in each stage section.
> Prefer this file alone; `report.json` has raw stage payloads if needed.

- **target_url**: `https://ywh.fichiers.zecible.fr`
- **apex_domain**: `ywh.fichiers.zecible.fr`
- **tech_stack**: PHP, YwhModSec
- **waf_cdn**: none
- **subdomain_count**: 1
- **live_subdomain_count**: 0
- **related_hosts_cert**: 0
- **other_sites_count**: 0
- **endpoint_count**: 3
- **sensitive_path_hits**: 0
- **js_secret_count**: 0
- **email_count**: 1
- **open_ports**: []
- **findings**: {'critical': 0, 'high': 0, 'medium': 0, 'low': 0, 'info': 3}
- **evidence_status**: {'CONFIRMED': 3, 'OBSERVED': 0, 'SPECULATIVE': 0}
- **zero_fp_gate**: only `CONFIRMED` (raw HTTP proof) may be claimed as a vulnerability; `SPECULATIVE` requires live verification before reporting
- **artifacts**: report.md · report.json · endpoints.txt · hosts.txt · emails.txt · findings/ (0) · pocs/ (0) · evidence/ (recon_notes + stage dumps) · SUMMARY.md · metadata.json (aggregator)

**Next actions for agent (priority):**

1. No critical/high/medium findings. Proceed to exploit recon on live hosts + interesting paths.

## Summary

- **Tech:** PHP, YwhModSec
- **Subdomains:** 1 · **Live:** 0
- **Related hosts (cert/org):** 0
- **Other sites seen:** 0
- **Endpoints:** 3 · **Path hits:** 0
- **Secrets:** 0 · **Emails:** 1
- **Open ports:** none in top list
- **Findings:** info=3

## Findings

### Overview

| # | Severity | Evidence | Stage | Title | File |
|---|----------|----------|-------|-------|------|
| 1 | `info` | `CONFIRMED` | http | Missing security header: permissions-policy | — |
| 2 | `info` | `CONFIRMED` | http | Missing security header: cross-origin-opener-policy | — |
| 3 | `info` | `CONFIRMED` | http | Missing security header: cross-origin-resource-policy | — |

### Grouped by severity

#### INFO (3)
- (http) [CONFIRMED] Missing security header: permissions-policy
- (http) [CONFIRMED] Missing security header: cross-origin-opener-policy
- (http) [CONFIRMED] Missing security header: cross-origin-resource-policy

### Evidence blocks (raw HTTP)

> **Zero-False-Positive Gate** — `CONFIRMED` = raw HTTP request/response proof captured.
> `OBSERVED` = reproducible stage output (status/header/port) without full raw capture.
> `SPECULATIVE` = heuristic match; verify live before reporting.
> CVSS/CWE values are `[STUB]` — recalculate with program scope before submission.

_No critical/high/medium/low findings — nothing meets the evidence-block threshold._

## Stage Details

### 1. HTTP / Tech / WAF

- Status: `200` · Final: `https://ywh.fichiers.zecible.fr/`
- Tech: PHP, YwhModSec
### Response headers (full selected)

- `server: YwhModSec`
- `set-cookie: [REDACTED]
- `content-type: text/html; charset=UTF-8`
- `expect-ct: max-age=0`

### Security headers present

- strict-transport-security: max-age=31536000; includeSubDomains; preload
- content-security-policy: default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob: *.zecible.fr *.zcb.fr *.google-analytics.com *.googleapis.com *.gstatic.com *.google.com *.googleta
- x-frame-options: sameorigin
- x-content-type-options: nosniff
- referrer-policy: strict-origin-when-cross-origin
- x-xss-protection: 1; mode=block

### Security headers missing

- `permissions-policy`
- `cross-origin-opener-policy`
- `cross-origin-resource-policy`

### Well-known / robots baseline

- `robots`: status=404 len=82
- `sitemap`: status=404 len=82
- `security_txt`: status=200 len=1115 preview=`-----BEGIN PGP SIGNED MESSAGE----- Hash: SHA512  Contact: security@zecible.pro Contact: https://www.zecible.fr/contactez`
- `crossdomain`: status=404 len=82
- `favicon`: status=404 len=82
- `humans`: status=404 len=82
- `ads`: status=404 len=82
- `manifest`: status=404 len=82
- `security_root`: status=404 len=82
- set_cookie: `SESSID-YWH-ZECIBLE=2563f5f506bfd299e856ebf38a17d5c1; path=/; domain=.zecible.fr; secure; HttpOnly; SameSite=Lax`
### Cookies
- `{"name": "SESSID-YWH-ZECIBLE", "value": "2563f5f506bfd299e856ebf38a17d5c1", "secure": true, "httponly": true, "samesite": "Lax"}`

### 2. DNS

| Type | Values |
|------|--------|
| A | `51.91.55.194` |
| RESOLVED | `51.91.55.194` |

### 3. Combined hosts.txt (ALL)

(1 hosts — also written to hosts.txt)

- `ywh.fichiers.zecible.fr`

### 4. JS Mining

### Scripts (5)

- `https://ywh.static.zecible.fr/theme/v8.1.6/assets/plugins/global/plugins.bundle.js`
- `https://ywh.static.zecible.fr/theme/v8.1.6/assets/js/theme2.scripts.bundle.js`
- `https://ywh.static.zecible.fr/js/common.js`
- `https://ywh.fichiers.zecible.fr/fichiers.js?t=1782471718`
- `https://ywh.static.zecible.fr/js/tarteaucitron/tarteaucitron.js`

### API-like paths (1)

- `/search.php`

### JS endpoints (1)

- `/search.php`

### 5. Wayback Surface

- Archived: 3 · params unique: 0
- Param URLs: 1 · Interesting: 0
- Other hosts: 0

### URLs with params (1)

- `https://ywh.fichiers.zecible.fr/fichiers.js?t=1739980424`

### 6. HTTP Methods / WAF

- OPTIONS: `{"status": 200, "allow": ""}`
- TRACE: `405` · WAF block hint: `False`
- Notable verbs: PUT:403, DELETE:403

### 7. External URLs seen (sample ALL capped store)

- `https://matomo.zecible.fr/`
- `https://matomo.zecible.fr/index.php?module=CoreAdminHome&action=optOut&language=fr&fontColor=ffffff&fontSize=11px&fontFamily=arial`
- `https://tarteaucitron.io/`
- `https://tarteaucitron.io/log/?`
- `https://tarteaucitron.io/service/`
- `https://www.zecible.fr/`
- `https://www.zecible.fr/info_donnees_personnelles/politique_rgpd.html`
- `https://www.zecible.fr/politique-de-confidentialite/`

### 8. Endpoints (ALL from endpoints.txt)

(3 paths — also in endpoints.txt)

- `/`
- `/fichiers.js`
- `/search.php`

## Artifacts

| Artifact | Path |
|----------|------|
| Full report | `report.md` |
| Machine JSON | `report.json` (redacted) |
| Endpoints | `endpoints.txt` |
| Hosts | `hosts.txt` |
| Emails | `emails.txt` |
| Findings | `findings/` (0) |
| PoCs | `pocs/` (0) |
| Evidence | `evidence/` (recon_notes + stage dumps, redacted) |
| Summary index | `SUMMARY.md` · `metadata.json` |

---

_Generated by YATIM recon.py · 2026-11-07 09:05:03 UTC_
_Evidence gate: CONFIRMED=3 · OBSERVED=0 · SPECULATIVE=0_
