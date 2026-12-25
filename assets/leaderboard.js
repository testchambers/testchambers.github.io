(() => {
  const qs = new URLSearchParams(window.location.search);
  const customFile = qs.get("data");
  const safeFile = customFile && /^[a-zA-Z0-9._-]+\.json$/.test(customFile) ? customFile : "leaderboard.json";
  const DATA_URL = `../data/${safeFile}`;

  const state = {
    payload: null,
    sortKey: "scored",
    sortDir: -1,
    showAppendix: false,
  };

  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function tex(expr) {
    if (window.katex && typeof window.katex.renderToString === "function") {
      return window.katex.renderToString(expr, { throwOnError: false, displayMode: false });
    }
    return esc(expr);
  }

  function hydrateStaticTex() {
    document.querySelectorAll("[data-tex]").forEach((el) => {
      el.innerHTML = tex(el.dataset.tex);
    });
  }

  function fmtPctTex(v, bold = false) {
    if (v == null) return "-";
    const s = `${(v * 100).toFixed(1)}\\%`;
    return tex(bold ? `\\mathbf{${s}}` : s);
  }

  function fmtCiPctTex(ci) {
    if (!ci) return "";
    return `<span class="ci">${tex(`[${(ci[0] * 100).toFixed(1)},\\, ${(ci[1] * 100).toFixed(1)}]`)}</span>`;
  }

  function fmtMinTex(s, bold = false) {
    if (s == null) return tex(">30.0\\,\\text{m}");
    const val = `${(s / 60).toFixed(1)}\\,\\text{m}`;
    return tex(bold ? `\\mathbf{${val}}` : val);
  }

  function fmtCiMinTex(ci) {
    if (!ci) return "";
    return `<span class="ci">${tex(`[${(ci[0] / 60).toFixed(1)},\\, ${(ci[1] / 60).toFixed(1)}]`)}</span>`;
  }

  function fmtRatioTex(pair, bold = false) {
    if (!pair) return "-";
    const expr = `${pair[0]}/${pair[1]}`;
    return tex(bold ? `\\mathbf{${expr}}` : expr);
  }

  function statusBadge(status) {
    if (!status) return `<span class="matrix-outcome--na">-</span>`;
    if (status === "PASS" || status === "SOLVED") {
      const label = status === "PASS" ? "Pass" : "Solved";
      return `<span class="status-pill status-pill--solved">${label}</span>`;
    }
    if (status === "TIME_LIMIT") {
      return `<span class="status-pill status-pill--timeout">Time limit</span>`;
    }
    if (status === "DIED") {
      return `<span class="status-pill status-pill--died">Died</span>`;
    }
    return `<span class="status-pill">${esc(status)}</span>`;
  }

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("bp-theme", theme);
    const lbl = document.getElementById("theme-label");
    if (lbl) lbl.textContent = theme === "dark" ? "Paper theme" : "Blueprint theme";
  }

  function initTheme() {
    const saved = localStorage.getItem("bp-theme");
    const preferred = saved || (window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
    applyTheme(preferred);
    document.getElementById("theme-toggle")?.addEventListener("click", () => {
      applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
    });
  }

  function sortVal(r, key) {
    if (key === "model") return (r.model || "").toLowerCase();
    if (key === "scored") return r.scored ? r.scored.solved / (r.scored.total || 11) : (r.pass1 ?? -1);
    if (key === "easy") return r.tiers?.easy ? r.tiers.easy[0] / r.tiers.easy[1] : -1;
    if (key === "medium") return r.tiers?.medium ? r.tiers.medium[0] / r.tiers.medium[1] : -1;
    if (key === "hard_tricky") return r.tiers?.hard_tricky ? r.tiers.hard_tricky[0] / r.tiers.hard_tricky[1] : -1;
    if (key === "hard_large") return r.tiers?.hard_large ? r.tiers.hard_large[0] / r.tiers.hard_large[1] : -1;
    if (key === "turns") return r.solved_median_turns ?? 1e9;
    if (key === "active") return r.solved_median_active_s ?? 1e9;
    if (key === "tokens") return r.scored_tokens_m ?? 1e9;
    return 0;
  }

  function renderHeadline() {
    const tbody = document.getElementById("ai-tbody");
    const subtitle = document.getElementById("ai-subtitle");
    const protoTag = document.getElementById("ai-protocol-tag");
    const footnote = document.getElementById("ai-footnote");
    const p = state.payload.protocol || {};
    const allRows = [...(state.payload.ai_models || [])];

    if (subtitle) {
      subtitle.innerHTML =
        `Single-trial (${tex(`k = ${p.k ?? 1}`)}) runs across ${tex("11")} scored chambers (c01–c11) in egocentric observation, medium effort, ${tex(`${p.max_active_llm_s ?? 600}\\,\\text{s}`)} active inference cap.`;
    }
    if (protoTag) {
      protoTag.innerHTML = `Active cap ${tex(`${p.max_active_llm_s ?? 600}\\,\\text{s}`)} · Wall cap ${tex(`${p.max_wall_s ?? 1200}\\,\\text{s}`)}`;
    }

    if (!allRows.length) {
      tbody.innerHTML = `<tr><td colspan="11" class="bp-empty">No AI model runs published yet.</td></tr>`;
      return;
    }

    // Compute best values among complete (non-partial) systems for subtle paper-style bolding.
    const complete = allRows.filter((r) => !r.partial);
    const maxScored = Math.max(...complete.map((r) => r.scored?.solved ?? -1));
    const maxHardTricky = Math.max(...complete.map((r) => r.tiers?.hard_tricky?.[0] ?? -1));
    const minActive = Math.min(...complete.filter((r) => r.solved_median_active_s != null).map((r) => r.solved_median_active_s));
    const minTokens = Math.min(...complete.filter((r) => r.scored_tokens_m != null).map((r) => r.scored_tokens_m));

    // Keep partial diagnostic rows below complete systems when sorting numerically.
    const sorted = [...allRows].sort((a, b) => {
      if (Boolean(a.partial) !== Boolean(b.partial)) return a.partial ? 1 : -1;
      const va = sortVal(a, state.sortKey);
      const vb = sortVal(b, state.sortKey);
      if (va === vb) return 0;
      return (va > vb ? 1 : -1) * state.sortDir;
    });

    tbody.innerHTML = sorted
      .map((r) => {
        const isPartial = Boolean(r.partial);
        const subParts = [r.harness, r.thinking ? `${r.thinking} effort` : null].filter(Boolean);
        const modelDisplay = isPartial ? `${esc(r.model)}<sup class="note-mark">†</sup>` : esc(r.model);

        // Scored cell
        let scoredHtml = "-";
        if (r.scored) {
          if (isPartial) {
            scoredHtml = `<span class="cell-main">${tex(`${r.scored.solved}/${r.scored.evaluated}`)}</span>`;
          } else {
            const isBest = r.scored.solved === maxScored;
            const pct = ((r.scored.solved / r.scored.total) * 100).toFixed(1);
            scoredHtml = `<span class="cell-main">${tex(isBest ? `\\mathbf{${r.scored.solved}/${r.scored.total}}` : `${r.scored.solved}/${r.scored.total}`)}</span><span class="cell-stack-sub">${tex(`${pct}\\%`)}</span>`;
          }
        }

        const easyHtml = fmtRatioTex(r.tiers?.easy);
        const medHtml = fmtRatioTex(r.tiers?.medium);
        const htHtml = fmtRatioTex(
          r.tiers?.hard_tricky,
          !isPartial && r.tiers?.hard_tricky?.[0] === maxHardTricky && maxHardTricky > 0
        );
        const hlHtml = fmtRatioTex(r.tiers?.hard_large);

        const turnsHtml = r.solved_median_turns != null ? tex(r.solved_median_turns.toFixed(1)) : "-";
        const isFastest = !isPartial && r.solved_median_active_s === minActive;
        const activeHtml =
          r.solved_median_active_s != null
            ? tex(
                isFastest
                  ? `\\mathbf{${r.solved_median_active_s.toFixed(1)}\\,\\text{s}}`
                  : `${r.solved_median_active_s.toFixed(1)}\\,\\text{s}`
              )
            : "-";

        const isLeastTok = !isPartial && r.scored_tokens_m === minTokens;
        let tokensHtml = "-";
        if (r.scored_tokens_m != null) {
          const tokExpr = isLeastTok
            ? `\\mathbf{${r.scored_tokens_m.toFixed(2)}\\,\\text{M}}`
            : `${r.scored_tokens_m.toFixed(2)}\\,\\text{M}`;
          const cacheHtml =
            r.cache_rate_pct != null ? `<span class="cell-stack-sub">${tex(`${r.cache_rate_pct.toFixed(1)}\\%`)} cache</span>` : "";
          tokensHtml = `<span class="cell-main">${tex(tokExpr)}</span>${cacheHtml}`;
        }

        const bonusHtml = statusBadge(r.bonus_c12?.status);
        const gateHtml = statusBadge(r.gate_c00?.status);

        return `<tr class="${isPartial ? "row-partial" : ""}">
          <td>
            <span class="cell-main">${modelDisplay}</span>
            <span class="cell-sub">${esc(subParts.join(" · "))}</span>
          </td>
          <td class="center">${gateHtml}</td>
          <td class="num">${scoredHtml}</td>
          <td class="num">${easyHtml}</td>
          <td class="num">${medHtml}</td>
          <td class="num">${htHtml}</td>
          <td class="num">${hlHtml}</td>
          <td class="num">${turnsHtml}</td>
          <td class="num">${activeHtml}</td>
          <td class="num">${tokensHtml}</td>
          <td class="center">${bonusHtml}</td>
        </tr>`;
      })
      .join("");

    if (footnote) {
      const hasPartial = allRows.some((r) => r.partial);
      const partialLine = hasPartial
        ? ` <sup>†</sup>Diagnostic partial run (${tex("8/11")} scored chambers evaluated; ${tex("1/6")} Easy + Medium).`
        : "";
      footnote.innerHTML =
        `Gate (c00) and Bonus (c12) are excluded from headline scored solve rates, solved-only medians, and scored token totals.${partialLine} ` +
        `Protocol: ${tex(`k = ${p.k ?? 1}`)}, egocentric observation, medium effort, ${tex(`\\text{max\\_turns} = ${p.max_turns ?? 1024}`)}, up to ${tex(`${p.max_rollbacks ?? 5}`)} rollbacks, give-up disabled, frozen physics reference.`;
    }
  }

  function renderMatrixCell(entry) {
    if (!entry) {
      return `<span class="matrix-outcome matrix-outcome--na">-</span>`;
    }
    const isStar = Boolean(entry.timeout_asterisk);
    let label = esc(entry.status);
    let cls = "matrix-outcome--na";
    if (entry.status === "SOLVED") {
      label = "Solved";
      cls = "matrix-outcome--solved";
    } else if (entry.status === "TIME_LIMIT") {
      label = isStar ? "Time limit*" : "Time limit";
      cls = "matrix-outcome--timeout";
    } else if (entry.status === "DIED") {
      label = "Died";
      cls = "matrix-outcome--died";
    }

    let metricsExpr = "";
    if (entry.turn_cap_s != null) {
      metricsExpr = `${entry.turns}\\,\\text{t} \\;/\\; ${entry.active_llm_s}\\,\\text{s} + ${entry.turn_cap_s}\\,\\text{s}`;
    } else if (entry.turns != null && entry.active_llm_s != null) {
      metricsExpr = `${entry.turns}\\,\\text{t} \\;/\\; ${Number(entry.active_llm_s).toFixed(1)}\\,\\text{s}`;
    }

    return `<span class="matrix-outcome ${cls}">${label}</span>${metricsExpr ? `<span class="matrix-metrics">${tex(metricsExpr)}</span>` : ""}`;
  }

  function renderMatrix() {
    const panel = document.getElementById("matrix-panel");
    const thead = document.getElementById("matrix-thead");
    const tbody = document.getElementById("matrix-tbody");
    const footnote = document.getElementById("matrix-footnote");
    const chambers = state.payload.suite?.chambers || [];
    const models = state.payload.ai_models || [];

    if (!chambers.length || !models.length || !models.some((m) => m.per_chamber)) {
      if (panel) panel.hidden = true;
      return;
    }
    if (panel) panel.hidden = false;

    thead.innerHTML = `<tr>
      <th>Code</th>
      <th>Tier</th>
      <th>Chamber</th>
      ${models
        .map(
          (m) =>
            `<th class="num"><span class="th-model">${esc(m.short_label || m.model)}${m.partial ? `<sup class="note-mark">†</sup>` : ""}</span><span class="th-harness">${esc(m.short_harness || m.harness || "")}</span></th>`
        )
        .join("")}
    </tr>`;

    tbody.innerHTML = chambers
      .map((ch, idx) => {
        const isGate = ch.role === "gate";
        const isBonus = ch.role === "bonus";
        const tierLabel = isBonus ? "Bonus" : ch.tier;
        const tierCls = isGate ? "tier-tag tier-tag--gate" : isBonus ? "tier-tag tier-tag--bonus" : "tier-tag";
        const rowClasses = [];
        if (isGate || isBonus) rowClasses.push("row-special");
        if (idx === 1 || isBonus) rowClasses.push("row-section-break");

        const workshopUrl = ch.workshop_url || (ch.id ? `https://steamcommunity.com/sharedfiles/filedetails/?id=${encodeURIComponent(ch.id)}` : null);
        const titleHtml = workshopUrl
          ? `<a class="chamber-link" href="${esc(workshopUrl)}" target="_blank" rel="noopener noreferrer">${esc(ch.title)}</a>`
          : `<span class="cell-main">${esc(ch.title)}</span>`;

        return `<tr class="${rowClasses.join(" ")}">
          <td>${esc(ch.code)}</td>
          <td><span class="${tierCls}">${esc(tierLabel)}</span></td>
          <td class="chamber-cell">${titleHtml}</td>
          ${models.map((m) => `<td class="num">${renderMatrixCell(m.per_chamber?.[ch.code])}</td>`).join("")}
        </tr>`;
      })
      .join("");

    if (footnote) {
      footnote.innerHTML =
        `* Marked Time limit runs hit the harness's ${tex("450\\,\\text{s}")} per-turn API safety interrupt while already deep into the ${tex("600\\,\\text{s}")} active inference cap ` +
        `(cumulative active time exceeding ${tex("600\\,\\text{s}")}), and are conservatively scored as Time limit (${tex("0/1")} solved).`;
    }
  }

  function renderHuman() {
    const tbody = document.getElementById("human-tbody");
    const subtitle = document.getElementById("human-subtitle");
    const rows = [...(state.payload.human_cohorts || [])];
    const appendix = state.payload.human_appendix || [];
    const wrap = document.getElementById("appendix-toggle-wrap");
    if (wrap) wrap.hidden = appendix.length === 0;
    if (state.showAppendix) rows.push(...appendix);

    if (!rows.length) {
      if (subtitle) {
        subtitle.textContent = "Human studies on Suite v1 are still ongoing. Baseline cohorts will be published here once complete.";
      }
      tbody.innerHTML = `<tr><td colspan="7" class="bp-empty"><strong>Human studies are still ongoing.</strong> Volunteer playthroughs on the same ${tex("13")} chambers are being collected in <a href="../ObservationRoom/">Observation Room</a>. Have Portal 2 on Steam? <a href="../ObservationRoom/">Join the human study →</a></td></tr>`;
      return;
    }

    if (subtitle) {
      subtitle.textContent = "Replay-verified human playthroughs recorded via Observation Room (studies ongoing).";
    }

    tbody.innerHTML = rows
      .map((r) => {
        const g = r.gate_c00 || {};
        const gateTxt = g.n ? `${fmtPctTex(g.rate)} <span class="ci">${tex(`(${g.solved}/${g.n})`)}</span>` : "-";
        const sub = `${tex(String(r.scored_chamber_runs))} blind runs${r.excluded_seen_before ? ` · ${tex(String(r.excluded_seen_before))} previously seen excluded` : ""}`;
        return `<tr>
          <td><span class="cell-main">${esc(r.label || r.cohort)}</span><span class="cell-sub">${sub}</span></td>
          <td class="num">${tex(String(r.n_participants))}</td>
          <td class="num">${gateTxt}</td>
          <td class="num">${fmtPctTex(r.solve_at_20m)}</td>
          <td class="num"><span class="cell-main">${fmtPctTex(r.solve_at_30m, true)}</span>${fmtCiPctTex(r.solve_at_30m_ci95)}</td>
          <td class="num">${fmtMinTex(r.km_median_s)}</td>
          <td class="num"><span class="cell-main">${fmtMinTex(r.rmst_30m_s, true)}</span>${fmtCiMinTex(r.rmst_30m_ci95)}</td>
        </tr>`;
      })
      .join("");
  }

  function renderMeta() {
    const gen = document.getElementById("generated-at");
    if (gen && state.payload.generated_utc) {
      const d = state.payload.generated_utc.slice(0, 10).replace(/-/g, "\\text{-}");
      gen.innerHTML = `Updated ${tex(d)}`;
    }
  }

  function renderStatus() {
    const tag = document.getElementById("data-status");
    const banner = document.getElementById("status-banner");
    const st = state.payload.status;
    const humanOngoing = state.payload.human_status === "ongoing" || !(state.payload.human_cohorts || []).length;

    banner.classList.remove("bp-banner--ongoing");

    if (st === "sample_preview") {
      tag.textContent = "Sample preview";
      banner.innerHTML = `<strong>Sample preview</strong>Synthetic placeholders for checking layout.`;
      banner.hidden = false;
    } else if (st === "pilot_v1" || humanOngoing) {
      tag.innerHTML = st === "pilot_v1" ? `Suite v1 (${tex("k = 1")}) · Human studies ongoing` : "Human studies ongoing";
      banner.classList.add("bp-banner--ongoing");
      banner.innerHTML = `
        <div>
          <p class="bp-banner__title">Human studies are still ongoing</p>
          <p class="bp-banner__body">AI tables below report Suite v1 results at ${tex("k = 1")} (${tex("10\\,\\text{min}")} active inference cap). Human reference playthroughs on the same ${tex("13")} chambers are actively being collected via Observation Room. Have Portal 2 on Steam? Play the suite to help build the human baseline.</p>
        </div>
        <a class="bp-banner__cta" href="../ObservationRoom/">Join human testing →</a>
      `;
      banner.hidden = false;
    } else {
      tag.textContent = "Live results";
      banner.hidden = true;
    }
  }

  function bindControls() {
    document.querySelectorAll("#ai-table th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        const ascDefault = key === "model" || key === "turns" || key === "active" || key === "tokens";
        state.sortDir = state.sortKey === key ? -state.sortDir : ascDefault ? 1 : -1;
        state.sortKey = key;
        document.querySelectorAll("#ai-table th.sortable").forEach((el) => el.classList.remove("is-sorted-asc", "is-sorted-desc"));
        th.classList.add(state.sortDir === 1 ? "is-sorted-asc" : "is-sorted-desc");
        renderHeadline();
      });
    });

    document.getElementById("toggle-appendix")?.addEventListener("change", (e) => {
      state.showAppendix = e.target.checked;
      renderHuman();
    });
  }

  initTheme();
  bindControls();
  hydrateStaticTex();

  fetch(DATA_URL, { cache: "no-store" })
    .then((r) => {
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return r.json();
    })
    .then((data) => {
      state.payload = data;
      renderStatus();
      renderHeadline();
      renderMatrix();
      renderHuman();
      renderMeta();
    })
    .catch((err) => {
      const banner = document.getElementById("status-banner");
      banner.innerHTML = `<strong>Could not load leaderboard data</strong>Failed to fetch ${esc(DATA_URL)} (${esc(err.message)}).`;
      banner.hidden = false;
    });
})();
