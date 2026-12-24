(() => {
  'use strict';

  const NAT_W = 1920;
  const NAT_H = 1080;
  const MOBILE_BP = 860;
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ==========================================================================
     1. EXACT 8-DOF PLANAR HOMOGRAPHY SOLVER -> CSS matrix3d()
     Maps source rect (0,0)-(w,h) onto any 4 destination screen points [TL,TR,BR,BL].
     ========================================================================== */
  function solveLinear8(A, b) {
    const n = 8;
    const M = A.map((row, i) => [...row, b[i]]);
    for (let col = 0; col < n; col++) {
      let pivot = col;
      for (let r = col + 1; r < n; r++) {
        if (Math.abs(M[r][col]) > Math.abs(M[pivot][col])) pivot = r;
      }
      [M[col], M[pivot]] = [M[pivot], M[col]];
      const diag = M[col][col];
      if (Math.abs(diag) < 1e-12) return null;
      for (let c = col; c <= n; c++) M[col][c] /= diag;
      for (let r = 0; r < n; r++) {
        if (r === col) continue;
        const f = M[r][col];
        for (let c = col; c <= n; c++) M[r][c] -= f * M[col][c];
      }
    }
    return M.map((row) => row[n]);
  }

  function quadMatrix3d(w, h, dst) {
    const src = [
      [0, 0],
      [w, 0],
      [w, h],
      [0, h],
    ];
    const A = [];
    const b = [];
    for (let i = 0; i < 4; i++) {
      const [u, v] = src[i];
      const [x, y] = dst[i];
      A.push([u, v, 1, 0, 0, 0, -u * x, -v * x]);
      b.push(x);
      A.push([0, 0, 0, u, v, 1, -u * y, -v * y]);
      b.push(y);
    }
    const sol = solveLinear8(A, b);
    if (!sol) return '';
    const [h0, h1, h2, h3, h4, h5, h6, h7] = sol;
    // Column-major CSS matrix3d
    const m = [
      h0, h3, 0, h6,
      h1, h4, 0, h7,
      0,  0,  1, 0,
      h2, h5, 0, 1,
    ];
    return `matrix3d(${m.map((v) => Number(v.toFixed(8))).join(',')})`;
  }

  /* ==========================================================================
     2. OBJECT-FIT: COVER COORDINATE MAPPER
     Maps normalized 1920x1080 image coords (u, v) to exact stage pixel (x, y).
     ========================================================================== */
  function getStageMapper(stageEl) {
    const isMobile = window.innerWidth <= MOBILE_BP;
    const posStr = isMobile
      ? (stageEl.dataset.posMobile || '50 50')
      : (stageEl.dataset.posDesktop || '50 50');
    const [oxPct, oyPct] = posStr.split(/\s+/).map(Number);
    const ox = oxPct / 100;
    const oy = oyPct / 100;

    const plate = stageEl.querySelector('.stage__plate');
    if (plate) plate.style.objectPosition = `${oxPct}% ${oyPct}%`;

    const cw = stageEl.clientWidth;
    const ch = stageEl.clientHeight;
    const scale = Math.max(cw / NAT_W, ch / NAT_H);
    const drawW = NAT_W * scale;
    const drawH = NAT_H * scale;
    const offsetX = (cw - drawW) * ox;
    const offsetY = (ch - drawH) * oy;

    return {
      isMobile,
      scale,
      toPx: (u, v) => [offsetX + u * drawW, offsetY + v * drawH],
      toSize: (du, dv) => [du * drawW, dv * drawH],
    };
  }

  /* ==========================================================================
     3. LAYOUT ENGINE — LOCKS FAN CAVITY, MATRIX3D WALLS, HOTSPOTS & OBS WINDOWS
     ========================================================================== */
  const fanClip = document.getElementById('fan-cavity-clip');
  const fanPlane = document.getElementById('fan-rotor-plane');
  const fanImg = document.getElementById('fan-rotor-img');
  const fanHub = document.getElementById('fan-hub-cap');
  const heroStage = document.querySelector('[data-scene="hero"] .stage');

  // Exact measured cavity & rotor params from 1920x1080 extraction
  const FAN = {
    cavCx: 892 / NAT_W,
    cavCy: 140 / NAT_H,
    cavRx: 440 / NAT_W,
    cavRy: 215 / NAT_H,
    hubCx: 900.5 / NAT_W,
    hubCy: 174 / NAT_H,
    hubSizeW: 160 / NAT_W,
    hubSizeH: 160 / NAT_H,
    rotRx: (468 / 0.96) / NAT_W,
    rotRy: (218 / 0.96) / NAT_H,
  };

  function layoutAll() {
    // 1) Lock real 8-blade Source fan rotor into the exact dark fan opening
    if (heroStage && fanClip && fanPlane) {
      const map = getStageMapper(heroStage);
      const [ccx, ccy] = map.toPx(FAN.cavCx, FAN.cavCy);
      const [crx, cry] = map.toSize(FAN.cavRx, FAN.cavRy);
      fanClip.style.left = `${(ccx - crx).toFixed(1)}px`;
      fanClip.style.top = `${(ccy - cry).toFixed(1)}px`;
      fanClip.style.width = `${(crx * 2).toFixed(1)}px`;
      fanClip.style.height = `${(cry * 2).toFixed(1)}px`;

      const [hcx, hcy] = map.toPx(FAN.hubCx, FAN.hubCy);
      const [rrx, rry] = map.toSize(FAN.rotRx, FAN.rotRy);
      const diam = rrx * 2;
      const ratioY = rry / rrx;

      fanPlane.style.left = `${(hcx - (ccx - crx)).toFixed(1)}px`;
      fanPlane.style.top = `${(hcy - (ccy - cry)).toFixed(1)}px`;
      fanPlane.style.width = `${diam.toFixed(1)}px`;
      fanPlane.style.height = `${diam.toFixed(1)}px`;
      fanPlane.style.marginLeft = `${(-diam / 2).toFixed(1)}px`;
      fanPlane.style.marginTop = `${(-diam / 2).toFixed(1)}px`;
      fanPlane.style.transform = `scaleY(${ratioY.toFixed(4)})`;

      if (fanHub) {
        const [hw, hh] = map.toSize(FAN.hubSizeW, FAN.hubSizeH);
        fanHub.style.left = `${hcx.toFixed(1)}px`;
        fanHub.style.top = `${hcy.toFixed(1)}px`;
        fanHub.style.width = `${hw.toFixed(1)}px`;
        fanHub.style.height = `${hh.toFixed(1)}px`;
      }
    }

    // 2) Update all remaining stages
    document.querySelectorAll('.scene:not([data-scene="hero"]) .stage').forEach((stage) => {
      const map = getStageMapper(stage);

      // Perspective-pinned DOM walls
      stage.querySelectorAll('.wall-projection').forEach((el) => {
        if (map.isMobile) {
          el.style.transform = '';
          return;
        }
        const w = Number(el.dataset.wallW) || 500;
        const h = Number(el.dataset.wallH) || 300;
        const pts = el.dataset.quad.trim().split(/\s+/).map((pair) => {
          const [u, v] = pair.split(',').map(Number);
          return map.toPx(u, v);
        });
        el.style.transform = quadMatrix3d(w, h, pts);
      });

      // Flat anchored copy blocks (TestChamber wall, Observation Room rock face)
      stage.querySelectorAll('[data-anchor-box]').forEach((el) => {
        if (map.isMobile) return;
        const [u, v, du] = el.dataset.anchorBox.split(',').map(Number);
        const [px, py] = map.toPx(u, v);
        const [bw] = map.toSize(du, 0);
        const maxW = Math.max(220, stage.clientWidth - px - 24);
        el.style.left = `${px.toFixed(1)}px`;
        el.style.top = `${py.toFixed(1)}px`;
        el.style.width = `${Math.min(Math.max(240, bw), maxW).toFixed(1)}px`;
      });
    });
  }

  /* ==========================================================================
     4. INTERACTION — REAL FAN SPIN + SCROLL VELOCITY BOOST + SCROLL CUE HIDE
     ========================================================================== */
  const scrollCue = document.getElementById('scroll-cue');

  let lastScrollY = window.scrollY || 0;
  let scrollBoost = 0;

  function onScroll() {
    const sy = window.scrollY || window.pageYOffset || 0;
    const dy = Math.abs(sy - lastScrollY);
    lastScrollY = sy;
    scrollBoost = Math.min(36, scrollBoost + dy * 0.14);
    if (scrollCue) {
      scrollCue.classList.toggle('is-hidden', sy > 40);
    }
  }

  let heroVisible = true;
  if ('IntersectionObserver' in window && heroStage) {
    new IntersectionObserver(
      (entries) => { heroVisible = entries[0].isIntersecting; },
      { rootMargin: '120px 0px' }
    ).observe(heroStage);
  }

  let fanAngle = 0;
  let lastTs = performance.now();

  function tick(now) {
    const dt = Math.min(0.05, (now - lastTs) / 1000);
    lastTs = now;
    if (fanImg && heroVisible) {
      // Exact calm industrial RPM from 516883.55 GHz (~11.5 deg/s) + subtle scroll inertia
      fanAngle = (fanAngle + (11.5 + scrollBoost) * dt) % 360;
      scrollBoost *= Math.pow(0.06, dt);
      fanImg.style.transform = `rotate(${fanAngle.toFixed(3)}deg)`;
    }
    requestAnimationFrame(tick);
  }

  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', layoutAll, { passive: true });

  layoutAll();
  onScroll();
  if (!reducedMotion && fanImg) {
    requestAnimationFrame(tick);
  }
})();
