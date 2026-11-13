---
name: fw-django
description: Django bypass surface — ORM lookup leak (__startswith/__regex oracle, CVE-2024-42005 raw order_by), admin mass-action authz, CSRF-trusted-origin + SameSite gaps, settings/env exposure, debug-toolbar query leak. Use on csrftoken/sessionid cookies, /admin/, Django debug pages, DRF browsable API.
sources: django_changelog, hackerone_public, cve_2024_42005_writeups
report_count: 10
---

## Lookup oracle (highest yield)

```
GET /users?password__startswith=a → 200 vs 404 (prefix true/false)
GET /api/items?ordering=(CASE WHEN 1=1 THEN name ELSE id END)
```
`__startswith/__istartswith/__regex/__icontains` on ANY filterable field = char oracle. CVE-2024-42005: raw SQL in `order_by`/`annotate` — order-flip proof.

## Bypass patterns

1. **Admin authz:** staff-only views reachable by `is_staff=False` with direct URL (auth on nav, not view); mass-action CSRF via GET-shaped POST.
2. **DRF:** browsable-API reveals filters/search_fields = injectable list handed to you; test each with `__startswith=a`.
3. **CSRF:** `CSRF_TRUSTED_ORIGINS` subdomain-wildcard + sibling-subdomain XSS = token plant; `SameSite=Lax` + top-level GET state-change.
4. **Debug toolbar:** `?debug` SQL panel = full query + params → exact injection syntax, zero guessing.
5. **Settings:** `/.env`, `/static/` listing, `DEBUG=True` tracebacks.

## Evidence

SOLID = prefix log recovering secret value + TRUE/FALSE pair, or unauthorized admin-action effect. Include filter-field list source (browsable API/toolbar) for reproducibility.
