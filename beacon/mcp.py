"""A small MCP server: lets an AI assistant read Beacon over a pipe, on this computer only.

MCP (Model Context Protocol) is the plug shape chat apps such as Claude Desktop, Cursor and Codex
already know. This server speaks the plain stdio version: one JSON-RPC message per line in, one per
line out. It adds no package and opens no port, so nothing on the network can reach it.

Start it from a chat app's MCP settings with:

    python <beacon folder>/run.py mcp

The tools are read-first. Two write, and only into Beacon's own data/ folder: `beacon_check` saves a snapshot,
and `beacon_market_draft` saves a post as a draft in the marketing notebook for the owner to review. Nothing
here changes a site, and nothing is ever posted or sent.
"""
import json
import sys
import traceback

from . import aeo, audit, coach, market, store
from .page import read_pages
from .site import Site

PROTOCOL = "2025-06-18"
SERVER = {"name": "beacon", "version": "1.1.0"}

TOOLS = [
    {"name": "beacon_sites", "description": "List the websites Beacon looks after, with their address or folder.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "beacon_report", "description": "The newest SEO check and traction numbers for a site, as plain text. "
                                             "Start here when asked what is wrong with a site.",
     "inputSchema": {"type": "object", "properties": {"site": {"type": "string", "description": "Site name, folder or address. Omit when there is only one."}},
                     "additionalProperties": False}},
    {"name": "beacon_score", "description": "The AI-answer score (0-100) for every page, with the facts behind it: "
                                            "answer-first opening, comparison, numbers, headings, questions, date, author.",
     "inputSchema": {"type": "object", "properties": {"site": {"type": "string"}}, "additionalProperties": False}},
    {"name": "beacon_coach", "description": "An ordered plan of what to fix first, with steps and the pages affected. "
                                            "Use format=json when a program will read it.",
     "inputSchema": {"type": "object", "properties": {"site": {"type": "string"},
                                                       "format": {"type": "string", "enum": ["markdown", "json"]}},
                     "additionalProperties": False}},
    {"name": "beacon_gaps", "description": "Phrases people type that a page does not use, and questions no heading asks.",
     "inputSchema": {"type": "object", "properties": {"site": {"type": "string"}, "page": {"type": "string"}},
                     "additionalProperties": False}},
    {"name": "beacon_check", "description": "Run the checks again on a site (reads the live site for an address site). "
                                            "This writes only Beacon's own snapshot, never the site.",
     "inputSchema": {"type": "object", "properties": {"site": {"type": "string"},
                                                       "live": {"type": "boolean", "default": True}},
                     "additionalProperties": False}},
    {"name": "beacon_try", "description": "Set a copy of a site's folder against the site itself: what the copy would fix, what it would "
                                          "break, and whether it is safe to apply. Reads both folders; saves nothing and changes nothing.",
     "inputSchema": {"type": "object", "properties": {"site": {"type": "string"},
                                                       "folder": {"type": "string", "description": "The folder of the copy, on this computer."}},
                     "required": ["folder"], "additionalProperties": False}},
    {"name": "beacon_market", "description": "The marketing notebook for a site, as plain text: the business card (who it is for, "
                                             "what it offers, how it talks), the plan with what is done and what to do next, where it "
                                             "is listed, and ideas from what people ask. Read this before writing any marketing.",
     "inputSchema": {"type": "object", "properties": {"site": {"type": "string"}}, "additionalProperties": False}},
    {"name": "beacon_market_draft", "description": "Save a post you wrote into the site's marketing notebook as a draft for the owner "
                                                   "to review. It is never posted or sent; this writes only Beacon's own notebook.",
     "inputSchema": {"type": "object", "properties": {"site": {"type": "string"}, "text": {"type": "string", "description": "The post, ready to paste."},
                                                       "where": {"type": "string", "description": "Where it is meant to go, like: Google Business Profile."}},
                     "required": ["text"], "additionalProperties": False}},
]


def _site(args):
    """The Site the tool should read. Raises ValueError with a sentence a person can act on."""
    from .cli import find_site
    try:
        return find_site((args or {}).get("site") or None)
    except SystemExit as err:
        raise ValueError(str(err)) from None


def _text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=1)


def _sites(args):
    rows = [{"key": k, "name": v.get("name"), "where": store.where(v)} for k, v in store.sites().items()]
    return _text(rows) if rows else "No sites yet. Add one with: beacon add <folder or address>"


def _report(args):
    site = _site(args)
    lines = []
    from .cli import report
    report(site, say=lines.append)
    return "\n".join(lines)


def _score(args):
    site = _site(args)
    pages = read_pages(site)
    result = aeo.analyze(site, pages)
    rows = [{"page": name, "label": site.label(name), **row} for name, row in result["pages"].items()]
    return _text({"site": site.name, "average": result["average"], "scored_pages": result["scored_pages"], "pages": rows})


def _coach(args):
    site = _site(args)
    pages = read_pages(site)
    _, issues = audit.audit(site, pages=pages)
    result = aeo.analyze(site, pages)
    return _text(coach.brief(site, pages, issues, result, fmt=(args or {}).get("format", "markdown")))


def _gaps(args):
    site = _site(args)
    lines = []
    from .cli import report
    report(site, only_gaps_for=(args or {}).get("page") or None, gaps=True, say=lines.append)
    return "\n".join(lines)


def _check(args):
    site = _site(args)
    lines = []
    from .cli import run_check
    code = run_check(site, live=bool((args or {}).get("live", True)), say=lines.append)
    return _text({"exit_code": code, "said": lines})


def _try(args):
    folder = str((args or {}).get("folder") or "").strip()
    if not folder:
        raise ValueError("Which folder holds the copy?")
    lines = []
    from .cli import run_try
    try:
        code = run_try(folder, _site(args), say=lines.append)
    except SystemExit as err:
        raise ValueError(str(err)) from None
    return _text({"exit_code": code, "said": lines})


def _market(args):
    site = _site(args)
    snaps = store.snapshots(site.key)
    lines = []
    market.brief(site.key, site, next((s for s in reversed(snaps) if "issues" in s), None),
                 next((s for s in reversed(snaps) if "gathered_at" in s), None), say=lines.append)
    return "\n".join(lines)


def _market_draft(args):
    site = _site(args)
    return market.apply(site.key, {"do": "post", "text": (args or {}).get("text"), "where": (args or {}).get("where")})


HANDLERS = {"beacon_market": _market, "beacon_market_draft": _market_draft, "beacon_sites": _sites, "beacon_report": _report, "beacon_score": _score, "beacon_coach": _coach,
            "beacon_gaps": _gaps, "beacon_check": _check, "beacon_try": _try}


def _answer(message):
    method = message.get("method")
    ident = message.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": ident, "result": {
            "protocolVersion": PROTOCOL, "capabilities": {"tools": {"listChanged": False}}, "serverInfo": SERVER}}
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": ident, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": ident, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        if name not in HANDLERS:
            return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32602, "message": f"No tool named {name}."}}
        try:
            text = HANDLERS[name](args)
            return {"jsonrpc": "2.0", "id": ident, "result": {"content": [{"type": "text", "text": text}], "isError": False}}
        except ValueError as err:
            return {"jsonrpc": "2.0", "id": ident, "result": {"content": [{"type": "text", "text": str(err)}], "isError": True}}
        except Exception as err:  # a tool must answer with a sentence, not kill the server
            traceback.print_exc(file=sys.stderr)
            return {"jsonrpc": "2.0", "id": ident, "result": {"content": [{"type": "text", "text": f"Beacon could not do that: {err}"}], "isError": True}}
    if ident is None:
        return None  # a notification we do not handle
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"Unknown method {method}."}}


def serve(stdin=None, stdout=None):
    """Read one message per line until the pipe closes. Nothing is printed except protocol messages."""
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "That was not JSON."}}
        else:
            try:
                reply = _answer(message)
            except Exception as err:  # never leave a request unanswered
                traceback.print_exc(file=sys.stderr)
                reply = {"jsonrpc": "2.0", "id": message.get("id"), "error": {"code": -32603, "message": str(err)}}
        if reply is not None:
            stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            stdout.flush()
    return 0
