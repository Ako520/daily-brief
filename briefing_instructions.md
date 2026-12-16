# 每日简报生成流程与编辑标准 (`briefing_instructions.md`)

每次生成每日简报时，严格按以下步骤执行：

1. **阅读偏好**：先读取 `/Users/ako520/Documents/coding/daily-brief/profile.md`，确保选题、视角、忌口、双层结构完全贴合用户最新偏好。
2. **采集最新素材**：运行：
   ```bash
   python3 /Users/ako520/Documents/coding/daily-brief/fetch.py
   ```
   然后读取脚本生成的当日候选池文件 `data/candidates_YYYY-MM-DD.md`（若需进一步确认重点条目细节与口碑，可用 `search_web` 针对性核实 2–4 条最值得深挖的内容）。
3. **严格筛选（宁缺毋滥）**：
   - 从候选池中挑选 **8–10 条** 当天真正高价值的内容，均衡覆盖 **AI 工具/Agent/模型**、**GitHub 爆款开源项目**、**科技大厂与新产品动态**。
   - 过滤掉 `seen: true` 的历史已推条目（除非发生重大里程碑更新）、纯水稿/融资通稿、纯学术无落地的论文。
   - 若多来源报道同一事件，合并为 1 条并整合官方信息与一线开发者反馈。
4. **严格按双层结构撰写简体中文简报**（确保 `build_site.py` 能完美解析成杂志网页）：
   - 文件头：`# 每日 AI · 科技 · GitHub 简报（YYYY-MM-DD · 第 N 期）`
   - 导语：`> **今日一句话风向**：...`
   - **上半部分：`## 一、今日速览（浅显直给，2 分钟扫完全局）`**
     - 编号 `1.` ~ `N.`，格式：`1. **标题** \`[领域标签]\` \`🔥 必看\``
     - 缩进三项：`* **是什么**：...`、`* **解决什么问题**：...`、`* **一句话评价**：...`
     - 可选文末彩蛋：`> **彩蛋快讯**：...`
   - **下半部分：`## 二、深度拆解（逐条详解）`**
     - 编号 `### 1. 标题` ~ `### N. 标题`，与上半部分严格一一对应。
     - 每条包含：`* **到底怎么样（核心细节）**`、`* **潜在玩法 & 能解决什么问题**`、`* **务实看法 & 避坑点**`、`* **直达链接**`（用标准 Markdown `[文本](https://...)`）。
   - 结尾：`## 三、今日最建议优先试试的 2 件事`（有序列表）与底部斜体采集统计。
5. **归档、去重与编译网页**：
   - 将完整简报写入 `/Users/ako520/Documents/coding/daily-brief/briefs/YYYY-MM-DD.md`。
   - 记录去重链接：
     ```bash
     python3 /Users/ako520/Documents/coding/daily-brief/fetch.py --mark-from-brief /Users/ako520/Documents/coding/daily-brief/briefs/YYYY-MM-DD.md
     ```
   - 编译更新静态网页数据：
     ```bash
     python3 /Users/ako520/Documents/coding/daily-brief/build_site.py
     ```
   - 若仓库已配置远端 `origin` 且用户已授权自动发布，可执行 `git add briefs/ docs/data/ state/seen.json && git commit -m "brief: YYYY-MM-DD" && git push` 触发 GitHub Pages 自动更新。
6. **对话展示**：
   - 在当前对话中呈现今日速览与关键要点，并附上本地归档文件链接与公网阅读网址（如已发布）。
