# Tencent Yuanbao: bug-first deepening note

Use this reference when a public SPA bundle exposes a large API surface but unauthenticated requests mostly return auth walls.

## Proven sequence

1. Save the program scope and required attribution User-Agent before probing.
2. Download first-party bundles and extract route families. This is reconnaissance, not evidence of a bug.
3. Select a concrete object-authorization hypothesis: conversation, share, resource, document, or agent.
4. Probe the exact route with controlled IDs and compare method, status, body, and auth behavior. Keep requests low-QPS and do not read customer content.
5. Treat generic `401`, `404`, `405`, `500`, `510`, public config, and uniform status responses as triage signals only.
6. For a real BOLA proof, use two researcher-owned sessions: create a harmless object in account A, replay the request with account B, and test read/write/delete only on those owned fixtures.
7. If no session is available, do not keep expanding the route list. Write the exact credential blocker and continue only with a different concrete unauthenticated impact path in the same target.

## Tencent observations from 2026-08-20

- Yuanbao bundles exposed conversation/share/resource/agent families, including `/api/convs`, `/api/conv`, `/api/conversations/share`, `/api/v5/share/detail`, `/api/resource/download`, and `/api/user/agent/list`.
- `/api/convs`, `/api/getuserinfo`, `/api/user/agent/list`, and `/api/user/docs/list` returned authentication errors unauthenticated.
- `/api/info/public/general` returned public configuration and was not a finding.
- `/api/share/status/{id}` returned a generic status for arbitrary IDs; no private content or impact was shown.
- `/api/conversations/share/1` returned metadata for an existing public/admin share. Public-share metadata alone is not an IDOR.
- `/api/v5/share/detail/{id}` returned generic errors for controlled IDs.

## Classification rule

Do not upgrade a route because it returns `200` or an object identifier. Promote only when a lower-privileged researcher-owned account can read or modify a private object belonging to another researcher-owned account, or when unauthenticated behavior demonstrates concrete sensitive-data, account, integrity, or server-side impact.
