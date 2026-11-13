---
name: hunt-tenant-idor
description: Cross-tenant/workspace IDOR hunting 2026 — workspace_id/tenant swap on export/upload/share endpoints (SQLBot CVE-2026-42463: /api/v1/datasource/exportDsSchema + uploadDsSchema cross-workspace, CVSS 8.6), org switch, invite-link tenant hop, AI-agent cross-workspace data. Use on multi-tenant SaaS, AI platforms, any /export /share /transfer /datasource /workspace endpoint.
sources: cve_2026_42463_sqlbot, cve_2026_67342_arcadedb, hackerone_idor_2026, hackerone_15k_idor_report
report_count: 16
---

## Why now

- 2026's top-paid IDORs are cross-tenant ($15k HackerOne: report-details via reference.json, error body leaking private data).
- AI platforms (SQLBot/RAG/LLM apps) add workspace layers devs forget to authorize — export/upload/share = jackpot endpoints.

## Battery (needs 2 accounts, same + different tenant)

1. **ID swap:** own object id → sequential/UUID neighbor → other's data = classic (still #1).
2. **Tenant swap:** `workspace_id`, `tenant_id`, `org_id` param → other tenant's id → data returned? (CVE-2026-42463 shape).
3. **Export/upload:** export endpoint with victim's datasource id; upload INTO victim workspace → write-primitive?
4. **Share/transfer:** share-link token scope (view→edit?), transfer to outside org, invite-link role upgrade.
5. **Error oracle:** 403 body leaking the private object anyway (2026 $15k pattern: access-denied + details in error message — READ error bodies!).
6. **AI-layer:** agent/RAG search across workspaces (prompt "summarize all datasources" from low-priv seat), vector-store tenant filter missing.
7. **Bulk:** export-all / list endpoints without tenant filter → full cross-tenant dump in 1 request.

## Evidence

SOLID = tenant-B data via tenant-A session + fresh replay (both directions tested). Quote endpoint, swapped key, returned foreign field. Error-body leaks: full response pair.
