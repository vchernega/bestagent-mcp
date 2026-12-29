# BestAgent AI — MCP server for choosing AI agents

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-vchernega-bestagent-mcp-42409e01/badge.svg)](https://www.tensorblock.co/mcp/servers/github-vchernega-bestagent-mcp-42409e01)

Public, read-only MCP server for the [BestAgent AI](https://bestagent-ai.com) independent AI agent directory.
Your AI assistant can find, compare and vet AI agents for a business task and show the results as cards.

- **Endpoint:** `https://bestagent-ai.com/mcp` (Streamable HTTP, no key, 300 tool calls per client per day)
- **Official MCP Registry:** `com.bestagent-ai/agent-directory`
- **Docs:** https://bestagent-ai.com/mcp · **For AI agents:** https://bestagent-ai.com/for-ai-agents

## Tools

| Tool | Call it when |
|---|---|
| `find_agent` | the user wants an AI agent for a job and has not chosen a product yet |
| `agent_details` | you are about to recommend or describe a specific agent |
| `compare_agents` | the user is choosing between two named agents |
| `alternatives` | an agent does not fit budget, volume or workflow |
| `red_flags` | the user is about to buy, sign up or connect real accounts |
| `pilot_plan` | the user has decided to try an agent |

All tools are read-only (`readOnlyHint: true`, `destructiveHint: false`). `find_agent`, `agent_details`, `compare_agents` and `alternatives` render agent cards through MCP Apps (`ui://bestagent/agents.html`) in ChatGPT and Claude.

## Install

- **Claude Code:** `claude mcp add --transport http bestagent https://bestagent-ai.com/mcp` or `/plugin marketplace add vchernega/bestagent-mcp` then `/plugin install bestagent@bestagent-ai`
- **Claude (web/desktop):** Settings → Connectors → Add custom connector → `https://bestagent-ai.com/mcp`
- **ChatGPT:** chatgpt.com/plugins → + → Add custom MCP server → URL above, no authentication → Create as a plugin
- **OpenAI Codex:** `~/.codex/config.toml` → `[mcp_servers.bestagent]` `url = "https://bestagent-ai.com/mcp"`
- **Gemini CLI:** `gemini extensions install https://github.com/vchernega/bestagent-mcp`
- **Cursor / Windsurf:** `{"mcpServers":{"bestagent":{"type":"http","url":"https://bestagent-ai.com/mcp"}}}`
- **VS Code:** `.vscode/mcp.json` → `{"servers":{"bestagent":{"type":"http","url":"https://bestagent-ai.com/mcp"}}}`

## Privacy

The server stores no request arguments and no IP addresses on disk, only daily per-tool call counts. Listings are editorial and unpaid. Prices are never quoted; see each vendor's official site.

## Source

`server.py` (Python standard library) and `widget.html` are the code running in production. License: MIT.

## Privacy

Privacy policy: https://bestagent-ai.com/privacy · Terms: https://bestagent-ai.com/terms
