---
name: fw-wordpress
description: WordPress bypass + exploitation surface — route confusion (/wp-json/batch primer), auth-boundary differentials (401/403/400 per route), Customizer/oEmbed internals, plugin/theme editor RCE after admin, XMLRPC + application-passwords, Sucuri/Wordfence layer gaps. Use on any wp-* paths, wp-json, xmlrpc.php, /wp-admin.
sources: wp_bounty_writeups, wordfence_research, hackerone_public, cve_2025_2026_wp
report_count: 20
---

## Map first (no payload until mapped)

- `wp-json/` index → route list; per-route anon probe: 401 (auth, good target) vs 403 (blocked) vs 400 (param) vs 404 (dead).
- Users/media/comments/search endpoints with `author_exclude`-style params = query-builder sinks.
- xmlrpc.php `system.listMethods` alive? = legacy auth path outside REST rules.

## Bypass patterns

1. **Batch primer:** `/wp-json/batch/v1` nested `{"method":"POST","path":"///"}` → 207 with desync artifacts = route-confusion family; map which nested paths inherit confused context.
2. **Method/path confusion:** `///` vs `/` vs encoded slashes per route; JSON `method` override vs HTTP verb.
3. **Auth-profile:** subscriber session replays admin-only REST (IDOR-shaped); application-passwords per-user (steal one = scoped admin without password).
4. **Plugin rules gap:** same sink via `admin-ajax.php?action=` vs REST (see waf-sucuri-wordfence).
5. **Login-loop handling:** HTTP→HTTPS redirect drops POST — use HTTPS directly or manual cookie capture; never call it "auth broken" when it's your client.

## Post-admin RCE (after any admin session)

Plugin-editor → first editable .php → `system($_GET)` → `?cmd=id` for `uid=`. Fallback theme-editor functions.php. Cleanup file after evidence.

## Evidence

SOLID = created-user/session/token + replay + `uid=` triple as applicable. Route-confusion claims need the 207 + inherited-context proof, not just 207 alone.
