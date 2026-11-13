---
name: hunt-oauth-sub-confusion
description: OAuth/OIDC subject-confusion hunting 2026 — client_credentials sub=client-id passed to retrieveById (Laravel Passport CVE-2026-39976: machine token authenticates as real user), audience/scope confusion, redirect_uri/token substitution. Use on OAuth token endpoints, machine-to-machine flows, OIDC login, Sanctum/Passport/Sanctum-style guards.
sources: cve_2026_39976_passport, hackerone_oauth_reports_2025_2026, oauth_security_bcp
report_count: 11
---

## The 2026 pattern (CVE-2026-39976)

`league/oauth2-server` sets JWT `sub` = client identifier (no user in client_credentials). Token guard passes `sub` to `retrieveById()` WITHOUT checking it's a user → machine token resolves a REAL user. Test: get client_credentials token → call user API → authenticated AS someone = SOLID critical.

## Battery

1. **M2M→user:** client_credentials token on `/api/user`, `/api/me` → user object returned = user-confusion SOLID.
2. **sub type:** numeric client-id colliding with user id 1/admin →whose session?
3. **Scope ignored:** token with `scope: []` / wrong scope on scoped routes → enforced?
4. **Audience:** token for service A replayed on service B (shared secret/JWKS) → cross-service auth.
5. **redirect_uri:** strict match vs prefix vs path-traversal (`/callback/../evil`, subdomain) → code theft.
6. **Code/token substitution:** victim code on attacker client_id; refresh-token rotation missing → replay?
7. **OIDC:** `nonce` absent/reused, `state` missing → CSRF login; `email_verified` trusted verbatim from IdP?

## Evidence

SOLID = machine/low-priv token accessing another user's data or admin function + replay pair. Include token claims (sub/aud/scope) + accessed-user proof.
