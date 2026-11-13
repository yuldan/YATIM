# Continuous Hunt Ledger Reference

## Compact observation schema

```json
{
  "target": "octopus-deploy",
  "aliases": ["octopus-deploy", "octopus_deploy"],
  "class": "public_api_catalog_auth_boundary",
  "verified": [
    "exact URL and timestamp",
    "status/content-type",
    "auth boundary",
    "impact check performed"
  ],
  "verdict": "not_a_finding",
  "next": "researcher-owned test space/API key required"
}
```

Use one observation per durable lesson, not one entry per request. Never store cookies, access tokens, API keys, OTPs, passwords, customer data, or full response bodies.

## Run verdicts

- `EXACT_TARGETS_CAPTURED`: the live brief contained filtered target URLs and those URLs were probed.
- `BRIEF_CAPTURED_NEEDS_TARGET_MAP`: the brief was readable but no exact target remained after filtering; do not guess subdomains.
- `blocked`: a prerequisite such as researcher credentials, test tenant, or scope permission is missing.
- `not_a_finding`: the live behavior is public-by-design, metadata-only, ordinary auth gating, or otherwise lacks impact.
- `pack_candidate`: only after reproducible private-data exposure, authz bypass, meaningful write, SSRF, RCE, token/secret exposure, ATO, or equivalent impact.

## Lessons from the 2026-08-08 deep-hunt wave

1. **Octopus Deploy:** `deploy.octopus.app/api` and `/api/swagger.json` are public hypermedia/documentation. `/api/Spaces-1` is a public shell; accounts, projects, variables, deployments, certificates, tenants, workers, and other resource collections returned 401. Installation UUID, version, OIDC discovery, and JWKS were not impact by themselves.
2. **Legacy aliases:** `fireblocks-mbb-og2` must match local `bugbounty_fireblocks`; `fivetran-mbb-og` must match `bugbounty_fivetran`. Suffix normalization must happen before selecting a target.
3. **Brief boilerplate:** W3C namespace URLs, disclose.io, policy/VRT links, Bugcrowd assets, and Atlassian links can appear in brief HTML. They are not target assets unless the brief explicitly makes them the target.
4. **Test gate:** a project placeholder test command is not useful. A deterministic focused test file should verify root discovery, alias normalization, boilerplate filtering, learning skip, and anti-repeat behavior; then the canonical project command should invoke that file.

## Scheduler recipe

The scheduler accepts a script filename relative to its approved scripts directory. Keep a workspace copy for source review and an installed copy for scheduling. The script should discover the workspace root by walking parent directories, because the installed copy and source copy have different paths. Run one manual tick and inspect `execution_success: true` before leaving the recurring job enabled.

## Completion criteria

A tick is complete when it has:

- selected a de-duplicated target;
- fetched the live brief;
- filtered boilerplate URLs;
- performed only in-scope low-QPS probes;
- written one compact run ledger;
- written a MID or PACK when the wave is complete;
- recorded the next prerequisite or high-signal path.
