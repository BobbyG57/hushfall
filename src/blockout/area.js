// One blockout map, built as a game area: the same kind of object as a shrine (shrine.js), so the real
// hero, Kith, enemies, HUD and camera all work in it. The ground is drawn straight from the grid as
// flat-shaded blocks with a faint checker (one square is 2 x 2 units), and the puzzle pieces react to
// your blade's element. Colours follow one code: yellow is something to use, cyan is a way out, the
// element colours mean "needs that element", purple is the Hush.
import * as THREE from 'three';
import { G } from '../state.js';
import { BIOME, EL, NPCS, SHRINES } from '../data.js';
import { clamp, lerp, smooth, rand, angDiff, weighted } from '../util.js';
import { fx } from '../fx.js';
import { audio } from '../audio.js';
import { spawnEnemy, spawnWild } from '../enemies.js';
import { makeNpcModel, animate } from '../models.js';
import { CS, K, WALKABLE, build, cellAt, heightAt as gridHeight } from './grid.js';
import { makePen, openPen, penLabel, restockMarket, refillForage, addNest, addForage, hatchReady } from '../eggs.js';
import { rewardScene } from '../cutscene.js';

const INTERIOR = { g1: 0x6c6a7c, g2: 0x78768a, rock: 0x4c495e, fog: 0x0e0c16, sun: 0xfff0dc, amb: 0.8, grass: 0x5a5a6a, el: 'none', mood: 'shrine' };
const ROAD = { meadow: 0xcaa874, ember: 0x6e5046, tide: 0xe2d8b6, storm: 0xa6acb6, gloam: 0x5e5278, interior: 0x8e887c };
const PAL = (id) => (id === 'interior' ? INTERIOR : BIOME[id]);
const GREY = new THREE.Color(0x9c9b98), WOOD = 0xa27c50, YELLOW = 0xffd24a, CYAN = 0x6ff0ff, HUSH = 0x7a3ad8;
const ROOFS = [0xc0503a, 0x3a8a8a, 0xd0a03a, 0x8a5ab0, 0x6a8a3a];
const ELNAME = (el) => (el === 'any' ? 'any element' : EL[el] ? EL[el].name : el);
// what an element object says when struck with the wrong blade
const HINT = {
  bramble: 'Dry brambles. Your blade bounces off, but they look ready to burn. (Ember)',
  firewall: 'Hush-fire. Your blade passes straight through. Water might put it out. (Tide)',
  conduit: 'A dead winch crystal. It needs a jolt. (Storm)',
  seed: 'A sleeping seed pod. Something green might wake it. (Verdant)',
  brazier: 'A cold brazier. It wants fire. (Ember)',
  crack: 'Cracked stone. A heavy attack would break it.',
  cool: 'Molten rock. Water would cool it into stone. (Tide)',
};

// how far a spot is along the map's blend, from its own palette (0) to the next region's (1)
function blendAt(m, x, z) {
  const b = m.blend; if (!b) return 0;
  const t = b.axis === 'x' ? x / (m.C * CS) : b.axis === '-x' ? 1 - x / (m.C * CS) : b.axis === 'z' ? z / (m.R * CS) : 1 - z / (m.R * CS);
  return smooth(b.a, b.b, t);
}
const cA = new THREE.Color(), cB = new THREE.Color(), cT = new THREE.Color();
function palColor(m, w, key, out) {
  const get = (id, c) => { const p = PAL(id); return key === 'ground' ? c.setHex(p.g1).lerp(cT.setHex(p.g2), 0.5) : key === 'rock' ? c.setHex(p.rock) : key === 'grass' ? c.setHex(p.grass) : c.setHex(ROAD[id] ?? 0xb89a6a); };
  get(m.palette, cA); get(m.blend ? m.blend.to : m.palette, cB);
  return out.copy(cA).lerp(cB, w);
}

// a floating text label, always drawn on top
function makeLabel(text, color = '#ffffff', size = 1) {
  const c = document.createElement('canvas'), x = c.getContext('2d'), font = '600 34px system-ui, sans-serif';
  x.font = font; const w = Math.ceil(x.measureText(text).width) + 30; c.width = w; c.height = 52;
  x.font = font; x.fillStyle = 'rgba(18,14,28,0.78)'; x.beginPath(); x.roundRect(0, 0, w, 52, 14); x.fill();
  x.fillStyle = color; x.textBaseline = 'middle'; x.fillText(text, 15, 27);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, depthWrite: false, transparent: true }));
  s.scale.set(w / 52 * 0.95 * size, 0.95 * size, 1); s.renderOrder = 30; return s;
}

export function makeArea(m, st, ctl) {
  const g = build(m), { C, R } = g, n = C * R, group = new THREE.Group();
  const lit = (color, o = {}) => new THREE.MeshLambertMaterial({ color, flatShading: true, ...o });
  const glow = (color, op = 1, add = false) => new THREE.MeshBasicMaterial({ color, transparent: op < 1, opacity: op, depthWrite: op >= 1, blending: add ? THREE.AdditiveBlending : THREE.NormalBlending });
  const GEO = {
    box: new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0), cyl: new THREE.CylinderGeometry(0.5, 0.5, 1, 10).translate(0, 0.5, 0),
    cone: new THREE.ConeGeometry(0.5, 1, 7).translate(0, 0.5, 0), sph: new THREE.IcosahedronGeometry(0.5, 1), oct: new THREE.OctahedronGeometry(0.5, 0),
    roof: new THREE.ConeGeometry(Math.SQRT1_2, 1, 4, 1).rotateY(Math.PI / 4).translate(0, 0.5, 0), blob: new THREE.IcosahedronGeometry(0.5, 0),
  };
  const mk = (geo, mat, sx, sy, sz, x, y, z, parent = group, shadow = true) => { const o = new THREE.Mesh(geo, mat); o.scale.set(sx, sy, sz); o.position.set(x, y, z); o.castShadow = shadow; o.receiveShadow = true; parent.add(o); return o; };
  const at = (x, y, z) => { const p = new THREE.Group(); p.position.set(x, y, z); group.add(p); return p; };
  const elColor = (el) => (EL[el] ? EL[el].color : 0xffffff);

  const A = {
    kind: 'shrine', mode: 'shrine', def: { id: 'blockout' }, blockout: true, m, g, st, group, el: m.el || PAL(m.palette).el || 'none', level: m.lvl || 5,
    slope: true, rects: [], interactables: [], circles: [], strikes: [], labels: [], occ: [], zones: [], anims: [], blocks: [], plates: [], needers: [], sig: {},
    objAt: new Map(), exitAt: new Map(), cellObjs: [], checkpoint: null, safe: null, exitArmed: false, swing: 0, lastAtk: null, lastAtkT: 0, hintT: 0, pushT: 0, mood: null,
    heightAt: (x, z) => gridHeight(g, x, z),
    // the region a spot belongs to, for Kith eggs (eggs.js): a transition map turns into its biome past halfway
    biomeAt: (x, z) => (m.interior ? { verdant: 'meadow', ember: 'ember', tide: 'tide', storm: 'storm', gloam: 'gloam' }[m.el] || 'meadow' : m.blend && blendAt(m, x, z) >= 0.5 ? m.blend.to : m.palette),
    gradAt(x, z) {
      const o = cellAt(g, x, z); if (o < 0 || !g.rampAxis[o] || !g.rampOn[o]) return { x: 0, z: 0 };
      const s = (g.rampH1[o] - g.rampH0[o]) / g.rampLen[o]; return g.rampAxis[o] === 1 ? { x: s, z: 0 } : { x: 0, z: s };
    },
    // the free camera stops at walls and ground; the fixed overhead view never needs to (south walls are drawn low)
    camBlocked(p) { if (G.opts.camera !== 'free') return false; const q = cellAt(g, p.x, p.z); return q >= 0 && g.kind[q] !== K.VOID && p.y < Math.max(vis[q], gridHeight(g, p.x, p.z)) + 0.4; },
    env(pos) {
      if (m.interior) return { flat: true, fog: FOG_IN, fogNear: 22, fogFar: 95, sun: SUN_IN, amb: 0.78 };
      const w = blendAt(m, pos.x, pos.z), a = PAL(m.palette), b = m.blend ? PAL(m.blend.to) : a;
      envFog.setHex(a.fog).lerp(cT.setHex(b.fog), w); envSun.setHex(a.sun).lerp(cT.setHex(b.sun), w);
      return { flat: true, fog: envFog, fogNear: 60, fogFar: 240, sun: envSun, amb: lerp(a.amb, b.amb, w) * 1.08 };
    },
    // circles and blocked cells push you out
    resolve(pos, r) {
      for (let it = 0; it < 2; it++) {
        const i0 = Math.floor((pos.x - r) / CS), i1 = Math.floor((pos.x + r) / CS), j0 = Math.floor((pos.z - r) / CS), j1 = Math.floor((pos.z + r) / CS);
        for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
          if (i >= 0 && j >= 0 && i < C && j < R && !g.B[j * C + i]) continue;
          const x0 = i * CS, x1 = x0 + CS, z0 = j * CS, z1 = z0 + CS, cx = clamp(pos.x, x0, x1), cz = clamp(pos.z, z0, z1), dx = pos.x - cx, dz = pos.z - cz, d = Math.hypot(dx, dz);
          if (d >= r) continue;
          if (d > 1e-5) { pos.x = cx + dx / d * r; pos.z = cz + dz / d * r; }
          else { const e = [pos.x - x0, x1 - pos.x, pos.z - z0, z1 - pos.z], k = e.indexOf(Math.min(...e)); if (k === 0) pos.x = x0 - r; else if (k === 1) pos.x = x1 + r; else if (k === 2) pos.z = z0 - r; else pos.z = z1 + r; }
        }
      }
      for (const c of A.circles) { if (c.off) continue; const dx = pos.x - c.x, dz = pos.z - c.z, d = Math.hypot(dx, dz), mm = c.r + r; if (d < mm && d > 1e-4) { pos.x = c.x + dx / d * mm; pos.z = c.z + dz / d * mm; } }
    },
    respawnPoint() { return A.checkpoint || { x: C, z: R }; },
    resetRooms() { for (const z of A.zones) { z.spawned = false; z.alive = []; } G.boss = null; },
    onEnter() { A.exitArmed = false; A.safe = null; A.pushT = 0; A.mood = null; },
    update: (dt, t) => update(dt, t),
  };
  const FOG_IN = new THREE.Color(INTERIOR.fog), SUN_IN = new THREE.Color(INTERIOR.sun), envFog = new THREE.Color(), envSun = new THREE.Color();
  for (const o of g.objs) if (o.cells) for (const q of o.cells) A.objAt.set(q, o);
  const typeAt = (q) => { const o = A.objAt.get(q); return o ? o.type : null; };
  const standable = (q) => q >= 0 && !g.B[q] && g.kind[q] !== K.VOID;
  const setBlocked = (cells, b) => { for (const q of cells) g.B[q] = b ? 1 : 0; };

  // ---------------------------------------------------------------- the ground
  const vis = new Float32Array(n);
  for (let q = 0; q < n; q++) {
    const k = g.kind[q], i = q % C, j = (q / C) | 0;
    if (k === K.WALL || k === K.CLIFF) {
      let floor = 0, low = false;
      for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) { const ii = i + di, jj = j + dj; if (ii >= 0 && jj >= 0 && ii < C && jj < R) { const w = jj * C + ii; if (WALKABLE(g.kind[w]) || g.kind[w] === K.OBJ) floor = Math.max(floor, g.H[w]); } }
      for (let dj = 1; dj <= 3 && !low; dj++) { const jj = j - dj; if (jj >= 0) { const w = jj * C + i; if (WALKABLE(g.kind[w]) || (g.kind[w] === K.OBJ && !g.B[w])) low = true; } }   // a wall south of open ground would hide it from the camera
      vis[q] = floor + (k === K.WALL ? (low ? 1.1 : 3) : (low ? 1.6 : m.interior ? 3 : 7));
    } else if (k === K.OBJ && typeAt(q) === 'bridge') vis[q] = -0.8;
    else if (k === K.OBJ && typeAt(q) === 'cool') vis[q] = g.H[q] - 0.3;
    else vis[q] = g.H[q];
  }
  const corners = (q) => {
    const i = q % C, j = (q / C) | 0;
    if (g.rampAxis[q] && g.rampOn[q]) {
      const f = (x, z) => g.rampH0[q] + (g.rampH1[q] - g.rampH0[q]) * clamp(((g.rampAxis[q] === 1 ? x : z) - g.rampA[q]) / g.rampLen[q], 0, 1);
      return [f(i * CS, j * CS), f((i + 1) * CS, j * CS), f((i + 1) * CS, (j + 1) * CS), f(i * CS, (j + 1) * CS)];
    }
    const v = vis[q]; return [v, v, v, v];
  };
  const cellColor = (q, out) => {
    const k = g.kind[q], i = q % C, j = (q / C) | 0, w = blendAt(m, (i + 0.5) * CS, (j + 0.5) * CS), chk = (i + j) & 1 ? 1 : 0.93, ty = typeAt(q);
    if (k === K.WALL) palColor(m, w, 'rock', out).lerp(GREY, m.interior ? 0.15 : 0.45);
    else if (k === K.CLIFF) palColor(m, w, 'rock', out).lerp(GREY, 0.3).multiplyScalar(0.92);
    else if (k === K.WATER || ty === 'bridge') out.setHex(0x2f78b0);
    else if (k === K.SHALLOW) out.setHex(0x62b2d6);
    else if (k === K.WOOD) out.setHex(WOOD);
    else if (ty === 'cool') out.setHex((i + j) & 1 ? 0xb8341a : 0xd8582a);   // crusted lava a Tide blade can cool
    else if (k === K.LAVA) out.setHex(0xff6a1a);
    else if (ty === 'house') out.setHex(0xa48660);
    else {
      palColor(m, w, 'ground', out).lerp(GREY, m.interior ? 0 : 0.22);
      if ((g.road[q] || k === K.ROAD) && (WALKABLE(k) || k === K.OBJ) && k !== K.SHALLOW) out.lerp(palColor(m, w, 'road', cB), 0.72);
      out.multiplyScalar(1 + Math.min(0.5, Math.max(0, g.H[q]) * 0.075));   // each level up is a step brighter, so heights read from above
    }
    return out.multiplyScalar(chk);
  };
  {
    const L = { p: [], c: [] }, Gl = { p: [], c: [] }, col = new THREE.Color(), side = new THREE.Color(), CN = new Array(n);
    for (let q = 0; q < n; q++) if (g.kind[q] !== K.VOID) CN[q] = corners(q);
    const push = (T, c, ...vs) => { for (const v of vs) { T.p.push(v[0], v[1], v[2]); T.c.push(c.r, c.g, c.b); } };
    const quad = (T, c, a, b, cc, d) => push(T, c, a, b, cc, a, cc, d);
    const face = (T, c, ax, az, botA, topA, bx, bz, botB, topB) => { botA = Math.min(botA, topA); botB = Math.min(botB, topB); if (topA - botA < 0.01 && topB - botB < 0.01) return; quad(T, c, [ax, botA, az], [ax, topA, az], [bx, topB, bz], [bx, botB, bz]); };
    const nb = (i, j) => (i < 0 || j < 0 || i >= C || j >= R || g.kind[j * C + i] === K.VOID ? null : CN[j * C + i]);
    const DEEP = m.interior ? -1 : -3;
    for (let q = 0; q < n; q++) {
      if (g.kind[q] === K.VOID) continue;
      const i = q % C, j = (q / C) | 0, x0 = i * CS, x1 = x0 + CS, z0 = j * CS, z1 = z0 + CS, [nw, ne, se, sw] = CN[q];
      const T = g.kind[q] === K.LAVA || typeAt(q) === 'cool' ? Gl : L;
      cellColor(q, col); if (T === Gl) side.copy(col).multiplyScalar(0.7); else palColor(m, blendAt(m, (i + 0.5) * CS, (j + 0.5) * CS), 'rock', side).lerp(GREY, 0.35).lerp(col, 0.35).multiplyScalar(0.8);   // cliff faces are rock
      quad(T, col, [x0, nw, z0], [x0, sw, z1], [x1, se, z1], [x1, ne, z0]);
      let b = nb(i + 1, j); face(T, side, x1, z0, b ? b[0] : DEEP, ne, x1, z1, b ? b[3] : DEEP, se);
      b = nb(i - 1, j); face(T, side, x0, z1, b ? b[2] : DEEP, sw, x0, z0, b ? b[1] : DEEP, nw);
      b = nb(i, j + 1); face(T, side, x1, z1, b ? b[1] : DEEP, se, x0, z1, b ? b[0] : DEEP, sw);
      b = nb(i, j - 1); face(T, side, x0, z0, b ? b[3] : DEEP, nw, x1, z0, b ? b[2] : DEEP, ne);
    }
    const geoOf = (T) => { const gg = new THREE.BufferGeometry(); gg.setAttribute('position', new THREE.Float32BufferAttribute(T.p, 3)); gg.setAttribute('color', new THREE.Float32BufferAttribute(T.c, 3)); gg.computeVertexNormals(); return gg; };
    const land = new THREE.Mesh(geoOf(L), new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true })); land.receiveShadow = true; land.castShadow = true; group.add(land);
    if (Gl.p.length) { A.lava = new THREE.Mesh(geoOf(Gl), new THREE.MeshBasicMaterial({ vertexColors: true })); group.add(A.lava); }
  }
  // the minimap draws these
  for (let j = 0; j < R; j++) { let s = -1; for (let i = 0; i <= C; i++) { const ok = i < C && standable(j * C + i); if (ok && s < 0) s = i; if (!ok && s >= 0) { A.rects.push({ x0: s * CS, x1: i * CS, z0: j * CS, z1: (j + 1) * CS, state: 'open' }); s = -1; } } }

  // ---------------------------------------------------------------- trees (their canopies fade when you walk behind them)
  const trunkMat = lit(0x6b4a2b);
  for (let q = 0; q < n; q++) {
    if (g.kind[q] !== K.TREE) continue;
    const i = q % C, j = (q / C) | 0, x = (i + 0.5) * CS + rand(-0.25, 0.25), z = (j + 0.5) * CS + rand(-0.25, 0.25), y = g.H[q], w = blendAt(m, x, z), s = rand(0.85, 1.2);
    const cm = lit(palColor(m, w, 'grass', new THREE.Color()).multiplyScalar(0.72).getHex(), { transparent: true });
    mk(GEO.cyl, trunkMat, 0.45, 1.4 * s, 0.45, x, y, z);
    mk(GEO.blob, cm, 2.3 * s, 2.5 * s, 2.3 * s, x, y + 2.4 * s, z);
    A.circles.push({ x, z, r: 0.85 }); A.occ.push({ x0: x - 1.2, x1: x + 1.2, z0: z - 1.2, h: 4 * s, y, mats: [cm] });
  }

  // ---------------------------------------------------------------- objects
  const label = (text, x, y, z, o = {}) => { const s = makeLabel(text, o.color, o.size); s.position.set(x, y, z); group.add(s); A.labels.push({ s, x, z, near: o.near ?? 16, far: o.far ?? 23 }); return s; };
  const interact = (x, y, z, r, lab, use, cond) => A.interactables.push({ pos: new THREE.Vector3(x, y, z), r, label: lab, use, cond });
  const strike = (o, el, dist, hit, active = () => true) => A.strikes.push({ o, el, dist, hit, active, swing: -1 });
  const pointDist = (o) => (p) => Math.hypot(p.x - o.x, p.z - o.z);
  const cellsDist = (cells) => (p) => { let best = 1e9; for (const q of cells) { const i = q % C, j = (q / C) | 0, cx = clamp(p.x, i * CS, (i + 1) * CS), cz = clamp(p.z, j * CS, (j + 1) * CS); best = Math.min(best, Math.hypot(p.x - cx, p.z - cz)); } return best; };
  const cellCenter = (q) => ({ x: (q % C + 0.5) * CS, z: (((q / C) | 0) + 0.5) * CS, y: g.H[q] });
  const say = (who, lines, cb) => G.ui.say(lines.map((l) => [who, l]), cb);
  const zoneLvl = (o) => o.lvl || m.lvl || 5;

  const B = {
    exit(o) {
      const mat = glow(CYAN, 0.38, true);
      for (const q of o.cells) { const c = cellCenter(q); mk(GEO.box, mat, CS * 0.98, 0.06, CS * 0.98, c.x, c.y + 0.02, c.z, group, false); A.exitAt.set(q, o); }
      label((o.to ? 'To ' : '') + o.label, o.x, o.h + 2.6, o.z, { color: '#9ff6ff', near: 22, far: 30 });
    },
    post(o) {
      const mat = lit(o.stone ? 0xa8ad9e : 0x8a8f9a);
      if (o.cells) for (const q of o.cells) { const c = cellCenter(q); mk(GEO.box, mat, 1.3, 4.2, 1.3, c.x, c.y, c.z); }
      else { const p = mk(GEO.box, mat, 1.2, 3.4, 0.9, o.x, o.h, o.z); p.rotation.y = rand(6.28); A.circles.push({ x: o.x, z: o.z, r: 0.75 }); }
    },
    house(o) {
      const x0 = o.i0 * CS - CS, x1 = (o.i1 + 1) * CS + CS, z0 = o.j0 * CS - CS, z1 = (o.j1 + 1) * CS + CS, top = o.h + 3;
      const mat = lit(o.roof || 0x8a5a3a, { transparent: true }), roof = mk(GEO.roof, mat, x1 - x0 + 0.6, 2.6, z1 - z0 + 0.6, (x0 + x1) / 2, top, (z0 + z1) / 2);
      A.anims.push(() => {
        const p = G.player.pos, inside = p.x > x0 + CS && p.x < x1 - CS && p.z > z0 + CS && p.z < z1 - CS, behind = p.z < z0 && p.z > z0 - 6 && p.x > x0 - 1 && p.x < x1 + 1;
        mat.opacity += ((inside ? 0 : behind ? 0.25 : 1) - mat.opacity) * 0.15; roof.visible = mat.opacity > 0.03;
      });
      label(o.name, (x0 + x1) / 2, top + 3.4, (z0 + z1) / 2, { color: '#ffe6a8' });
    },
    hut(o) {
      const x0 = o.i0 * CS + 0.15, x1 = (o.i1 + 1) * CS - 0.15, z0 = o.j0 * CS + 0.15, z1 = (o.j1 + 1) * CS - 0.15, h = o.tall || 2.8;
      const wall = lit(0xe0d0a8, { transparent: true }), roofM = lit(o.roof || ROOFS[(o.i0 + o.j0) % ROOFS.length], { transparent: true });
      mk(GEO.box, wall, x1 - x0, h, z1 - z0, (x0 + x1) / 2, o.h, (z0 + z1) / 2); mk(GEO.roof, roofM, x1 - x0 + 1, 2.4, z1 - z0 + 1, (x0 + x1) / 2, o.h + h, (z0 + z1) / 2);
      A.occ.push({ x0, x1, z0, h: h + 2.4, y: o.h, mats: [wall, roofM] });
      if (o.label) label(o.label, (x0 + x1) / 2, o.h + h + 3.6, (z0 + z1) / 2, { color: '#ffe6a8' });
    },
    kilnwall(o) {
      const x0 = o.i0 * CS, x1 = (o.i1 + 1) * CS, z0 = o.j0 * CS, z1 = (o.j1 + 1) * CS, mat = lit(0x7a6458, { transparent: true });
      const d = mk(GEO.sph, mat, x1 - x0, 7, z1 - z0, (x0 + x1) / 2, o.h + 0.5, (z0 + z1) / 2); d.scale.y = 7;
      mk(GEO.cyl, lit(0x4a3a34), 1.6, 3, 1.6, (x0 + x1) / 2 + 1.5, o.h + 3.2, (z0 + z1) / 2 - 1);
      A.occ.push({ x0, x1, z0, h: 5, y: o.h, mats: [mat] });
      if (o.label) label(o.label, (x0 + x1) / 2, o.h + 6.5, (z0 + z1) / 2, { color: '#ffe6a8' });
    },
    forge(o) { const c = at(o.x, o.h, o.z); mk(GEO.box, lit(0x4a4458), 3.4, 1.2, 3.2, 0, 0, 0, c); mk(GEO.box, glow(0xff7a3c), 2.2, 0.2, 2, 0, 1.2, 0, c, false); mk(GEO.cyl, lit(0x3a3340), 0.9, 4, 0.9, -1, 1.2, 0, c); label('Forge', o.x, o.h + 5.4, o.z); },
    stall(o) {
      const c = at(o.x, o.h, o.z), w = (o.i1 - o.i0 + 1) * CS - 0.6, d = (o.j1 - o.j0 + 1) * CS - 0.6;
      for (const [sx, sz] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) mk(GEO.cyl, lit(0x6b4a2b), 0.2, 2.6, 0.2, sx * w / 2, 0, sz * d / 2, c);
      mk(GEO.box, lit(0xd0562e), w + 0.6, 0.2, d + 0.6, 0, 2.6, 0, c); mk(GEO.box, lit(0x8a6a3a), w, 1, d * 0.5, 0, 0, 0, c);
      label("Pip's stall", o.x, o.h + 4, o.z);
    },
    fence(o) {
      const mat = lit(0x8a6a3a);
      for (const q of o.cells) {
        const c = cellCenter(q), horiz = A.objAt.get(q - 1) === o || A.objAt.get(q + 1) === o;
        mk(GEO.box, mat, 0.22, 1.1, 0.22, c.x, c.y, c.z); mk(GEO.box, mat, horiz ? CS : 0.12, 0.14, horiz ? 0.12 : CS, c.x, c.y + 0.75, c.z, group, false);
      }
    },
    bigtree(o) {
      const tree = at(o.x, o.h, o.z); mk(GEO.cyl, lit(0x6b4a2b), 3.2, 9, 3.2, 0, 0, 0, tree);
      const mats = [];
      for (const [x, y, z, s, cl] of [[0, 9, 0, 11, 0x3f9a3c], [3.5, 11.5, 1, 7, 0x58b84a], [-3, 11, -2, 7.5, 0x4aa641], [0.5, 13, -1, 6, 0x7fd060]]) { const cm = lit(cl, { transparent: true }); mats.push(cm); mk(GEO.sph, cm, s, s * 0.8, s, x, y, z, tree); }
      const lm = glow(0xffd98a); for (let i = 0; i < 9; i++) { const a = i / 9 * 6.28, r = 3.5 + (i % 3); mk(GEO.sph, lm, 0.45, 0.6, 0.45, Math.cos(a) * r, 6.2 + (i % 2) * 1.2, Math.sin(a) * r, tree, false); }
      A.circles.push({ x: o.x, z: o.z, r: 1.9 }); A.occ.push({ x0: o.x - 9, x1: o.x + 9, z0: o.z - 2, h: 22, y: o.h, mats });
      label('The Lantern Tree', o.x, o.h + 16.5, o.z, { color: '#ffe6a8', near: 30, far: 40 });
    },
    well(o) {
      const c = at(o.x, o.h, o.z); mk(GEO.cyl, lit(0x8b9088), 2.6, 1, 2.6, 0, 0, 0, c); mk(GEO.cyl, glow(0x08060f), 1.9, 0.05, 1.9, 0, 1, 0, c, false);
      for (const sx of [-1, 1]) mk(GEO.cyl, lit(0x6b4a2b), 0.2, 2.6, 0.2, sx * 1.1, 0.9, 0, c); mk(GEO.cone, lit(0x5a3f78), 3.2, 1.2, 3.2, 0, 3.4, 0, c);
      A.circles.push({ x: o.x, z: o.z, r: 1.4 });
      interact(o.x, o.h, o.z, 3.4, 'Look down the well', () => say('The old well', ['In the crafted map the Abyss keeps its home here. The well is the one door in the hub that leads down instead of out.']));
    },
    npc(o) {
      const look = typeof o.look === 'string' ? NPCS.find((x) => x.id === o.look).look : o.look, md = makeNpcModel(look, typeof o.look === 'string' ? o.look : 'blockout');
      md.root.position.set(o.x, o.h, o.z); group.add(md.root); A.circles.push({ x: o.x, z: o.z, r: 0.6 });
      const tt = { t: rand(10) }; A.anims.push((dt) => { tt.t += dt; if (Math.hypot(G.player.pos.x - o.x, G.player.pos.z - o.z) < 40) animate(md, { t: tt.t, run: 0 }, dt); });
      label(o.name, o.x, o.h + 3, o.z, { color: '#ffe6a8', near: 12, far: 18 });
      const menu = { market: () => G.ui.merchantMenu(), keeper: () => G.ui.keeperMenu() }[o.menu], who = o.name.split(',')[0];
      interact(o.x, o.h, o.z, 2.9, 'Talk to ' + who, () => { if (menu && st['talk_' + who]) menu(); else { st['talk_' + who] = 1; say(who, o.lines, menu); } });
    },
    note(o) {
      const c = at(o.x, o.h, o.z); mk(GEO.box, lit(0x6b4a2b), 0.22, 1.5, 0.22, 0, 0, 0, c); mk(GEO.box, lit(YELLOW), 1.3, 0.9, 0.16, 0, 1.3, 0, c);
      A.circles.push({ x: o.x, z: o.z, r: 0.35 });
      label('?', o.x, o.h + 2.8, o.z, { color: '#ffd24a', near: 34, far: 44, size: 1.1 }); label(o.title, o.x, o.h + 3.9, o.z, { color: '#ffd24a', near: 11, far: 16 });
      interact(o.x, o.h, o.z, 2.6, 'Read: ' + o.title, () => say('Design note: ' + o.title, o.lines));
    },
    way(o) {
      const c = at(o.x, o.h, o.z); mk(GEO.cyl, lit(0x7b8090), 3, 0.4, 3, 0, -0.05, 0, c); mk(GEO.box, lit(0x8b90a0), 0.9, 3.4, 0.9, 0, 0.3, 0, c);
      const cm = glow(0x556070), cr = mk(GEO.oct, cm, 0.8, 1.2, 0.8, 0, 4.4, 0, c, false); A.circles.push({ x: o.x, z: o.z, r: 0.9 });
      A.anims.push((dt, t) => { cr.position.y = 4.4 + Math.sin(t * 2) * 0.2; cr.rotation.y = t; cm.color.setHex(st['rest_' + o.id] ? 0x6ff0ff : 0x556070); });
      label('Waystone' + (o.name ? ': ' + o.name : ''), o.x, o.h + 6, o.z, { near: 14, far: 20 });
      interact(o.x, o.h, o.z, 3.3, 'Rest at Waystone', () => {
        const p = G.player; st['rest_' + o.id] = 1; A.checkpoint = { x: o.x + 2.6, z: o.z + 2.6 }; p.fullRestore(); G.artCd = {};
        restockMarket(); refillForage(); audio.sfx('heal'); fx.column(p.pos, 0x6ff0c8, 5, 40); G.ui.toast('Rested. You will wake here if you fall.', 'gold');
        hatchReady();   // ready eggs hatch while you rest
      });
    },
    camp(o) {
      const c = at(o.x, o.h, o.z); mk(GEO.cone, lit(0x231f2e), 1.4, 3.6, 1.4, 0, 0, 0, c); mk(GEO.oct, glow(elColor(A.el)), 0.6, 0.9, 0.6, 0, 3.7, 0, c, false);
      A.circles.push({ x: o.x, z: o.z, r: 0.7 }); A.zones.push({ kind: 'camp', o, spawned: false, alive: [] });
    },
    wild(o) {
      const mat = lit(0xcfd6d8); for (let k = 0; k < 6; k++) { const a = k / 6 * 6.28; mk(GEO.blob, mat, 0.9, 1.1 + (k % 3) * 0.4, 0.9, o.x + Math.cos(a) * 4, o.h, o.z + Math.sin(a) * 4); }
      label('Wild Kith', o.x, o.h + 2.4, o.z, { color: '#8af0a0', near: 12, far: 18 }); A.zones.push({ kind: 'wild', o, spawned: false, alive: [] });
    },
    dummy(o) { A.zones.push({ kind: 'dummy', o, spawned: false, alive: [] }); },
    chest(o) {
      const c = at(o.x, o.h, o.z); mk(GEO.box, lit(0x7a4a2a), 1.3, 0.7, 0.9, 0, 0, 0, c); mk(GEO.box, lit(YELLOW), 1.36, 0.12, 0.96, 0, 0.3, 0, c, false);
      const lid = new THREE.Group(); lid.position.set(0, 0.7, -0.45); c.add(lid); mk(GEO.box, lit(0x8a5a34), 1.3, 0.3, 0.9, 0, 0, 0.45, lid);
      A.circles.push({ x: o.x, z: o.z, r: 0.8 }); A.anims.push(() => { lid.rotation.x += ((st[o.id] ? -1.9 : 0) - lid.rotation.x) * 0.2; });
      label(o.label || 'Chest', o.x, o.h + 2, o.z, { near: 10, far: 15 });
      interact(o.x, o.h, o.z, 2.6, 'Open chest', () => { st[o.id] = 1; audio.sfx('chest'); fx.column({ x: o.x, y: o.h, z: o.z }, 0xffd98a, 3, 30); const r = o.reward || 'something'; rewardScene(r[0].toUpperCase() + r.slice(1), 'A stand-in: the blockout gives nothing real.'); }, () => !st[o.id]);
    },
    shard(o) {
      const c = at(o.x, o.h, o.z), gem = mk(GEO.oct, glow(0xd8f6ff), 0.7, 1.1, 0.7, 0, 0.9, 0, c, false);
      c.add(new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 30, 5).translate(0, 15, 0), glow(0x9adfff, 0.3, true)));
      label(o.label || 'Echo Shard', o.x, o.h + 2.6, o.z, { color: '#bfefff', near: 18, far: 26 });
      A.anims.push((dt, t) => {
        c.visible = !st[o.id]; if (st[o.id]) return; gem.rotation.y = t * 2; gem.position.y = 0.9 + Math.sin(t * 2.4) * 0.2;
        const p = G.player.pos; if (Math.hypot(p.x - o.x, p.z - o.z) < 1.8 && Math.abs(p.y - o.h) < 2.5) { st[o.id] = 1; audio.sfx('chest'); fx.column({ x: o.x, y: o.h, z: o.z }, 0x9adfff, 8, 60); G.ui.toast('Echo Shard found. (A stand-in: the blockout gives nothing real.)', 'gold', 3.5); }
      });
    },
    // ---- things that react to your blade
    bramble(o) {
      const parts = new THREE.Group(); group.add(parts); const mats = [lit(0x4a3a22), lit(0x3f5a2a)];
      for (const q of o.cells) { const c = cellCenter(q); for (let k = 0; k < 4; k++) { const s = rand(1.2, 2.2), b = mk(GEO.cone, mats[k % 2], s * 0.8, s * 1.4, s * 0.8, c.x + rand(-0.6, 0.6), c.y, c.z + rand(-0.6, 0.6), parts); b.rotation.z = rand(-0.5, 0.5); b.rotation.x = rand(-0.5, 0.5); } }
      const done = () => !!st[o.id];
      label('Brambles: burn with Ember', o.x, o.h + 3.4, o.z, { color: '#ffb08a' });
      A.anims.push((dt) => { parts.scale.y += ((done() ? 0.001 : 1) - parts.scale.y) * Math.min(1, dt * 3); parts.visible = parts.scale.y > 0.01; });
      if (done()) setBlocked(o.cells, false);
      strike(o, 'ember', cellsDist(o.cells), () => { st[o.id] = 1; setBlocked(o.cells, false); audio.sfx('fire'); for (const q of o.cells) { const c = cellCenter(q); fx.burst({ x: c.x, y: c.y + 1, z: c.z }, 0xff7a3c, 18, { speed: 5, up: 3 }); } G.ui.toast('The brambles burn away.'); }, () => !done());
    },
    firewall(o) {
      const mat = glow(0xff6a2a, 0.55, true), parts = new THREE.Group(); group.add(parts);
      for (const q of o.cells) { const c = cellCenter(q); mk(GEO.box, mat, CS, 4, CS * 0.7, c.x, c.y, c.z, parts, false); }
      const done = () => !!st[o.id];
      label('Hush-fire: put out with Tide', o.x, o.h + 5.2, o.z, { color: '#ffb08a' });
      A.anims.push((dt, t) => { parts.visible = !done(); if (done()) return; mat.opacity = 0.45 + 0.15 * Math.sin(t * 9); if (Math.random() < dt * 30) { const q = o.cells[Math.floor(Math.random() * o.cells.length)], c = cellCenter(q); fx.spawn(c.x + rand(-1, 1), c.y + rand(0, 2), c.z + rand(-0.6, 0.6), 0, rand(2, 4), 0, rand() < 0.5 ? 0xff7a2a : 0xb06cff, 0.5, 0.7, 0); } });
      if (done()) setBlocked(o.cells, false);
      strike(o, 'tide', cellsDist(o.cells), () => { st[o.id] = 1; setBlocked(o.cells, false); audio.sfx('water'); for (const q of o.cells) { const c = cellCenter(q); fx.burst({ x: c.x, y: c.y + 1.5, z: c.z }, 0xf2f6f8, 16, { speed: 3, up: 4, life: 0.9 }); } G.ui.toast('The Hush-fire hisses out.'); }, () => !done());
    },
    crack(o) {
      const mat = lit(0x8a7f78), dark = lit(0x2a2224), parts = new THREE.Group(); group.add(parts);
      for (const q of o.cells) { const c = cellCenter(q); mk(GEO.box, mat, CS, 3.2, CS, c.x, c.y, c.z, parts); const s = mk(GEO.box, dark, 0.12, 2.4, CS + 0.02, c.x + rand(-0.5, 0.5), c.y + 0.4, c.z, parts, false); s.rotation.z = rand(-0.5, 0.5); }
      const done = () => !!st[o.id];
      label('Cracked stone: heavy attack', o.x, o.h + 4.2, o.z);
      A.anims.push(() => { parts.visible = !done(); });
      if (done()) setBlocked(o.cells, false);
      strike(o, 'heavy', cellsDist(o.cells), () => { st[o.id] = 1; setBlocked(o.cells, false); audio.sfx('boom'); fx.shake(0.5); for (const q of o.cells) { const c = cellCenter(q); fx.burst({ x: c.x, y: c.y + 1.5, z: c.z }, 0x8a7f78, 20, { speed: 7, up: 3 }); } G.ui.toast('The cracked stone gives way.'); }, () => !done());
    },
    cool(o) {
      st.cool ||= {}; const stones = new THREE.Group(); group.add(stones); const mat = lit(0x4a3a36), shown = new Set();
      const refresh = () => { for (const q of o.cells) if (st.cool[q] && !shown.has(q)) { shown.add(q); g.B[q] = 0; const c = cellCenter(q); mk(GEO.box, mat, CS * 0.98, 0.8, CS * 0.98, c.x, c.y - 0.8, c.z, stones); } };
      refresh();
      label('Lava: cool with Tide', o.x, o.h + 2.4, o.z, { color: '#ffb08a' });
      strike(o, 'tide', cellsDist(o.cells.filter((q) => !st.cool[q])), () => {
        const p = G.player.pos; let k = 0;
        for (const q of o.cells) { const c = cellCenter(q); if (!st.cool[q] && Math.hypot(c.x - p.x, c.z - p.z) < 4.6) { st.cool[q] = 1; k++; fx.burst({ x: c.x, y: c.y + 0.5, z: c.z }, 0xf2f6f8, 12, { speed: 3, up: 4, life: 0.8 }); } }
        if (k) { audio.sfx('water'); refresh(); }
      }, () => o.cells.some((q) => !st.cool[q]));
      A.strikes[A.strikes.length - 1].dist = (p) => cellsDist(o.cells.filter((q) => !st.cool[q]))(p);
    },
    conduit(o) {
      const c = at(o.x, o.h, o.z); mk(GEO.cyl, lit(0x6f7484), 1.2, 1, 1.2, 0, 0, 0, c); const cm = glow(0x6a6440), cr = mk(GEO.oct, cm, 1, 1.6, 1, 0, 1.9, 0, c, false);
      A.circles.push({ x: o.x, z: o.z, r: 0.7 }); label('Winch crystal: jolt with Storm', o.x, o.h + 3.6, o.z, { color: '#fff08a' });
      A.anims.push((dt, t) => { const on = !!st[o.id]; cm.color.setHex(on ? EL.storm.color : 0x6a6440); cr.rotation.y = on ? t * 3 : 0; if (on && Math.random() < dt * 8) fx.spawn(o.x + rand(-0.6, 0.6), o.h + 2 + rand(0, 1), o.z + rand(-0.6, 0.6), rand(-2, 2), rand(1, 3), rand(-2, 2), EL.storm.color, 0.3, 0.3, 0); });
      strike(o, 'storm', pointDist(o), () => { st[o.id] = 1; audio.sfx('zap'); fx.burst({ x: o.x, y: o.h + 2, z: o.z }, EL.storm.color, 26, { speed: 8 }); G.ui.toast('The crystal crackles awake.'); }, () => !st[o.id]);
    },
    seed(o) {
      const c = at(o.x, o.h, o.z); mk(GEO.cyl, lit(0x4a7a3a), 0.25, 1, 0.25, 0, 0, 0, c); const bm = lit(0x5a7a4a), bulb = mk(GEO.sph, bm, 1.3, 1.5, 1.3, 0, 1.5, 0, c);
      A.circles.push({ x: o.x, z: o.z, r: 0.7 }); label('Seed pod: wake with Verdant', o.x, o.h + 3.2, o.z, { color: '#a8f08a' });
      A.anims.push((dt, t) => { const on = !!st[o.id]; bm.color.setHex(on ? EL.verdant.color : 0x5a7a4a); bulb.scale.setScalar(1.3 + (on ? 0.15 * Math.sin(t * 3) : 0)); });
      strike(o, 'verdant', pointDist(o), () => { st[o.id] = 1; audio.sfx('art'); fx.burst({ x: o.x, y: o.h + 1.5, z: o.z }, EL.verdant.color, 24, { speed: 5, up: 3 }); G.ui.toast('The seed pod bursts. A vine climbs the cliff.'); }, () => !st[o.id]);
    },
    brazier(o) {
      const c = at(o.x, o.h, o.z); mk(GEO.cyl, lit(0x6f6a78), 0.6, 1.2, 0.6, 0, 0, 0, c); mk(GEO.cyl, lit(0x4a4458), 1.6, 0.5, 1.6, 0, 1.2, 0, c);
      const fl = mk(GEO.cone, glow(0xff8a3a, 0.9, true), 1, 1.6, 1, 0, 1.6, 0, c, false);
      A.circles.push({ x: o.x, z: o.z, r: 0.8 }); label('Brazier: light with Ember', o.x, o.h + 3.4, o.z, { color: '#ffb08a', near: 12, far: 18 });
      A.anims.push((dt, t) => { const on = !!st[o.id]; fl.visible = on; if (on) { fl.scale.y = 1.6 + Math.sin(t * 11 + o.x) * 0.3; if (Math.random() < dt * 14) fx.spawn(o.x + rand(-0.4, 0.4), o.h + 2.2, o.z + rand(-0.4, 0.4), 0, rand(1.5, 3), 0, 0xffb03a, 0.35, 0.6, 0); } });
      strike(o, 'ember', pointDist(o), () => { st[o.id] = 1; audio.sfx('fire'); fx.burst({ x: o.x, y: o.h + 1.8, z: o.z }, 0xff7a3c, 18, { speed: 4, up: 3 }); }, () => !st[o.id]);
    },
    lantern(o) {
      const c = at(o.x, o.h, o.z); mk(GEO.box, lit(0x3a3340), 0.3, 2.6, 0.3, 0, 0, 0, c); const gm = glow(0x4a4234), lamp = mk(GEO.box, gm, 0.8, 1, 0.8, 0, 2.6, 0, c, false);
      A.circles.push({ x: o.x, z: o.z, r: 0.5 }); o.litUntil = 0;
      label('Lantern: strike to light', o.x, o.h + 4.6, o.z, { color: '#ffe6a8', near: 12, far: 18 });
      const timer = label('', o.x, o.h + 3.8, o.z, { color: '#ffd24a', near: 0, far: 0 }); timer.visible = false; let shownSec = -1;
      A.anims.push((dt, t) => {
        const lit = st[o.id] || G.time < o.litUntil; gm.color.setHex(lit ? 0xffd98a : 0x4a4234); lamp.scale.setScalar(lit ? 0.9 + 0.08 * Math.sin(t * 6) : 0.8);
        const left = Math.ceil(o.litUntil - G.time); if (!st[o.id] && left > 0) { if (left !== shownSec) { shownSec = left; const s = makeLabel(left + 's', '#ffd24a', 0.8); timer.material.map.dispose(); timer.material.map = s.material.map; timer.scale.copy(s.scale); } timer.visible = true; } else timer.visible = false;
      });
      strike(o, 'any', pointDist(o), () => { o.litUntil = G.time + (o.timer || 9999); audio.sfx('pickup'); fx.burst({ x: o.x, y: o.h + 2.8, z: o.z }, 0xffd98a, 16, { speed: 4 }); });
      A.sigFns.push(() => { A.sig[o.id] = !!st[o.id] || G.time < o.litUntil; });
    },
    pedestal(o) {
      const c = at(o.x, o.h, o.z), col = elColor(o.el); mk(GEO.cyl, lit(0x6f7484), 1.1, 1.6, 1.1, 0, 0, 0, c); const om = glow(new THREE.Color(col).multiplyScalar(0.28).getHex()), orb = mk(GEO.sph, om, 1, 1, 1, 0, 2.2, 0, c, false);
      A.circles.push({ x: o.x, z: o.z, r: 0.7 }); label(ELNAME(o.el) + ' pedestal', o.x, o.h + 3.6, o.z, { color: EL[o.el].css });
      A.anims.push((dt, t) => { const on = !!st[o.id]; om.color.setHex(on ? col : new THREE.Color(col).multiplyScalar(0.28).getHex()); orb.position.y = 2.2 + (on ? Math.sin(t * 2 + o.x) * 0.15 : 0); });
      strike(o, o.el, pointDist(o), () => { st[o.id] = 1; audio.sfx('bindGood'); fx.column({ x: o.x, y: o.h, z: o.z }, col, 5, 30); }, () => !st[o.id]);
      A.sigFns.push(() => { A.sig[o.id] = !!st[o.id]; });
    },
    lever(o) {
      const c = at(o.x, o.h, o.z); mk(GEO.box, lit(0x5a5466), 0.9, 0.6, 0.6, 0, 0, 0, c); const arm = new THREE.Group(); arm.position.set(0, 0.5, 0); c.add(arm); mk(GEO.box, lit(YELLOW), 0.18, 1.5, 0.18, 0, 0, 0, arm);
      A.circles.push({ x: o.x, z: o.z, r: 0.5 }); label('Lever', o.x, o.h + 2.6, o.z, { near: 10, far: 15 });
      A.anims.push(() => { arm.rotation.z += ((st[o.id] ? -0.8 : 0.8) - arm.rotation.z) * 0.2; });
      interact(o.x, o.h, o.z, 2.4, 'Pull the lever', () => { st[o.id] = 1; audio.sfx('gate'); G.ui.toast('Somewhere, a gate opens.'); }, () => !st[o.id]);
      A.sigFns.push(() => { A.sig[o.id] = !!st[o.id]; });
    },
    plate(o) {
      const ci = cellAt(g, o.x, o.z), c = at(o.x, o.h, o.z), pm = lit(0x9a8a4a), d = mk(GEO.cyl, pm, CS * 0.8, 0.18, CS * 0.8, 0, 0, 0, c, false);
      label('Pressure plate', o.x, o.h + 1.6, o.z, { near: 10, far: 15 });
      A.sigFns.push(() => {
        const p = G.player; let on = !!(cellAt(g, p.pos.x, p.pos.z) === ci && p.pos.y - o.h < 0.4);
        for (const b of A.blocks) if (b.q === ci && !b.moving && !b.sunk) on = true;
        A.sig[o.id] = on; d.position.y = on ? -0.1 : 0; pm.color.setHex(on ? YELLOW : 0x9a8a4a);
      });
    },
    block(o) {
      const sunk = st.sunk && st.sunk[o.id], q0 = cellAt(g, o.x, o.z), mat = lit(0xb08850), b = { o, q: q0, moving: false, sunk: false, mesh: null, y: g.H[q0] };
      b.mesh = mk(GEO.box, mat, CS * 0.9, 1.8, CS * 0.9, o.x, g.H[q0], o.z); mk(GEO.box, lit(0x7a5a34), 1.02, 0.12, 1.02, 0, 0.5, 0, b.mesh, false);
      if (sunk) { b.mesh.visible = false; b.sunk = true; } else g.B[q0] = 1;
      A.blocks.push(b);
    },
    // ---- things that open when their need list is met
    gate(o) {
      const bars = new THREE.Group(); group.add(bars); const bm = lit(0x7a7f8f), tm = lit(YELLOW);
      const horiz = o.i1 - o.i0 >= o.j1 - o.j0;
      for (const q of o.cells) { const c = cellCenter(q); for (let k = -1; k <= 1; k++) mk(GEO.box, bm, 0.24, 3.2, 0.24, c.x + (horiz ? k * 0.62 : 0), c.y, c.z + (horiz ? 0 : k * 0.62), bars); mk(GEO.box, tm, horiz ? CS : 0.3, 0.3, horiz ? 0.3 : CS, c.x, c.y + 3.2, c.z, bars); }
      label(o.label || 'Gate', o.x, o.h + 4.3, o.z, { near: 14, far: 20 });
      A.needers.push({ o, set: (open) => { setBlocked(o.cells, !open); }, anim: (open, dt) => { bars.position.y += ((open ? -3.6 : 0) - bars.position.y) * Math.min(1, dt * 5); bars.visible = bars.position.y > -3.5; } });
    },
    fog(o) {
      const mat = new THREE.MeshLambertMaterial({ color: 0x4a2f7a, transparent: true, opacity: 0.62, depthWrite: false }), parts = new THREE.Group(); group.add(parts);
      for (const q of o.cells) { const c = cellCenter(q); mk(GEO.box, mat, CS, 5, CS, c.x, c.y, c.z, parts, false); }
      label(o.label || 'Hush fog', o.x, o.h + 6, o.z, { color: '#d0b0ff', near: 18, far: 26 });
      A.needers.push({ o, latch: true, set: (open) => { setBlocked(o.cells, !open); }, anim: (open, dt) => { mat.opacity += ((open ? 0 : 0.62) - mat.opacity) * Math.min(1, dt * 2); parts.visible = mat.opacity > 0.02; if (!open && Math.random() < dt * 20) { const q = o.cells[Math.floor(Math.random() * o.cells.length)], c = cellCenter(q); fx.spawn(c.x + rand(-1, 1), c.y + rand(0, 4), c.z + rand(-1, 1), 0, rand(0.3, 1), 0, HUSH, 0.6, 1.2, 0); } } });
    },
    bridge(o) {
      const planks = new THREE.Group(); group.add(planks); const mat = lit(WOOD);
      for (const q of o.cells) { const c = cellCenter(q); mk(GEO.box, mat, CS * 0.98, 0.3, CS * 0.98, c.x, c.y - 0.3, c.z, planks); }
      label('Drawbridge', o.x, o.h + 2.2, o.z, { near: 12, far: 18 });
      A.needers.push({ o, latch: true, set: (open) => { setBlocked(o.cells, !open); }, anim: (open, dt) => { planks.position.y += ((open ? 0 : -1.6) - planks.position.y) * Math.min(1, dt * 3); } });
    },
    vine(o) {
      // the vine is a green ramp laid over its cells, grown from the bottom of the cliff
      const p = [], hLow = Math.min(...o.cells.map((q) => g.rampH0[q] === undefined ? 0 : Math.min(g.rampH0[q], g.rampH1[q])));
      for (const q of o.cells) {
        const i = q % C, j = (q / C) | 0, x0 = i * CS, x1 = x0 + CS, z0 = j * CS, z1 = z0 + CS;
        const f = (x, z) => g.rampH0[q] + (g.rampH1[q] - g.rampH0[q]) * clamp(((g.rampAxis[q] === 1 ? x : z) - g.rampA[q]) / g.rampLen[q], 0, 1) - hLow;
        const a = [x0, f(x0, z0), z0], b = [x0, f(x0, z1), z1], cc = [x1, f(x1, z1), z1], d = [x1, f(x1, z0), z0];
        p.push(...a, ...b, ...cc, ...a, ...cc, ...d);
      }
      const gg = new THREE.BufferGeometry(); gg.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); gg.computeVertexNormals();
      const vm = new THREE.Mesh(gg, lit(0x4aa641, { side: THREE.DoubleSide })); vm.position.y = hLow + 0.05; vm.receiveShadow = true; group.add(vm);
      label('Vine (grows for Verdant)', o.x, o.h + 6.5, o.z, { color: '#a8f08a', near: 14, far: 20 });
      A.needers.push({ o, latch: true, set: (open) => { setBlocked(o.cells, !open); for (const q of o.cells) g.rampOn[q] = open ? 1 : 0; }, anim: (open, dt) => { vm.scale.y += ((open ? 1 : 0.001) - vm.scale.y) * Math.min(1, dt * 2.5); vm.visible = vm.scale.y > 0.01; } });
    },
    veil(o) {
      const mat = new THREE.MeshBasicMaterial({ color: 0x1a0f30, transparent: true, opacity: 0.82, side: THREE.DoubleSide, depthWrite: false }), parts = new THREE.Group(); group.add(parts);
      const horiz = o.i1 - o.i0 >= o.j1 - o.j0, len = horiz ? (o.i1 - o.i0 + 1) * CS : (o.j1 - o.j0 + 1) * CS;
      const pl = new THREE.Mesh(new THREE.PlaneGeometry(len, 12), mat); pl.position.set(o.x, o.h + 6, o.z); pl.rotation.y = horiz ? 0 : Math.PI / 2; parts.add(pl);
      const shrine = SHRINES[o.shrine], open = () => !!st[o.id];
      if (G.save && G.save.shrines[o.shrine]) st[o.id] = 1;
      label('Hush veil: lifts when the ' + shrine.name.replace(/^The /, '') + ' wakes', o.x, o.h + 4, o.z, { color: '#d0b0ff', near: 18, far: 26 });
      setBlocked(o.cells, !open());
      A.anims.push((dt, t) => { mat.opacity += ((open() ? 0 : 0.78 + 0.08 * Math.sin(t * 1.7)) - mat.opacity) * Math.min(1, dt * 2); parts.visible = mat.opacity > 0.02; if (!open() && Math.random() < dt * 18) fx.spawn(o.x + (horiz ? rand(-len / 2, len / 2) : 0), o.h + rand(0, 10), o.z + (horiz ? 0 : rand(-len / 2, len / 2)), 0, rand(1, 3), 0, HUSH, 0.7, 1, 0); });
      interact(o.x, o.h, o.z, 4.5, 'Part the Hush veil (blockout)', () => G.ui.confirm(`In the game this veil stays shut until the ${shrine.name.replace(/^The /, '')} wakes. Part it for the blockout?`, () => { st[o.id] = 1; setBlocked(o.cells, false); audio.sfx('dark'); }, 'Part the veil'), () => !open());
    },
    updraft(o) {
      const ring = new THREE.Mesh(new THREE.RingGeometry(0.6, 0.95, 24).rotateX(-Math.PI / 2), glow(0xdfe8ff, 0.7, true));
      for (const q of o.cells) { const c = cellCenter(q), r = ring.clone(); r.position.set(c.x, c.y + 0.05, c.z); group.add(r); A.objAt.set(q, o); }
      label('Updraft', o.x, o.h + 2.2, o.z, { color: '#dfe8ff', near: 12, far: 18 });
      A.anims.push((dt) => { if (Math.random() < dt * 30) { const c = cellCenter(o.cells[Math.floor(Math.random() * o.cells.length)]); fx.spawn(c.x + rand(-0.8, 0.8), c.y + rand(0, 1), c.z + rand(-0.8, 0.8), 0, rand(6, 10), 0, 0xdfe8ff, 0.3, 0.6, 0); } });
    },
    door(o) {
      const c = at(o.x, o.h, o.z); mk(GEO.box, lit(0xd0b080), 0.4, 3.4, 0.4, -1.2, 0, -0.6, c); mk(GEO.box, lit(0xd0b080), 0.4, 3.4, 0.4, 1.2, 0, -0.6, c); mk(GEO.box, lit(0xd0b080), 2.8, 0.4, 0.5, 0, 3.4, -0.6, c);
      mk(GEO.box, glow(0x120e1a), 2.0, 3.3, 0.1, 0, 0, -0.75, c, false);
      label(o.label, o.x, o.h + 4.6, o.z, { color: '#9ff6ff' });
      interact(o.x, o.h, o.z, 2.8, o.label, () => ctl.go(o.to, o.spawn));
    },
    shrine(o) {
      const c = at(o.x, o.h, o.z), col = EL[{ 'Shrine of Roots': 'verdant', 'Shrine of Cinders': 'ember' }[o.name] || 'gloam'].color;
      const pm = new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.6, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false });
      const portal = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 4.4), pm); portal.position.set(0, 2.3, -0.4); c.add(portal);
      A.anims.push((dt, t) => { pm.opacity = 0.45 + 0.25 * Math.sin(t * 2.5); });
      interact(o.x, o.h, o.z, 3.4, 'Enter the ' + o.name, () => say(o.name, o.lines));
    },
    roost(o) {
      const c = at(o.x, o.h, o.z), col = elColor(o.el); mk(GEO.cyl, lit(0x8a6a3a), 1.2, 1.2, 1.2, 0, 0, 0, c); mk(GEO.sph, glow(col), 0.9, 0.9, 0.9, 0, 1.8, 0, c, false);
      A.circles.push({ x: o.x, z: o.z, r: 0.7 }); label(ELNAME(o.el), o.x, o.h + 3, o.z, { color: EL[o.el].css, near: 10, far: 14 });
      interact(o.x, o.h, o.z, 1.9, `Borrow ${/^[AEIOU]/.test(ELNAME(o.el)) ? 'an' : 'a'} ${ELNAME(o.el)} Kith (blockout tool)`, () => ctl.borrow(o.el));
    },
    pen(o) {
      const c = at(o.x, o.h, o.z), wood = lit(0x8a6a3a);
      for (let i = 0; i < 10; i++) { const a = i / 10 * 6.28; mk(GEO.box, wood, 0.16, 0.9, 0.16, Math.cos(a) * 3, 0, Math.sin(a) * 3, c); const b = mk(GEO.box, wood, 1.9, 0.12, 0.1, Math.cos(a + 0.314) * 2.9, 0.6, Math.sin(a + 0.314) * 2.9, c, false); b.rotation.y = -(a + 0.314) + Math.PI / 2; }
      makePen('blockout', c, o.x, o.z, () => 0);
      label('Kith pen', o.x, o.h + 2.4, o.z, { color: '#ffe6a8', near: 12, far: 18 });
      interact(o.x, o.h, o.z, 3.6, penLabel, () => openPen({ x: o.x, y: o.h, z: o.z }));
    },
    // a Kith egg nest (eggs.js): its egg is from this spot's region unless the map says otherwise; found once per save
    nest(o) { addNest(A, group, `bo:${m.id}:${o.id}`, o, A.biomeAt(o.x, o.z), o.x, o.h, o.z, m.name); },
    // a food bush: its region's food, refilled when you rest
    forage(o) { addForage(A, group, `bo:${m.id}:${o.id}`, o.from || A.biomeAt(o.x, o.z), o.x, o.h, o.z); },
    label(o) { label(o.text, o.x, o.h + (o.y || 2.5), o.z, { color: o.color }); },
  };
  A.sigFns = [];
  for (const o of g.objs) { const f = B[o.type]; if (f) f(o); }

  // ---------------------------------------------------------------- the frame
  const tmpP = new THREE.Vector3();
  function update(dt, t) {
    const p = G.player, pos = p.pos, q = cellAt(g, pos.x, pos.z);
    // music follows the blend from one region to the next
    const w = blendAt(m, pos.x, pos.z), mood = m.interior ? 'shrine' : PAL(w > 0.5 && m.blend ? m.blend.to : m.palette).mood;
    if (mood !== A.mood) { A.mood = mood; G.game.setMood(mood); }
    // signals (levers, braziers, crystals... are on once used; plates and lanterns work it out live), then everything that waits on them
    for (const o of g.objs) if (o.point && o.id) A.sig[o.id] = !!st[o.id];
    for (const f of A.sigFns) f();
    for (const nd of A.needers) {
      const need = String(nd.o.need || '').split(',').map((s) => s.trim()).filter(Boolean), met = need.length > 0 && need.every((id) => A.sig[id]);
      if (met && (nd.latch || nd.o.latch)) { if (!st[nd.o.id]) { st[nd.o.id] = 1; if (nd.o.type === 'fog') for (const id of need) st[id] = 1; } }
      const open = !!st[nd.o.id] || met;
      if (open !== nd.open) { if (nd.open !== undefined) { audio.sfx(nd.o.type === 'fog' ? 'dark' : 'gate'); if (open && nd.o.type !== 'gate') G.ui.toast(nd.o.type === 'fog' ? 'The Hush fog lifts.' : nd.o.type === 'bridge' ? 'The drawbridge comes down.' : nd.o.type === 'vine' ? 'The vine reaches the top.' : ''); } nd.open = open; nd.set(open); }
      nd.anim(open, nd.snapped ? dt : 10); nd.snapped = true;   // the first frame snaps straight to the saved state
    }
    for (const f of A.anims) f(dt, t);
    if (A.lava) A.lava.material.color.setRGB(1, 0.86 + 0.14 * Math.sin(t * 1.7), 0.8 + 0.2 * Math.sin(t * 1.3));
    // a blade swing that touches an element object
    if (p.state === 'attack' && p.atk) {
      if (p.atk !== A.lastAtk || p.t < A.lastAtkT) { A.swing++; A.lastAtk = p.atk; }
      A.lastAtkT = p.t; const a = p.atk;
      if (p.t >= a.hit[0] - 0.02 && p.t <= a.hit[1] + 0.04) for (const s of A.strikes) {
        if (s.swing === A.swing || !s.active()) continue;
        const d = s.dist(pos); if (d > a.range + 0.9) continue;
        if (s.o.point && a.arc < 360 && d > 0.9 && Math.abs(angDiff(p.yaw, Math.atan2(s.o.x - pos.x, s.o.z - pos.z))) > a.arc * Math.PI / 360 + 0.35) continue;
        s.swing = A.swing; const el = p.element, ok = s.el === 'any' || (s.el === 'heavy' ? !!a.heavy : el === s.el);
        if (ok) s.hit(); else { audio.sfx('deny'); fx.burst({ x: s.o.x, y: s.o.h + 1.5, z: s.o.z }, 0x9a9a9a, 6, { speed: 3 }); if (A.hintT <= 0) { A.hintT = 2.5; G.ui.toast(s.o.type === 'pedestal' ? `This pedestal wants ${ELNAME(s.o.el)}. Your blade is ${ELNAME(el)}.` : HINT[s.o.type] || 'Nothing happens.', 'tip', 4); } }
      }
    } else A.lastAtk = null;
    A.hintT -= dt;
    // pushing crates: walk into one for a moment and it slides a cell
    pushCrates(dt);
    for (const b of A.blocks) if (b.moving) {
      b.t += dt / 0.3; const k = Math.min(1, b.t), fx0 = cellCenter(b.from), fx1 = cellCenter(b.to);
      b.mesh.position.x = lerp(fx0.x, fx1.x, k); b.mesh.position.z = lerp(fx0.z, fx1.z, k);
      if (k >= 1) {
        b.moving = false; g.B[b.from] = 0; b.q = b.to;
        if (b.sinking) { b.sunk = true; g.B[b.to] = 0; g.H[b.to] = -0.2; g.kind[b.to] = K.SHALLOW; b.mesh.position.y = -0.2 - 1.8; (st.sunk ||= {})[b.o.id] = 1; (st.stones ||= {})[b.to] = 1; audio.sfx('water'); fx.burst({ x: fx1.x, y: 0, z: fx1.z }, 0xbfe6ff, 16, { speed: 4, up: 3 }); }
        else b.mesh.position.y = g.H[b.to];
      }
    }
    // exits
    const ex = q >= 0 ? A.exitAt.get(q) : null;
    if (!ex) A.exitArmed = true;
    else if (A.exitArmed && !p.dead && G.mode === 'play') {
      A.exitArmed = false;
      if (ex.to) ctl.go(ex.to, ex.spawn);
      else { say(ex.label, [ex.plan || 'This map is not blocked out yet.', 'It is not blocked out yet. WORLD_DESIGN.md has the plan for it.']); if (A.safe) { pos.copy(A.safe); p.vel.set(0, 0, 0); } }
    }
    // lava, the safe spot it throws you back to, and updrafts
    const onGround = p.grounded && pos.y - gridHeight(g, pos.x, pos.z) < 0.3;
    if (q >= 0 && onGround && g.kind[q] === K.LAVA && !p.dead) {
      if ((A.lavaCd || 0) <= 0) { A.lavaCd = 1; p.takeHit(p.maxHp * 0.15, { unblockable: true, el: 'ember', noStagger: true }); G.ui.toast('The lava throws you back!'); audio.sfx('fire'); }
      if (!p.dead && A.safe) { pos.copy(A.safe); p.vel.set(0, 0, 0); }
    } else if (q >= 0 && onGround && !ex && standable(q) && g.kind[q] !== K.LAVA) (A.safe ||= new THREE.Vector3()).copy(pos);
    A.lavaCd = (A.lavaCd || 0) - dt;
    const up = q >= 0 ? A.objAt.get(q) : null;
    if (up && up.type === 'updraft' && pos.y - gridHeight(g, pos.x, pos.z) < 1.2 && p.vel.y < 12 && !p.dead) { p.vel.y = 19; p.grounded = false; p.jumps = 1; audio.sfx('wind'); fx.ring(pos, 0xdfe8ff, 0.4, 2.2, 0.35); }
    // camps, wild Kith and dummies wake when you come near
    for (const z of A.zones) {
      const o = z.o, d = Math.hypot(pos.x - o.x, pos.z - o.z);
      z.alive = z.alive.filter((e) => !e.dead && !e.gone);
      if (z.kind === 'dummy') { if (!z.alive.length) { if (!z.spawned || (z.respawn -= dt) <= 0) { z.alive.push(spawnEnemy(o.shield ? 'shielddummy' : 'dummy', o.x, o.z, 1, 'none')); z.spawned = true; z.respawn = 4; } } continue; }
      if (!z.spawned && d < 26 && (d < 6 || sees(pos.x, pos.z, o.x, o.z))) {   // camps wake when you can see them, not through walls or shut gates
        z.spawned = true;
        if (z.kind === 'camp') for (const tname of o.list) { const a = rand(6.28), r = rand(0.5, 2.6); z.alive.push(spawnEnemy(tname, o.x + Math.cos(a) * r, o.z + Math.sin(a) * r, zoneLvl(o), A.el)); }
        else for (let k = 0; k < (o.n || 2); k++) { const a = rand(6.28), r = rand(0.5, 3); z.alive.push(spawnWild(weighted(o.table), o.x + Math.cos(a) * r, o.z + Math.sin(a) * r, zoneLvl(o))); }
      }
    }
    // labels fade in near you; tall things fade out when you walk behind them
    for (const l of A.labels) { const d = Math.hypot(pos.x - l.x, pos.z - l.z), op = l.far <= 0 ? 1 : smooth(l.far, l.near, d); l.s.material.opacity = op; if (l.far > 0) l.s.visible = op > 0.02; }
    for (const oc of A.occ) {
      const behind = pos.z < oc.z0 && pos.z > oc.z0 - oc.h * 0.85 - 1.5 && pos.x > oc.x0 - 1.2 && pos.x < oc.x1 + 1.2 && pos.y < oc.y + oc.h;
      for (const mat of oc.mats) mat.opacity += ((behind ? 0.22 : 1) - mat.opacity) * Math.min(1, dt * 6);
    }
  }

  // nothing solid between two points (checked every metre over the grid)
  function sees(x0, z0, x1, z1) {
    const d = Math.hypot(x1 - x0, z1 - z0), n = Math.ceil(d);
    for (let k = 1; k < n; k++) { const q = cellAt(g, x0 + (x1 - x0) * k / n, z0 + (z1 - z0) * k / n); if (q < 0 || (g.B[q] && !A.blocks.some((b) => b.q === q))) return false; }
    return true;
  }

  function pushCrates(dt) {
    const p = G.player, pos = p.pos;
    if (!p.grounded || p.state !== 'move' || !p.hasMove || !A.blocks.length) { A.pushT = 0; return; }
    const dx = Math.sin(p.moveYaw), dz = Math.cos(p.moveYaw), ax = Math.abs(dx) > 0.72 ? Math.sign(dx) : 0, az = Math.abs(dz) > 0.72 ? Math.sign(dz) : 0;
    if (!ax && !az) { A.pushT = 0; return; }
    tmpP.set(pos.x + ax * (p.radius + 0.5), 0, pos.z + az * (p.radius + 0.5));
    const qf = cellAt(g, tmpP.x, tmpP.z), b = A.blocks.find((bb) => bb.q === qf && !bb.moving && !bb.sunk);
    if (!b) { A.pushT = 0; return; }
    A.pushT += dt; if (A.pushT < 0.3) return; A.pushT = 0;
    const i = b.q % C + ax, j = ((b.q / C) | 0) + az; if (i < 0 || j < 0 || i >= C || j >= R) return;
    const to = j * C + i, k = g.kind[to], busy = A.blocks.some((bb) => bb !== b && !bb.sunk && bb.q === to) || A.exitAt.has(to) || A.objAt.has(to);
    if (busy) { audio.sfx('deny', 0.5); return; }
    if (k === K.WATER) { b.sinking = true; }
    else if (!standable(to) || g.rampAxis[to] || Math.abs(g.H[to] - g.H[b.q]) > 0.26) { audio.sfx('deny', 0.5); return; }
    else b.sinking = false;
    b.from = b.q; b.to = to; b.t = 0; b.moving = true; g.B[to] = 1; audio.sfx('step');
  }

  // stones left by crates sunk on an earlier visit
  if (st.stones) for (const k in st.stones) { const q = +k; g.B[q] = 0; g.H[q] = -0.2; g.kind[q] = K.SHALLOW; const c = cellCenter(q); mk(GEO.box, lit(0xb08850), CS * 0.9, 1.8, CS * 0.9, c.x, -2, c.z); }
  return A;
}
