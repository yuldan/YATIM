---
name: hunt-jwt-claim-injection
description: JWT claim-injection hunting 2026 — extra identity claims surviving allowlist merge (Simple JWT Login CVE-2026-14262: payload param keeps email/id intact, subscriber→admin via /autologin), alg confusion, kid/jku abuse, sub confusion. Use on ANY JWT login/auth/refresh/autologin endpoint, especially WordPress JWT plugins.
sources: cve_2026_14262_wordfence, hackerone_jwt_reports_2025_2026, portswigger_jwt
report_count: 14
---

## The 2026 pattern (CVE-2026-14262)

`AuthenticateService::generatePayload()` overwrote ONLY keys in admin's `jwt_payload` list — attacker `email/id/username` in `payload` param survived, signed with site HS256 secret → redeem at `/autologin` = admin session. Test EVERY JWT-issuing endpoint for merge-not-replace behavior.

## Battery

1. **Extra-claim smuggle:** add `{"email":"admin@site","id":1,"username":"admin","role":"administrator"}` to token-request body/params → decode issued JWT (jwt.io) → claim present AND signed = privesc path.
2. **Redeem:** use smuggled-claim token at session/autologin endpoint → admin session = SOLID.
3. **alg:none:** strip signature, `alg:none` → accepted?
4. **RS256→HS256:** public RSA key as HMAC secret (fetch from `/.well-known/jwks.json`).
5. **kid/jku:** `kid: ../../key`, `jku: https://you/keys` → key load from attacker URL?
6. **exp/nbf strip:** remove expiry → forever token accepted?
7. **sub confusion:** numeric vs string id (`"1"` vs `1`), email vs id mismatch — which wins server-side?

## Endpoints to map

`/auth`, `/token`, `/login`, `/autologin`, `/refresh`, `/impersonate`, `/switch-user`, plugin paths (`/wp-json/simple-jwt-login/v1/*`, `/api/auth/*`). Per-endpoint: anon vs subscriber vs admin token claims diff.

## Evidence

SOLID = admin session/token from subscriber start + fresh replay. Include decoded header+payload (redact signature), merge-proof (sent claim → signed claim), redeem response.
