---
name: hunt-api-schema
description: API-schema discovery hunting — openapi.json/swagger/api-docs harvest, path enumeration from schema, GraphQL introspection test ({__typename}), method/param mining per operation, mass-assignment + BOLA follow-up. Use on API-first targets, SPAs with /api, or when recon stage api harvests paths.
sources: OWASP_API_top10_2023_2026, hackerone_api_reports_2025_2026, graphql_security_research
report_count: 15
---

## Discover (bounded, read-only)

Schema paths: `/openapi.json`, `/swagger.json`, `/swagger/v1/swagger.json`, `/api-docs`, `/v2/api-docs`, `/api/openapi.json`, `/redoc`, `/docs`, `/api/docs`, `/.well-known/openapi.json`. GraphQL: POST `{"query":"{__typename}"}` → `data.__typename` = introspection LIVE.
Ready: `python recon.py --target D --stages api,report --fast` (auto-harvest ≤100 paths into endpoints.txt).

## Exploit the schema (schema = attack map)

1. **Full path list** from `paths{}` — every operation = test surface (no guessing).
2. **Method matrix:** try GET/POST/PUT/DELETE/PATCH per path → 405 vs 200/401 differential (method-tamper bypass).
3. **Param mining:** required vs optional, types, enums → type-juggle (`[]` vs `""` vs `0`), extra-field mass-assignment (`role`, `admin`, `price`).
4. **Auth matrix:** anon vs low-priv per operation → BOLA/tenant swap (pair with hunt-idor/hunt-tenant-idor).
5. **GraphQL:** introspection → mutations list → field-level authz per mutation; alias batching for brute-force/DoS check (single request, observe cost limit).
6. **Version sprawl:** `/v1` vs `/v2` vs unversioned — old versions keep old vulns.

## Stop rules

Schema 404 everywhere + no introspection = no API surface, pivot (don't fuzz blind). Introspection LIVE on prod = INFO/HIGH finding by itself (schema exposure) even before deeper bugs.

## Evidence

SOLID = operation-level differential (unauth/low-priv access to gated op) + replay. Schema/introspection exposure = response pair showing full schema dump.
