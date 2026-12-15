# x-reader

Read public X (Twitter) posts, threads, replies, profiles and X Articles **without login, API key, or a browser** — one zero-dependency Python file.

Built for AI-agent and research workflows that need the text and metrics of a known post in seconds, not minutes of browser automation. Actively maintained and used daily in production agent pipelines (content research, reply triage, metrics checks).

## Why

- Browser-based reading is slow (minutes per post) and fragile (login walls, rate limits, 403s).
- Official API access is paid and quota-limited.
- `x-reader` uses public, unauthenticated endpoints with a fallback ladder, so a known URL/ID returns structured data in ~1–3 seconds.

## Quick start

Requires Python 3.10+. No dependencies to install.

```bash
git clone https://github.com/<your-username>/x-reader.git
cd x-reader

python3 xread.py post https://x.com/dotey/status/2132572492434682273
python3 xread.py thread 2132631888401703410 --json
python3 xread.py replies https://x.com/aiwaremax/status/2132337267641585902 --count 50 --pages 3
python3 xread.py user InfinityAI2
python3 xread.py batch urls.txt        # one URL/ID per line
```

Add `--json` to any command for structured output.

## What you get

| Command | Output |
| --- | --- |
| `post` | Full text, author, likes/reposts/replies/quotes/bookmarks/views, quoted post, media URLs; X Articles return the full Markdown body |
| `thread` | The author's self-reply chain, unrolled from any post back to the root |
| `replies` | Conversation replies with cursor pagination |
| `user` | Profile: name, bio, followers/following, banner/avatar URLs |
| `timeline` | Recent posts of an account (best-effort; upstream is intermittent) |
| `batch` | Run `post` over a file of URLs/IDs |

Every result carries a `source` field naming the route that served it, plus a `note` when a fallback route degraded completeness — so downstream code can judge how much to trust each number.

## How it works

A fallback ladder over public endpoints, richest first:

1. `api.fxtwitter.com` v1 — single post + X Article full body + full metrics
2. `api.fxtwitter.com/2` — thread unroll, replies, profile, timeline
3. `cdn.syndication.twimg.com` — official embed payload (basic fields)
4. `api.vxtwitter.com` — mirror fallback (numbers may be stale)
5. `publish.twitter.com` oEmbed — last resort (text + author)

If one route fails, the next is tried automatically. Exit codes: `0` ok, `2` bad input, `3` all routes failed (per-route errors on stderr).

## Use as an agent skill

`SKILL.md` in this repo is a ready-to-use skill definition for agent frameworks that support skill files (e.g. Muse / Muse-style skills): copy the folder into your skills directory and the agent will route known-URL X reading to this script instead of a browser.

## Scope and limits

- **Public posts only.** No login, no DMs, no protected/deleted/age-gated content, no write actions (posting, liking, following).
- **Read-only and polite.** Upstreams are volunteer-run mirrors and undocumented endpoints; keep request rates modest. This is not a bulk-crawling or monitoring tool.
- **Metrics are snapshots** at fetch time; fallback routes may omit views/bookmarks or serve stale numbers (flagged via `source`/`note`).
- Endpoints may change or disappear without notice; the ladder is maintained as they evolve.

## Maintenance

This project is actively maintained by its primary maintainer and used in daily production agent workflows. Issues and pull requests are welcome — especially new fallback routes, field-completeness fixes, and tests.

Roadmap: richer Article block rendering, optional cache layer, more offline unit tests, MCP server wrapper.

## License

MIT — see [LICENSE](LICENSE).

---

## 中文简介

`x-reader` 是一个零依赖的 Python 小工具：免登录、免 API Key、免浏览器，1–3 秒读出公开 X 帖子的正文、串文、评论区、账号资料与全量互动指标，长文（X Articles）返回全文。专为 AI 智能体与研究工作流设计，输出带 `source` 字段标明数据路线与完整度。仅读公开内容，不做写操作与批量抓取。仓库内附 `SKILL.md`，可直接作为智能体技能使用。
