(function () {
  "use strict";

  const STORAGE_KEYS = {
    theme: "daily-brief-theme",
    stars: "daily-brief-stars-v1",
    actions: "daily-brief-actions-v1",
  };

  const state = {
    issues: [],
    currentIndex: 0,
    activeCategory: "全部",
    searchQuery: "",
    stars: loadSet(STORAGE_KEYS.stars),
    doneActions: loadSet(STORAGE_KEYS.actions),
    tocObserver: null,
  };

  const els = {
    issueMeta: document.getElementById("issue-meta"),
    issueTitle: document.getElementById("issue-title"),
    issueLead: document.getElementById("issue-lead"),
    issueLeadText: document.getElementById("issue-lead-text"),
    filterBar: document.getElementById("filter-bar"),
    overviewGrid: document.getElementById("overview-grid"),
    emptyState: document.getElementById("empty-state"),
    resetFiltersBtn: document.getElementById("reset-filters-btn"),
    bonusBanner: document.getElementById("bonus-banner"),
    bonusText: document.getElementById("bonus-text"),
    deepStream: document.getElementById("deep-stream"),
    tocNav: document.getElementById("toc-nav"),
    actionSection: document.getElementById("action-section"),
    actionList: document.getElementById("action-list"),
    footerNote: document.getElementById("footer-note"),
    currentDatePill: document.getElementById("current-date-pill"),
    searchInput: document.getElementById("search-input"),
    themeToggle: document.getElementById("theme-toggle"),
    metaThemeColor: document.getElementById("meta-theme-color"),
    archiveBtn: document.getElementById("archive-btn"),
    archiveDrawer: document.getElementById("archive-drawer"),
    archiveList: document.getElementById("archive-list"),
    drawerBackdrop: document.getElementById("drawer-backdrop"),
    drawerClose: document.getElementById("drawer-close"),
    readingProgress: document.getElementById("reading-progress"),
    fabReturn: document.getElementById("fab-return"),
  };

  function loadSet(key) {
    try {
      const raw = JSON.parse(localStorage.getItem(key) || "[]");
      return new Set(Array.isArray(raw) ? raw : []);
    } catch {
      return new Set();
    }
  }

  function saveSet(key, setObj) {
    try {
      localStorage.setItem(key, JSON.stringify(Array.from(setObj)));
    } catch {
      // Ignore storage quota errors
    }
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatInlineMd(text) {
    let s = escapeHtml(text);
    // Links [text](https://...)
    s = s.replace(
      /\[([^\]]+)\]\((https?:\/\/[^\s\)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
    );
    // Inline code
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    // Bold
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    return s;
  }

  function stripMdPlain(text) {
    return String(text || "")
      .replace(/`([^`]+)`/g, "$1")
      .replace(/\*\*([^*]+)\*\*/g, "$1");
  }

  function padNum(n) {
    return String(n).padStart(2, "0");
  }

  function formatWeekday(dateStr) {
    const parts = dateStr.split("-").map(Number);
    if (parts.length !== 3) return "";
    const d = new Date(parts[0], parts[1] - 1, parts[2]);
    const days = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];
    return days[d.getDay()] || "";
  }

  function starSvg(filled) {
    return filled
      ? '<svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><path d="M10 2.3l2.36 4.78 5.28.77-3.82 3.72.9 5.26L10 14.34l-4.72 2.49.9-5.26-3.82-3.72 5.28-.77L10 2.3z"/></svg>'
      : '<svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M10 2.7l2.2 4.46 4.92.72-3.56 3.47.84 4.9L10 13.94l-4.4 2.31.84-4.9-3.56-3.47 4.92-.72L10 2.7z" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>';
  }

  function extLinkSvg() {
    return '<svg viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M6.5 3.5H3.8A1.3 1.3 0 0 0 2.5 4.8v7.4a1.3 1.3 0 0 0 1.3 1.3h7.4a1.3 1.3 0 0 0 1.3-1.3V9.5M9.5 2.5h4v4M13.5 2.5L7.5 8.5" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(STORAGE_KEYS.theme, theme);
    if (els.metaThemeColor) {
      els.metaThemeColor.setAttribute("content", theme === "dark" ? "#121110" : "#F7F4EE");
    }
  }

  function toggleTheme() {
    const cur = document.documentElement.getAttribute("data-theme") || "light";
    applyTheme(cur === "dark" ? "light" : "dark");
  }

  function openArchive() {
    els.drawerBackdrop.hidden = false;
    requestAnimationFrame(() => {
      els.drawerBackdrop.classList.add("is-open");
      els.archiveDrawer.classList.add("is-open");
      els.archiveDrawer.setAttribute("aria-hidden", "false");
      els.archiveBtn.setAttribute("aria-expanded", "true");
    });
  }

  function closeArchive() {
    els.drawerBackdrop.classList.remove("is-open");
    els.archiveDrawer.classList.remove("is-open");
    els.archiveDrawer.setAttribute("aria-hidden", "true");
    els.archiveBtn.setAttribute("aria-expanded", "false");
    setTimeout(() => {
      if (!els.archiveDrawer.classList.contains("is-open")) {
        els.drawerBackdrop.hidden = true;
      }
    }, 240);
  }

  function currentIssue() {
    return state.issues[state.currentIndex] || null;
  }

  function getFilteredItems(issue) {
    const q = state.searchQuery.trim().toLowerCase();
    return (issue.items || []).filter((item) => {
      if (state.activeCategory === "已收藏") {
        if (!state.stars.has(item.id)) return false;
      } else if (state.activeCategory !== "全部") {
        if (item.categoryGroup !== state.activeCategory) return false;
      }
      if (!q) return true;
      const haystack = [
        item.title,
        item.deepTitle,
        item.categoryTag,
        item.badge,
        item.what,
        item.solves,
        item.take,
        ...(item.sections || []).flatMap((s) => [s.label, ...(s.points || [])]),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(q);
    });
  }

  function renderArchiveDrawer() {
    els.archiveList.innerHTML = state.issues
      .map((iss, idx) => {
        const isCurrent = idx === state.currentIndex;
        const issueTag = iss.issueNumber ? `NO.${padNum(iss.issueNumber)}` : "ISSUE";
        return `
          <button class="archive-item ${isCurrent ? "is-current" : ""}" data-issue-idx="${idx}" type="button">
            <div class="archive-item-top">
              <span>${escapeHtml(iss.date)} · ${escapeHtml(formatWeekday(iss.date))}</span>
              <span>${issueTag} · ${iss.itemCount} 条</span>
            </div>
            <div class="archive-item-lead">${escapeHtml(iss.lead || iss.title)}</div>
          </button>
        `;
      })
      .join("");

    els.archiveList.querySelectorAll(".archive-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.getAttribute("data-issue-idx"));
        if (!Number.isNaN(idx) && idx !== state.currentIndex) {
          state.currentIndex = idx;
          state.activeCategory = "全部";
          state.searchQuery = "";
          els.searchInput.value = "";
          const iss = currentIssue();
          if (iss && window.history && window.history.replaceState) {
            const url = new URL(window.location.href);
            url.searchParams.set("date", iss.date);
            window.history.replaceState({}, "", url.toString());
          }
          renderIssue();
          window.scrollTo({ top: 0, behavior: "smooth" });
        }
        closeArchive();
      });
    });
  }

  function renderFilterBar(issue) {
    const items = issue.items || [];
    const groups = ["全部", "AI 工具与 Agent", "GitHub 开源", "模型与工程", "科技与趋势"];
    const counts = { 全部: items.length };
    groups.slice(1).forEach((g) => {
      counts[g] = items.filter((it) => it.categoryGroup === g).length;
    });
    const starCount = items.filter((it) => state.stars.has(it.id)).length;

    const visibleGroups = groups.filter((g) => g === "全部" || counts[g] > 0);
    if (starCount > 0 || state.activeCategory === "已收藏") {
      visibleGroups.push("已收藏");
      counts["已收藏"] = starCount;
    }

    els.filterBar.innerHTML = visibleGroups
      .map((g) => {
        const active = g === state.activeCategory;
        const label = g === "已收藏" ? "★ 已收藏" : g;
        return `
          <button
            class="filter-pill ${active ? "is-active" : ""}"
            role="tab"
            aria-selected="${active}"
            data-cat="${escapeHtml(g)}"
            type="button"
          >
            <span>${escapeHtml(label)}</span>
            <span class="filter-count">${counts[g] || 0}</span>
          </button>
        `;
      })
      .join("");

    els.filterBar.querySelectorAll(".filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeCategory = btn.getAttribute("data-cat") || "全部";
        renderContentOnly();
      });
    });
  }

  function jumpToDeep(itemId) {
    const target = document.getElementById(`deep-${itemId}`);
    if (!target) return;
    target.scrollIntoView({ behavior: "smooth", block: "start" });
    target.classList.remove("is-highlighted");
    void target.offsetWidth;
    target.classList.add("is-highlighted");
    setTimeout(() => target.classList.remove("is-highlighted"), 1800);
  }

  function toggleStar(itemId) {
    if (state.stars.has(itemId)) {
      state.stars.delete(itemId);
    } else {
      state.stars.add(itemId);
    }
    saveSet(STORAGE_KEYS.stars, state.stars);
    renderContentOnly();
  }

  function renderContentOnly() {
    const issue = currentIssue();
    if (!issue) return;
    renderFilterBar(issue);

    const filtered = getFilteredItems(issue);
    els.emptyState.hidden = filtered.length > 0;

    // Overview cards
    els.overviewGrid.innerHTML = filtered
      .map((item, idx) => {
        const starred = state.stars.has(item.id);
        return `
          <article
            class="overview-card"
            style="--stagger-i: ${Math.min(idx, 8)}"
            tabindex="0"
            data-jump-id="${escapeHtml(item.id)}"
            aria-label="查看第 ${item.number} 条深度拆解：${escapeHtml(item.title)}"
          >
            <div class="card-top">
              <div class="card-badges">
                <span class="card-num">${padNum(item.number)}</span>
                <span class="cat-tag">${escapeHtml(item.categoryTag)}</span>
                <span class="rec-badge tone-${escapeHtml(item.badgeTone)}">${escapeHtml(item.badge)}</span>
              </div>
              <button
                class="star-btn ${starred ? "is-starred" : ""}"
                type="button"
                data-star-id="${escapeHtml(item.id)}"
                aria-label="${starred ? "取消收藏" : "收藏此条"}"
                aria-pressed="${starred}"
              >
                ${starSvg(starred)}
              </button>
            </div>
            <h3 class="card-title">${formatInlineMd(item.title)}</h3>
            <div class="card-rows">
              ${item.what ? `<p class="card-row"><span class="row-k">是什么：</span>${formatInlineMd(item.what)}</p>` : ""}
              ${item.solves ? `<p class="card-row"><span class="row-k">解决什么：</span>${formatInlineMd(item.solves)}</p>` : ""}
            </div>
            ${item.take ? `<div class="card-take"><span class="card-take-k">务实评价 · </span>${formatInlineMd(item.take)}</div>` : ""}
            <div class="card-foot">
              <span>${escapeHtml(item.categoryGroup)}</span>
              <span class="card-jump">看深度拆解 ↓</span>
            </div>
          </article>
        `;
      })
      .join("");

    // Bind card click & star
    els.overviewGrid.querySelectorAll(".overview-card").forEach((card) => {
      const id = card.getAttribute("data-jump-id");
      card.addEventListener("click", (e) => {
        if (e.target.closest(".star-btn")) return;
        jumpToDeep(id);
      });
      card.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          jumpToDeep(id);
        }
      });
    });

    els.overviewGrid.querySelectorAll(".star-btn").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        toggleStar(btn.getAttribute("data-star-id"));
      });
    });

    // Deep articles
    els.deepStream.innerHTML = filtered
      .map((item) => {
        const starred = state.stars.has(item.id);
        const sectionsHtml = (item.sections || [])
          .map((sec) => {
            const pts = (sec.points || [])
              .map((p) => `<li>${formatInlineMd(p)}</li>`)
              .join("");
            return `
              <div class="deep-block kind-${escapeHtml(sec.kind || "detail")}">
                <h4 class="deep-block-label">${escapeHtml(sec.label)}</h4>
                <ul class="deep-points">${pts}</ul>
              </div>
            `;
          })
          .join("");

        const linksHtml = (item.links || []).length
          ? `<div class="deep-links">${item.links
              .map(
                (lk) =>
                  `<a class="ext-link" href="${escapeHtml(lk.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(lk.label)}${extLinkSvg()}</a>`
              )
              .join("")}</div>`
          : "";

        return `
          <article class="deep-article" id="deep-${escapeHtml(item.id)}" data-toc-target="${escapeHtml(item.id)}">
            <div class="deep-head">
              <div>
                <div class="deep-meta-row">
                  <span class="deep-index">${padNum(item.number)}</span>
                  <span class="cat-tag">${escapeHtml(item.categoryTag)}</span>
                  <span class="rec-badge tone-${escapeHtml(item.badgeTone)}">${escapeHtml(item.badge)}</span>
                </div>
                <h3 class="deep-title">${formatInlineMd(item.deepTitle || item.title)}</h3>
              </div>
              <button
                class="star-btn ${starred ? "is-starred" : ""}"
                type="button"
                data-star-id="${escapeHtml(item.id)}"
                aria-label="${starred ? "取消收藏" : "收藏此条"}"
                aria-pressed="${starred}"
              >
                ${starSvg(starred)}
              </button>
            </div>
            <div class="deep-sections">${sectionsHtml}</div>
            ${linksHtml}
          </article>
        `;
      })
      .join("");

    els.deepStream.querySelectorAll(".star-btn").forEach((btn) => {
      btn.addEventListener("click", () => toggleStar(btn.getAttribute("data-star-id")));
    });

    // TOC
    els.tocNav.innerHTML = filtered
      .map(
        (item) => `
        <a class="toc-link" href="#deep-${escapeHtml(item.id)}" data-toc-id="${escapeHtml(item.id)}">
          <span class="toc-num">${padNum(item.number)}</span>
          <span class="toc-text">${escapeHtml(stripMdPlain(item.title))}</span>
        </a>
      `
      )
      .join("");

    setupTocObserver();
  }

  function setupTocObserver() {
    if (state.tocObserver) {
      state.tocObserver.disconnect();
    }
    const articles = els.deepStream.querySelectorAll(".deep-article");
    if (!articles.length || !("IntersectionObserver" in window)) return;

    state.tocObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const id = entry.target.getAttribute("data-toc-target");
            els.tocNav.querySelectorAll(".toc-link").forEach((a) => {
              a.classList.toggle("is-active", a.getAttribute("data-toc-id") === id);
            });
          }
        });
      },
      { rootMargin: "-18% 0px -65% 0px", threshold: 0 }
    );

    articles.forEach((art) => state.tocObserver.observe(art));
  }

  function renderActions(issue) {
    const actions = issue.actions || [];
    if (!actions.length) {
      els.actionSection.hidden = true;
      return;
    }
    els.actionSection.hidden = false;
    els.actionList.innerHTML = actions
      .map((act, idx) => {
        const key = `${issue.date}-act-${idx}`;
        const done = state.doneActions.has(key);
        return `
          <label class="action-item ${done ? "is-done" : ""}" data-act-key="${escapeHtml(key)}">
            <input type="checkbox" ${done ? "checked" : ""} />
            <div>
              <div class="action-title">${formatInlineMd(act.title)}</div>
              <div class="action-detail">${formatInlineMd(act.detail)}</div>
            </div>
          </label>
        `;
      })
      .join("");

    els.actionList.querySelectorAll(".action-item").forEach((label) => {
      const cb = label.querySelector("input");
      const key = label.getAttribute("data-act-key");
      cb.addEventListener("change", () => {
        if (cb.checked) {
          state.doneActions.add(key);
          label.classList.add("is-done");
        } else {
          state.doneActions.delete(key);
          label.classList.remove("is-done");
        }
        saveSet(STORAGE_KEYS.actions, state.doneActions);
      });
    });
  }

  function renderIssue() {
    const issue = currentIssue();
    if (!issue) {
      els.issueTitle.textContent = "暂无已归档的简报";
      return;
    }

    const issueTag = issue.issueNumber ? `ISSUE NO.${padNum(issue.issueNumber)}` : "DAILY EDITION";
    const weekday = formatWeekday(issue.date);
    els.issueMeta.innerHTML = `
      <span class="meta-issue">${issueTag}</span>
      <span class="meta-sep">/</span>
      <span>${escapeHtml(issue.date)} ${escapeHtml(weekday)}</span>
      <span class="meta-sep">/</span>
      <span>精选 ${issue.itemCount} 条</span>
      <span class="meta-sep">/</span>
      <span>约 ${issue.readingMinutes} 分钟精读</span>
    `;

    els.currentDatePill.textContent = issue.date;
    els.issueTitle.textContent = `AI · 科技 · GitHub 每日内参`;
    document.title = `${issue.date} · DAILY BRIEF`;

    if (issue.lead) {
      els.issueLead.hidden = false;
      els.issueLeadText.innerHTML = formatInlineMd(issue.lead);
    } else {
      els.issueLead.hidden = true;
    }

    if (issue.bonus) {
      els.bonusBanner.hidden = false;
      els.bonusText.innerHTML = formatInlineMd(issue.bonus);
    } else {
      els.bonusBanner.hidden = true;
    }

    els.footerNote.textContent = issue.footerNote || "";

    renderArchiveDrawer();
    renderContentOnly();
    renderActions(issue);
  }

  function updateScrollUi() {
    const scrollTop = window.scrollY || document.documentElement.scrollTop;
    const maxScroll = document.documentElement.scrollHeight - window.innerHeight;
    const ratio = maxScroll > 0 ? Math.min(1, Math.max(0, scrollTop / maxScroll)) : 0;
    els.readingProgress.style.transform = `scaleX(${ratio})`;

    const deepTop = document.getElementById("deep-section")?.offsetTop || 900;
    els.fabReturn.classList.toggle("is-visible", scrollTop > deepTop - 160);
  }

  async function loadData() {
    // Prefer live JSON on http/https so updates always reflect cleanly; fall back to window.__DAILY_BRIEF_DATA__ on file://
    if (window.location.protocol.startsWith("http")) {
      try {
        const res = await fetch(`data/briefs.json?v=${Date.now()}`, { cache: "no-store" });
        if (res.ok) {
          return await res.json();
        }
      } catch {
        // Fallback below
      }
    }
    if (window.__DAILY_BRIEF_DATA__) {
      return window.__DAILY_BRIEF_DATA__;
    }
    return { issues: [] };
  }

  function bindGlobalEvents() {
    els.themeToggle.addEventListener("click", toggleTheme);
    els.archiveBtn.addEventListener("click", openArchive);
    els.drawerClose.addEventListener("click", closeArchive);
    els.drawerBackdrop.addEventListener("click", closeArchive);

    els.searchInput.addEventListener("input", () => {
      state.searchQuery = els.searchInput.value;
      renderContentOnly();
    });

    els.resetFiltersBtn.addEventListener("click", () => {
      state.activeCategory = "全部";
      state.searchQuery = "";
      els.searchInput.value = "";
      renderContentOnly();
    });

    els.fabReturn.addEventListener("click", () => {
      document.getElementById("overview-section")?.scrollIntoView({ behavior: "smooth" });
    });

    window.addEventListener("scroll", updateScrollUi, { passive: true });

    document.addEventListener("keydown", (e) => {
      const tag = (document.activeElement?.tagName || "").toLowerCase();
      const inInput = tag === "input" || tag === "textarea";
      if (e.key === "/" && !inInput) {
        e.preventDefault();
        els.searchInput.focus();
      } else if (e.key === "Escape") {
        if (els.archiveDrawer.classList.contains("is-open")) {
          closeArchive();
        } else if (inInput) {
          els.searchInput.value = "";
          state.searchQuery = "";
          els.searchInput.blur();
          renderContentOnly();
        }
      } else if ((e.key === "t" || e.key === "T") && !inInput && !e.metaKey && !e.ctrlKey && !e.altKey) {
        toggleTheme();
      }
    });
  }

  async function init() {
    bindGlobalEvents();
    const curTheme = document.documentElement.getAttribute("data-theme") || "light";
    if (els.metaThemeColor) {
      els.metaThemeColor.setAttribute("content", curTheme === "dark" ? "#121110" : "#F7F4EE");
    }

    const data = await loadData();
    state.issues = Array.isArray(data.issues) ? data.issues : [];

    // Support ?date=YYYY-MM-DD deep linking
    const reqDate = new URLSearchParams(window.location.search).get("date");
    if (reqDate) {
      const idx = state.issues.findIndex((i) => i.date === reqDate);
      if (idx !== -1) state.currentIndex = idx;
    }

    renderIssue();
    updateScrollUi();
  }

  init();
})();
