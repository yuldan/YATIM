# Recon Notes — info findings, negative tests, context

Target: `https://ywh.fichiers.zecible.fr` · mode: `fast` · 2026-11-07 09:05:03 UTC

## Evidence status counts

- CONFIRMED (raw HTTP proof): 3
- OBSERVED (stage output): 0
- SPECULATIVE (heuristic, verify live): 0

## Info-severity findings (not vulnerability claims)

- (http) [CONFIRMED] Missing security header: permissions-policy
- (http) [CONFIRMED] Missing security header: cross-origin-opener-policy
- (http) [CONFIRMED] Missing security header: cross-origin-resource-policy

## Negative tests (this pass)

- Sensitive paths probed: 0 → interesting hits: 0
- Open-redirect confirmed: 0
- CORS reflection confirmed: 0
- JS secrets matched (verify before claiming): 0
