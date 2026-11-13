---
name: waf-f5
description: F5 BIG-IP ASM/Advanced WAF bypass — policy-builder (automatic vs manual) distinction, staging-period gaps, parameter-level enforcement vs wildcard entities, evasion via encoding layers ASM normalizes differently. Use on BigIP/F5 cookies (BIGipServer*), 403 with "The requested URL was rejected" + support ID, X-WAF-Event headers.
sources: f5_docs, hackerone_public, waf_bypass_community
report_count: 8
---

## Fingerprint

- `BIGipServer*` cookies; block page `The requested URL was rejected. Please consult with your administrator` + support ID.
- Staging mode = blocks logged, not enforced — test with blatant payload; 200 means staging (attack freely, note policy as monitor).

## Gaps

1. **Wildcard entities:** manually-defined params are strict; `*` wildcard params use generic checks — move injection to least-defined param (fuzz each param with `'` alone, pick the quiet one).
2. **Encoding layers:** ASM decodes in fixed order — double-encode + `%u00xx` unicode variants slip when policy expects single layer. Confirm backend differential.
3. **XML/JSON content-type:** policy built for form-encoded may barely cover `application/json` / `text/xml` — same sink via JSON body often uninspected. Backend framework usually parses both.
4. **HTTP/2 + header case:** `x-forwarded-for` vs `X-Forwarded-For` enforced differently on some builds — test case variants for header-sink paths.
5. **Length:** overlong param values (>policy length) may bypass check and still reach backend truncated — test boundary lengths.

## Evidence

SOLID = support-ID block sample vs passed-variant differential on the SAME param (or documented param-move with sink proof). Include staging-vs-enforced verdict explicitly.
