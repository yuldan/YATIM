---
name: waf-battery
description: Vendor-agnostic WAF battery protocol — ordered 12-step sequence (detect → baseline → per-param isolate → tamper ladder → header/method rotation → session-profile swap → verdict), scoring matrix, stop rules. Use FIRST on any 403-walled target to pick the right vendor skill instead of guessing.
sources: portswigger_research, owasp_waf_testing, hackerone_public
report_count: 12
---

## Battery order (never skip steps)

1. Baseline legit request (status/len/ms) — everything compares to this.
2. Single-quote per param, one at a time — which param is inspected? (quiet param = sink candidate).
3. `UNION SELECT` literal — vendor fingerprint from block page/headers.
4. Route to vendor skill (cloudflare/modsecurity/aws/akamai/imperva/f5/sucuri-wordfence).
5. Vendor ladder (skill steps) — max 10 min per vendor.
6. Cross-cutting: header vectors, method swap, content-type swap, HTTP/2.
7. Session profiles: anon / low-priv / mobile-UA / warmed (akamai-style).
8. Verdict + evidence pair.

## Scoring matrix (per variant)

| Variant | Status | LenΔ | ms | Verdict |
|---|---|---|---|---|
| baseline | 200 | 0 | 120 | ref |
| `'` raw | 403 | big | 90 | WAF-block (vendor?) |
| `/**/` tamper | 200 | small | 130 | PASS → differential next |
| TRUE/FALSE after pass | 200/200 | Δ≠0 | ~ | INJECTABLE |

No verdict without TRUE/FALSE pair. WAF-pass ≠ injectable; injectable needs backend differential.

## Stop rules

- 3 vendor ladders fail → mark WAF-HARD, pivot to origin-hunt / header-sink / auth-profile paths; don't burn 500 requests on wall.
- 429 twice → 5-min cooldown, then one confirmation burst; rate-death is not a finding.
- Any 200-differential → STOP battery, switch to dump skill (blind/union/oast) immediately.

## Tooling

- `python yatim-evasion.py fingerprint --url U` (vendor detect, 35 sigs).
- `python yatim-evasion.py evade --url U --payload P` (mutation ladder).
- `python dbdumpx.py tamper --payload P` (variant list).
- `python wafbypassx.py run --url U --payload P` (meta-runner: fingerprint + evade + matrix in one).
