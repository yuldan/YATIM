---
name: waf-cloudflare
description: Cloudflare WAF + Bot Management bypass — managed ruleset quirks, cf-clearance capture, Turnstile vs bot-fight-mode distinction, TLS/JA3 mimicry via curl_cffi, header-order + cookie persist ladder. Use when Server: cloudflare, cf-ray / __cf_bm / cf_clearance cookies, 403 with cloudflare ray-id body, or JS challenge / Turnstile widget.
sources: cloudflare_docs, hackerone_public, portswigger_research, tls_fingerprint_research
report_count: 15
---

## Fingerprint (confirm CF, not origin)

- Headers: `server: cloudflare`, `cf-ray:`, `cf-cache-status:`, set-cookie `__cf_bm`.
- Body: `attention required | cloudflare` + `ray id` / error 1020 (access denied rule).
- Managed-rule block = 403 + `cf-ray`; bot-fight = challenge/JS redirect; Turnstile = widget iframe.

## Ladder R1→R4 (stop at first pass; pass = 200 + 0 block-marks)

1. **R1 header hygiene:** real Chrome UA + `Accept-Language` + `Sec-CH-UA` + `Referer` same-origin; single retry with jitter. Fixes ~30% false-bot blocks.
2. **R2 TLS mimicry:** `curl_cffi` impersonate `chrome131` — CF fingerprints JA3; `requests` JA3 is python-typical and flagged. Never tune payload before fixing TLS.
3. **R3 cookie persist:** keep `__cf_bm`/`cf_clearance` jar across requests; solve challenge once (browser, 1x), export clearance cookie, reuse in HTTP. Clearance theft from own session only.
4. **R4 payload-side (only if R1–R3 pass baseline but SQLi string still 403):** inline comments `/**/`, `%09`, case-mix, versioned comments — CF managed rules are signature-heavy on `UNION SELECT` literal; break the literal, not the logic.

## SQLi-through-CF specifics

- CF decodes once: single-encoded `%55NION` blocked, double `%2555NION` often passes to origin double-decoding. Verify backend actually double-decodes (differential!) — else it's a WAF-echo false positive.
- JSON body to origin that only inspects `application/json` for classic patterns: try `text/plain` content-type with same JSON (origin still parses, CF rule skipped).
- Header vectors (`X-Forwarded-For`, `User-Agent`) land in log-queries behind CF — CF inspects them less than params.

## Rate discipline

CF counts per-IP + per-ray: 1-2 rps, jitter, backoff 60-300s on 429/1015 (rate limit). Rotate egress only after backoff fails twice.

## Evidence

SOLID = same payload 403-with-ray-id vs 200-differential pair + rule-id if leaked (`::CAPTCHA`/`::BLOCK`). Report both samples with ray ids.
