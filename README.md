# Daily Brief · 个人 AI · 科技 · GitHub 每日内参

一个零第三方依赖的个人情报工作流与多风格静态网页阅读器：每天早上 9:00（北京时间）自动拉取 15 个高信噪比聚合源、跨天去重、按个人口味画像深度撰写「上浅下深」双层简报，并自动编译部署到 GitHub Pages。

- **在线阅读（推荐 · Cloudflare 专属域名）**：[https://brief.flowfx.net](https://brief.flowfx.net)
- **备用地址（GitHub Pages）**：[https://ako520.github.io/daily-brief/](https://ako520.github.io/daily-brief/)

## 15 套精选视觉风格画廊（均支持明 / 暗双模式）

点击顶栏「风格」按钮或按快捷键 `[` / `]` 即可实时轮换，支持 `?style=<id>` 链接直达、本地持久化与自动匹配推荐明暗（按 `T` 随时手动切换明暗）：

### 建筑与空间美学大师 · 6
- `kuma` · **负建筑 · 隈研吾**（Kuma × Nakamura）：轻量退让、自然杉木和纸肌理与细微地域变化
- `taniguchi` · **和风摩登 · 谷口**（Taniguchi / Okura）：美术馆展陈留白、障子格律与静谧典雅秩序
- `hotelk5` · **暧昧温润 · K5**（CKR · HOTEL K5）：北欧极简秩序与日本暧昧边界，松弛有呼吸感
- `suppose` · **选书策展 · 十帖**（Suppose × artless）：松本十帖独立书店策展感与极简杂志排版
- `supernormal` · **超级正常 · 莫里森**（Jasper Morrison）：极度克制去装饰、自然耐看，让界面退居幕后
- `ninehours` · **导视美学 · 9h**（Hiromura × Shibata）：9h 清晰导视标牌系统与柔和克制的功能美学

### 经典与科技产品风格 · 9
- `editorial` · **杂志内参**（Editorial Paper）：暖纸白与朱砂印记，经典科技内参
- `apple` · **苹果极简**（Apple HIG）：通透液态玻璃与 Cupertino 秩序
- `google` · **谷歌 Material**（Material You 3）：清爽色阶表面与现代几何胶囊
- `binance` · **币安终端**（Binance Pro）：标志性黑金盘面与高密度专业感
- `linear` · **Linear 极客**（Linear Precision）：深邃黑曜石、发丝微光与冷靛蓝
- `notion` · **Notion 文档**（Notion Workspace）：零干扰知识库纸面与柔和彩标
- `swiss` · **瑞士网格**（Swiss / Braun）：工业平面几何纪律与信号橙
- `bloomberg` · **财经终端**（FT / Bloomberg）：三文鱼新闻纸 / 琥珀暗黑双栖
- `brutalist` · **新粗野波普**（Neo-Brutalism）：硬朗黑描边、硬投影与明快撞色

## 目录结构

- `profile.md`：个人兴趣画像、视角要求与过滤忌口（随时微调，次日生效）。
- `sources.json`：15 个高信噪比聚合源与官方 RSS / API 清单。
- `fetch.py`：纯 Python 3 标准库并发采集与近 30 天跨天去重脚本。
- `build_site.py`：将 `briefs/*.md` 全部历史简报解析编译为 `docs/data/briefs.json` 与 `docs/data/briefs.js`。
- `briefs/YYYY-MM-DD.md`：每日归档的 Markdown 正式简报。
- `docs/`：静态阅读站点（含 `docs/themes/` 下的 14 套独立主题样式表与基础 `editorial` 风格，可直接本地预览或通过 GitHub Pages 发布）。
- `state/seen.json`：近 30 天已入选条目的去重记录。
- `.github/workflows/pages.yml`：推送 `main` 后自动部署到 GitHub Pages 的工作流。

## 常用命令

```bash
# 1. 抓取今日候选池（自动适配 macOS 系统代理并过滤已推条目）
python3 ./fetch.py

# 2. 将当日正式简报的链接写入去重库
python3 ./fetch.py --mark-from-brief briefs/2026-12-16.md

# 3. 重新编译网页数据（同时更新本地与 GitHub Pages 数据源）
python3 ./build_site.py

# 4. 本地预览网页（或直接双击 docs/index.html）
python3 -m http.server 4173 -d docs
```
