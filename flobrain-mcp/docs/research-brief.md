# Memory gateway research brief

Researched 2026-12-22 by three web sweeps and one reviewing pass that re-opened the primary sources.
Vendor behaviour changes often: re-check the Verification log before relying on a claim.

## Verdict
**SERVE: yes, MCP.** Both vendors accept a remote MCP server.

**RECEIVE: MCP is a supplement, not the main route.** Neither vendor documents a consumer-memory API that we found. A write tool gets only what the model chooses to send, and nobody has published how complete that is. Better: Claude's official memory export (a ZIP of Markdown) and pasted replies, through the same import pipeline. For the test build, ship `import_memories` and prove the round trip in Claude first.

## Server requirements
Batch sizes and return shapes marked * are our design choices, not vendor rules.

- [ ] **Transport (both):** public HTTPS, Streamable HTTP, one POST endpoint `/mcp`. Claude requires port 443. No new HTTP+SSE.
- [ ] **Response mode (both):** stateless, plain `application/json`; the spec allows JSON or SSE per request.
- [ ] **Versions (both):** use an SDK serving 2026-07-28 (`server/discover`, `resultType`, `Mcp-Method`/`Mcp-Name` validation) and 2025-11-25 (`initialize`). Reject invalid `Origin` with 403.
- [ ] **Test auth (Claude):** existing per-user token as `Authorization: Bearer`. Never in the URL. On Team/Enterprise the whole organization shares one token, so test on an individual plan.
- [ ] **Test auth (ChatGPT):** custom API keys are unsupported. Use OAuth, or no-auth with dummy data only.
- [ ] **Production auth (both):** OAuth 2.1, S256 PKCE advertised, 401 with `resource_metadata`, RFC 9728 metadata, audience check, CIMD plus DCR fallback, separate read/write scopes. Claude callback: `https://claude.ai/api/mcp/auth_callback`. ChatGPT: copy the URI from its management page.
- [ ] **`search`** `{query}` → `{results:[{id,title,url}]}` (ChatGPT deep research/company knowledge only; useful for both)
- [ ] **`fetch`** `{id}` → `{id,title,text,url,metadata?}` (same). Non-empty `url` for citations.
- [ ] **`import_memories`** (both) `{source, memories:[{content,title,type,importance}]}` → `{batch_id,received,created,duplicates,rejected:[{index,reason}]}`*
- [ ] **Results (ChatGPT; safe for both):** output schema, `structuredContent`, and the same JSON as text.
- [ ] **Annotations (both):** `title` on every tool. Reads: `readOnlyHint:true`. Import: `readOnlyHint:false, destructiveHint:false, openWorldHint:false`. Claude's directory checklist wants `destructiveHint:true` on tools that "modify or delete"; recheck before listing.
- [ ] **Limits:** Claude allows ~150,000 characters and 240 s per call (Claude Code: 25,000 tokens). ChatGPT limits not found. Cap imports at 25 items per call*, content at 10,000 characters.
- [ ] **Safety (both):** take the user from the token, never an argument. Deduplicate by content hash. Record provenance. Treat imported text as untrusted.

## Import strategy
1. **Claude memory ZIP upload:** best completeness; low friction; low risk.
2. **Paste-back box:** completeness varies; low friction; works without connectors.
3. **MCP push:** completeness unknown; approval prompts; plan and policy risk.
4. **ChatGPT export ZIP:** full chat history, but saved memories undocumented; up to 7 days; needs extraction.
5. **Scraping extension:** avoid; terms and maintenance risk.

**Ship first:** MCP server with 3, as requested. Then 1 and 2 before promising users a "full import".

## Paste-in prompts
**ChatGPT**
```
I want to copy what you remember about me into my own memory store, using the import_memories tool I connected.
1. List every saved memory and everything in your memory summary about me: response preferences, personal details, projects, goals, tools, corrections. Use my wording. Do not summarize, merge, skip or invent. Leave out passwords and ID or payment numbers.
2. Show me the numbered list and total, and wait for my OK.
3. Call import_memories with source "chatgpt", at most 25 memories per call, until all are sent. Each has content (one fact, with date if known), title (under 10 words), type ("chunk" for facts, "summary" for overviews, "interaction" for events, "workflow" for how I do things) and importance (0 to 1).
4. Report: listed, sent, created, duplicates, rejected with reasons. Say whether the list is complete or what you could not access. If a call fails or is blocked, tell me and print the unsent items in a code block.
```
**Claude**
```
Write out your memories of me verbatim, exactly as they appear in your memory, covering every topic. Number them and give the total. Do not summarize, merge, skip or invent. Leave out passwords and ID or payment numbers. Wait for my OK.
Then call import_memories with source "claude", at most 25 memories per call, until all are sent. Split long topics into single facts. Each has content, title (under 10 words), type ("chunk" for facts, "summary" for overviews, "interaction" for events, "workflow" for how I do things) and importance (0 to 1).
Finish with: listed, sent, created, duplicates, rejected with reasons, and whether anything was left out. Print any unsent items in a code block.
```

## Verification log
Opened 2026-12-22. Vendor pages lack absolute dates unless shown.

- **CONFIRMED** ChatGPT: SSE/streaming HTTP; OAuth, none or mixed; `search`/`fetch` not required; writes confirmed by default. https://developers.openai.com/api/docs/guides/developer-mode
- **CONFIRMED** ChatGPT: no custom API keys; S256 mandatory. https://developers.openai.com/plugins/build/auth
- **CONFIRMED** `search`/`fetch` shapes. https://developers.openai.com/api/docs/mcp
- **CORRECTED** "Pricing lists MCP on Plus/Pro": that is the Codex pricing page, not evidence for ChatGPT chat. https://learn.chatgpt.com/docs/pricing
- **UNCONFIRMED** Plus/Pro writes. Help names only Business and Enterprise/Edu. https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt
- **CONFIRMED** Claude: static bearer or OAuth. https://claude.com/docs/connectors/building/authentication
- **CONFIRMED** Claude: all plans (Free: one connector); tools may write. https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp
- **CORRECTED** "Claude support for 2026-07-28 unconfirmed": docs describe elicitation on that version, though its OAuth client lists specs only to 2025-11-25. https://claude.com/docs/connectors/building
- **CONFIRMED** Claude memory export. https://support.claude.com/en/articles/12123587-import-and-export-your-memory-from-claude
- **UNCONFIRMED** Saved memories in ChatGPT's export; page is silent. https://help.openai.com/en/articles/7260999-exporting-your-chatgpt-history-and-data
- **CONFIRMED** ChatGPT's memory summary is not exhaustive. https://help.openai.com/en/articles/8590148-memory-faq
- **CONFIRMED** Spec (2026-07-28): stateless; authorization optional. https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http, https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization
- **CONFIRMED** Anthropic (2026-10-27) bars software from extracting Claude's memory; reach to unlisted connectors is unclear. https://support.claude.com/en/articles/13145358-anthropic-software-directory-policy

## Open risks
- **ChatGPT plan access:** try one write on real Plus, Pro and Business accounts.
- **Memory available alongside a custom server:** undocumented; ask ChatGPT what it remembers with the server enabled.
- **Completeness:** seed 30 known memories, push, count.
- **Safety blocks (user reports, not rechecked):** log every call to separate blocks from server errors.
- **Policy:** ask Anthropic before listing `import_memories`; ChatGPT's directory also bars reconstructing full histories.
- **ChatGPT and 2026-07-28:** log `MCP-Protocol-Version`.
