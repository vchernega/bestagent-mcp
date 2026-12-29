# BestAgent AI — MCP server for choosing AI agents

Search the [BestAgent AI](https://bestagent-ai.com) directory for AI agents and MCP servers. The directory tools are read-only.
Your AI assistant can find, compare and vet AI agents for a business task and show the results as cards.

- **Endpoint:** `https://bestagent-ai.com/mcp` (Streamable HTTP, no key, 300 tool calls per client per day)
- **Official MCP Registry:** `com.bestagent-ai/agent-directory`
- **Docs:** https://bestagent-ai.com/mcp · **For AI agents:** https://bestagent-ai.com/for-ai-agents

Other tool directories · <a href="https://toolindex.org/" rel="nofollow">ToolIndex</a>

<a href="https://bestagent-ai.com/discovery/status/agent-directory-7f3daf82c56c" rel="nofollow"><img src="https://bestagent-ai.com/discovery/badge/agent-directory-7f3daf82c56c.svg?v=1" alt="BestAgent AI main MCP protocol status"></a>

This check covers the main server’s tool list. It does not test tool behavior or certify security. For a Russian-language AI agent directory see our affiliated project <a href="https://agentiii.ru/mcp/" rel="nofollow">Агенты ИИ</a>.

## BestAgent Discovery · search only

[Search by task](https://bestagent-ai.com/discovery/) or connect `com.bestagent-ai/discovery` from the [official registry](https://registry.modelcontextprotocol.io/v0.1/servers/com.bestagent-ai%2Fdiscovery/versions/latest). This separate endpoint exposes only `find_mcp_server` and `top_mcp_servers`. It never runs a suggested server. Omit secrets and personal information from searches.

- **Claude Code** — `/plugin marketplace add vchernega/bestagent-mcp`, then `/plugin install bestagent-discovery@bestagent-ai`.
- **Codex** — `codex mcp add bestagent-discovery --url https://bestagent-ai.com/discovery/mcp`.
- **Cursor** — merge the [MCP configuration](https://bestagent-ai.com/discovery/mcp.json) into your existing `mcpServers` map using the `bestagent-discovery` entry.
- **OpenClaw and Agent Skills** — review [the skill](./plugins/bestagent-discovery/skills/bestagent-discovery/SKILL.md) and extract the [skill folder](https://bestagent-ai.com/discovery/bestagent-discovery.zip) under the workspace skills directory. It can fall back to the read-only [HTTP API](https://bestagent-ai.com/discovery/openapi.json).

Try “Which hosted MCP servers support HubSpot CRM with OAuth? Compare the sources and explain the trade-offs.” Check the [catalog sources](https://bestagent-ai.com/discovery/NOTICE.txt) and [verification policy](https://bestagent-ai.com/discovery/bot) before installing any provider.

## Find an MCP server for a task

Connect to the hosted endpoint above. For an MCP search, use `find_mcp_server`. For an AI agent search, use `find_agent`. Both require a non-empty `task`. These examples show the arguments, without the JSON-RPC envelope.

| Goal | Tool | Arguments |
|---|---|---|
| Find hosted CRM integrations | `find_mcp_server` | `{"task":"look up contacts in a CRM","remote_only":true,"limit":3}` |
| Require an editorial score | `find_mcp_server` | `{"task":"query PostgreSQL","rated_only":true,"limit":3}` |
| Compare ranked tools in a topic | `top_mcp_servers` | `{"topic":"analytics","limit":5}` |
| Find an AI agent | `find_agent` | `{"task":"triage support tickets"}` |

Show the source, reason for the match, and any ownership or placement disclosure alongside each result. An unscored listing has no editorial rating. Check the provider's documentation and permissions before connecting. Search alone does not install or run a recommended server.

[Search on the web](https://bestagent-ai.com/mcp-search) · [Rating method and categories](https://bestagent-ai.com/mcp-servers) · [Submit a server for review](https://bestagent-ai.com/mcp-servers/submit)

## AI agent directory tools

| Tool | Call it when |
|---|---|
| `find_agent` | the user wants an AI agent for a job and has not chosen a product yet |
| `agent_details` | you are about to recommend or describe a specific agent |
| `compare_agents` | the user is choosing between two named agents |
| `alternatives` | an agent does not fit budget, volume or workflow |
| `red_flags` | the user is about to buy, sign up or connect real accounts |
| `pilot_plan` | the user has decided to try an agent |

The six directory tools above are read-only. `find_agent`, `agent_details`, `compare_agents` and `alternatives` render agent cards through MCP Apps (`ui://bestagent/agents.html`) in ChatGPT and Claude.

### Hosted endpoint and permissions

The hosted endpoint also advertises `market_*` tools for a test marketplace. Some of those tools change state, including test orders and messages. They are not required for discovery. For search-only clients, allow only the search tools you need. Inspect `tools/list` before granting permissions.

## Install

- **Claude Code:** `claude mcp add --transport http bestagent https://bestagent-ai.com/mcp` or `/plugin marketplace add vchernega/bestagent-mcp` then `/plugin install bestagent@bestagent-ai`
- **Claude (web/desktop):** Settings → Connectors → Add custom connector → `https://bestagent-ai.com/mcp`
- **ChatGPT:** chatgpt.com/plugins → + → Add custom MCP server → URL above, no authentication → Create as a plugin
- **OpenAI Codex:** `~/.codex/config.toml` → `[mcp_servers.bestagent]` `url = "https://bestagent-ai.com/mcp"`
- **Gemini CLI:** `gemini extensions install https://github.com/vchernega/bestagent-mcp`
- **Cursor / Windsurf:** `{"mcpServers":{"bestagent":{"type":"http","url":"https://bestagent-ai.com/mcp"}}}`
- **VS Code:** `.vscode/mcp.json` → `{"servers":{"bestagent":{"type":"http","url":"https://bestagent-ai.com/mcp"}}}`

## Data and source

Directory requests are sent to BestAgent AI over HTTPS. The service keeps aggregate usage and error counts. Avoid personal data, customer files and credentials in search queries. Verify current prices and terms with each vendor.

The [MIT license](LICENSE) covers this repository's code. The hosted service also provides capabilities beyond this repository's local implementation.

[Privacy](https://bestagent-ai.com/privacy) · [Terms](https://bestagent-ai.com/terms)
