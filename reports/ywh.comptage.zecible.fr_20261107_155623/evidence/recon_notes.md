# Recon Notes — info findings, negative tests, context

Target: `https://ywh.comptage.zecible.fr` · mode: `fast` · 2026-11-07 08:58:00 UTC

## Evidence status counts

- CONFIRMED (raw HTTP proof): 5
- OBSERVED (stage output): 3
- SPECULATIVE (heuristic, verify live): 3

## Info-severity findings (not vulnerability claims)

- (http) [SPECULATIVE] Missing security header: permissions-policy
- (http) [SPECULATIVE] Missing security header: cross-origin-opener-policy
- (http) [SPECULATIVE] Missing security header: cross-origin-resource-policy
- (cert) [OBSERVED] Cert validity: 2026-10-28T08:46:35+00:00 → 2027-01-26T08:46:34+00:00
- (cert) [OBSERVED] Cert SAN hosts: 1 (related/other sites enumerated)
- (emails) [OBSERVED] Emails harvested: 3

## Negative tests (this pass)

- Sensitive paths probed: 40 → interesting hits: 5
- Open-redirect confirmed: 0
- CORS reflection confirmed: 0
- JS secrets matched (verify before claiming): 0
