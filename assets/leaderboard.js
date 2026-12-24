(() => {
  const qs = new URLSearchParams(window.location.search);
  const customFile = qs.get("data");
  const safeFile = customFile && /^[a-zA-Z0-9._-]+\.json$/.test(customFile) ? customFile : "leaderboard.json";
  const DATA_URL = `../data/${safeFile}`;

  const state = { payload: null, mode: "all", sortKey: "pass1", sortDir: -1, showAppendix: false };

  const fmtPct = (v) => (v == null ? "—" : `${(v * 100).toFixed(1)}%`);
  const fmtCiPct = (ci) => (ci ? `<span class="ci">[${(ci[0] * 100).toFixed(1)}, ${(ci[1] * 100).toFixed(1)}]</span>` : "");
  const fmtSec = (s) => (s == null ? ">30.0m" : `${(s / 60).toFixed(1)}m`);
  const fmtCiSec = (ci) => (ci ? `<span class="ci">[${(ci[0] / 60).toFixed(1)}, ${(ci[1] / 60).toFixed(1)}]</span>` : "");
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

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

  function renderHuman() {
    const tbody = document.getElementById("human-tbody");
    const rows = [...(state.payload.human_cohorts || [])];
    const appendix = state.payload.human_appendix || [];
    const wrap = document.getElementById("appendix-toggle-wrap");
    if (wrap) wrap.hidden = appendix.length === 0;
    if (state.showAppendix) rows.push(...appendix);

    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="bp-empty">No human runs published yet. Help build the baseline in <a href="../ObservationRoom/">Observation Room</a>.</td></tr>`;
      return;
    }

    tbody.innerHTML = rows.map((r) => {
      const g = r.gate_c00 || {};
      const gateTxt = g.n ? `${fmtPct(g.rate)} <span class="ci">(${g.solved}/${g.n})</span>` : "—";
      const sub = `${r.scored_chamber_runs} blind runs${r.excluded_seen_before ? ` · ${r.excluded_seen_before} previously seen excluded` : ""}`;
      return `<tr>
        <td><span class="cell-main">${esc(r.label || r.cohort)}</span><span class="cell-sub">${sub}</span></td>
        <td class="num">${r.n_participants}</td>
        <td class="num">${gateTxt}</td>
        <td class="num">${fmtPct(r.solve_at_20m)}</td>
        <td class="num"><span class="cell-main">${fmtPct(r.solve_at_30m)}</span>${fmtCiPct(r.solve_at_30m_ci95)}</td>
        <td class="num">${fmtSec(r.km_median_s)}</td>
        <td class="num"><span class="cell-main">${fmtSec(r.rmst_30m_s)}</span>${fmtCiSec(r.rmst_30m_ci95)}</td>
      </tr>`;
    }).join("");
  }

  function sortVal(r, key) {
    if (key === "model") return (r.model || "").toLowerCase();
    if (key === "gate") return r.gate_c00?.pass1 ?? -1;
    if (key === "pass1") return r.pass1 ?? -1;
    if (key === "pass2") return r.pass2 ?? -1;
    if (key === "turns") return r.solved_median_turns ?? 1e9;
    if (key === "infra") return r.infra_errors ?? 0;
    return 0;
  }

  function renderAi() {
    const tbody = document.getElementById("ai-tbody");
    let rows = [...(state.payload.ai_models || [])];
    if (state.mode !== "all") rows = rows.filter((r) => r.obs_mode === state.mode);

    rows.sort((a, b) => {
      const va = sortVal(a, state.sortKey);
      const vb = sortVal(b, state.sortKey);
      if (va === vb) return 0;
      return (va > vb ? 1 : -1) * state.sortDir;
    });

    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="bp-empty">No AI model runs published yet.</td></tr>`;
      return;
    }

    tbody.innerHTML = rows.map((r) => {
      const g = r.gate_c00 || {};
      const gateTxt = g.trials ? `${fmtPct(g.pass1)} <span class="ci">(${g.solved}/${g.trials})</span>` : "—";
      const viewLabel = r.obs_mode === "egocentric" ? "First-person" : r.obs_mode === "global" ? "Full-room" : r.obs_mode;
      const metaBits = [
        r.thinking ? `thinking: ${r.thinking}` : null,
        r.max_rollbacks != null ? `rollbacks: ${r.max_rollbacks}` : null,
      ].filter(Boolean).join(" · ");
      return `<tr>
        <td><span class="cell-main">${esc(r.model)}</span>${metaBits ? `<span class="cell-sub">${esc(metaBits)}</span>` : ""}</td>
        <td><span class="role-label">${esc(viewLabel)}</span></td>
        <td class="num">${gateTxt}</td>
        <td class="num"><span class="cell-main">${fmtPct(r.pass1)}</span>${fmtCiPct(r.pass1_ci95)}</td>
        <td class="num">${fmtPct(r.pass2)}${fmtCiPct(r.pass2_ci95)}</td>
        <td class="num">${r.solved_median_turns == null ? "—" : r.solved_median_turns.toFixed(1)}</td>
        <td class="num">${r.infra_errors ?? 0}</td>
      </tr>`;
    }).join("");
  }

  function renderMeta() {
    const gen = document.getElementById("generated-at");
    if (gen && state.payload.generated_utc) gen.textContent = `Updated ${state.payload.generated_utc}`;
  }

  function renderStatus() {
    const tag = document.getElementById("data-status");
    const banner = document.getElementById("status-banner");
    const st = state.payload.status;

    banner.classList.remove("bp-banner--ongoing");
    if (st === "sample_preview") {
      tag.textContent = "Sample preview";
      banner.innerHTML = `<strong>Sample preview</strong>Synthetic placeholders for checking layout.`;
      banner.hidden = false;
    } else if (st === "awaiting_data") {
      tag.textContent = "Ongoing effort";
      banner.classList.add("bp-banner--ongoing");
      banner.innerHTML = `
        <div>
          <p class="bp-banner__title">Ongoing effort</p>
          <p class="bp-banner__body">AI sweeps and human reference runs are underway and will land here as they finish. Have Portal 2 on Steam? Play the chambers through Observation Room to help build the human baseline.</p>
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
    document.querySelectorAll(".bp-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".bp-pill").forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        state.mode = btn.dataset.mode;
        renderAi();
      });
    });

    document.querySelectorAll("#ai-table th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        state.sortDir = state.sortKey === key ? -state.sortDir : (key === "model" || key === "turns" || key === "infra" ? 1 : -1);
        state.sortKey = key;
        document.querySelectorAll("#ai-table th.sortable").forEach((el) => el.classList.remove("is-sorted-asc", "is-sorted-desc"));
        th.classList.add(state.sortDir === 1 ? "is-sorted-asc" : "is-sorted-desc");
        renderAi();
      });
    });

    document.getElementById("toggle-appendix")?.addEventListener("change", (e) => {
      state.showAppendix = e.target.checked;
      renderHuman();
    });
  }

  initTheme();
  bindControls();

  fetch(DATA_URL, { cache: "no-store" })
    .then((r) => {
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return r.json();
    })
    .then((data) => {
      state.payload = data;
      renderStatus();
      renderHuman();
      renderAi();
      renderMeta();
    })
    .catch((err) => {
      const banner = document.getElementById("status-banner");
      banner.innerHTML = `<strong>Could not load leaderboard data</strong>Failed to fetch <code>${esc(DATA_URL)}</code> (${esc(err.message)}).`;
      banner.hidden = false;
    });
})();
