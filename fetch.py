#!/usr/bin/env python3
"""Zero-dependency daily AI, Tech, and GitHub briefing fetcher."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import email.utils
import html
import json
import os
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
SOURCES_PATH = BASE_DIR / "sources.json"
STATE_DIR = BASE_DIR / "state"
SEEN_PATH = STATE_DIR / "seen.json"
DATA_DIR = BASE_DIR / "data"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)


def detect_proxies() -> dict[str, str]:
    """Detect HTTP/HTTPS proxy from env or macOS SystemConfiguration."""
    env_http = os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
    env_https = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if env_http or env_https:
        proxies = {}
        if env_http:
            proxies["http"] = env_http
        if env_https:
            proxies["https"] = env_https
        return proxies

    proxies = urllib.request.getproxies()
    if proxies.get("http") or proxies.get("https"):
        return {k: v for k, v in proxies.items() if k in ("http", "https")}

    if sys.platform == "darwin":
        try:
            out = subprocess.check_output(
                ["scutil", "--proxy"], text=True, timeout=3
            )
            http_en = re.search(r"HTTPEnable\s*:\s*1", out)
            https_en = re.search(r"HTTPSEnable\s*:\s*1", out)
            http_host = re.search(r"HTTPProxy\s*:\s*(\S+)", out)
            http_port = re.search(r"HTTPPort\s*:\s*(\d+)", out)
            https_host = re.search(r"HTTPSProxy\s*:\s*(\S+)", out)
            https_port = re.search(r"HTTPSPort\s*:\s*(\d+)", out)
            found: dict[str, str] = {}
            if http_en and http_host and http_port:
                found["http"] = f"http://{http_host.group(1)}:{http_port.group(1)}"
            if https_en and https_host and https_port:
                found["https"] = f"http://{https_host.group(1)}:{https_port.group(1)}"
            if found:
                return found
        except Exception:
            pass
    return {}


def build_opener(proxies: dict[str, str]) -> urllib.request.OpenerDirector:
    handlers: list[Any] = []
    if proxies:
        handlers.append(urllib.request.ProxyHandler(proxies))
    ctx = ssl.create_default_context()
    handlers.append(urllib.request.HTTPSHandler(context=ctx))
    return urllib.request.build_opener(*handlers)


def http_get(
    opener: urllib.request.OpenerDirector,
    url: str,
    timeout: int = 12,
    headers: dict[str, str] | None = None,
) -> bytes:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with opener.open(req, timeout=timeout) as resp:
        return resp.read()


def clean_html(raw: str | None, max_len: int = 380) -> str:
    if not raw:
        return ""
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text


def normalize_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    try:
        p = urllib.parse.urlsplit(url)
        scheme = p.scheme.lower() or "https"
        netloc = p.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        path = p.path.rstrip("/")
        # Strip tracking query params
        qs = urllib.parse.parse_qsl(p.query, keep_blank_values=False)
        kept = [
            (k, v)
            for k, v in qs
            if not k.lower().startswith("utm_")
            and k.lower() not in ("ref", "source", "fbclid", "gclid", "mc_cid", "mc_eid")
        ]
        query = urllib.parse.urlencode(kept)
        return urllib.parse.urlunsplit((scheme, netloc, path, query, ""))
    except Exception:
        return url


def parse_date(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    s = value.strip()
    try:
        parsed = email.utils.parsedate_to_datetime(s)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except Exception:
        pass
    iso = s.replace("Z", "+00:00")
    try:
        parsed = dt.datetime.fromisoformat(iso)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except Exception:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(s[: len(fmt)], fmt).replace(tzinfo=dt.timezone.utc)
        except Exception:
            continue
    return None


def load_seen() -> dict[str, str]:
    if not SEEN_PATH.exists():
        return {}
    try:
        data = json.loads(SEEN_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    except Exception:
        pass
    return {}


def save_seen(seen: dict[str, str], retain_days: int = 30) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=retain_days)).date().isoformat()
    pruned = {k: v for k, v in seen.items() if v >= cutoff}
    SEEN_PATH.write_text(
        json.dumps(pruned, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def mark_from_brief(brief_path: Path) -> int:
    if not brief_path.exists():
        print(f"Brief file not found: {brief_path}", file=sys.stderr)
        return 0
    text = brief_path.read_text(encoding="utf-8")
    urls = re.findall(r"https?://[^\s\)\]>\"']+", text)
    seen = load_seen()
    today = dt.datetime.now().date().isoformat()
    added = 0
    for u in urls:
        u = u.rstrip(".,;:!?")
        norm = normalize_url(u)
        if norm and norm not in seen:
            seen[norm] = today
            added += 1
        elif norm:
            seen[norm] = today
    save_seen(seen)
    print(f"Recorded {len(urls)} URLs ({added} newly added) from {brief_path.name} into {SEEN_PATH}")
    return added


def _first_child(parent: ET.Element, paths: list[str], ns: dict[str, str]) -> ET.Element | None:
    for p in paths:
        el = parent.find(p, ns) if ":" in p else parent.find(p)
        if el is not None:
            return el
    return None


def fetch_rss_feed(
    opener: urllib.request.OpenerDirector,
    feed_cfg: dict[str, Any],
    cutoff_utc: dt.datetime,
) -> tuple[str, list[dict[str, Any]], str | None]:
    name = feed_cfg["name"]
    url = feed_cfg["url"]
    category = feed_cfg.get("category", "RSS")
    limit = int(feed_cfg.get("limit", 8))
    try:
        raw = http_get(opener, url, timeout=14)
        # Strip leading BOM or whitespace
        raw = raw.lstrip(b"\xef\xbb\xbf \t\r\n")
        root = ET.fromstring(raw)
        items: list[dict[str, Any]] = []

        # RSS 2.0
        channel_items = root.findall(".//item")
        if channel_items:
            for it in channel_items:
                title = clean_html(it.findtext("title"), 200)
                link = (it.findtext("link") or "").strip()
                pub = (
                    it.findtext("pubDate")
                    or it.findtext("{http://purl.org/dc/elements/1.1/}date")
                    or it.findtext("date")
                )
                pub_dt = parse_date(pub)
                if pub_dt and pub_dt < cutoff_utc:
                    continue
                desc = (
                    it.findtext("description")
                    or it.findtext("{http://purl.org/rss/1.0/modules/content/}encoded")
                    or ""
                )
                if title and link:
                    items.append(
                        {
                            "source": name,
                            "category": category,
                            "title": title,
                            "url": link,
                            "published": pub_dt.isoformat() if pub_dt else (pub or ""),
                            "summary": clean_html(desc, 420),
                        }
                    )
                if len(items) >= limit:
                    break
        else:
            # Atom 1.0
            ns = {"a": "http://www.w3.org/2005/Atom"}
            entries = root.findall("a:entry", ns) or root.findall(".//entry")
            for entry in entries:
                title_el = entry.find("a:title", ns)
                if title_el is None:
                    title_el = entry.find("title")
                title = clean_html(title_el.text if title_el is not None else "", 200)
                link = ""
                for l_el in entry.findall("a:link", ns) or entry.findall("link"):
                    rel = l_el.attrib.get("rel", "alternate")
                    href = l_el.attrib.get("href", "")
                    if href and rel in ("alternate", ""):
                        link = href
                        break
                if not link:
                    first_l = entry.find("a:link", ns) or entry.find("link")
                    if first_l is not None:
                        link = first_l.attrib.get("href", "")
                pub_el = _first_child(
                    entry, ["a:published", "a:updated", "published", "updated"], ns
                )
                pub = pub_el.text if pub_el is not None else None
                pub_dt = parse_date(pub)
                if pub_dt and pub_dt < cutoff_utc:
                    continue
                sum_el = _first_child(
                    entry, ["a:summary", "a:content", "summary", "content"], ns
                )
                desc = sum_el.text if sum_el is not None else ""
                if title and link:
                    items.append(
                        {
                            "source": name,
                            "category": category,
                            "title": title,
                            "url": link,
                            "published": pub_dt.isoformat() if pub_dt else (pub or ""),
                            "summary": clean_html(desc, 420),
                        }
                    )
                if len(items) >= limit:
                    break

        return name, items, None
    except Exception as e:
        return name, [], str(e)


def fetch_hacker_news(
    opener: urllib.request.OpenerDirector,
    cfg: dict[str, Any],
    cutoff_utc: dt.datetime,
) -> tuple[str, list[dict[str, Any]], str | None]:
    items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    try:
        fp_limit = int(cfg.get("front_page_limit", 25))
        fp_url = f"https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage={fp_limit}"
        fp_data = json.loads(http_get(opener, fp_url, timeout=12).decode("utf-8"))

        min_pts = int(cfg.get("recent_high_points_min", 90))
        rec_limit = int(cfg.get("recent_limit", 20))
        since_ts = int(cutoff_utc.timestamp())
        rec_url = (
            "https://hn.algolia.com/api/v1/search_by_date?tags=story"
            f"&numericFilters=points>{min_pts},created_at_i>{since_ts}"
            f"&hitsPerPage={rec_limit}"
        )
        rec_data = json.loads(http_get(opener, rec_url, timeout=12).decode("utf-8"))

        for hit in (fp_data.get("hits", []) + rec_data.get("hits", [])):
            oid = str(hit.get("objectID", ""))
            if not oid or oid in seen_ids:
                continue
            seen_ids.add(oid)
            title = (hit.get("title") or "").strip()
            hn_url = f"https://news.ycombinator.com/item?id={oid}"
            target_url = (hit.get("url") or hn_url).strip()
            points = hit.get("points") or 0
            comments = hit.get("num_comments") or 0
            if not title:
                continue
            items.append(
                {
                    "source": "Hacker News",
                    "category": "HN热议",
                    "title": title,
                    "url": target_url,
                    "hn_url": hn_url,
                    "points": points,
                    "comments": comments,
                    "published": hit.get("created_at") or "",
                    "summary": f"{points} points · {comments} comments · HN讨论: {hn_url}",
                }
            )
        items.sort(key=lambda x: x.get("points", 0), reverse=True)
        return "Hacker News", items[:30], None
    except Exception as e:
        return "Hacker News", [], str(e)


def fetch_github_trending(
    opener: urllib.request.OpenerDirector,
    cfg: dict[str, Any],
) -> tuple[str, list[dict[str, Any]], str | None]:
    items: list[dict[str, Any]] = []
    limit = int(cfg.get("limit", 15))
    try:
        for url in cfg.get("urls", ["https://github.com/trending?since=daily"]):
            page = http_get(opener, url, timeout=14).decode("utf-8", errors="replace")
            articles = re.findall(r"<article class=\"Box-row\">(.*?)</article>", page, flags=re.S)
            for art in articles[:limit]:
                repo_m = re.search(r"<h2[^>]*>.*?<a[^>]*href=\"/([^\"/]+/[^\"/]+)\"", art, flags=re.S)
                if not repo_m:
                    continue
                repo = repo_m.group(1).strip()
                desc_m = re.search(r"<p[^>]*>(.*?)</p>", art, flags=re.S)
                desc = clean_html(desc_m.group(1), 320) if desc_m else ""
                lang_m = re.search(r"itemprop=\"programmingLanguage\"[^>]*>(.*?)</span>", art, flags=re.S)
                lang = clean_html(lang_m.group(1), 40) if lang_m else ""
                today_m = re.search(r"([0-9,]+)\s+stars\s+today", art, flags=re.I)
                stars_today = today_m.group(1) if today_m else ""
                total_m = re.search(r"href=\"/" + re.escape(repo) + r"/stargazers\"[^>]*>(.*?)</a>", art, flags=re.S)
                stars_total = clean_html(total_m.group(1), 30) if total_m else ""
                items.append(
                    {
                        "source": "GitHub Trending",
                        "category": "GitHub热榜",
                        "repo": repo,
                        "title": repo,
                        "url": f"https://github.com/{repo}",
                        "language": lang,
                        "stars_total": stars_total,
                        "stars_today": stars_today,
                        "summary": desc,
                    }
                )
        return "GitHub Trending", items, None
    except Exception as e:
        return "GitHub Trending", [], str(e)


def fetch_github_rising(
    opener: urllib.request.OpenerDirector,
    cfg: dict[str, Any],
    days: int,
) -> tuple[str, list[dict[str, Any]], str | None]:
    items: list[dict[str, Any]] = []
    seen_repos: set[str] = set()
    since_date = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).date().isoformat()
    per_q = int(cfg.get("per_query_limit", 10))
    headers = {"Accept": "application/vnd.github+json"}
    gh_token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if gh_token:
        headers["Authorization"] = f"Bearer {gh_token}"

    errors: list[str] = []
    for q_extra in cfg.get("queries", ["stars:>=80"]):
        q = urllib.parse.quote(f"created:>={since_date} {q_extra}")
        url = f"https://api.github.com/search/repositories?q={q}&sort=stars&order=desc&per_page={per_q}"
        try:
            data = json.loads(http_get(opener, url, timeout=14, headers=headers).decode("utf-8"))
            for repo_obj in data.get("items", []):
                full_name = repo_obj.get("full_name", "")
                if not full_name or full_name in seen_repos:
                    continue
                seen_repos.add(full_name)
                items.append(
                    {
                        "source": "GitHub Rising (7d)",
                        "category": "GitHub新锐",
                        "repo": full_name,
                        "title": full_name,
                        "url": repo_obj.get("html_url", f"https://github.com/{full_name}"),
                        "language": repo_obj.get("language") or "",
                        "stars_total": str(repo_obj.get("stargazers_count", 0)),
                        "created_at": repo_obj.get("created_at") or "",
                        "topics": repo_obj.get("topics") or [],
                        "summary": clean_html(repo_obj.get("description") or "", 320),
                    }
                )
        except Exception as e:
            errors.append(f"{q_extra}: {e}")

    items.sort(key=lambda x: int(x.get("stars_total", "0") or 0), reverse=True)
    err_str = "; ".join(errors) if errors and not items else None
    return "GitHub Rising (7d)", items[:18], err_str


def enrich_github_readme(opener: urllib.request.OpenerDirector, item: dict[str, Any]) -> None:
    repo = item.get("repo")
    if not repo:
        return
    for branch in ("HEAD", "main", "master"):
        for fname in ("README.md", "readme.md"):
            raw_url = f"https://raw.githubusercontent.com/{repo}/{branch}/{fname}"
            try:
                content = http_get(opener, raw_url, timeout=6).decode("utf-8", errors="replace")
                # Remove HTML tags, badges, image markdown, excessive whitespace
                content = re.sub(r"<[^>]+>", " ", content)
                content = re.sub(r"!\[[^\]]*\]\([^\)]+\)", " ", content)
                content = re.sub(r"\[!\[[^\]]*\]\([^\)]+\)\]\([^\)]+\)", " ", content)
                lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
                excerpt = " | ".join(lines[:14])
                excerpt = re.sub(r"\s+", " ", excerpt)
                if len(excerpt) > 700:
                    excerpt = excerpt[:699] + "…"
                item["readme_excerpt"] = excerpt
                return
            except Exception:
                continue


def render_candidates_markdown(
    today_str: str,
    status: dict[str, dict[str, Any]],
    sections: dict[str, list[dict[str, Any]]],
) -> str:
    lines: list[str] = [
        f"# Daily Brief Raw Candidates — {today_str}",
        "",
        "## 采集源状态",
    ]
    ok_sources = [k for k, v in status.items() if not v.get("error")]
    err_sources = [f"{k} ({v['error']})" for k, v in status.items() if v.get("error")]
    lines.append(f"- 成功 ({len(ok_sources)}): {', '.join(ok_sources)}")
    if err_sources:
        lines.append(f"- 异常/跳过 ({len(err_sources)}): {'; '.join(err_sources)}")
    lines.append("")

    for sec_title, items in sections.items():
        lines.append(f"## {sec_title} ({len(items)})")
        if not items:
            lines.append("- (无符合时间窗口的新条目)")
            lines.append("")
            continue
        for idx, it in enumerate(items, 1):
            seen_tag = " [SEEN]" if it.get("seen") else ""
            meta_parts: list[str] = [it.get("source", "")]
            if it.get("language"):
                meta_parts.append(it["language"])
            if it.get("stars_total"):
                st = f"★{it['stars_total']}"
                if it.get("stars_today"):
                    st += f" (+{it['stars_today']} today)"
                meta_parts.append(st)
            if it.get("points"):
                meta_parts.append(f"{it['points']} pts / {it.get('comments', 0)} cmts")
            if it.get("published"):
                meta_parts.append(it["published"][:16])
            meta = " · ".join([p for p in meta_parts if p])
            lines.append(f"{idx}. **{it['title']}**{seen_tag} — [{meta}]")
            lines.append(f"   - URL: {it['url']}")
            if it.get("hn_url") and it["hn_url"] != it["url"]:
                lines.append(f"   - HN: {it['hn_url']}")
            if it.get("summary"):
                lines.append(f"   - 摘要: {it['summary']}")
            if it.get("readme_excerpt"):
                lines.append(f"   - README节选: {it['readme_excerpt']}")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch daily AI/Tech/GitHub briefing candidates.")
    parser.add_argument("--mark-from-brief", type=str, help="Mark URLs in a finished brief markdown as seen.")
    parser.add_argument("--hours", type=int, default=None, help="Override lookback hours for RSS/HN.")
    args = parser.parse_args()

    if args.mark_from_brief:
        mark_from_brief(Path(args.mark_from_brief))
        return 0

    cfg = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    lookback_hours = args.hours or int(cfg.get("lookback_hours", 48))
    now_utc = dt.datetime.now(dt.timezone.utc)
    cutoff_utc = now_utc - dt.timedelta(hours=lookback_hours)
    today_str = dt.datetime.now().date().isoformat()

    proxies = detect_proxies()
    opener = build_opener(proxies)
    seen = load_seen()

    status: dict[str, dict[str, Any]] = {}
    all_items: list[dict[str, Any]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        futs = []
        if cfg.get("hacker_news", {}).get("enabled", True):
            futs.append(pool.submit(fetch_hacker_news, opener, cfg["hacker_news"], cutoff_utc))
        if cfg.get("github_trending", {}).get("enabled", True):
            futs.append(pool.submit(fetch_github_trending, opener, cfg["github_trending"]))
        if cfg.get("github_rising", {}).get("enabled", True):
            futs.append(
                pool.submit(
                    fetch_github_rising,
                    opener,
                    cfg["github_rising"],
                    int(cfg.get("github_search_days", 7)),
                )
            )
        for feed_cfg in cfg.get("rss_feeds", []):
            futs.append(pool.submit(fetch_rss_feed, opener, feed_cfg, cutoff_utc))

        for fut in concurrent.futures.as_completed(futs):
            src_name, items, err = fut.result()
            status[src_name] = {"count": len(items), "error": err}
            all_items.extend(items)

    # Deduplicate across sources by normalized URL and tag historical seen
    deduped: list[dict[str, Any]] = []
    batch_urls: set[str] = set()
    for it in all_items:
        norm = normalize_url(it.get("url", ""))
        if not norm or norm in batch_urls:
            continue
        batch_urls.add(norm)
        it["norm_url"] = norm
        it["seen"] = norm in seen
        deduped.append(it)

    # Enrich top unseen GitHub repos with README excerpts for accurate evaluation
    gh_items = [it for it in deduped if it.get("repo") and not it.get("seen")]
    top_n = int(cfg.get("readme_enrich_top_n", 10))
    if gh_items:
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(lambda it: enrich_github_readme(opener, it), gh_items[:top_n]))

    sections = {
        "GitHub 热门与新锐开源项目": [
            it for it in deduped if it.get("category") in ("GitHub热榜", "GitHub新锐")
        ],
        "AI 聚合、大厂一手与工程动态": [
            it
            for it in deduped
            if it.get("category") in ("AI聚合", "AI工程", "大厂一手", "AI开源", "中英聚合")
        ],
        "Hacker News 高热讨论": [
            it for it in deduped if it.get("category") == "HN热议"
        ],
        "科技要闻与新产品": [
            it
            for it in deduped
            if it.get("category") in ("科技聚合", "科技媒体", "新产品", "中文科技效率")
        ],
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = DATA_DIR / f"raw_{today_str}.json"
    cand_path = DATA_DIR / f"candidates_{today_str}.md"

    payload = {
        "date": today_str,
        "generated_at_utc": now_utc.isoformat(),
        "proxies_used": bool(proxies),
        "status": status,
        "sections": sections,
    }
    raw_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    cand_md = render_candidates_markdown(today_str, status, sections)
    cand_path.write_text(cand_md, encoding="utf-8")

    ok_cnt = sum(1 for v in status.values() if not v.get("error"))
    total_cnt = len(deduped)
    unseen_cnt = sum(1 for it in deduped if not it.get("seen"))
    print(f"Fetched {total_cnt} unique items ({unseen_cnt} unseen) from {ok_cnt}/{len(status)} sources.")
    print(f"Candidates saved to: {cand_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
