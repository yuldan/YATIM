# MCP-over-SSE server probing (no MCP client required)

Proving a Model Context Protocol server (e.g. `mcp.<brand>.io`) with plain curl/bash
instead of installing an MCP client. Proven against OpenSea MCP (2026-08-08).

## Protocol
MCP servers commonly expose SSE transport at `/sse`:
1. `GET /sse` (User-Agent required — some reject urllib default as 403; plain curl works).
   Server streams `event: endpoint` then `data: /sse/message?sessionId=...`.
2. POST JSON-RPC to `<base>/sse/message?sessionId=...`:
   - `initialize` with `protocolVersion: "2024-11-05"` (newer `2025-03-26` may return CF
     worker error 1101 on some hosts).
   - `tools/list`, `resources/list`, `prompts/list`, `tools/call`.
3. Responses arrive **asynchronously on the SSE stream**, not in the POST reply (POST
   returns just "Accepted"). Keep the SSE stream open (background `curl -N > file`),
   POST your JSON-RPC, then parse the file.

## Bash recipe (tested)
```bash
BASE="https://mcp.example.com"; UA="Mozilla/5.0 ... Chrome/126.0"
OUT=/tmp/mcp_s.txt; rm -f "$OUT"
curl -s --max-time 14 -N -H "User-Agent: $UA" -H "Accept: text/event-stream" "$BASE/sse" > "$OUT" &
CURL_PID=$!
for i in $(seq 1 20); do
  SESS=$(grep -o 'data: /[^ ]*' "$OUT" 2>/dev/null | head -1 | sed 's/data: //'); [ -n "$SESS" ] && break; sleep 0.5
done
# POST initialize + tools/list, then kill stream and read OUT
```

## Pitfalls learned
- Python urllib may be blocked/proxied where curl succeeds — use subprocess+curl or bash.
- `get text/event-stream` parser must split on `\n\n`, each `data:` line may be JSON.
- Hardcoded-looking PKCE challenge (`PKCE_CODE_VERIFIER_HASH`) on a login page is usually
  **per-session random** (fetch the page 3x, hashes differ). Do NOT report "static PKCE"
  without that 3x check.
- MCP servers often expose only a small no-auth toolset (`get_instant_api_key`) and gate
  the rest behind a real API key header (`x-api-key`) — send the key on BOTH the SSE GET
  and POST calls, then re-list tools to see unlocked set.
- Key-farm the instant-key tool is usually rate-limited (429 retry-after), so do not
  run it more than a couple times.