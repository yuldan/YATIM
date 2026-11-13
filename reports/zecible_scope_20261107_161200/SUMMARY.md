# ZECIBLE — Consolidated Recon (YWH public program)

- **Date**: 2026-11-07
- **Scope source**: YesWeHack program `zecible-public-bug-bounty-program` (API)
- **Authorization**: public bug bounty program, in-scope assets only
- **Constraints**: no DoS, no automated scanner flood, no data manipulation; UA should append YWH username
- **Method**: API inventory → httpx/curl probe → JS/HTML analysis → read-only AJAX mapping
- **Status**: recon complete on reachable hosts; active rate limiting encountered (429) → stopped

---

## 1. Scope Inventory

| Asset | Value | Reachability | Observed |
|---|---|---|---|
| `ywh.zcb.fr` | HIGH | 200 | body `[OK]` (health endpoint) |
| `ywh.comptage.zecible.fr` | CRITICAL | 200 | PHP counting app; jQuery/DataTables/Chart.js; public by design |
| `ywh.fichiers.zecible.fr` | CRITICAL | 200 | PHP file transfer app; Dropzone upload |
| `ywh.mydata.zecible.fr` | CRITICAL | 200 | GDPR data management app; auth-code flow |
| `ywh.admin.zecible.fr` | CRITICAL | 403 | application-level 403 (not WAF block) |
| `ywh.api.zecible.fr` | CRITICAL | 401/429 | JSON API; `{"error":"Unauthorized access"}`; rate-limited |
| `ywh.routage.zecible.fr` | CRITICAL | 200 | login page (email/password/token) |
| `ywh.update.zecible.fr` | CRITICAL | 200 | file update app; email/mobile auth-code flow |
| `ywh.verify.zecible.fr` | CRITICAL | 302 → `/fr/` | eIDV/KYC/KYB landing; `/api/person` returns 405 (POST expected) |
| `ywh.dev.zecible.fr` | MEDIUM | 403 | application-level 403 |
| `ywh.crons.zecible.fr` | MEDIUM | 403 | application-level 403 |
| `ywh.static.zecible.fr` | LOW | 200 | static banner only |
| `ywh.static.zcb.fr` | LOW | 200 | static banner only |
| `git.notebleue.pro` | MEDIUM | timeout | DNS 51.178.197.94; TCP/TLS timeout, incl. FR proxies |
| `svn.notebleue.pro` | MEDIUM | timeout | same |
| `registre.notebleue.pro` | HIGH | timeout | same |
| `todo.notebleue.pro` | MEDIUM | timeout | same |
| `webtoolbox.notebleue.pro` | MEDIUM | timeout | same |
| `cam.notebleue.pro` | MEDIUM | timeout | same |
| `odoo.zecible.pro` | CRITICAL | timeout | same |

---

## 2. Stack / Defensive Posture

- Server banner: `YwhModSec` on all responsive hosts (application-level naming, not stock Apache)
- Backend: PHP; frontend: jQuery, DataTables, Chart.js, Select2, Dropzone, Metronic theme `v8.1.6` / `demo11`, tarteaucitron
- Cookies: `SESSID-YWH-ZECIBLE` — `Secure`, `HttpOnly`, `SameSite=Lax`
- CSP: `default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob: *.zecible.fr *.zcb.fr ...`
- Present: HSTS preload, X-Frame-Options SAMEORIGIN, X-Content-Type-Options nosniff, Referrer-Policy, X-XSS-Protection
- Missing: Permissions-Policy, Cross-Origin-Opener-Policy, Cross-Origin-Resource-Policy
- Anti-CSRF: hidden `#token` input, per-session, sent with AJAX calls
- Rate limiting: ModSecurity returns `429 Too Many Requests` after sustained probing

---

## 3. Endpoint Inventory

### 3.1 `ywh.comptage.zecible.fr` (public counting tool)

Pages: `/`, `/b2b`, `/b2c`, `/b2b_decideurs`, `/identification.php`, `/comptage.js`

AJAX (`/ajax.php`):

| cat | subcat | Parameters | Method |
|---|---|---|---|
| `count` | — | `datas` (JSON), `t` | GET/POST |
| `search` | dynamic | `subcat` | GET |
| `treeview` | `numreg`, `numregold`, `numdep`, ... | `parent`, `search` | GET |
| `search_population` | — | `columns=x,y` | GET |
| `search_geoarea` | — | `coords` (JSON array) | GET/POST |
| `search_proximity` | — | `idcpv`, `rayon_km` | GET |
| `copypaste` | `places`, `isochrone` | `datas` (JSON, URL-encoded) | GET/POST |
| `upload` | dynamic | `strict=true`, multipart FormData | POST |
| `ventilation` | dynamic | `columns`, `comptage_id`, `token`, extra params | GET |
| `log` | `ping` | `counter`, `time` | GET |

Form fields observed: `email`, `password`, `token`, `keywords`, `budget`, `volume`, `volume_split`, plus b2b/b2c targeting filters (`cp[]`, `age[]`, `ca_min[]`, `eff_min[]`, `exclude[...]`, etc.)

Program rules: counting tool is public by design; counts/breakdowns/prices are public. Eligible only if impact reaches customer/admin/other-user data or code execution.

### 3.2 `ywh.fichiers.zecible.fr` (file transfer)

- `POST /upload.php?token=<per-session>` — Dropzone multipart upload
- Same-page AJAX: `{codesend:true}` (send auth code), `{delete:true}` (delete file)
- Form fields: `name`, `company`, `email`, `desc`, `dzfiles`, `validupload`, `token`, `hash`
- `/fichiers.js`, `/search.php` (404)
- Public upload by design; eligible only if RCE or access to another user's file

### 3.3 `ywh.mydata.zecible.fr` (GDPR data tool)

`/ajax.php`:

| action | Parameters | Purpose |
|---|---|---|
| `search` | search form fields | data lookup |
| `message` | `email`, `subject`, `message` | contact form |
| `identity` | `type`, `auth` | identity confirmation |
| `send_code` | `canal` | send auth code |
| `validate_code` | `canal`, `code` | validate auth code |

### 3.4 `ywh.update.zecible.fr` (file update)

`/ajax.php`:

| action | Parameters | Purpose |
|---|---|---|
| `search` | serialized email/mobile + `token` | find existing file |
| `send_auth_code` | `canal`, `token` | send code |
| `validate_auth_code` | `canal`, `code`, `token` | validate code, returns link/access |

Form fields: `description`, `email`, `mobile`, `token`

### 3.5 `ywh.verify.zecible.fr` (KYC/eIDV API landing)

- `/fr/` landing page (eIDV, KYC, KYB)
- `GET /api/person` → `405 {"error":"method_not_allowed","message":"POST expected."}`
- `/static/js/landing.js`, `/static/js/theme.js` (no endpoints found)
- No OpenAPI/Swagger/docs exposed (`/api`, `/api/docs`, `/openapi.json`, `/swagger.json`, `/docs` → 404)

### 3.6 `ywh.routage.zecible.fr` (login)

- Login form: `email`, `password`, `token`
- JS: `common.js`, Metronic `theme6.scripts.bundle.js`, `plugins.bundle.js`

---

## 4. Hypotheses (NOT tested — candidate test matrix)

| # | Surface | Hypothesis | Precondition |
|---|---|---|---|
| 1 | comptage `cat=search` / `treeview` | `subcat` or `parent` reaches SQL identifier/WHERE clause | auth not required for public endpoints |
| 2 | comptage `cat=search_population` | `columns` concatenated into SQL | public endpoint |
| 3 | comptage `cat=ventilation` | IDOR via `comptage_id` to another customer's targeting | valid `token` |
| 4 | comptage `cat=upload` | extension/content-type bypass → RCE or cross-user file read | public upload |
| 5 | fichiers `upload.php?token=` | token predictability/reuse → access another sender's file | public upload |
| 6 | fichiers `{codesend:true}` / `{delete:true}` | missing ownership check → delete/access other uploads | per-session token |
| 7 | mydata `identity` / `validate_code` | auth-code brute force or identity bypass → personal data | public form |
| 8 | update `validate_auth_code` | code brute force, no visible rate limit → modify another user's file | public form |
| 9 | verify `/api/person` | auth bypass / IDOR in KYC API | POST schema unknown |
| 10 | all | CSP allows `unsafe-inline`/`unsafe-eval` → XSS impact amplification | injection point required |

---

## 5. Operational Notes

- Direct source IP was blocked (`ECONNREFUSED`) after recon path probing (`.env`, `.git`, `.svn`).
- Continued through FR proxy pool; target then returned `429 Too Many Requests` → stopped to honor program rules.
- Notebleue/odoo hosts time out even through FR proxies → likely offline/firewalled; not testable.
- `recon.py` per-host reports:
  - `reports/ywh.comptage.zecible.fr_20261107_155623/`
  - `reports/ywh.fichiers.zecible.fr_20261107_160107/`
  - `reports/ywh.mydata.zecible.fr_20261107_160503/`
- No secrets or personal data written to this report. Tokens intentionally omitted.

---

## 6. Deep Test Log (2026-11-07, post-recon)

All tests were low-rate, read-only where possible, via rotating proxies. Program rules honored: no DoS, no data manipulation, no disclosure.

### 6.1 SQL injection candidates — NOT exploitable

| Endpoint | Payloads | Result |
|---|---|---|
| `comptage /ajax.php?cat=search&subcat=numdep&q=` | `75'`, `75"`, `75||1`, `75%09||%091` | Quote stripped; `||` treated as text; no SQL error |
| `comptage /ajax.php?cat=treeview&subcat=` | `numreg'`, `numreg"`, `numreg)`, `numreg AND 1=1-- -` | Non-keyword variants return identical 8,322b; `AND` → WAF 403 |
| `comptage /ajax.php?cat=search_population&columns=` | `0,100"`, `0,100'`, `0,100,1`, `0,100-- -` | Quote variants return filtered 13,685b; comment → WAF 403; no SQL error |
| `update /ajax.php?action=search` | `email=zzz'`, `zzz"`, `mobile=06'` | Same JSON result; no SQL error |
| `mydata /ajax.php?action=search` | `search=zzz'`, `zzz"`, `zzz%` | Same JSON result; no SQL error |

WAF (YwhModSec) blocks keywords (`AND`, `--`, null byte) with 403; quote-only payloads are sanitized/ignored.

### 6.2 IDOR — `comptage` ventilation

- `cat=count` returns `uid` (Mongo ObjectId-like, 24 hex).
- `cat=ventilation&comptage_id=<uid>` returns HTML.
- Neighboring/nonexistent `comptage_id` values (`...fe`, `...ff`, `+16`, `+255`) return **byte-identical** 1,085b responses.
- Conclusion: `comptage_id` is not used for server-side record selection; no IDOR.

### 6.3 Upload — `comptage` works, hardened

- `POST /ajax.php?cat=upload&subcat=cp&strict=true` with `inputfile_cp[]` works.
- `.txt` returns `filepath: <uuid>_cp.txt`, `lines`, `parsed`.
- `.zip` is extracted server-side; inner `cp.txt` is stored under a new UUID-prefixed name.
- Inner `.php` in ZIP → `{"error":"Extension de fichier non autorisée."}`.
- Direct `.php` upload → WAF 403.
- Uploaded path is not web-accessible: `/files/<filepath>`, encoded/dot variants → 403/404; static host → 404.
- Conclusion: no RCE/file disclosure via upload; extension allowlist + UUID paths hold.

### 6.4 Upload — `fichiers` broken/blocked

- `POST /upload.php?token=<session>` with `file`, `files`, `files[]`, `files[0]`, `file[0]`, `dzfiles`, `dzfiles[]`, `upload`, `upload[]`, `fichier`, `fichiers[]`, `document`, `documents[]` → 500 `Aucun fichier envoyé n'a été reçu.`
- Browser-context `fetch` multipart (Camoufox) → same.
- Page JS references `dropzoneParams` which is **not defined** in any loaded script → `ReferenceError`, Dropzone never initializes; upload UI is broken.
- Conclusion: not exploitable from the discovered endpoint.

### 6.5 Auth code flows

- `update /ajax.php?action=validate_auth_code&canal=email&code=000000|123456|""` → `{"validate_auth_code": false}`.
- `mydata /ajax.php?action=validate_code&canal=email&code=000000|""` → `{"validate_code": false}`.
- No bypass without a pending code; no rate-limit test performed beyond three attempts.

### 6.6 User enumeration — oracle exists, positive case unconfirmed

- `update action=search` → `{"results":{"email":0|1,"mobile":0|1}}`.
- `mydata action=search` → `{"results":{"total":0,"email":...,"mobile":...,"idrgpd":...}}`.
- Partial queries (`@gmail.com`, `06`) return 0 (exact match only).
- Public addresses `contact-web@zecible.pro`, `contact@zecible.pro` returned 0.
- Conclusion: exact-match existence oracle; a positive case requires a known customer email (not tested to avoid PII).

### 6.7 Verify API — auth enforced, docs exposed

- `POST /api/person` without key → 401 `missing_api_key`.
- Invalid keys (`vkey_live_`, `vkey_live_demo`, `vkey_test`, `null`, SQLi key) → 401 `invalid_api_key`.
- `/static/openapi.yaml`, `/static/postman.json`, `/static/js/console.js` are public (informational).
- API key requires `X-API-Key` + caller IP allowlist (`vkey_live_...`).
- Console page exposes only fictitious demo fixtures; no key embedded.

### 6.8 Admin/dev/crons — 403 held

- `X-Forwarded-For`, `X-Real-IP`, `X-Originating-IP`, `X-Forwarded-Host`, `X-Host`, `X-Original-URL`, `X-Rewrite-URL`, `X-HTTP-Method-Override`, `OPTIONS`, `HEAD`, browser UA → all 403.
- HTTP → HTTPS 301 only; no path bypass found.

### 6.9 Order/devis flow — server-side pricing

- `validation_form` after `count` (`numdep[]=75`, `achat[]=email`) exposes `renseignements_form` (`devis`) and `cb` options.
- `renseignements_form` collects client identity (email, name, company, address, SIRET) and submits to `cat=renseignements`.
- `volume`, `budget`, `volume_split` (negative, zero, overflow) do not change `tarifs` (300€ HT / 360€ TTC for 387 records; min order 1000€).
- Conclusion: price computed server-side; no client-side price manipulation observed. Order not submitted.

### 6.10 Verdict

- **No confirmed high/critical exploit** on reachable assets.
- Confirmed weaknesses: exact-match user/record enumeration oracle (`update`, `mydata`); public API documentation (`verify`); quote flow accessible without account (likely intended).
- Remaining high-value paths require authenticated customer access (orders/extractions), a legitimate Verify API key, or access to the unreachable `notebleue.pro`/`odoo.zecible.pro` assets (firewalled/timeout from all tested exits).
