---
name: waf-imperva
description: Imperva/Incapsula bypass — incap_ses/js-challenge cookie flow, AJAX-fingerprint gaps, param-name allowlisting quirks, RU (recently used) session reuse. Use on incap_ses_* / visid_incap cookies, 403 with Incapsula incident ID, X-Iinfo header.
sources: imperva_docs, hackerone_public, cdn_bypass_research
report_count: 8
---

## Fingerprint

- Cookies `incap_ses_*`, `visid_incap_*`; `X-Iinfo`, `X-CDN: Incapsula`; block page with incident ID + `Request unsuccessful. Incapsula incident ID`.
- JS challenge sets cookies then 302s — HTTP client without jar loops forever (looks like "site down", actually challenge).

## Playbook

1. **Jar discipline:** persist cookies across ALL requests; complete one challenge (real browser once) then reuse `incap_ses` in HTTP for hours.
2. **AJAX path:** `X-Requested-With: XMLHttpRequest` endpoints often carry looser rules than page loads (rule profile per content-type) — probe API variant of same function.
3. **Param rename:** Incapsula rules key on param names in learned-allowlist mode — new/rare param (`x2=`) with same backend sink may be unprofiled. Confirm sink via differential, don't assume.
4. **Chunked/encoded:** single-encode blocked → double-encode test; `/**/ ` + `%0a` mix.
5. **Origin hunt (parallel):** Imperva hides origin — crt.sh + cert + DNS history + header-diff for direct-IP (see recon skill). Direct origin = no WAF at all. Verify ownership/scope before touching origin IP.

## Evidence

SOLID = incident-ID block vs cookied-session passed differential, or direct-origin differential with origin-proof (cert/header match). Never present origin findings without the origin-proof step.
