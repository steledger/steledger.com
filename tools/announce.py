#!/usr/bin/env python3
"""Post to Bluesky as @steledger.com. Stdlib only.

    python tools/announce.py <slug>                  # show the announcement, send nothing
    python tools/announce.py <slug> --send           # announce a published blog post
    python tools/announce.py --file NOTE.txt [--send] [--reply-to AT_URI] [--pin]
    python tools/announce.py --check                 # sign in, show the account

Run by hand after the post is live — there is no CI, and a person should see the
text before it goes out. Refuses to send unless every steledger.com link in the
text already answers 200, so an announcement never points at an undeployed page.

Links are made clickable with facets (Bluesky does not autolink text); in a
`--file`, `[label](https://…)` shows just the label. The first steledger.com
link gets a link card built from that page's own OG tags.
`--file` posts any text (a note, a reply); `--reply-to` threads it under a post;
`--pin` pins the new post on the profile.

Auth: an app password for the handle, BSKY_APP_PASSWORD in .common_envs
(gitignored). The project moved here from X on 2026-12-23.
"""
from __future__ import annotations

import datetime as dt
import html.parser
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402 — POSTS, KINDS, SITE_URL: one source for post metadata

ENV_FILE = build.ROOT / ".common_envs"
HANDLE = "steledger.com"
ENTRYWAY = "https://bsky.social"
LIMIT = 300  # graphemes; code points are close enough for this text
URL_RE = re.compile(r"https://[^\s)\"'<>]+[^\s)\"'<>.,;:!?]")
UA = "steledger-announce/1.0"


def load_env() -> dict:
    env = {}
    for line in ENV_FILE.read_text().splitlines():
        line = line.strip().removeprefix("export ")
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip().strip("'\"")
    return env


def call(url: str, token: str | None = None, body: dict | bytes | None = None,
         ctype: str = "application/json") -> dict:
    headers = {"User-Agent": UA}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        headers["Content-Type"] = ctype
    req = urllib.request.Request(url, data=data, headers=headers,
                                 method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        sys.exit(f"Bluesky refused {url.split('/xrpc/')[-1]}: {e.code} "
                 f"{e.read().decode(errors='replace')[:300]}")


class Session:
    def __init__(self) -> None:
        s = call(f"{ENTRYWAY}/xrpc/com.atproto.server.createSession",
                 body={"identifier": HANDLE, "password": load_env()["BSKY_APP_PASSWORD"]})
        self.did, self.token = s["did"], s["accessJwt"]
        services = (s.get("didDoc") or {}).get("service", [])
        self.pds = next((x["serviceEndpoint"] for x in services
                         if x.get("id") == "#atproto_pds"), ENTRYWAY)

    def xrpc(self, method: str, body=None, ctype="application/json", **query) -> dict:
        url = f"{self.pds}/xrpc/{method}"
        if query:
            url += "?" + urllib.parse.urlencode(query)
        return call(url, self.token, body, ctype)


def compose(post: dict) -> str:
    """A blog post's announcement: kind and title, description, URL — within the limit."""
    url = build.SITE_URL + build.post_url(post)
    head = f"{build.KINDS[post['kind']]}: {post['title']}"
    body = post["description"]
    room = LIMIT - len(url) - len(head) - 4  # two blank-line separators
    if len(body) > room:
        body = body[: room - 1].rsplit(" ", 1)[0].rstrip(",;:—- ") + "…"
    return f"{head}\n\n{body}\n\n{url}"


def render(source: str) -> tuple[str, list[tuple[int, int, str]]]:
    """Plain text plus its links as (byteStart, byteEnd, uri).

    Bluesky does not autolink, and it counts a link's full text against the limit,
    so `[label](https://…)` shows only the label and links it; bare https URLs are
    linked as they stand. Offsets are UTF-8 bytes, as facets require.
    """
    out, links, pos = "", [], 0
    for m in re.finditer(r"\[([^\]]+)\]\((https://[^)\s]+)\)|" + URL_RE.pattern, source):
        out += source[pos:m.start()]
        label, uri = (m.group(1), m.group(2)) if m.group(1) else (m.group(), m.group())
        start = len(out.encode())
        out += label
        links.append((start, len(out.encode()), uri))
        pos = m.end()
    return out + source[pos:], links


def facets(links: list[tuple[int, int, str]]) -> list[dict]:
    return [{"index": {"byteStart": a, "byteEnd": b},
             "features": [{"$type": "app.bsky.richtext.facet#link", "uri": uri}]}
            for a, b, uri in links]


def own_links(links: list[tuple[int, int, str]]) -> list[str]:
    site = urllib.parse.urlsplit(build.SITE_URL).netloc
    return [uri for _, _, uri in links if urllib.parse.urlsplit(uri).netloc == site]


class _OG(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.og: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and (a.get("property") or "").startswith("og:"):
            self.og.setdefault(a["property"][3:], a.get("content") or "")


def fetch(url: str) -> tuple[int, bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        return e.code, b"", ""
    except urllib.error.URLError:
        return 0, b"", ""


def card(session: Session, url: str) -> dict | None:
    """An external embed from the page's OG tags, with its image uploaded as a blob."""
    status, page, _ = fetch(url)
    if status != 200:
        return None
    p = _OG()
    p.feed(page.decode("utf-8", errors="replace"))
    og = p.og
    if not og.get("title"):
        return None  # not a page (a text file, say): the facet alone is enough
    ext = {"uri": url, "title": og["title"], "description": og.get("description", "")}
    if og.get("image"):
        status, img, ctype = fetch(og["image"])
        if status == 200 and img:
            ext["thumb"] = session.xrpc("com.atproto.repo.uploadBlob", img,
                                        ctype or "image/png")["blob"]
    return {"$type": "app.bsky.embed.external", "external": ext}


def reply_ref(session: Session, uri: str) -> dict:
    """Thread under `uri`, keeping the root of its thread as the root."""
    repo, collection, rkey = uri.removeprefix("at://").split("/")
    rec = call(f"{ENTRYWAY}/xrpc/com.atproto.repo.getRecord?" + urllib.parse.urlencode(
        {"repo": repo, "collection": collection, "rkey": rkey}))
    parent = {"uri": rec["uri"], "cid": rec["cid"]}
    root = (rec["value"].get("reply") or {}).get("root", parent)
    return {"root": root, "parent": parent}


def web_url(uri: str) -> str:
    return f"https://bsky.app/profile/{HANDLE}/post/{uri.rsplit('/', 1)[-1]}"


def send(text: str, links: list, reply_to: str | None, pin: bool) -> None:
    session = Session()
    record = {"$type": "app.bsky.feed.post", "text": text, "langs": ["en"],
              "createdAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")}
    if links:
        record["facets"] = facets(links)
    if (own := own_links(links)) and (embed := card(session, own[0])):
        record["embed"] = embed
    if reply_to:
        record["reply"] = reply_ref(session, reply_to)
    made = session.xrpc("com.atproto.repo.createRecord", {
        "repo": session.did, "collection": "app.bsky.feed.post", "record": record})
    print(f"\nPosted: {web_url(made['uri'])}\n  {made['uri']}")
    if pin:
        prof = session.xrpc("com.atproto.repo.getRecord", repo=session.did,
                            collection="app.bsky.actor.profile", rkey="self")
        value = prof["value"]
        value["pinnedPost"] = {"uri": made["uri"], "cid": made["cid"]}
        session.xrpc("com.atproto.repo.putRecord", {
            "repo": session.did, "collection": "app.bsky.actor.profile", "rkey": "self",
            "record": value, "swapRecord": prof["cid"]})
        print("  pinned on the profile")


def option(name: str) -> str | None:
    args = sys.argv[1:]
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            sys.exit(f"{name} needs a value")
        return args[i + 1]
    return None


def main() -> None:
    if "--check" in sys.argv[1:]:
        s = Session()
        print(f"@{HANDLE} = {s.did}; PDS {s.pds}")
        return

    path, reply_to = option("--file"), option("--reply-to")
    if path:
        text = Path(path).read_text(encoding="utf-8").strip()
    else:
        skip = {path, reply_to}
        args = [a for a in sys.argv[1:] if not a.startswith("--") and a not in skip]
        if len(args) != 1:
            sys.exit(__doc__)
        posts = {p["slug"]: p for p in build.POSTS}
        if args[0] not in posts:
            sys.exit(f"no published post {args[0]!r}; drafts cannot be announced")
        text = compose(posts[args[0]])
    text, links = render(text)
    print(text, f"\n\n[{len(text)}/{LIMIT} characters]")
    if len(text) > LIMIT:
        sys.exit("Too long for one post.")

    if "--send" not in sys.argv[1:]:
        print("\nDry run. Add --send to post it.")
        return
    for url in own_links(links):
        if fetch(url)[0] != 200:
            sys.exit(f"\n{url} is not live yet — push and let the site sync first.")
    send(text, links, reply_to, "--pin" in sys.argv[1:])


if __name__ == "__main__":
    main()
