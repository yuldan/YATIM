---
name: waf-sucuri-wordfence
description: Sucuri + Wordfence (WordPress-layer WAF) bypass — plugin-rule signatures, logged-in vs anonymous rule profiles, admin-ajax action routing gaps, REST vs admin-ajax coverage differences. Use on WordPress targets with x-sucuri-id / wordfence blocking pages, wfBypass User-Agent quirks, Sucuri cloudproxy headers.
sources: wordfence_docs, sucuri_docs, wp_bounty_writeups, hackerone_public
report_count: 10
---

## Fingerprint

- Sucuri: `x-sucuri-id`, `x-sucuri-cache`, block page "Access Denied - Sucuri".
- Wordfence: `wordfence` block HTML, `wfvt_` cookies; WAF in plugin (PHP) vs extended-protection (.user.ini auto_prepend) — extended covers earlier.
- Learning mode / "allowlisted admin" = logged-in admins skip most rules.

## Gaps

1. **Auth profile:** test payload anonymous AND low-priv authenticated — Wordfence default skips heavy rules for logged-in users; subscriber-session + IDOR-shaped SQLi is the classic combo.
2. **admin-ajax vs REST:** rules tuned per entry point — same sink via `admin-ajax.php?action=X` vs `/wp-json/...` may differ in coverage. Probe both.
3. **Chunked action params:** `action=legit&_ajax_nonce=...` wrapper with injection in secondary field — signatures key on known-bad param names, backend reads all.
4. **Case/encode:** Wordfence signatures are literal-heavy — `/**/` + case-mix + `CHAR()` breaks most; Sucuri cloud rules similar to ModSecurity set (reuse waf-modsecurity ladder).
5. **XMLRPC / oEmbed paths:** legacy endpoints (`xmlrpc.php`, oEmbed proxy) often outside tuned rules — route confusion + injection there (pairs with wp-tools skill).

## Evidence

SOLID = anonymous-block vs authed-pass differential (with session role stated), or entry-point A-block vs B-pass with shared sink proof. State WAF mode (plugin vs extended) in report.
