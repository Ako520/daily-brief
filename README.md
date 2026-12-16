# Daily Brief · 个人 AI · 科技 · GitHub 每日内参

一个零第三方依赖的个人情报工作流与杂志风静态网页项目：每天早上 9:00（北京时间）自动拉取 15 个高信噪比聚合源、跨天去重、由 Antigravity 按你的个人口味画像深度撰写「上浅下深」双层简报，并自动编译成适合桌面与手机/iPad 通勤阅读的杂志风网页（支持 GitHub Pages 公网发布）。

## 目录结构

- `profile.md`：你的个人兴趣画像、视角要求与过滤忌口（随时微调，次日生效）。
- `sources.json`：15 个高信噪比聚合源与官方 RSS / API 清单。
- `fetch.py`：纯 Python 3 标准库并发采集与近 30 天跨天去重脚本。
- `build_site.py`：将 `briefs/*.md` 全部历史简报解析编译为 `docs/data/briefs.json` 与 `docs/data/briefs.js`。
- `briefs/YYYY-MM-DD.md`：每日归档的 Markdown 正式简报。
- `docs/`：现代极简杂志风静态站点（可直接双击 `docs/index.html` 本地查看，也可直接通过 GitHub Pages 发布到公网）。
- `state/seen.json`：近 30 天已入选条目的去重记录。
- `.github/workflows/pages.yml`：推送 `main` 后自动部署到 GitHub Pages 的工作流。

## 常用命令

```bash
# 1. 抓取今日候选池（自动适配 macOS 系统代理并过滤已推条目）
python3 /Users/ako520/Documents/coding/daily-brief/fetch.py

# 2. 将当日正式简报的链接写入去重库
python3 /Users/ako520/Documents/coding/daily-brief/fetch.py --mark-from-brief /Users/ako520/Documents/coding/daily-brief/briefs/2026-12-16.md

# 3. 重新编译网页数据（同时更新本地与 GitHub Pages 数据源）
python3 /Users/ako520/Documents/coding/daily-brief/build_site.py

# 4. 本地预览网页（或直接双击 docs/index.html）
python3 -m http.server 4173 -d /Users/ako520/Documents/coding/daily-brief/docs
```
