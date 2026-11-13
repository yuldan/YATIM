# Recon Report — `ywh.comptage.zecible.fr`

## Meta

| Field | Value |
|-------|-------|
| Target | https://ywh.comptage.zecible.fr |
| Host | ywh.comptage.zecible.fr |
| Domain | ywh.comptage.zecible.fr |
| Mode | **fast** |
| Started | 2026-11-07 08:55:53 UTC |
| Finished | 2026-11-07 08:55:58 UTC |
| Duration | 4.6s |
| Stages | http, report |
| Threads | 6 |
| Caps | subs=150 paths=40 wayback=2500 js=12 ports=20 |

## AI AGENT BRIEF

> Machine-oriented summary. Full lists follow in each stage section.
> Prefer this file alone; `report.json` has raw stage payloads if needed.

- **target_url**: `https://ywh.comptage.zecible.fr`
- **apex_domain**: `ywh.comptage.zecible.fr`
- **tech_stack**: PHP, YwhModSec
- **waf_cdn**: none
- **subdomain_count**: 0
- **live_subdomain_count**: 0
- **related_hosts_cert**: 0
- **other_sites_count**: 0
- **endpoint_count**: 4
- **sensitive_path_hits**: 0
- **js_secret_count**: 0
- **email_count**: 3
- **open_ports**: []
- **findings**: {'critical': 0, 'high': 0, 'medium': 0, 'low': 0, 'info': 3}
- **evidence_status**: {'CONFIRMED': 3, 'OBSERVED': 0, 'SPECULATIVE': 0}
- **zero_fp_gate**: only `CONFIRMED` (raw HTTP proof) may be claimed as a vulnerability; `SPECULATIVE` requires live verification before reporting
- **artifacts**: report.md · report.json · endpoints.txt · hosts.txt · emails.txt · findings/ (0) · pocs/ (0) · evidence/ (recon_notes + stage dumps) · SUMMARY.md · metadata.json (aggregator)

**Next actions for agent (priority):**

1. No critical/high/medium findings. Proceed to exploit recon on live hosts + interesting paths.

## Summary

- **Tech:** PHP, YwhModSec
- **Subdomains:** 0 · **Live:** 0
- **Related hosts (cert/org):** 0
- **Other sites seen:** 0
- **Endpoints:** 4 · **Path hits:** 0
- **Secrets:** 0 · **Emails:** 3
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

- Status: `200` · Final: `https://ywh.comptage.zecible.fr/`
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

- `robots`: status=404 len=273
- `sitemap`: status=404 len=273
- `security_txt`: status=200 len=1115 preview=`-----BEGIN PGP SIGNED MESSAGE----- Hash: SHA512  Contact: security@zecible.pro Contact: https://www.zecible.fr/contactez`
- `crossdomain`: status=404 len=273
- `favicon`: status=404 len=273
- `humans`: status=404 len=273
- `ads`: status=404 len=273
- `manifest`: status=404 len=273
- `security_root`: status=404 len=273
- set_cookie: `SESSID-YWH-ZECIBLE=cfce28003fb131461e89521d3ddc221f; path=/; domain=.zecible.fr; secure; HttpOnly; SameSite=Lax`
### Cookies
- `{"name": "SESSID-YWH-ZECIBLE", "value": "cfce28003fb131461e89521d3ddc221f", "secure": true, "httponly": true, "samesite": "Lax"}`

### 2. External URLs seen (sample ALL capped store)

- `https://comptage.zecible.fr/`
- `https://matomo.zecible.fr/`
- `https://matomo.zecible.fr/index.php?module=CoreAdminHome&action=optOut&language=fr&fontColor=ffffff&fontSize=11px&fontFamily=arial`
- `https://twitter.com/zecible`
- `https://www.facebook.com/zecible`
- `https://www.linkedin.com/company/zecible/`
- `https://www.zecible.fr/`
- `https://www.zecible.fr/conditions-generales-de-vente`
- `https://www.zecible.fr/contactez-nous`
- `https://www.zecible.fr/creer-un-compte-en-quelques-clics/?mtm_campaign=zcb_cpte_autonome&mtm_source=comptage`
- `https://www.zecible.fr/engagement-et-evolution-des-procedures-zecible-normes-RGPD`
- `https://www.zecible.fr/mentions-legales`
- `https://www.zecible.fr/politique-de-confidentialite/`
- `https://ywh.static.zecible.fr/images/logo_reglementation_optin.png`
- `https://ywh.static.zecible.fr/images/logo_reglementation_rgpd.png`
- `https://ywh.static.zecible.fr/images/ywh/logo_comptage.png`
- `https://ywh.static.zecible.fr/images/ywh/logo_notxt.png`

### 3. Endpoints (ALL from endpoints.txt)

(4 paths — also in endpoints.txt)

- `/b2b`
- `/b2b_decideurs`
- `/b2c`
- `/identification.php`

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

_Generated by YATIM recon.py · 2026-11-07 08:55:58 UTC_
_Evidence gate: CONFIRMED=3 · OBSERVED=0 · SPECULATIVE=0_
