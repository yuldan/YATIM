---
name: fw-laravel
description: Laravel bypass surface — signed-URL/APP_KEY oracle, mass-assignment (_method + fillable), Blade SSTI via user-controlled includes, Eloquent orderBy/raw-fragment injection, Sanctum token-scope gaps, debugbar/env exposure. Use on X-Powered-By PHP + laravel_session / XSRF-TOKEN cookies, /api sanctum routes, Telescope/Debugbar paths.
sources: laravel_docs, hackerone_public, cve_laravel_research
report_count: 11
---

## Quick wins first

- `/.env` + `/telescope` + `/debugbar` + `/horizon` exposed? (config/queue/queries leak) — 2 min, often the whole engagement.
- `APP_KEY` leak → signed-cookie/URL forge (decrypt + re-sign session).
- Debug mode stack traces = query + binding leak → tailor injection exactly.

## Bypass patterns

1. **Mass assignment:** extra JSON keys (`is_admin`, `role`) on update/profile endpoints; `_method=PUT` override where route expects POST.
2. **orderBy/raw:** `?sort=(CASE...)` / `?order=` raw-fragment → row-order oracle (same engine as PG CASE oracle).
3. **Blade:** user input into view names/cache paths → SSTI (`{{7*7}}` → 49 = engine eval); log-view / mail-preview endpoints.
4. **Sanctum:** token abilities ignored per-route (token works beyond declared scope) — cross-route replay test.
5. **Signed URLs:** `?expires`/`signature` tamper → access extension; key leak turns it into full forge.

## Evidence

SOLID = forged/extended access replayed in fresh session + server-side effect (row order flip, role change, eval output). Config-leak findings quote key names, never key values, in reports.
