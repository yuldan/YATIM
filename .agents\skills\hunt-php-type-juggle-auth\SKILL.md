---
name: hunt-php-type-juggle-auth
description: PHP type-juggling auth-bypass hunting 2026 — array-vs-empty() + sanitize_key collapse (Temporary Login CVE-2026-7567: temp-login-token[] → get_users returns ALL temp users), loose ==, magic hashes (0e...), strcmp/array bypass. Use on PHP login/token/reset endpoints, especially WordPress plugins with token GET params.
sources: cve_2026_7567_sentinelone, php_type_juggling_research, wordfence_2026_reports
report_count: 12
---

## The 2026 pattern (CVE-2026-7567)

`maybe_login_temporary_user()`: `empty($_GET['temp-login-token'])` guard → array input makes `empty()` false → `sanitize_key(array)` returns `""` → `get_users(meta_value="")` — WP IGNORES empty meta_value, returns EVERY user with that meta_key → login as first temp user. One GET request, unauthenticated. Test EVERY token param as array.

## Battery (per token/login param)

1. **Array:** `?token[]=x`, `?token[0]=`, `?token=` (empty) → session issued / different user?
2. **Type vs guard:** `?token=0`, `?token=false`, `?token=null` → `empty()` true-path vs false-path behavior flip.
3. **Loose compare:** password `0e123` vs stored `0e456` (`==` → equal, both zero) — magic-hash login on MD5/SHA1-era apps (2026 disclosures: 4 weak-hash cases).
4. **strcmp:** `password[]=` vs `strcmp()` → null/length confusion on old code.
5. **OTP:** `?code[]=`, `code=000000` vs `code=` rate-limit differential; int-cast truncation (`123456abc` → 123456).
6. **JSON type:** `{"token":12345}` vs `{"token":"12345"}` vs `{"token":[]}` on API logins — strict (`===`) vs loose?

## Evidence

SOLID = session/token for wrong-type input + replay, or login as another user. Show type sent, guard bypassed, session proof triple.
