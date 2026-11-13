---
name: fw-express
description: Express/Node bypass surface — query-parser extended (qs) prototype-pollution + operator injection, middleware-order gaps (auth after static/parse), express-jwt alg/key confusion, NoSQL operator pass-through, path-regexp route shadows. Use on X-Powered-By: Express, connect.sid cookies, /api Node stacks, Mongoose errors.
sources: express_docs, hackerone_public, snyk_research, nodejs_security_wg
report_count: 12
---

## Parser first (decides everything)

- `qs` extended: `?a[b]=c` → object; `?__proto__[x]=1` → pollution probe (check property on fresh object server-side effect, e.g. polluted default in response).
- `query parser simple` builds = only strings (operator injection dead) — verify before burning NoSQL battery.

## Bypass patterns

1. **Operator:** `{"$gt":""}` / `{"$ne":null}` login JSON (see hunt-nosqli); `?price[$gt]=0` filter bypass.
2. **Pollution → sink:** `__proto__` merge (lodash/assign) → admin flag / template path / query option override. Prove with behavior change, not 200.
3. **Middleware order:** static/cors/body-parser before auth = unauth file/route read; `next()` fallthrough on error paths skips auth — trigger error + request protected route in same session.
4. **JWT:** `alg:none`, HS256-vs-RS256 confusion (`jsonwebtoken` without alg lock), `kid` path traversal to local key.
5. **Route shadow:** `/admin` blocked but `/admin/` or `/ADMIN` or `//admin` hits different regexp layer — status-map every variant.

## Evidence

SOLID = session/token or data from bypassed control + fresh-session replay. Pollution needs server-side-effect proof (default-value change), never just reflected JSON.
