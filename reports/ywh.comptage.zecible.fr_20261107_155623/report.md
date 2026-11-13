# Recon Report — `ywh.comptage.zecible.fr`

## Meta

| Field | Value |
|-------|-------|
| Target | https://ywh.comptage.zecible.fr |
| Host | ywh.comptage.zecible.fr |
| Domain | ywh.comptage.zecible.fr |
| Mode | **fast** |
| Started | 2026-11-07 08:56:23 UTC |
| Finished | 2026-11-07 08:58:00 UTC |
| Duration | 97.1s |
| Stages | http, dns, cert, probe, paths, robots, js, wayback, emails, methods, quick, ai, api, report |
| Threads | 6 |
| Caps | subs=150 paths=40 wayback=2500 js=12 ports=20 |

## AI AGENT BRIEF

> Machine-oriented summary. Full lists follow in each stage section.
> Prefer this file alone; `report.json` has raw stage payloads if needed.

- **target_url**: `https://ywh.comptage.zecible.fr`
- **apex_domain**: `ywh.comptage.zecible.fr`
- **tech_stack**: PHP, YwhModSec
- **waf_cdn**: none
- **subdomain_count**: 1
- **live_subdomain_count**: 0
- **related_hosts_cert**: 0
- **other_sites_count**: 0
- **endpoint_count**: 11
- **sensitive_path_hits**: 5
- **js_secret_count**: 0
- **email_count**: 3
- **open_ports**: []
- **findings**: {'critical': 0, 'high': 0, 'medium': 0, 'low': 5, 'info': 6}
- **evidence_status**: {'CONFIRMED': 5, 'OBSERVED': 3, 'SPECULATIVE': 3}
- **zero_fp_gate**: only `CONFIRMED` (raw HTTP proof) may be claimed as a vulnerability; `SPECULATIVE` requires live verification before reporting
- **artifacts**: report.md · report.json · endpoints.txt · hosts.txt · emails.txt · findings/ (5) · pocs/ (0) · evidence/ (recon_notes + stage dumps) · SUMMARY.md · metadata.json (aggregator)

**Next actions for agent (priority):**

1. No critical/high/medium findings. Proceed to exploit recon on live hosts + interesting paths.

## Summary

- **Tech:** PHP, YwhModSec
- **Subdomains:** 1 · **Live:** 0
- **Related hosts (cert/org):** 0
- **Other sites seen:** 0
- **Endpoints:** 11 · **Path hits:** 5
- **Secrets:** 0 · **Emails:** 3
- **Open ports:** none in top list
- **Findings:** low=5, info=6

## Findings

### Overview

| # | Severity | Evidence | Stage | Title | File |
|---|----------|----------|-------|-------|------|
| 1 | `low` | `CONFIRMED` | paths | Path /.env → 403 (276b) | `findings/[LOW]_path_env_403_276b.md` |
| 2 | `low` | `CONFIRMED` | paths | Path /.git/HEAD → 403 (276b) | `findings/[LOW]_path_git_head_403_276b.md` |
| 3 | `low` | `CONFIRMED` | paths | Path /.git/config → 403 (276b) | `findings/[LOW]_path_git_config_403_276b.md` |
| 4 | `low` | `CONFIRMED` | paths | Path /.gitignore → 403 (276b) | `findings/[LOW]_path_gitignore_403_276b.md` |
| 5 | `low` | `CONFIRMED` | paths | Path /.svn/entries → 403 (276b) | `findings/[LOW]_path_svn_entries_403_276b.md` |
| 6 | `info` | `SPECULATIVE` | http | Missing security header: permissions-policy | — |
| 7 | `info` | `SPECULATIVE` | http | Missing security header: cross-origin-opener-policy | — |
| 8 | `info` | `SPECULATIVE` | http | Missing security header: cross-origin-resource-policy | — |
| 9 | `info` | `OBSERVED` | cert | Cert validity: 2026-10-28T08:46:35+00:00 → 2027-01-26T08:46:34+00:00 | — |
| 10 | `info` | `OBSERVED` | cert | Cert SAN hosts: 1 (related/other sites enumerated) | — |
| 11 | `info` | `OBSERVED` | emails | Emails harvested: 3 | — |

### Grouped by severity

#### LOW (5)
- (paths) [CONFIRMED] Path /.env → 403 (276b)
- (paths) [CONFIRMED] Path /.git/HEAD → 403 (276b)
- (paths) [CONFIRMED] Path /.git/config → 403 (276b)
- (paths) [CONFIRMED] Path /.gitignore → 403 (276b)
- (paths) [CONFIRMED] Path /.svn/entries → 403 (276b)

#### INFO (6)
- (http) [SPECULATIVE] Missing security header: permissions-policy
- (http) [SPECULATIVE] Missing security header: cross-origin-opener-policy
- (http) [SPECULATIVE] Missing security header: cross-origin-resource-policy
- (cert) [OBSERVED] Cert validity: 2026-10-28T08:46:35+00:00 → 2027-01-26T08:46:34+00:00
- (cert) [OBSERVED] Cert SAN hosts: 1 (related/other sites enumerated)
- (emails) [OBSERVED] Emails harvested: 3

### Evidence blocks (raw HTTP)

> **Zero-False-Positive Gate** — `CONFIRMED` = raw HTTP request/response proof captured.
> `OBSERVED` = reproducible stage output (status/header/port) without full raw capture.
> `SPECULATIVE` = heuristic match; verify live before reporting.
> CVSS/CWE values are `[STUB]` — recalculate with program scope before submission.

#### [1] LOW — Path /.env → 403 (276b)

| Field | Value |
|-------|-------|
| Evidence status | **CONFIRMED** |
| CWE | CWE-284 |
| CVSS v3.1 | 5.3 [STUB] |
| Stage | `paths` |
| Endpoint | `https://ywh.comptage.zecible.fr/.env` |
| Finding file | `findings/[LOW]_path_env_403_276b.md` |

**Step-by-step repro:**

1. `python recon.py --target https://ywh.comptage.zecible.fr --stages paths,report`
2. `curl -sk -D- https://ywh.comptage.zecible.fr/.env | head -40`

**Raw HTTP Request**

```http
GET /.env HTTP/1.1
Host: ywh.comptage.zecible.fr
User-Agent: Mozilla/5.0 (compatible; YATIM-Security-Auditor/1.0; YesWeHa
Accept: */*
```

**Raw HTTP Response**

```http
HTTP/1.1 403 Forbidden
Date: Sat, 07 Nov 2026 08:56:31 GMT
Server: YwhModSec
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
X-Frame-Options: sameorigin
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
X-XSS-Protection: 1; mode=block
Expect-CT: max-age=0
Cache-Control: no-cache
Expires: 0
Feature-Policy: accelerometer 'none'; autoplay 'none'; camera 'none'; encrypted-media 'none'; fullscreen 'self'; geolocation 'none'; gyroscope 'none'; magnetometer 'none'; microphone 'none'; midi 'none'; payment 'none'; picture-in-picture 'none'; sync-xhr 'none'; usb 'none';
Content-Security-Policy: default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob: *.zecible.fr *.zcb.fr *.google-analytics.com *.googleapis.com *.gstatic.com *.google.com *.googletagmanager.com *.matomo.cloud *.doubleclick.net *.google.com *.google.fr;
Content-Length: 276
Keep-Alive: timeout=3
Connection: Keep-Alive
Content-Type: text/html; charset=iso-8859-1

<!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 2.0//EN">
<html><head>
<title>403 Forbidden</title>
</head><body>
<h1>Forbidden</h1>
<p>You don't have permission to access this resource.</p>
<hr>
<address>YwhModSec Server at ywh.comptage.zecible.fr Port 443</address>
</body></html>

```

**Remediation:** Remove or auth-gate the resource; deny at reverse proxy; rotate any credentials found inside; scan history/CDN copies.

#### [2] LOW — Path /.git/HEAD → 403 (276b)

| Field | Value |
|-------|-------|
| Evidence status | **CONFIRMED** |
| CWE | CWE-284 |
| CVSS v3.1 | 5.3 [STUB] |
| Stage | `paths` |
| Endpoint | `https://ywh.comptage.zecible.fr/.git/HEAD` |
| Finding file | `findings/[LOW]_path_git_head_403_276b.md` |

**Step-by-step repro:**

1. `python recon.py --target https://ywh.comptage.zecible.fr --stages paths,report`
2. `curl -sk -D- https://ywh.comptage.zecible.fr/.git/HEAD | head -40`

**Raw HTTP Request**

```http
GET /.git/HEAD HTTP/1.1
Host: ywh.comptage.zecible.fr
User-Agent: Mozilla/5.0 (compatible; YATIM-Security-Auditor/1.0; YesWeHa
Accept: */*
```

**Raw HTTP Response**

```http
HTTP/1.1 403 Forbidden
Date: Sat, 07 Nov 2026 08:56:30 GMT
Server: YwhModSec
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
X-Frame-Options: sameorigin
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
X-XSS-Protection: 1; mode=block
Expect-CT: max-age=0
Cache-Control: no-cache
Expires: 0
Feature-Policy: accelerometer 'none'; autoplay 'none'; camera 'none'; encrypted-media 'none'; fullscreen 'self'; geolocation 'none'; gyroscope 'none'; magnetometer 'none'; microphone 'none'; midi 'none'; payment 'none'; picture-in-picture 'none'; sync-xhr 'none'; usb 'none';
Content-Security-Policy: default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob: *.zecible.fr *.zcb.fr *.google-analytics.com *.googleapis.com *.gstatic.com *.google.com *.googletagmanager.com *.matomo.cloud *.doubleclick.net *.google.com *.google.fr;
Content-Length: 276
Keep-Alive: timeout=3
Connection: Keep-Alive
Content-Type: text/html; charset=iso-8859-1

<!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 2.0//EN">
<html><head>
<title>403 Forbidden</title>
</head><body>
<h1>Forbidden</h1>
<p>You don't have permission to access this resource.</p>
<hr>
<address>YwhModSec Server at ywh.comptage.zecible.fr Port 443</address>
</body></html>

```

**Remediation:** Remove or auth-gate the resource; deny at reverse proxy; rotate any credentials found inside; scan history/CDN copies.

#### [3] LOW — Path /.git/config → 403 (276b)

| Field | Value |
|-------|-------|
| Evidence status | **CONFIRMED** |
| CWE | CWE-284 |
| CVSS v3.1 | 5.3 [STUB] |
| Stage | `paths` |
| Endpoint | `https://ywh.comptage.zecible.fr/.git/config` |
| Finding file | `findings/[LOW]_path_git_config_403_276b.md` |

**Step-by-step repro:**

1. `python recon.py --target https://ywh.comptage.zecible.fr --stages paths,report`
2. `curl -sk -D- https://ywh.comptage.zecible.fr/.git/config | head -40`

**Raw HTTP Request**

```http
GET /.git/config HTTP/1.1
Host: ywh.comptage.zecible.fr
User-Agent: Mozilla/5.0 (compatible; YATIM-Security-Auditor/1.0; YesWeHa
Accept: */*
```

**Raw HTTP Response**

```http
HTTP/1.1 403 Forbidden
Date: Sat, 07 Nov 2026 08:56:31 GMT
Server: YwhModSec
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
X-Frame-Options: sameorigin
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
X-XSS-Protection: 1; mode=block
Expect-CT: max-age=0
Cache-Control: no-cache
Expires: 0
Feature-Policy: accelerometer 'none'; autoplay 'none'; camera 'none'; encrypted-media 'none'; fullscreen 'self'; geolocation 'none'; gyroscope 'none'; magnetometer 'none'; microphone 'none'; midi 'none'; payment 'none'; picture-in-picture 'none'; sync-xhr 'none'; usb 'none';
Content-Security-Policy: default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob: *.zecible.fr *.zcb.fr *.google-analytics.com *.googleapis.com *.gstatic.com *.google.com *.googletagmanager.com *.matomo.cloud *.doubleclick.net *.google.com *.google.fr;
Content-Length: 276
Keep-Alive: timeout=3
Connection: Keep-Alive
Content-Type: text/html; charset=iso-8859-1

<!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 2.0//EN">
<html><head>
<title>403 Forbidden</title>
</head><body>
<h1>Forbidden</h1>
<p>You don't have permission to access this resource.</p>
<hr>
<address>YwhModSec Server at ywh.comptage.zecible.fr Port 443</address>
</body></html>

```

**Remediation:** Remove or auth-gate the resource; deny at reverse proxy; rotate any credentials found inside; scan history/CDN copies.

#### [4] LOW — Path /.gitignore → 403 (276b)

| Field | Value |
|-------|-------|
| Evidence status | **CONFIRMED** |
| CWE | CWE-284 |
| CVSS v3.1 | 5.3 [STUB] |
| Stage | `paths` |
| Endpoint | `https://ywh.comptage.zecible.fr/.gitignore` |
| Finding file | `findings/[LOW]_path_gitignore_403_276b.md` |

**Step-by-step repro:**

1. `python recon.py --target https://ywh.comptage.zecible.fr --stages paths,report`
2. `curl -sk -D- https://ywh.comptage.zecible.fr/.gitignore | head -40`

**Raw HTTP Request**

```http
GET /.gitignore HTTP/1.1
Host: ywh.comptage.zecible.fr
User-Agent: Mozilla/5.0 (compatible; YATIM-Security-Auditor/1.0; YesWeHa
Accept: */*
```

**Raw HTTP Response**

```http
HTTP/1.1 403 Forbidden
Date: Sat, 07 Nov 2026 08:56:31 GMT
Server: YwhModSec
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
X-Frame-Options: sameorigin
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
X-XSS-Protection: 1; mode=block
Expect-CT: max-age=0
Cache-Control: no-cache
Expires: 0
Feature-Policy: accelerometer 'none'; autoplay 'none'; camera 'none'; encrypted-media 'none'; fullscreen 'self'; geolocation 'none'; gyroscope 'none'; magnetometer 'none'; microphone 'none'; midi 'none'; payment 'none'; picture-in-picture 'none'; sync-xhr 'none'; usb 'none';
Content-Security-Policy: default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob: *.zecible.fr *.zcb.fr *.google-analytics.com *.googleapis.com *.gstatic.com *.google.com *.googletagmanager.com *.matomo.cloud *.doubleclick.net *.google.com *.google.fr;
Content-Length: 276
Keep-Alive: timeout=3
Connection: Keep-Alive
Content-Type: text/html; charset=iso-8859-1

<!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 2.0//EN">
<html><head>
<title>403 Forbidden</title>
</head><body>
<h1>Forbidden</h1>
<p>You don't have permission to access this resource.</p>
<hr>
<address>YwhModSec Server at ywh.comptage.zecible.fr Port 443</address>
</body></html>

```

**Remediation:** Remove or auth-gate the resource; deny at reverse proxy; rotate any credentials found inside; scan history/CDN copies.

#### [5] LOW — Path /.svn/entries → 403 (276b)

| Field | Value |
|-------|-------|
| Evidence status | **CONFIRMED** |
| CWE | CWE-284 |
| CVSS v3.1 | 5.3 [STUB] |
| Stage | `paths` |
| Endpoint | `https://ywh.comptage.zecible.fr/.svn/entries` |
| Finding file | `findings/[LOW]_path_svn_entries_403_276b.md` |

**Step-by-step repro:**

1. `python recon.py --target https://ywh.comptage.zecible.fr --stages paths,report`
2. `curl -sk -D- https://ywh.comptage.zecible.fr/.svn/entries | head -40`

**Raw HTTP Request**

```http
GET /.svn/entries HTTP/1.1
Host: ywh.comptage.zecible.fr
User-Agent: Mozilla/5.0 (compatible; YATIM-Security-Auditor/1.0; YesWeHa
Accept: */*
```

**Raw HTTP Response**

```http
HTTP/1.1 403 Forbidden
Date: Sat, 07 Nov 2026 08:56:31 GMT
Server: YwhModSec
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
X-Frame-Options: sameorigin
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
X-XSS-Protection: 1; mode=block
Expect-CT: max-age=0
Cache-Control: no-cache
Expires: 0
Feature-Policy: accelerometer 'none'; autoplay 'none'; camera 'none'; encrypted-media 'none'; fullscreen 'self'; geolocation 'none'; gyroscope 'none'; magnetometer 'none'; microphone 'none'; midi 'none'; payment 'none'; picture-in-picture 'none'; sync-xhr 'none'; usb 'none';
Content-Security-Policy: default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob: *.zecible.fr *.zcb.fr *.google-analytics.com *.googleapis.com *.gstatic.com *.google.com *.googletagmanager.com *.matomo.cloud *.doubleclick.net *.google.com *.google.fr;
Content-Length: 276
Keep-Alive: timeout=3
Connection: Keep-Alive
Content-Type: text/html; charset=iso-8859-1

<!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 2.0//EN">
<html><head>
<title>403 Forbidden</title>
</head><body>
<h1>Forbidden</h1>
<p>You don't have permission to access this resource.</p>
<hr>
<address>YwhModSec Server at ywh.comptage.zecible.fr Port 443</address>
</body></html>

```

**Remediation:** Remove or auth-gate the resource; deny at reverse proxy; rotate any credentials found inside; scan history/CDN copies.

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
- set_cookie: `SESSID-YWH-ZECIBLE=e16b9096264fc70beead52fa30f6aeff; path=/; domain=.zecible.fr; secure; HttpOnly; SameSite=Lax`
### Cookies
- `{"name": "SESSID-YWH-ZECIBLE", "value": "e16b9096264fc70beead52fa30f6aeff", "secure": true, "httponly": true, "samesite": "Lax"}`

### 2. TLS Certificate

- **Issuer:** CN=YE2,O=Let's Encrypt,C=US
- **Subject:** CN=ywh.comptage.zecible.fr
- **Validity:** 2026-10-28T08:46:35+00:00 → 2027-01-26T08:46:34+00:00

### SAN names (ALL 1)

- `ywh.comptage.zecible.fr`

### Related / other sites from cert (0)

_ (empty)_

### 3. DNS

| Type | Values |
|------|--------|
| A | `51.91.55.194` |
| RESOLVED | `51.91.55.194` |

### 4. Live Subdomains (ALL)

Tool: `None` · Live: **0**

_No live hosts returned (all down or probe skipped)._

### 5. Combined hosts.txt (ALL)

(1 hosts — also written to hosts.txt)

- `ywh.comptage.zecible.fr`

### 6. Sensitive Paths

Probed: 40 · Interesting hits: **5**

| Status | Path | Size | Type | Location |
|--------|------|------|------|----------|
| 403 | `/.env` | 276 | text/html; charset=iso-8859-1 |  |
| 403 | `/.git/HEAD` | 276 | text/html; charset=iso-8859-1 |  |
| 403 | `/.git/config` | 276 | text/html; charset=iso-8859-1 |  |
| 403 | `/.gitignore` | 276 | text/html; charset=iso-8859-1 |  |
| 403 | `/.svn/entries` | 276 | text/html; charset=iso-8859-1 |  |

### 7. Wayback Surface

- Archived: 12 · params unique: 4
- Param URLs: 7 · Interesting: 0
- Other hosts: 0

### Query params (ALL unique 4)

`cat`, `counter`, `subcat`, `time`

### URLs with params (7)

- `https://ywh.comptage.zecible.fr/ajax.php?cat=log&subcat=ping&counter=0&time=1791453261617`
- `https://ywh.comptage.zecible.fr/comptage.js?t=1714056072`
- `https://ywh.comptage.zecible.fr/comptage.js?t=1745489415`
- `https://ywh.comptage.zecible.fr/comptage.js?t=1772441824`
- `https://ywh.comptage.zecible.fr/comptage.js?t=1791370185`
- `https://ywh.comptage.zecible.fr/comptage.js?t=1791468365`
- `https://ywh.comptage.zecible.fr/comptage.js?t=1791799135`

### 8. HTTP Methods / WAF

- OPTIONS: `null`
- TRACE: `ERR` · WAF block hint: `False`

### 9. Emails / Social (ALL)

### Emails (3)

- `contact-web@zecible.pro`
- `email@exemple.com`
- `security@zecible.pro`

### Social (3)

- https://twitter.com/zecible
- https://www.facebook.com/zecible
- https://www.linkedin.com/company/zecible/

### 10. External URLs seen (sample ALL capped store)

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

### 11. Endpoints (ALL from endpoints.txt)

(11 paths — also in endpoints.txt)

- `/`
- `/.env`
- `/.git/HEAD`
- `/.git/config`
- `/.gitignore`
- `/.svn/entries`
- `/b2b`
- `/b2b_decideurs`
- `/b2c`
- `/comptage.js`
- `/identification.php`

## Artifacts

| Artifact | Path |
|----------|------|
| Full report | `report.md` |
| Machine JSON | `report.json` (redacted) |
| Endpoints | `endpoints.txt` |
| Hosts | `hosts.txt` |
| Emails | `emails.txt` |
| Findings | `findings/` (5) |
| PoCs | `pocs/` (0) |
| Evidence | `evidence/` (recon_notes + stage dumps, redacted) |
| Summary index | `SUMMARY.md` · `metadata.json` |

---

_Generated by YATIM recon.py · 2026-11-07 08:58:00 UTC_
_Evidence gate: CONFIRMED=5 · OBSERVED=3 · SPECULATIVE=3_
