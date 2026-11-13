---
name: waf-akamai
description: Akamai (Kona/WAF + Bot Manager) bypass — ABMR cookie lifecycle, sensor-data (_abck) handling, slow-loris-safe pacing, rule-profile probing without burning reputation. Use on akamaihd / AkamaiGHost server header, _abck / bm_sz cookies, 403 reference-string pages (#18.xxxxx).
sources: akamai_docs, hackerone_public, bot_manager_research
report_count: 9
---

## Fingerprint

- `Server: AkamaiGHost`, cookies `_abck`, `bm_sz`, `bm_sv`; block page with `Reference #18.`.
- Bot Manager scores IP+behavior over minutes — first 5 requests may pass, then wall. That's scoring, not patching.

## Playbook

1. **Warm-up:** 3-5 benign navigations (homepage → link → link) with full browser headers + cookie jar before any payload. Cold-IP payload-first = instant high score.
2. **Pace:** ≤1 rps, human gaps 3-8s. Akamai punishes bursts harder than payload content.
3. **Keep `_abck`:** never drop sensor cookies mid-session; rotate IP = new warm-up, not resume.
4. **Payload-side (after trust):** `/**/` + case-mix + `BETWEEN` swaps; Akamai signatures resemble CRS — ModSecurity tamper set ports directly.
5. **API endpoints:** mobile-app UA profile scores lower scrutiny than desktop-chrome on some configs — test both profiles, keep the passing one.

## Evidence

SOLID = reference-number block sample vs warmed-session passed differential. Note warm-up steps in report (reproducibility) — triager reruns cold will see block; give them the warm sequence.
