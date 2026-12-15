#!/usr/bin/env python3
"""xread — read public X posts/threads/replies/articles without login or API key.

Clean-room implementation (2026-12-15) over public unauthenticated endpoints:
  1. api.fxtwitter.com v1        single post + X Article full body + full metrics
  2. api.fxtwitter.com/2         thread unroll, conversation replies, profile, timeline
  3. cdn.syndication.twimg.com   official embed payload (basic fields fallback)
  4. api.vxtwitter.com           mirror fallback (numbers may be stale)
  5. publish.twitter.com oEmbed  last resort (text + author only)

Stdlib only. Read-only. Public posts only.

Usage:
  xread.py post <url-or-id> [--json]
  xread.py thread <url-or-id> [--json]
  xread.py replies <url-or-id> [--count N] [--pages N] [--json]
  xread.py user <handle> [--json]
  xread.py timeline <handle> [--count N] [--json]
  xread.py batch <file>          one URL/id per line
Exit codes: 0 ok, 2 bad input, 3 all routes failed.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "curl/8.0"
FX1 = "https://api.fxtwitter.com"
FX2 = "https://api.fxtwitter.com/2"
SYND = "https://cdn.syndication.twimg.com/tweet-result"
VX = "https://api.vxtwitter.com"

URL_RE = re.compile(
    r"(?:https?://)?(?:www\.|mobile\.|m\.)?(?:x|twitter)\.com/"
    r"([A-Za-z0-9_]{1,20})/status(?:es)?/(\d{10,25})", re.I)
ID_RE = re.compile(r"^\d{10,25}$")


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_json(url, timeout=25):
    return json.loads(fetch(url, timeout).decode("utf-8"))


def parse_ref(value):
    v = value.strip()
    m = URL_RE.search(v)
    if m:
        return m.group(1), m.group(2)
    if ID_RE.match(v):
        return None, v
    return None, None


def article_markdown(article):
    if not article:
        return ""
    blocks = (article.get("content") or {}).get("blocks") or []
    out = []
    title = article.get("title") or ""
    if title:
        out.append(f"## {title}")
    for b in blocks:
        text = (b.get("text") or "").strip()
        if not text:
            continue
        btype = b.get("type") or ""
        if btype.startswith("header"):
            out.append(f"### {text}")
        elif btype in ("unordered-list-item", "ordered-list-item"):
            out.append(f"- {text}")
        else:
            out.append(text)
    return "\n\n".join(out)


def norm_fx(t, source="fxtwitter"):
    a = t.get("author") or {}
    media = []
    m = t.get("media") or {}
    for kind in ("photos", "videos"):
        for item in m.get(kind) or []:
            media.append({"type": kind[:-1], "url": item.get("url")})
    q = t.get("quote")
    quote = None
    if q:
        qa = q.get("author") or {}
        quote = {
            "id": q.get("id"), "url": q.get("url"),
            "author": {"name": qa.get("name"), "screen_name": qa.get("screen_name")},
            "text": q.get("text") or "",
        }
    return {
        "source": source,
        "id": t.get("id"),
        "url": t.get("url"),
        "created_at": t.get("created_at"),
        "author": {
            "name": a.get("name"), "screen_name": a.get("screen_name"),
            "followers": a.get("followers"), "following": a.get("following"),
        },
        "text": (t.get("text") or "").strip(),
        "metrics": {
            "likes": t.get("likes"), "reposts": t.get("retweets"),
            "replies": t.get("replies"), "quotes": t.get("quotes"),
            "bookmarks": t.get("bookmarks"), "views": t.get("views"),
        },
        "article_markdown": article_markdown(t.get("article")),
        "quote": quote,
        "media": media,
    }


def norm_synd(d):
    u = d.get("user") or {}
    return {
        "source": "syndication",
        "id": d.get("id_str"),
        "url": f"https://x.com/{u.get('screen_name')}/status/{d.get('id_str')}",
        "created_at": d.get("created_at"),
        "author": {"name": u.get("name"), "screen_name": u.get("screen_name"),
                   "followers": u.get("followers_count")},
        "text": (d.get("full_text") or d.get("text") or "").strip(),
        "metrics": {"likes": d.get("favorite_count"), "reposts": d.get("retweet_count"),
                    "replies": d.get("conversation_count"), "quotes": None,
                    "bookmarks": None, "views": None},
        "article_markdown": "",
        "quote": None,
        "media": [],
        "note": "syndication payload: preview text only for long-form posts; no views/bookmarks",
    }


def norm_vx(d):
    return {
        "source": "vxtwitter",
        "id": str(d.get("tweetID") or ""),
        "url": d.get("tweetURL"),
        "created_at": d.get("date"),
        "author": {"name": d.get("user_name"), "screen_name": d.get("user_screen_name")},
        "text": (d.get("text") or "").strip(),
        "metrics": {"likes": d.get("likes"), "reposts": d.get("retweets"),
                    "replies": d.get("replies"), "quotes": None,
                    "bookmarks": None, "views": None},
        "article_markdown": "",
        "quote": None,
        "media": [{"type": "media", "url": u} for u in (d.get("mediaURLs") or [])],
        "note": "vxtwitter numbers may be stale; article body is preview-only on this route",
    }


def read_post(ref):
    handle, tid = parse_ref(ref)
    if not tid:
        print(f"error: cannot parse a post id from {ref!r}", file=sys.stderr)
        sys.exit(2)
    errors = []
    routes = [
        ("fxtwitter", f"{FX1}/{handle or 'i'}/status/{tid}"),
        ("syndication", f"{SYND}?id={tid}&lang=en&token=a"),
        ("vxtwitter", f"{VX}/{handle or 'i'}/status/{tid}"),
    ]
    for name, url in routes:
        try:
            d = fetch_json(url)
            if name == "fxtwitter" and d.get("tweet"):
                return norm_fx(d["tweet"])
            if name == "syndication" and d.get("__typename") == "Tweet":
                return norm_synd(d)
            if name == "vxtwitter" and (d.get("text") is not None):
                return norm_vx(d)
            errors.append(f"{name}: empty payload")
        except Exception as e:
            errors.append(f"{name}: {e}")
    # last resort: oEmbed (needs handle for a canonical URL; use i/status form)
    try:
        post_url = f"https://x.com/{handle or 'i'}/status/{tid}"
        d = fetch_json("https://publish.twitter.com/oembed?url=" +
                       urllib.parse.quote(post_url, safe=""))
        html = d.get("html") or ""
        text = re.sub(r"<[^>]+>", " ", html)
        text = re.sub(r"\s+", " ", text).strip()
        return {
            "source": "oembed", "id": tid, "url": post_url, "created_at": None,
            "author": {"name": d.get("author_name"), "screen_name": handle},
            "text": text,
            "metrics": {"likes": None, "reposts": None, "replies": None,
                        "quotes": None, "bookmarks": None, "views": None},
            "article_markdown": "", "quote": None, "media": [],
            "note": "oEmbed last resort: text + author only",
        }
    except Exception as e:
        errors.append(f"oembed: {e}")
    print("error: all routes failed:\n  " + "\n  ".join(errors), file=sys.stderr)
    sys.exit(3)


def fmt_post(p):
    a = p["author"]
    m = p["metrics"]
    lines = [
        f"### {a.get('name')} (@{a.get('screen_name')})",
        f"URL: {p.get('url')}  (source: {p['source']}, fetched {time.strftime('%Y-%m-%d %H:%M:%S')})",
    ]
    if p.get("created_at"):
        lines.append(f"created: {p['created_at']}")
    lines.append(
        f"likes={m['likes']} reposts={m['reposts']} replies={m['replies']} "
        f"quotes={m['quotes']} bookmarks={m['bookmarks']} views={m['views']}")
    if p.get("note"):
        lines.append(f"note: {p['note']}")
    lines += ["", p["text"]]
    if p.get("article_markdown"):
        lines += ["", "--- X Article full text ---", p["article_markdown"]]
    if p.get("quote"):
        q = p["quote"]
        lines += ["", f"> quoted @{q['author'].get('screen_name')}: {q['text']}"]
    for item in p.get("media") or []:
        lines.append(f"media[{item['type']}]: {item['url']}")
    return "\n".join(lines)


def status_line(s):
    a = s.get("author") or {}
    txt = (s.get("text") or "").strip()
    meta = []
    for k in ("likes", "reposts", "replies", "bookmarks", "views"):
        if s.get(k) is not None:
            meta.append(f"{k}={s[k]}")
    head = f"@{a.get('screen_name', '?')} ({s.get('id')})"
    if meta:
        head += "  [" + ", ".join(meta) + "]"
    return head + f"\n    {txt}"


def cmd_post(args):
    p = read_post(args.ref)
    print(json.dumps(p, ensure_ascii=False, indent=2) if args.json else fmt_post(p))


def cmd_thread(args):
    handle, tid = parse_ref(args.ref)
    if not tid:
        print(f"error: bad ref {args.ref!r}", file=sys.stderr); sys.exit(2)
    try:
        d = fetch_json(f"{FX2}/thread/{tid}")
    except Exception as e:
        print(f"error: thread route failed ({e}); falling back to single post", file=sys.stderr)
        cmd_post(args); return
    thread = d.get("thread") or []
    if args.json:
        print(json.dumps({"thread": thread}, ensure_ascii=False, indent=2)); return
    print(f"thread: {len(thread)} posts")
    for i, s in enumerate(thread, 1):
        print(f"\n[{i}/{len(thread)}] " + status_line(s))


def cmd_replies(args):
    handle, tid = parse_ref(args.ref)
    if not tid:
        print(f"error: bad ref {args.ref!r}", file=sys.stderr); sys.exit(2)
    replies, thread, cursor, pages = [], [], None, 0
    while pages < args.pages:
        url = f"{FX2}/conversation/{tid}"
        if cursor:
            url += "?cursor=" + urllib.parse.quote(cursor)
        try:
            d = fetch_json(url)
        except Exception as e:
            print(f"error: conversation route failed on page {pages + 1} ({e})", file=sys.stderr)
            if not replies:
                sys.exit(3)
            break
        pages += 1
        if pages == 1:
            thread = d.get("thread") or []
        replies += d.get("replies") or []
        cursor = (d.get("cursor") or {}).get("bottom")
        if not cursor or len(replies) >= args.count:
            break
    replies = replies[: args.count]
    if args.json:
        print(json.dumps({"thread": thread, "replies": replies,
                          "pages_fetched": pages, "more_available": bool(cursor)},
                         ensure_ascii=False, indent=2)); return
    if thread:
        print(f"--- thread ({len(thread)}) ---")
        for s in thread:
            print(status_line(s) + "\n")
    print(f"--- replies ({len(replies)} shown, {pages} page(s) fetched"
          f"{', more available' if cursor else ''}) ---")
    for s in replies:
        print(status_line(s) + "\n")


def cmd_user(args):
    h = args.handle.lstrip("@")
    u, last_err = None, None
    for url in (f"{FX2}/profile/{h}", f"{FX1}/{h}"):
        for _ in range(2):
            try:
                d = fetch_json(url)
                u = d.get("user") or d
                if u and (u.get("screen_name") or u.get("name")):
                    break
                u = None
            except Exception as e:
                last_err = e
                time.sleep(1.2)
        if u:
            break
    if not u:
        print(f"error: profile routes failed ({last_err})", file=sys.stderr); sys.exit(3)
    if args.json:
        print(json.dumps(u, ensure_ascii=False, indent=2)); return
    print(f"{u.get('name')} (@{u.get('screen_name')})")
    print(f"followers={u.get('followers')} following={u.get('following')} posts={u.get('statuses')}")
    print(u.get("description") or "")


def cmd_timeline(args):
    h = args.handle.lstrip("@")
    last_err = None
    for attempt in range(3):
        try:
            d = fetch_json(f"{FX2}/profile/{h}/statuses?count={args.count}&with_replies=0")
            res = d.get("results") or []
            break
        except Exception as e:
            last_err = e
            time.sleep(1.5)
    else:
        print(f"error: timeline route failed after retries ({last_err})", file=sys.stderr); sys.exit(3)
    if args.json:
        print(json.dumps({"results": res}, ensure_ascii=False, indent=2)); return
    print(f"@{h}: {len(res)} posts")
    for s in res:
        print(status_line(s) + "\n")


def cmd_batch(args):
    refs = [ln.strip() for ln in open(args.file, encoding="utf-8") if ln.strip()]
    for ref in refs:
        try:
            print(fmt_post(read_post(ref)))
        except SystemExit:
            print(f"[{ref}] -> failed on all routes")
        print("\n" + "-" * 72 + "\n")


def main():
    p = argparse.ArgumentParser(prog="xread", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn, extra in [
        ("post", cmd_post, []),
        ("thread", cmd_thread, []),
        ("replies", cmd_replies, ["count", "pages"]),
        ("user", cmd_user, []),
        ("timeline", cmd_timeline, ["count"]),
        ("batch", cmd_batch, []),
    ]:
        sp = sub.add_parser(name)
        sp.add_argument("file" if name == "batch" else ("handle" if name in ("user", "timeline") else "ref"))
        if "count" in extra:
            sp.add_argument("--count", type=int, default=20)
        if "pages" in extra:
            sp.add_argument("--pages", type=int, default=3)
        sp.add_argument("--json", action="store_true")
        sp.set_defaults(fn=fn)
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
