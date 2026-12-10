(() => {
  'use strict';

  const canvas = document.getElementById('game');
  const ctx = canvas.getContext('2d');
  const scoreEl = document.getElementById('score');
  const movesEl = document.getElementById('moves');
  const bestEl = document.getElementById('best');
  const messageEl = document.getElementById('message');
  const restartEl = document.getElementById('restart');

  const W = canvas.width, H = canvas.height, N = 8;
  const TILE = W / N;
  const COLORS = ['#ff5e7e', '#ffd166', '#80ed99', '#4cc9f0', '#c98bff', '#ff9d5e'];
  const BEST_KEY = 'match3-best';

  let grid, score, moves, best, sel, busy;

  function rand() { return Math.floor(Math.random() * COLORS.length); }

  function newBoard() {
    grid = [];
    for (let r = 0; r < N; r++) {
      grid.push([]);
      for (let c = 0; c < N; c++) {
        let v;
        do { v = rand(); } while ((c >= 2 && grid[r][c - 1] === v && grid[r][c - 2] === v) ||
                                 (r >= 2 && grid[r - 1][c] === v && grid[r - 2][c] === v));
        grid[r][c] = v;
      }
    }
  }

  function bestKey() { try { return parseInt(localStorage.getItem(BEST_KEY) || '0', 10) || 0; } catch (e) { return 0; } }

  function newGame() {
    newBoard();
    score = 0; moves = 20; sel = null; busy = false;
    best = bestKey();
    scoreEl.textContent = '0'; movesEl.textContent = '20'; bestEl.textContent = String(best);
    messageEl.textContent = 'Swap adjacent gems to match three or more.';
    draw();
  }

  function findMatches() {
    const set = new Set();
    for (let r = 0; r < N; r++)
      for (let c = 0; c < N; c++) {
        const v = grid[r][c];
        let n = 1; for (let k = c + 1; k < N && grid[r][k] === v; k++) n++;
        if (n >= 3) for (let k = c; k < c + n; k++) set.add(r + ',' + k);
        n = 1; for (let k = r + 1; k < N && grid[k][c] === v; k++) n++;
        if (n >= 3) for (let k = r; k < r + n; k++) set.add(k + ',' + c);
      }
    return set;
  }

  // ---- MODIFICATION (STATS 414 bonus): animated clears + falling gems so cascades are visible ----
  const CLEAR_MS = 220, FALL_MS = 380, PAUSE_MS = 90;
  let yOff = null, scl = null;          // per-cell pixel offset / scale used only while animating
  function resetAnim() { yOff = grid.map(row => row.map(() => 0)); scl = grid.map(row => row.map(() => 1)); }
  function tween(ms, step) {
    return new Promise(done => {
      const t0 = performance.now();
      function frame(now) {
        const t = Math.min(1, (now - t0) / ms);
        step(t); draw();
        if (t < 1) requestAnimationFrame(frame); else done();
      }
      requestAnimationFrame(frame);
    });
  }
  const wait = ms => new Promise(r => setTimeout(r, ms));
  function easeOutBounce(x) {
    const n = 7.5625, d = 2.75;
    if (x < 1 / d) return n * x * x;
    if (x < 2 / d) return n * (x -= 1.5 / d) * x + 0.75;
    if (x < 2.5 / d) return n * (x -= 2.25 / d) * x + 0.9375;
    return n * (x -= 2.625 / d) * x + 0.984375;
  }

  async function resolve() {
    let combo = 0;
    resetAnim();
    while (true) {
      const m = findMatches();
      if (m.size === 0) break;
      combo++;
      const cells = [...m].map(k => k.split(',').map(Number));
      score += m.size * 10 * combo;
      // 1) matched gems shrink away
      await tween(CLEAR_MS, t => cells.forEach(([r, c]) => { scl[r][c] = 1 - t; }));
      cells.forEach(([r, c]) => { grid[r][c] = -1; scl[r][c] = 1; });
      // 2) gems above fall into the gaps, new gems drop in from above the board
      const drop = grid.map(row => row.map(() => 0));
      for (let c = 0; c < N; c++) {
        const col = [];
        for (let r = N - 1; r >= 0; r--) if (grid[r][c] !== -1) col.push({ v: grid[r][c], from: r });
        const spawn = N - col.length;
        let k = 0;
        while (col.length < N) { col.push({ v: rand(), from: -1 - k }); k++; }
        for (let r = N - 1, i = 0; r >= 0; r--, i++) { grid[r][c] = col[i].v; drop[r][c] = (r - col[i].from) * TILE; }
      }
      await tween(FALL_MS, t => {
        const e = easeOutBounce(t);
        for (let r = 0; r < N; r++) for (let c = 0; c < N; c++) yOff[r][c] = -drop[r][c] * (1 - e);
      });
      scoreEl.textContent = String(score);
      await wait(PAUSE_MS);
    }
    yOff = null; scl = null;
    scoreEl.textContent = String(score);
    if (score > best) { best = score; bestEl.textContent = String(best); try { localStorage.setItem(BEST_KEY, String(best)); } catch (e) {} }
  }

  function cellFromEvent(e) {
    const rect = canvas.getBoundingClientRect();
    const x = (e.clientX - rect.left) * (W / rect.width);
    const y = (e.clientY - rect.top) * (H / rect.height);
    return { c: Math.floor(x / TILE), r: Math.floor(y / TILE) };
  }

  function onClick(e) {
    if (busy || moves <= 0) return;
    const { r, c } = cellFromEvent(e);
    if (r < 0 || c < 0 || r >= N || c >= N) return;
    if (!sel) { sel = { r, c }; draw(); return; }
    const adj = Math.abs(sel.r - r) + Math.abs(sel.c - c) === 1;
    if (!adj) { sel = { r, c }; draw(); return; }
    busy = true;
    const a = sel, b = { r, c };
    [grid[a.r][a.c], grid[b.r][b.c]] = [grid[b.r][b.c], grid[a.r][a.c]];
    if (findMatches().size === 0) {
      [grid[a.r][a.c], grid[b.r][b.c]] = [grid[b.r][b.c], grid[a.r][a.c]];
      sel = null; busy = false; draw();
      messageEl.textContent = 'No match — try another swap.';
      return;
    }
    moves--; movesEl.textContent = String(moves);
    sel = null;
    draw();
    resolve().then(() => {
      busy = false;
      if (moves <= 0 && findMatches().size === 0) messageEl.textContent = 'Out of moves! Press New Board.';
      else messageEl.textContent = 'Nice! Cascades scored points.';
      draw();
    });
  }

  function draw() {
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, '#141a3a'); g.addColorStop(1, '#0a0c1d');
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    for (let r = 0; r < N; r++)
      for (let c = 0; c < N; c++) {
        const x = c * TILE, y = r * TILE;
        if (sel && sel.r === r && sel.c === c) {
          ctx.strokeStyle = '#fff'; ctx.lineWidth = 3;
          roundRect(ctx, x + 3, y + 3, TILE - 6, TILE - 6, 8); ctx.stroke();
        }
        const v = grid[r][c];
        if (v < 0) continue;
        const oy = yOff ? yOff[r][c] : 0, s = scl ? scl[r][c] : 1;
        if (s <= 0.01) continue;
        ctx.save();
        ctx.beginPath(); ctx.rect(0, 0, W, H); ctx.clip();
        ctx.translate(x + TILE / 2, y + oy + TILE / 2); ctx.scale(s, s); ctx.translate(-TILE / 2, -TILE / 2);
        if (s < 1) { ctx.globalAlpha = 0.4 + 0.6 * s; }
        ctx.save(); ctx.shadowBlur = s < 1 ? 28 : 12; ctx.shadowColor = s < 1 ? '#fff' : COLORS[v];
        ctx.fillStyle = COLORS[v];
        roundRect(ctx, 6, 6, TILE - 12, TILE - 12, 10); ctx.fill();
        ctx.restore();
        ctx.fillStyle = 'rgba(255,255,255,0.35)';
        roundRect(ctx, 11, 11, TILE - 22, (TILE - 22) / 2, 6); ctx.fill();
        ctx.restore();
      }
  }

  function roundRect(c, x, y, w, h, r) {
    c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r);
    c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
  }

  canvas.addEventListener('click', onClick);
  restartEl.addEventListener('click', newGame);

  newGame();
})();
