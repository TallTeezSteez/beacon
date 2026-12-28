"""Tells Bing and the other IndexNow search engines which pages changed, so they are picked up in minutes
instead of at the next crawl. Free, no account. (Google does not use IndexNow; it reads the sitemap.)

The site proves it is yours with a key file at its root: <32 hex characters>.txt holding that same key.
The key is public by design, not a secret.
"""
import json
import re
import urllib.error
import urllib.request

MEANING = {200: "accepted", 202: "received, key check pending", 400: "bad request", 403: "key not valid",
           422: "addresses do not belong to the site", 429: "too many requests, try later"}


def tell(site, pages=None):
    """Returns (ok, sentence)."""
    keys = [f for f in site.built.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}", f.stem) and f.read_text().strip() == f.stem]
    if len(keys) != 1:
        return False, "This site has no IndexNow key file yet (a file named <32 letters and digits>.txt in its root)."
    key = keys[0].stem
    if pages:
        urls = [site.url_of("index" if p in ("index", "/", "home") else p.strip("/")) for p in pages]
    else:
        sm = site.built / "sitemap.xml"
        urls = re.findall(r"<loc>(.*?)</loc>", sm.read_text(encoding="utf-8")) if sm.exists() else []
    if not urls:
        return False, "There are no page addresses to send."
    agent = {"User-Agent": "Mozilla/5.0 (compatible; site-check)"}
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{site.url}/{key}.txt", headers=agent), timeout=20) as r:
            live = r.read().decode().strip()
    except urllib.error.URLError as err:
        return False, f"The key file is not live yet ({err}). Wait for the site to update, then try again."
    if live != key:
        return False, "The live key file does not match. Wait for the site to update, then try again."
    body = json.dumps({"host": site.host(), "key": key, "keyLocation": f"{site.url}/{key}.txt", "urlList": urls}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8", **agent})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status = r.status
    except urllib.error.HTTPError as err:
        status = err.code
    except urllib.error.URLError as err:
        return False, f"IndexNow did not answer ({err})."
    return status in (200, 202), f"Sent {len(urls)} page{'s' if len(urls) != 1 else ''} to Bing: {MEANING.get(status, f'unexpected answer {status}')}."
