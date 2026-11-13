---
name: fw-nextjs
description: Next.js bypass surface — middleware vs page-route auth gaps, _next/data JSON twin endpoints, RSC flight-payload leak, image-optimizer SSRF, draft/preview mode, Vercel deployment-protection quirks. Use on __nextjs / _next/static markers, /_next/data/ URLs, Vercel headers.
sources: vercel_docs, nextjs_security, hackerone_public
report_count: 9
---

## Twin-endpoint rule

Every page has a JSON twin: `/_next/data/<buildId>/<page>.json?...` — auth often enforced in page-component/server-render but NOT on data twin. Request twin directly with same params.

## Bypass patterns

1. **Middleware gaps:** `middleware.ts` matcher excludes `/_next`, `/api/_`, static, locale variants — protected content via excluded prefix (`/_next/data/.../admin.json`).
2. **RSC flight:** `RSC: 1` / `Next-Router-State-Tree` headers return flight payload with data the HTML strips (props, queries, internal IDs) — diff HTML vs flight.
3. **Image optimizer:** `/_next/image?url=` SSRF (internal/metadata fetch) — allowlist bypass via redirect chain / DNS rebind / decimal-IP.
4. **Preview/draft:** `?preview=true` / draft cookies leak unpublished data; Vercel protection-bypass cookie shared across deployments.
5. **Build ID:** leaked buildId lets you enumerate ALL data twins offline — scrape sitemap → twin-farm.

## Evidence

SOLID = twin/flight response containing auth-gated data vs HTML 403/redirect pair. SSRF needs metadata/internal-fetch proof (see ssrf skill), not just fetched-example.com.
