---
name: x-reader
description: Read public X (Twitter) posts, threads, replies and X Articles without login, API key or browser, via public unauthenticated endpoints (fxtwitter primary). Use when a specific X post URL/ID or account is known and its text, metrics, thread or comments are needed. Not for posting, liking, DMs, private content, or bulk crawling.
---

# X Reader

Default route for reading public X posts: known URL/ID → this skill's script (seconds); script fully down or login-only content needed (DMs, own-account backend, follower lists) → browser. Discovery (finding posts) belongs to search, not this skill — upstream search endpoints are unstable.

Implementation: `xread.py` in this repo root (Python standard library, zero dependencies). Route ladder: fxtwitter v1/v2 → syndication → vxtwitter → oEmbed, with automatic fallback. Typical latency: single post/article ~1.5s, thread ~1.2s, replies 1–3s. Metrics are fetch-time snapshots.

## Usage

```bash
python3 xread.py post <url-or-id>            # post: text + full metrics; X Articles include full body
python3 xread.py thread <url-or-id>          # author thread, unrolled back to the root post
python3 xread.py replies <url-or-id> --count 50 --pages 3   # replies, cursor-paginated
python3 xread.py user <handle>               # profile
python3 xread.py timeline <handle> --count 10  # recent posts (upstream intermittent; script retries)
python3 xread.py batch <file>                # one URL/ID per line
# add --json to any command for structured JSON
```

## Fields and completeness

- `post` (fxtwitter route): text, author, likes/reposts/replies/quotes/bookmarks/views, quoted post, media URLs; X Articles return full Markdown. Richest route.
- `thread`: the author's self-reply chain only; other people's replies are not mixed in.
- `replies`: paginated; total count follows the root post's replies metric, returned rows may be fewer (upstream page caps).
- Fallback routes degrade: syndication gives preview text + likes/replies only; vxtwitter numbers may be stale; oEmbed gives text + author. The `source` and `note` fields flag the route — weight numbers accordingly (fxtwitter > syndication > vxtwitter).

## Scope

Good for: reading known posts/threads/articles/replies, profile and recent-post checks, batch metrics verification, feeding teardown and reply workflows.
Not for: write actions, DMs, protected/deleted/age-gated posts, own-account backend data, site-wide discovery, bulk crawling or polling (upstreams are volunteer mirrors; keep rates modest).

## Failure handling

Exit code 3 = all routes failed: read the per-route errors on stderr; if the post is deleted/protected, report that instead of retry-looping. Occasional upstream 500/503 (timeline/search most often): retry once after a few seconds, then fall back to a browser.
