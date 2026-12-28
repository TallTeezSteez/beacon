"""Read a search export you downloaded yourself: Google Search Console, Bing Webmaster Tools, or
Bing's AI Performance report. No key, no account, no request: the file is already on this computer.

The columns differ a little between exports and change over time, so this reads the header it finds
instead of assuming one exact layout. When it cannot tell what a file is, it says so and changes
nothing. Numbers are kept as the file wrote them, with a numeric copy for sorting.
"""
import csv
import datetime
import io
import pathlib
import re

MAX_ROWS = 5000

URL_NAMES = {"page", "pages", "top pages", "url", "urls", "address", "landing page", "page url"}
QUERY_NAMES = {"query", "queries", "top queries", "search query", "phrase", "keyword", "grounding query", "grounding queries"}
DATE_NAMES = {"date", "day", "period"}
NUMBER_NAMES = {"clicks", "impressions", "ctr", "position", "average position", "avg position", "avg. position",
                "citations", "citation", "cited pages", "views", "users", "sessions", "conversions"}


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").strip().lower()).strip()


def _number(text):
    text = (text or "").strip().replace(",", "")
    if text.endswith("%"):
        try:
            return round(float(text[:-1]) / 100, 4)
        except ValueError:
            return None
    try:
        return float(text) if "." in text else int(text)
    except ValueError:
        return None


def _pick(headers, names):
    for i, h in enumerate(headers):
        if h in names:
            return i
    for i, h in enumerate(headers):
        if any(h.startswith(n + " ") or h.endswith(" " + n) for n in names):
            return i
    return None


def read(path):
    """Returns {kind, columns, rows, source, imported_at} or raises ValueError with a plain sentence."""
    path = pathlib.Path(path)
    if not path.is_file():
        raise ValueError(f"There is no file at {path}.")
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    if not raw.strip():
        raise ValueError("That file is empty.")
    try:
        dialect = csv.Sniffer().sniff(raw[:4000], delimiters=",\t;")
        rows = list(csv.reader(io.StringIO(raw), dialect))
    except csv.Error:
        rows = list(csv.reader(io.StringIO(raw)))
    if len(rows) < 2:
        raise ValueError("That file has no rows under its heading.")
    headers = [_norm(h) for h in rows[0]]
    body = [row for row in rows[1:] if any(cell.strip() for cell in row)]
    url_i, query_i, date_i = _pick(headers, URL_NAMES), _pick(headers, QUERY_NAMES), _pick(headers, DATE_NAMES)
    number_cols = [i for i, h in enumerate(headers) if h in NUMBER_NAMES or any(h.startswith(n + " ") for n in NUMBER_NAMES)]
    if "citation" in " ".join(headers):
        kind = "bing-ai"
    elif query_i is not None:
        kind = "queries"
    elif url_i is not None:
        kind = "pages"
    elif date_i is not None:
        kind = "dates"
    else:
        raise ValueError("Beacon does not recognize these columns. Export the table from Google Search Console "
                         "(Queries or Pages) or Bing Webmaster Tools, then try again.")
    out = []
    for row in body[:MAX_ROWS]:
        row = row + [""] * (len(headers) - len(row))
        item = {}
        for i, name in enumerate(headers):
            if not name:
                continue
            value = row[i].strip()
            item[name] = _number(value) if i in number_cols and value != "" else value
        if query_i is not None:
            item["query"] = row[query_i].strip()
        if url_i is not None:
            item["url"] = row[url_i].strip()
        if date_i is not None:
            item["date"] = row[date_i].strip()
        out.append(item)
    return {"kind": kind, "columns": headers, "rows": out, "source": path.name,
            "imported_at": datetime.datetime.now().isoformat(timespec="minutes")}


def summary(data):
    """A short plain sentence for the dashboard: what was read and how much of it."""
    if not data:
        return ""
    kind = {"bing-ai": "Bing AI Performance", "queries": "search queries", "pages": "search pages", "dates": "search by day"}.get(data.get("kind"), "search data")
    return f"{len(data.get('rows', []))} rows of {kind} from {data.get('source', 'a file')}"


def table(data, limit=40):
    """Rows shaped for the dashboard: a heading list and a list of cell lists. Recognized fields first."""
    if not data or not data.get("rows"):
        return [], []
    kind = data.get("kind")
    rows = data["rows"][:limit]
    if kind == "queries":
        heads = ["Query", "Clicks", "Impressions", "Position"]
        body = [[r.get("query", ""), r.get("clicks", ""), r.get("impressions", ""), r.get("position", "")] for r in rows]
    elif kind == "pages":
        heads = ["Page", "Clicks", "Impressions", "Position"]
        body = [[r.get("url", ""), r.get("clicks", ""), r.get("impressions", ""), r.get("position", "")] for r in rows]
    elif kind == "bing-ai":
        heads = ["Page", "Citations", "Grounding query", "Date"]
        body = [[r.get("url", ""), r.get("citations", r.get("citation", "")), r.get("grounding query", r.get("grounding queries", "")), r.get("date", "")] for r in rows]
    else:
        heads = [h.replace(" ", " ").title() for h in data.get("columns", [])[:4]]
        body = [[r.get(h, "") for h in data.get("columns", [])[:4]] for r in rows]
    return heads, body
