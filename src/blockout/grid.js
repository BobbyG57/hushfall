// The blockout's maps are grids of 2 x 2 unit cells, painted with a few simple tools and read as
// characters (see maps.js for the legend). This file turns a painted map into heights, walls and
// objects. It has no three.js in it, so tools/blockout/check.mjs can load it in node too.

export const CS = 2;                 // one cell is 2 x 2 units (the hero is about 1.9 tall)
export const JUMP = 2.0, DOUBLE = 3.4, STEP = 0.25;   // what the hero can climb: a jump, the double jump, a plain step

// cell kinds
export const K = { VOID: 0, FLOOR: 1, ROAD: 2, LEVEL: 3, RAMP: 4, WALL: 5, CLIFF: 6, TREE: 7, WATER: 8, SHALLOW: 9, WOOD: 10, LAVA: 11, OBJ: 12 };
const BASE = { ' ': K.VOID, '.': K.FLOOR, ':': K.ROAD, '/': K.RAMP, '#': K.WALL, 'M': K.CLIFF, 'T': K.TREE, '~': K.WATER, ',': K.SHALLOW, '=': K.WOOD, '^': K.LAVA };
const BASE_H = { [K.VOID]: 0, [K.FLOOR]: 0, [K.ROAD]: 0, [K.WALL]: 3, [K.CLIFF]: 7, [K.TREE]: 0, [K.WATER]: -0.8, [K.SHALLOW]: -0.2, [K.WOOD]: 0, [K.LAVA]: -0.3 };
const BLOCKS = new Set([K.VOID, K.WALL, K.CLIFF, K.WATER]);
export const WALKABLE = (k) => k === K.FLOOR || k === K.ROAD || k === K.LEVEL || k === K.RAMP || k === K.SHALLOW || k === K.WOOD;

// object types that fill their cells and stop you walking through (until they are cleared)
export const SOLID = new Set(['gate', 'bramble', 'firewall', 'fog', 'veil', 'hut', 'post', 'crack', 'forge', 'stall', 'kilnwall', 'fence', 'bridge', 'vine', 'cool', 'stones']);
// object types whose cells are ramps once they appear
const RAMPY = new Set(['vine']);

// ---------------------------------------------------------------- painting
// A map's paint(p) function draws on the grid with these tools. x is the column (west to east),
// z the row (north to south), both counted in cells from the top left corner.
export function paint(def) {
  const [C, R] = def.size, g = Array.from({ length: R }, () => Array(C).fill(' '));
  const objs = [], spawns = {}, keys = { ...(def.keys || {}) }, road = new Uint8Array(C * R);
  let seed = def.seed || 7;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
  const inb = (x, z) => x >= 0 && z >= 0 && x < C && z < R;
  const p = {
    C, R, rnd,
    get: (x, z) => (inb(x, z) ? g[z][x] : ' '),
    put(x, z, ch) { if (inb(x, z)) g[z][x] = ch; },
    fill(ch) { for (const row of g) row.fill(ch); },
    rect(x0, z0, x1, z1, ch) { for (let z = Math.min(z0, z1); z <= Math.max(z0, z1); z++) for (let x = Math.min(x0, x1); x <= Math.max(x0, x1); x++) p.put(x, z, ch); },
    frame(x0, z0, x1, z1, ch, t = 1) { for (let k = 0; k < t; k++) { p.rect(x0 + k, z0 + k, x1 - k, z0 + k, ch); p.rect(x0 + k, z1 - k, x1 - k, z1 - k, ch); p.rect(x0 + k, z0 + k, x0 + k, z1 - k, ch); p.rect(x1 - k, z0 + k, x1 - k, z1 - k, ch); } },
    disc(cx, cz, r, ch) { for (let z = Math.floor(cz - r); z <= Math.ceil(cz + r); z++) for (let x = Math.floor(cx - r); x <= Math.ceil(cx + r); x++) if (Math.hypot(x - cx, z - cz) <= r) p.put(x, z, ch); },
    // a thick line through the points (w cells wide); only paints over the characters in `over`, if given
    path(pts, w, ch, over) {
      for (let k = 0; k < pts.length - 1; k++) {
        const [ax, az] = pts[k], [bx, bz] = pts[k + 1], L = Math.hypot(bx - ax, bz - az) || 1, r = w / 2;
        for (let z = Math.floor(Math.min(az, bz) - r - 1); z <= Math.ceil(Math.max(az, bz) + r + 1); z++) for (let x = Math.floor(Math.min(ax, bx) - r - 1); x <= Math.ceil(Math.max(ax, bx) + r + 1); x++) {
          const t = Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / (L * L))), d = Math.hypot(x - (ax + (bx - ax) * t), z - (az + (bz - az) * t));
          if (d < r + 0.01 && (!over || over.includes(p.get(x, z)))) p.put(x, z, ch);
        }
      }
    },
    // sprinkle n of ch over cells that are currently `on` (default: plain floor) inside the box
    scatter(ch, n, x0, z0, x1, z1, on = '.') { for (let k = 0, tries = 0; k < n && tries < n * 40; tries++) { const x = x0 + Math.floor(rnd() * (x1 - x0 + 1)), z = z0 + Math.floor(rnd() * (z1 - z0 + 1)); if (on.includes(p.get(x, z))) { p.put(x, z, ch); k++; } } },
    // a rough border of cliffs t cells thick, with trees along its inner edge
    border(t = 2, trees = 0.35, ch = 'M') {
      p.frame(0, 0, C - 1, R - 1, ch, t);
      for (let z = t; z < R - t; z++) for (let x = t; x < C - t; x++) if ((x === t || z === t || x === C - t - 1 || z === R - t - 1) && rnd() < trees && p.get(x, z) === '.') p.put(x, z, 'T');
    },
    // a small building: walls round it, `inner` inside, a doorway in one side (n, s, e, w) at `at`
    house(x0, z0, x1, z1, inner, side = 's', at) {
      p.frame(x0, z0, x1, z1, '#'); p.rect(x0 + 1, z0 + 1, x1 - 1, z1 - 1, inner);
      const mx = at ?? Math.floor((x0 + x1) / 2), mz = at ?? Math.floor((z0 + z1) / 2);
      if (side === 's') p.put(mx, z1, '.'); if (side === 'n') p.put(mx, z0, '.'); if (side === 'e') p.put(x1, mz, '.'); if (side === 'w') p.put(x0, mz, '.');
    },
    // swap one character for another inside the box (for example water for boardwalk)
    swap(x0, z0, x1, z1, from, to) { for (let z = Math.min(z0, z1); z <= Math.max(z0, z1); z++) for (let x = Math.min(x0, x1); x <= Math.max(x0, x1); x++) if (from.includes(p.get(x, z))) p.put(x, z, to); },
    // a road: only colour, so it can climb terraces and ramps; it clears trees and border cliffs in its way
    road(pts, w = 2) {
      const before = g.map((r) => r.slice()); p.path(pts, w, '\u0001');
      for (let z = 0; z < R; z++) for (let x = 0; x < C; x++) if (g[z][x] === '\u0001') { const c = before[z][x]; g[z][x] = c === 'T' || c === 'M' ? '.' : c; road[z * C + x] = 1; }
    },
    key(ch, o) { keys[ch] = o; },
    obj(type, x, z, o = {}) { objs.push({ type, x, z, ...o }); },
    spawn(id, x, z, yaw = Math.PI) { spawns[id] = { x, z, yaw }; },
  };
  def.paint(p);
  return { ...def, C, R, rows: g.map((r) => r.join('')), objs, spawns, keys, road };
}

// ---------------------------------------------------------------- reading the grid
export function build(m) {
  const { C, R, rows, keys } = m, n = C * R;
  const kind = new Uint8Array(n), H = new Float32Array(n), B = new Uint8Array(n), ch = new Array(n), known = new Uint8Array(n), warn = [];
  for (let j = 0; j < R; j++) for (let i = 0; i < C; i++) {
    const o = j * C + i, c = rows[j][i] ?? ' '; ch[o] = c;
    if (c in BASE) { kind[o] = BASE[c]; H[o] = BASE_H[kind[o]] ?? 0; known[o] = kind[o] !== K.RAMP && kind[o] !== K.WOOD && kind[o] !== K.LAVA; }
    else if (c >= '1' && c <= '9') { kind[o] = K.LEVEL; H[o] = +c; known[o] = 1; }
    else if (m.levels && m.levels[c] !== undefined) { kind[o] = K.LEVEL; H[o] = m.levels[c]; known[o] = 1; }
    else if (keys[c]) { kind[o] = K.OBJ; }
    else { kind[o] = K.VOID; if (!warn.includes(c)) warn.push(c); }
    B[o] = BLOCKS.has(kind[o]) ? 1 : 0;
  }
  // objects and boardwalks take their height from the walkable ground round them
  const walkH = (o) => (known[o] && (WALKABLE(kind[o]) || kind[o] === K.OBJ) ? H[o] : null);
  for (let pass = 0; pass < Math.max(C, R); pass++) {
    let changed = false;
    for (let j = 0; j < R; j++) for (let i = 0; i < C; i++) {
      const o = j * C + i; if (known[o] || (kind[o] !== K.OBJ && kind[o] !== K.WOOD)) continue;
      const k = kind[o] === K.OBJ ? keys[ch[o]] : {}; if (k.h !== undefined) { H[o] = k.h; known[o] = 1; changed = true; continue; }
      const seen = {};
      for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const ii = i + di, jj = j + dj; if (ii < 0 || jj < 0 || ii >= C || jj >= R) continue; const h = walkH(jj * C + ii); if (h !== null) seen[h] = (seen[h] || 0) + 1; }
      const hs = Object.keys(seen).map(Number); if (!hs.length) continue;
      hs.sort((a, b) => seen[b] - seen[a] || b - a); H[o] = hs[0]; known[o] = 1; changed = true;
    }
    if (!changed) break;
  }
  for (let o = 0; o < n; o++) if ((kind[o] === K.OBJ || kind[o] === K.WOOD) && !known[o]) { H[o] = 0; known[o] = 1; }
  // each pool or thread of lava lies flat, a little below the lowest ground beside it
  const lseen = new Uint8Array(n);
  for (let o = 0; o < n; o++) {
    if (kind[o] !== K.LAVA || lseen[o]) continue;
    const comp = [], st = [o]; let low = null; lseen[o] = 1;
    while (st.length) {
      const q = st.pop(); comp.push(q); const qi = q % C, qj = (q / C) | 0;
      for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const ii = qi + di, jj = qj + dj; if (ii < 0 || jj < 0 || ii >= C || jj >= R) continue; const w = jj * C + ii;
        if (kind[w] === K.LAVA) { if (!lseen[w]) { lseen[w] = 1; st.push(w); } } else if (known[w] && (WALKABLE(kind[w]) || kind[w] === K.OBJ) && (low === null || H[w] < low)) low = H[w];
      }
    }
    for (const q of comp) { H[q] = (low ?? 0) - 0.3; known[q] = 1; }
  }
  // ramps: height runs straight between the ground at either end
  const isRamp = (o) => kind[o] === K.RAMP || (kind[o] === K.OBJ && RAMPY.has(keys[ch[o]].type));
  const rampOn = new Uint8Array(n), rampAxis = new Uint8Array(n), rampA = new Float32Array(n), rampLen = new Float32Array(n), rampH0 = new Float32Array(n), rampH1 = new Float32Array(n);
  const endH = (o) => (WALKABLE(kind[o]) && !isRamp(o) ? H[o] : kind[o] === K.OBJ && !isRamp(o) ? H[o] : null);
  for (let j = 0; j < R; j++) for (let i = 0; i < C; i++) {
    const o = j * C + i; if (!isRamp(o)) continue;
    const runs = [];
    for (const ax of [1, 2]) {
      const di = ax === 1 ? 1 : 0, dj = ax === 2 ? 1 : 0; let a = 0, b = 0;
      while (true) { const ii = i - (a + 1) * di, jj = j - (a + 1) * dj; if (ii < 0 || jj < 0 || !isRamp(jj * C + ii)) break; a++; }
      while (true) { const ii = i + (b + 1) * di, jj = j + (b + 1) * dj; if (ii >= C || jj >= R || !isRamp(jj * C + ii)) break; b++; }
      const li = i - (a + 1) * di, lj = j - (a + 1) * dj, ri = i + (b + 1) * di, rj = j + (b + 1) * dj;
      if (li < 0 || lj < 0 || ri >= C || rj >= R) continue;
      const h0 = endH(lj * C + li), h1 = endH(rj * C + ri);
      if (h0 === null || h1 === null || Math.abs(h1 - h0) < 0.01) continue;
      runs.push({ ax, len: a + b + 1, start: (ax === 1 ? i - a : j - a) * CS, h0, h1 });
    }
    if (!runs.length) { H[o] = 0; continue; }
    runs.sort((p, q) => p.len - q.len); const r = runs[0];
    rampAxis[o] = r.ax; rampOn[o] = kind[o] === K.RAMP ? 1 : 0; rampA[o] = r.start; rampLen[o] = r.len * CS; rampH0[o] = r.h0; rampH1[o] = r.h1; H[o] = Math.min(r.h0, r.h1);
    if (Math.abs(r.h1 - r.h0) / (r.len * CS) > 0.85) warn.push(`ramp at ${i},${j} is too steep to walk`);
  }
  // objects: every connected patch of one object character is one object
  const objs = [], seen = new Uint8Array(n);
  for (let o = 0; o < n; o++) {
    if (kind[o] !== K.OBJ || seen[o]) continue;
    const c = ch[o], cells = [], st = [o]; seen[o] = 1;
    while (st.length) { const q = st.pop(); cells.push(q); const qi = q % C, qj = (q / C) | 0; for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const ii = qi + di, jj = qj + dj; if (ii < 0 || jj < 0 || ii >= C || jj >= R) continue; const w = jj * C + ii; if (!seen[w] && ch[w] === c) { seen[w] = 1; st.push(w); } } }
    let i0 = C, i1 = 0, j0 = R, j1 = 0; for (const q of cells) { const qi = q % C, qj = (q / C) | 0; i0 = Math.min(i0, qi); i1 = Math.max(i1, qi); j0 = Math.min(j0, qj); j1 = Math.max(j1, qj); }
    const k = keys[c], id = c + (objs.filter((x) => x.ch === c).length || '');
    objs.push({ ...k, ch: c, id, cells, i0, i1, j0, j1, x: (i0 + i1 + 1) / 2 * CS, z: (j0 + j1 + 1) / 2 * CS, h: H[cells[0]] });
    if (SOLID.has(k.type)) for (const q of cells) B[q] = 1;
  }
  // point objects placed by coordinates (cell units; .5 is a cell's centre)
  for (const po of m.objs) objs.push({ ...po, id: po.id || po.type + objs.length, x: (po.x + 0.5) * CS, z: (po.z + 0.5) * CS, point: true, h: po.h ?? H[Math.min(R - 1, Math.max(0, Math.floor(po.z))) * C + Math.min(C - 1, Math.max(0, Math.floor(po.x)))] });
  return { C, R, road: m.road || new Uint8Array(n), kind, H, B, ch, rampOn, rampAxis, rampA, rampLen, rampH0, rampH1, objs, warn, isRamp };
}

export function cellAt(g, x, z) { const i = Math.floor(x / CS), j = Math.floor(z / CS); return i < 0 || j < 0 || i >= g.C || j >= g.R ? -1 : j * g.C + i; }
// ground height at a point (ramps slope; everything else is flat per cell)
export function heightAt(g, x, z) {
  const o = cellAt(g, x, z); if (o < 0) return 0;
  const ax = g.rampAxis[o];
  if (ax && g.rampOn[o]) { const t = Math.min(1, Math.max(0, ((ax === 1 ? x : z) - g.rampA[o]) / g.rampLen[o])); return g.rampH0[o] + (g.rampH1[o] - g.rampH0[o]) * t; }
  return g.H[o];
}
