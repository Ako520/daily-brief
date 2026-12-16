#!/usr/bin/env python3
"""Parse briefs/*.md into structured JSON/JS payloads for the static editorial site."""

from __future__ import annotations

import datetime as dt
import json
import math
import re
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
BRIEFS_DIR = BASE_DIR / "briefs"
OUT_DIR = BASE_DIR / "docs" / "data"


def classify_group(tag: str) -> str:
    t = (tag or "").lower()
    if "github" in t or "开源" in t:
        if "ai" in t and "github" not in t and "端侧" not in t:
            return "AI 工具与 Agent"
        return "GitHub 开源"
    if "agent" in t or "工具" in t or "订阅" in t:
        return "AI 工具与 Agent"
    if "模型" in t or "api" in t or "基础" in t or "工程" in t:
        return "模型与工程"
    return "科技与趋势"


def classify_badge_tone(badge: str) -> str:
    b = badge or ""
    if "必看" in b or "🔥" in b:
        return "hot"
    if "上手" in b or "🧪" in b:
        return "try"
    if "预警" in b or "切身" in b or "⚠️" in b:
        return "warn"
    if "重磅" in b or "风向" in b or "⚡" in b:
        return "trend"
    return "fun"


def extract_links(text: str) -> list[dict[str, str]]:
    links: list[dict[str, str]] = []
    seen: set[str] = set()
    for m in re.finditer(r"\[([^\]]+)\]\((https?://[^\s\)]+)\)", text):
        label, url = m.group(1).strip(), m.group(2).strip()
        if url not in seen:
            seen.add(url)
            links.append({"label": label, "url": url})
    return links


def strip_md_prefix(line: str) -> str:
    return re.sub(r"^\s*[\*\-]\s+", "", line).strip()


def parse_overview_section(section_text: str) -> tuple[list[dict[str, Any]], str]:
    bonus = ""
    bonus_m = re.search(r"^>\s*\*\*彩蛋快讯\*\*[：:]\s*(.+)$", section_text, flags=re.M)
    if bonus_m:
        bonus = bonus_m.group(1).strip()
        section_text = section_text[: bonus_m.start()].strip()

    items: list[dict[str, Any]] = []
    blocks = re.split(r"(?m)^(?=\d+\.\s+\*\*)", section_text.strip())
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        lines = block.splitlines()
        head = lines[0].strip()
        m = re.match(r"^(\d+)\.\s+\*\*(.+?)\*\*\s*(.*)$", head)
        if not m:
            continue
        num = int(m.group(1))
        title = m.group(2).strip()
        tail = m.group(3).strip()

        code_tokens = re.findall(r"`([^`]+)`", tail)
        category_tag = ""
        badge = ""
        for tok in code_tokens:
            if tok.startswith("[") and tok.endswith("]"):
                category_tag = tok[1:-1].strip()
            else:
                badge = tok.strip()
        if not category_tag and code_tokens:
            category_tag = code_tokens[0].strip("[]")

        what = ""
        solves = ""
        take = ""
        for ln in lines[1:]:
            clean = strip_md_prefix(ln)
            if clean.startswith("**是什么**"):
                what = re.sub(r"^\*\*是什么\*\*[：:]\s*", "", clean).strip()
            elif clean.startswith("**解决什么问题**"):
                solves = re.sub(r"^\*\*解决什么问题\*\*[：:]\s*", "", clean).strip()
            elif clean.startswith("**一句话评价**"):
                take = re.sub(r"^\*\*一句话评价\*\*[：:]\s*", "", clean).strip()

        items.append(
            {
                "number": num,
                "title": title,
                "categoryTag": category_tag or "综合",
                "categoryGroup": classify_group(category_tag),
                "badge": badge or "精选",
                "badgeTone": classify_badge_tone(badge),
                "what": what,
                "solves": solves,
                "take": take,
            }
        )
    return items, bonus


def parse_deep_section(section_text: str) -> dict[int, dict[str, Any]]:
    deep_map: dict[int, dict[str, Any]] = {}
    blocks = re.split(r"(?m)^(?=###\s+\d+\.\s+)", section_text.strip())
    for block in blocks:
        block = block.strip()
        if not block.startswith("###"):
            continue
        lines = block.splitlines()
        hm = re.match(r"^###\s+(\d+)\.\s+(.+)$", lines[0].strip())
        if not hm:
            continue
        num = int(hm.group(1))
        deep_title = hm.group(2).strip()

        sections: list[dict[str, Any]] = []
        links: list[dict[str, str]] = []
        cur_sec: dict[str, Any] | None = None

        for raw_ln in lines[1:]:
            if raw_ln.strip() == "---":
                continue
            # Top-level bullet like "*   **到底怎么样（核心细节）**" or "* **直达链接**：..."
            top_m = re.match(r"^\*\s+\*\*(.+?)\*\*(?:[：:]\s*(.*))?$", raw_ln.strip())
            is_indented = raw_ln.startswith("  ") or raw_ln.startswith("\t")
            if top_m and not is_indented:
                label = top_m.group(1).strip()
                inline_val = (top_m.group(2) or "").strip()
                if "直达链接" in label or "链接" == label:
                    cur_sec = {"label": "__links__", "points": []}
                    if inline_val:
                        links.extend(extract_links(inline_val))
                else:
                    kind = "detail"
                    if "玩法" in label or "场景" in label:
                        kind = "play"
                    elif "看法" in label or "避坑" in label or "评估" in label:
                        kind = "caveat"
                    cur_sec = {"label": label, "kind": kind, "points": []}
                    if inline_val:
                        cur_sec["points"].append(inline_val)
                    sections.append(cur_sec)
            elif cur_sec is not None:
                stripped = raw_ln.strip()
                if not stripped:
                    continue
                if cur_sec["label"] == "__links__":
                    links.extend(extract_links(stripped))
                else:
                    cleaned = strip_md_prefix(stripped)
                    if cleaned:
                        cur_sec["points"].append(cleaned)

        deep_map[num] = {
            "deepTitle": deep_title,
            "sections": sections,
            "links": links,
        }
    return deep_map


def parse_actions_section(section_text: str) -> tuple[list[dict[str, str]], str]:
    actions: list[dict[str, str]] = []
    footer = ""
    for raw_ln in section_text.splitlines():
        s = raw_ln.strip()
        if not s or s == "---":
            continue
        am = re.match(r"^\d+\.\s+\*\*(.+?)\*\*[：:]\s*(.+)$", s)
        if am:
            actions.append({"title": am.group(1).strip(), "detail": am.group(2).strip()})
        elif s.startswith("*") and s.endswith("*") and len(s) > 4:
            footer = s.strip("*").strip()
    return actions, footer


def parse_brief_file(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    date_str = path.stem

    title_m = re.search(r"^#\s+(.+)$", text, flags=re.M)
    full_title = title_m.group(1).strip() if title_m else f"每日简报（{date_str}）"
    issue_m = re.search(r"第\s*(\d+)\s*期", full_title)
    issue_num = int(issue_m.group(1)) if issue_m else None

    lead_m = re.search(r"^>\s*\*\*今日一句话风向\*\*[：:]\s*(.+)$", text, flags=re.M)
    lead = lead_m.group(1).strip() if lead_m else ""

    # Split major sections by ## headings
    sec_parts = re.split(r"(?m)^##\s+", text)
    overview_md = ""
    deep_md = ""
    actions_md = ""
    for part in sec_parts[1:]:
        first_nl = part.find("\n")
        heading = part[:first_nl].strip() if first_nl != -1 else part.strip()
        body = part[first_nl + 1 :].strip() if first_nl != -1 else ""
        if "今日速览" in heading or "一、" in heading:
            overview_md = body
        elif "深度拆解" in heading or "二、" in heading:
            deep_md = body
        elif "三、" in heading or "建议" in heading or "行动" in heading:
            actions_md = body

    overview_items, bonus = parse_overview_section(overview_md)
    deep_map = parse_deep_section(deep_md)
    actions, footer_note = parse_actions_section(actions_md)

    merged_items: list[dict[str, Any]] = []
    for ov in overview_items:
        num = ov["number"]
        deep = deep_map.get(num, {"deepTitle": ov["title"], "sections": [], "links": []})
        merged_items.append(
            {
                **ov,
                "id": f"{date_str}-item-{num}",
                "deepTitle": deep["deepTitle"],
                "sections": deep["sections"],
                "links": deep["links"],
            }
        )

    # Estimate reading time after stripping URLs and Markdown syntax (~650 chars/min)
    plain = re.sub(r"https?://\S+", "", text)
    plain = re.sub(r"[#*_`>\[\]\(\)\-]", " ", plain)
    cjk_len = len(re.findall(r"[\u4e00-\u9fff]|[A-Za-z0-9]+", plain))
    reading_minutes = max(2, math.ceil(cjk_len / 650))

    return {
        "date": date_str,
        "issueNumber": issue_num,
        "title": full_title,
        "lead": lead,
        "bonus": bonus,
        "readingMinutes": reading_minutes,
        "itemCount": len(merged_items),
        "items": merged_items,
        "actions": actions,
        "footerNote": footer_note,
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    brief_files = sorted(BRIEFS_DIR.glob("*.md"), reverse=True)
    issues = [parse_brief_file(p) for p in brief_files]

    payload = {
        "generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "totalIssues": len(issues),
        "issues": issues,
    }

    json_str = json.dumps(payload, ensure_ascii=False, indent=2)
    (OUT_DIR / "briefs.json").write_text(json_str + "\n", encoding="utf-8")
    (OUT_DIR / "briefs.js").write_text(
        f"window.__DAILY_BRIEF_DATA__ = {json_str};\n",
        encoding="utf-8",
    )
    print(f"Built site data for {len(issues)} issue(s) -> {OUT_DIR / 'briefs.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
