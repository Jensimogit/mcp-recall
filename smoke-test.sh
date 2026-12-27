#!/bin/sh
# Smoke test (run by `nasmgr monitor smoke-test`, after image updates and daily):
# a real semantic search through the MCP endpoint, and no access without a token.
set -u
docker exec mcp-recall node -e '
const url = "http://127.0.0.1:3000/mcp";
const body = JSON.stringify({jsonrpc: "2.0", id: 1, method: "tools/call",
  params: {name: "memory_search", arguments: {query: "test", limit: 1}}});
const h = {"Content-Type": "application/json", Accept: "application/json, text/event-stream"};
(async () => {
  const open = await fetch(url, {method: "POST", headers: h, body});
  if (process.env.MCP_API_KEY && open.status !== 401) throw new Error("open without token: " + open.status);
  const r = await fetch(url, {method: "POST", body, headers: {...h, Authorization: "Bearer " + process.env.MCP_API_KEY}});
  const t = await r.text();
  if (r.status !== 200 || !t.includes("match)")) throw new Error("search failed: HTTP " + r.status);
})().catch(e => { console.error(e.message); process.exit(1); });
' || { echo "mcp-recall: search or auth broken"; exit 1; }
echo "mcp-recall: ok"
