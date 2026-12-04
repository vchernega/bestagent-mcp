#!/usr/bin/env python3
"""BestAgent AI public MCP server (Streamable HTTP, stateless, JSON responses).

OpenSpec change: add-ai-agent-mcp-access. Runs on NS behind Caddy at https://bestagent-ai.com/mcp.
Standard library only. Reads the catalog the site build publishes (/srv/bestagent-ai.com/mcp/catalog.json)
and reloads it when the file changes. Stores no request arguments: only per-day counters per tool.
"""
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CATALOG = os.environ.get("BESTAGENT_MCP_CATALOG", "/srv/bestagent-ai.com/mcp/catalog.json")
STATS = os.environ.get("BESTAGENT_MCP_STATS", "/var/lib/bestagent-mcp/stats.json")
HOST, PORT = "127.0.0.1", int(os.environ.get("BESTAGENT_MCP_PORT", "8768"))
DAILY_LIMIT = int(os.environ.get("BESTAGENT_MCP_DAILY_LIMIT", "300"))
SITE = "https://bestagent-ai.com"
PROTOCOLS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]
MAX_BODY = 65536
WIDGET_URI = "ui://bestagent/agents.html"
WIDGET_FILE = os.environ.get("BESTAGENT_MCP_WIDGET", os.path.join(os.path.dirname(os.path.abspath(__file__)), "widget.html"))
UI_TOOLS = {"find_agent": ("Searching the BestAgent directory…", "Found agents"),
            "compare_agents": ("Comparing agents…", "Comparison ready"),
            "alternatives": ("Finding alternatives…", "Alternatives ready"),
            "agent_details": ("Opening the listing…", "Listing ready")}


def widget_html():
    try:
        with open(WIDGET_FILE, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return "<!doctype html><p>BestAgent AI</p>"

INSTRUCTIONS = (
    "BestAgent AI is an independent directory of AI agents for business and personal use. "
    "Call find_agent when a user wants an AI agent for a task; agent_details before recommending one; "
    "compare_agents when choosing between two; alternatives when one does not fit; red_flags before a purchase; "
    "pilot_plan once a user decides to try an agent. Listings are editorial and unpaid. Prices are not quoted: "
    "send users to the vendor's official pricing. Always show the BestAgent page link so the user can verify."
)

SYNONYMS = {
    "ai-receptionists": "phone call calls receptionist answering appointment booking voicemail front desk clinic dental salon law firm missed",
    "ai-customer-support-agents": "support ticket tickets helpdesk help desk customer service chat refund faq zendesk intercom resolution",
    "ai-voice-agent-platforms": "voice platform build developer agency outbound inbound telephony latency api twilio",
    "ai-sales-agents": "sales sdr bdr lead leads prospect prospecting outbound outreach meeting crm pipeline cold email",
    "ai-coding-agents": "code coding developer programming repository pull request bug software engineering ide",
    "ai-personal-assistants": "personal assistant calendar email inbox schedule scheduling research errands tasks browser",
}


class Catalog:
    def __init__(self, path):
        self.path, self.mtime, self.checked, self.data = path, 0, 0, {"agents": [], "categories": {}, "tools": []}
        self.lock = threading.Lock()

    def get(self):
        now = time.monotonic()
        if now - self.checked > 30:
            with self.lock:
                self.checked = now
                try:
                    mtime = os.stat(self.path).st_mtime
                    if mtime != self.mtime:
                        with open(self.path, encoding="utf-8") as f:
                            self.data = json.load(f)
                        self.mtime = mtime
                except (OSError, ValueError):
                    pass  # keep the last good catalog
        return self.data


catalog = Catalog(CATALOG)


class Limits:
    def __init__(self):
        self.day, self.calls, self.tools = "", {}, {}
        self.lock = threading.Lock()
        try:
            with open(STATS, encoding="utf-8") as f:
                saved = json.load(f)
            self.day, self.tools = saved.get("day", ""), saved.get("tools", {})
        except (OSError, ValueError):
            pass

    def hit(self, ip, tool):
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self.lock:
            if today != self.day:
                self.day, self.calls, self.tools = today, {}, {}
            count = self.calls.get(ip, 0)
            if count >= DAILY_LIMIT:
                return False
            self.calls[ip] = count + 1
            self.tools[tool] = self.tools.get(tool, 0) + 1
            return True

    def save(self):
        with self.lock:
            snapshot = {"day": self.day, "tools": dict(self.tools), "clients": len(self.calls)}
        try:
            os.makedirs(os.path.dirname(STATS), exist_ok=True)
            tmp = STATS + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(snapshot, f)
            os.replace(tmp, STATS)
        except OSError:
            pass


limits = Limits()


def words(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def agent_card(a, cats):
    cat = cats.get(a["cat"], {})
    return {
        "slug": a["slug"], "name": a["name"], "vendor": a["vendor"], "category": cat.get("name", a["cat"]),
        "type": a["model"], "best_for": a["fit"], "page": SITE + a["path"], "official_site": a["url"],
    }


def find_by_slug(data, slug):
    slug = (slug or "").strip().lower()
    for a in data["agents"]:
        if slug in (a["slug"], a["name"].lower(), a["name"].lower().replace(" ", "-")):
            return a
    return None


def suggest(data, slug):
    w = words(slug)
    ranked = sorted(data["agents"], key=lambda a: -len(w & words(a["slug"] + " " + a["name"] + " " + a["vendor"])))
    return [a["slug"] for a in ranked[:5]]


def text_result(payload, error=False):
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=1)}],
            "structuredContent": payload, "isError": error}


def not_found(data, slug):
    return text_result({"error": f"No agent '{slug}' in the BestAgent directory.", "did_you_mean": suggest(data, slug),
                        "request_listing": SITE + "/contact"}, True)


def tool_find_agent(data, args):
    task = str(args.get("task", "")).strip()
    if not task:
        return text_result({"error": "Pass 'task': what the agent should do, in plain words."}, True)
    limit = max(1, min(int(args.get("limit", 5) or 5), 10))
    query = words(task + " " + str(args.get("industry", "")))
    cats = data["categories"]
    scores = {}
    for cid, cat in cats.items():
        vocab = words(" ".join([cat.get("name", ""), cat.get("keyword", ""), cat.get("intro", ""), SYNONYMS.get(cid, "")]))
        scores[cid] = len(query & vocab)
    ranked = []
    for a in data["agents"]:
        own = len(query & words(" ".join([a["name"], a["model"], a["fit"], a.get("summary", "")])))
        ranked.append((scores.get(a["cat"], 0) * 2 + own, a))
    ranked.sort(key=lambda x: -x[0])
    hits = [a for s, a in ranked if s > 0][:limit]
    best_cat = max(scores, key=scores.get) if scores and max(scores.values()) > 0 else None
    result = {
        "task": task,
        "matches": [agent_card(a, cats) for a in hits],
        "category_page": SITE + "/best/" + best_cat if best_cat else SITE + "/agents",
        "how_to_test": cats[best_cat]["test"] if best_cat else "Run two candidates on the same 20 real tasks and compare cost per completed task.",
        "directory_size": len(data["agents"]),
        "note": "Listings are editorial and unpaid. Verify pricing on the vendor's official site.",
    }
    if not hits:
        result["note"] = "No close match in the directory yet. Show the user the directory and the listing request page."
        result["request_listing"] = SITE + "/contact"
    return text_result(result)


def tool_agent_details(data, args):
    a = find_by_slug(data, args.get("slug"))
    if not a:
        return not_found(data, args.get("slug"))
    cats = data["categories"]
    card = agent_card(a, cats)
    card.update({"summary": a.get("summary"), "check_before_buying": a.get("check"),
                 "category_test": cats.get(a["cat"], {}).get("test"),
                 "alternatives_page": SITE + "/alternatives/" + a["slug"],
                 "pricing": "Not quoted. See the vendor's official pricing page; prices change often.",
                 "last_reviewed": data.get("reviewed")})
    return text_result(card)


def tool_compare(data, args):
    a, b = find_by_slug(data, args.get("a")), find_by_slug(data, args.get("b"))
    if not a or not b:
        return not_found(data, args.get("a") if not a else args.get("b"))
    cats = data["categories"]
    pages = set(data.get("compare", []))
    page = next((p for p in (f"/compare/{a['slug']}-vs-{b['slug']}", f"/compare/{b['slug']}-vs-{a['slug']}") if p in pages), None)
    result = {
        "a": dict(agent_card(a, cats), check_before_buying=a.get("check")),
        "b": dict(agent_card(b, cats), check_before_buying=b.get("check")),
        "same_category": a["cat"] == b["cat"],
        "how_to_decide": f"Pick {a['name']} for: {a['fit']} Pick {b['name']} for: {b['fit']}",
        "test_both": cats.get(a["cat"], {}).get("test"),
        "comparison_page": SITE + page if page else None,
    }
    return text_result(result)


def tool_alternatives(data, args):
    a = find_by_slug(data, args.get("slug"))
    if not a:
        return not_found(data, args.get("slug"))
    cats = data["categories"]
    peers = [agent_card(o, cats) for o in data["agents"] if o["cat"] == a["cat"] and o["slug"] != a["slug"]]
    return text_result({"agent": a["name"], "alternatives": peers, "page": SITE + "/alternatives/" + a["slug"],
                        "switch_safely": "Run old and new tools side by side for at least two weeks before cancelling."})


GENERIC_FLAGS = [
    "Data access: which accounts, inboxes, CRMs or files the agent can read and change, and whether access can be limited to read-only.",
    "Data use: whether your data trains vendor models, where it is stored, and whether a data processing agreement (DPA) is offered.",
    "Billing unit: what exactly is billed (call, minute, resolution, seat, task) and what happens when volume spikes.",
    "Human handoff: how the agent escalates to a person and whether the handoff keeps the full context.",
    "Actions needing approval: refunds, payments, emails to customers and deletions should require a human approval step.",
    "Exit: contract length, cancellation terms and whether you can export transcripts, logs and configuration.",
    "Audit trail: whether every run is logged with inputs, actions and outcome so failures can be traced.",
]


def tool_red_flags(data, args):
    a = find_by_slug(data, args.get("slug")) if args.get("slug") else None
    if args.get("slug") and not a:
        return not_found(data, args.get("slug"))
    cats = data["categories"]
    result = {"checklist": GENERIC_FLAGS, "guides": [SITE + "/blog/ai-agent-action-permissions-checklist",
                                                      SITE + "/blog/ai-agent-audit-log-checklist"]}
    if a:
        result.update({"agent": agent_card(a, cats), "agent_specific": a.get("check"),
                       "category_test": cats.get(a["cat"], {}).get("test")})
    return text_result(result)


def tool_pilot_plan(data, args):
    a = find_by_slug(data, args.get("slug"))
    if not a:
        return not_found(data, args.get("slug"))
    cats = data["categories"]
    business = str(args.get("business", "")).strip() or "your business"
    weeks = max(1, min(int(args.get("weeks", 2) or 2), 8))
    plan = [
        {"step": "Define success", "detail": f"Pick one workflow at {business} and 2-3 numbers to move (for example handled volume, error rate, hours saved). Write them down before the pilot."},
        {"step": "Collect test cases", "detail": "Gather 20-100 real past cases, remove personal data, include hard and unusual ones."},
        {"step": "Limit access", "detail": "Connect the smallest set of accounts, read-only where possible; require approval for money, customer emails and deletions."},
        {"step": "Run side by side", "detail": f"For {weeks} week(s) run {a['name']} next to the current process. Category test: {cats.get(a['cat'], {}).get('test', '')}"},
        {"step": "Check vendor terms", "detail": a.get("check")},
        {"step": "Decide", "detail": "Compare cost per completed task and error cost against the baseline. Keep, extend the pilot, or try an alternative."},
    ]
    return text_result({"agent": agent_card(a, cats), "weeks": weeks, "plan": plan,
                        "alternatives_page": SITE + "/alternatives/" + a["slug"]})


HANDLERS = {"find_agent": tool_find_agent, "agent_details": tool_agent_details, "compare_agents": tool_compare,
            "alternatives": tool_alternatives, "red_flags": tool_red_flags, "pilot_plan": tool_pilot_plan}


def tools_list(data):
    out = []
    for t in data.get("tools", []):
        if t["name"] in HANDLERS:
            item = {"name": t["name"], "title": t.get("title"), "description": f"{t['description']} When to call: {t['when']}",
                    "inputSchema": t["inputSchema"], "outputSchema": {"type": "object"},
                    "annotations": {"title": t.get("title"), "readOnlyHint": True, "destructiveHint": False,
                                    "idempotentHint": True, "openWorldHint": False}}
            if t["name"] in UI_TOOLS:
                invoking, invoked = UI_TOOLS[t["name"]]
                item["_meta"] = {"ui": {"resourceUri": WIDGET_URI}, "openai/outputTemplate": WIDGET_URI,
                                 "openai/toolInvocation/invoking": invoking, "openai/toolInvocation/invoked": invoked}
            out.append(item)
    return out


def handle(msg, ip):
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
    mid, method, params = msg.get("id"), msg["method"], msg.get("params") or {}
    if mid is None:  # notification
        return None
    data = catalog.get()

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def err(code, message, extra=None):
        e = {"code": code, "message": message}
        if extra:
            e["data"] = extra
        return {"jsonrpc": "2.0", "id": mid, "error": e}

    if method == "initialize":
        asked = params.get("protocolVersion")
        return ok({"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
                   "capabilities": {"tools": {"listChanged": False}, "resources": {"listChanged": False}},
                   "serverInfo": {"name": "bestagent-ai", "title": "BestAgent AI agent directory", "version": "1.1.0",
                                  "websiteUrl": SITE + "/mcp"},
                   "instructions": INSTRUCTIONS})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": tools_list(data)})
    if method == "resources/list":
        return ok({"resources": [{"uri": WIDGET_URI, "name": "BestAgent agent cards", "mimeType": "text/html;profile=mcp-app",
                                  "description": "Cards for agents found, compared or listed as alternatives."}]})
    if method == "resources/templates/list":
        return ok({"resourceTemplates": []})
    if method == "resources/read":
        if params.get("uri") != WIDGET_URI:
            return err(-32002, "Resource not found")
        return ok({"contents": [{"uri": WIDGET_URI, "mimeType": "text/html;profile=mcp-app", "text": widget_html(),
                                 "_meta": {"ui": {"csp": {"connectDomains": [], "resourceDomains": []}, "prefersBorder": True},
                                           "openai/widgetDescription": "Shows AI agent cards from the BestAgent AI directory with links to reviews and official sites.",
                                           "openai/widgetPrefersBorder": True}}]})
    if method == "prompts/list":
        return ok({"prompts": []})
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in HANDLERS:
            return err(-32602, f"Unknown tool: {name}")
        if not limits.hit(ip, name):
            reset = datetime.now(timezone.utc).strftime("%Y-%m-%dT23:59:59Z")
            return err(-32029, f"Daily limit of {DAILY_LIMIT} calls reached for this client.", {"resets_at": reset})
        try:
            return ok(HANDLERS[name](data, args if isinstance(args, dict) else {}))
        except (TypeError, ValueError) as e:
            return ok(text_result({"error": f"Bad arguments: {e}"}, True))
    return err(-32601, f"Method not found: {method}")


class Handler(BaseHTTPRequestHandler):
    server_version = "bestagent-mcp/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):  # no request logging (privacy)
        pass

    def client_ip(self):
        return (self.headers.get("Cf-Connecting-IP") or (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
                or self.client_address[0])

    def send(self, code, body=b"", ctype="application/json", extra=None):
        self.send_response(code)
        if body:
            self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept, Mcp-Session-Id, Mcp-Protocol-Version, Authorization")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_OPTIONS(self):
        self.send(204)

    def do_GET(self):
        if self.path.startswith("/healthz"):
            d = catalog.get()
            self.send(200, json.dumps({"ok": True, "agents": len(d["agents"]), "tools": len(tools_list(d))}).encode())
            return
        self.send(405, b'{"error":"Use POST (MCP Streamable HTTP). Docs: https://bestagent-ai.com/mcp"}', extra={"Allow": "POST, OPTIONS"})

    def do_DELETE(self):
        self.send(405, extra={"Allow": "POST, OPTIONS"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            self.send(413 if length > MAX_BODY else 400, b'{"error":"bad body"}')
            return
        try:
            msg = json.loads(self.rfile.read(length))
        except ValueError:
            self.send(400, json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}).encode())
            return
        ip = self.client_ip()
        if isinstance(msg, list):
            replies = [r for r in (handle(m, ip) for m in msg[:20]) if r]
            out = replies or None
        else:
            out = handle(msg, ip)
        if out is None:
            self.send(202)
            return
        self.send(200, json.dumps(out, ensure_ascii=False).encode("utf-8"))


def saver():
    while True:
        time.sleep(300)
        limits.save()


if __name__ == "__main__":
    catalog.get()
    threading.Thread(target=saver, daemon=True).start()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.daemon_threads = True
    server.serve_forever()
