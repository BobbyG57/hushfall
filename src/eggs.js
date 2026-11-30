// Kith eggs: a reward for beating monsters, also sold from Pip's crates, and kept in Keeper Oona's
// pen in Lanternrest until they hatch (hatching is not built yet: eggs only wait in the straw).
//
// An egg's Kith is drawn when the egg is found, from the same table as the wild Kith of the region
// it came from (KTABLE in data.js). So eggs are local, with chance on top: tougher foes lean the draw
// toward rarer Kith, and bosses always leave one. The shell shows the region (its colours) and the
// rarity (its pattern); which Kith is inside stays a surprise.
//
// Eggs ride in Wren's satchel (EGG.carry) until you bring them to the pen, which settles them into
// its nests (EGG.nests). Save data: G.save.eggs = { bag, pen, next, pity, stock } (see save.js).
import * as THREE from 'three';
import { G } from './state.js';
import { KITH, KTABLE, BIOME, ORDER, VEIL_REQ, EL } from './data.js';
import { audio } from './audio.js';
import { fx } from './fx.js';
import { weighted } from './util.js';
import { spawnPickupObj } from './combat.js';

export const EGG = {
  carry: 6,      // eggs Wren can carry at once
  nests: 12,     // nests in the Kith pen
  // chance that a defeated foe leaves an egg, by type (training dummies and Brannoc never do)
  drop: { husk: 0.06, skitter: 0.04, spitter: 0.06, brute: 0.15, warder: 0.12, wraith: 0.12 },
  elite: 3,      // elites are this many times likelier
  pity: 20,      // after this many eggless kills in a row, the next foe always leaves one
  lean: { foe: 0, elite: 0.8, boss: 2, market: 0.4 },   // how far a draw leans toward rarer Kith (0: the region's own odds)
  stock: 3,      // eggs in Pip's crates; he restocks whenever you rest at a Waystone
  price: [0, 120, 300, 750],   // by pattern (Kith rarity), before the markup
  markup: 0.25,  // +25% for each region further along the journey
};
export const PATTERN = ['', 'Plain', 'Speckled', 'Shimmering'];
export const HINT = ['',
  'A plain shell, warm to the touch. The common Kith of its region hatch from eggs like this.',
  'A speckled shell. Uncommon Kith hatch from these.',
  'It shimmers when you turn it in the light. Rare Kith hatch from eggs like this.'];
// shell colours per region: [shell, pattern]
const SHELL = { meadow: [0xf0f0cc, 0x6fbf4e], ember: [0xf2b48c, 0xc0442a], tide: [0xd2ecf6, 0x2f86c4], storm: [0xe8eaf2, 0xd8a820], gloam: [0xb8a6e2, 0x4e3484] };
const EL_REGION = { verdant: 'meadow', ember: 'ember', tide: 'tide', storm: 'storm', gloam: 'gloam' };

const S = () => G.save.eggs;
export const eggName = (e) => `${PATTERN[e.tier]} egg`;
export const regionName = (id) => BIOME[id].name;
export const regionGlyph = (id) => `<span style="color:${EL[BIOME[id].el].css}">${EL[BIOME[id].el].glyph}</span>`;

// the region a spot belongs to, for its egg table
export function regionHere(x, z) {
  const A = G.area; if (!A) return 'meadow';
  if (A.biomeAt) return A.biomeAt(x, z);                       // the map blockout
  if (A.kind === 'overworld' && BIOME[A.id]) return A.id;      // Vael's regions
  return EL_REGION[A.el] || 'meadow';                          // shrines, rifts and the Abyss, by element
}

// draw a Kith from a region's table; lean > 0 favours rarer Kith, minRar drops the commoner ones
export function rollEgg(from, lean = 0, minRar = 1) {
  let table = KTABLE[from].filter(([sp]) => KITH[sp].rar >= minRar); if (!table.length) table = KTABLE[from];
  const sp = weighted(table.map(([s, w]) => [s, w * (1 + lean * (KITH[s].rar - 1))]));
  return { sp, from, tier: KITH[sp].rar };
}
const newEgg = (r, how) => ({ id: S().next++, sp: r.sp, from: r.from, tier: r.tier, how, at: Math.floor(G.save.playtime) });

// ---------------------------------------------------------------- eggs from defeated foes
let fullT = -1e9;
export function eggOnKill(e) {
  const ev = S(); if (!ev) return;
  const chance = e.boss ? 1 : (EGG.drop[e.type] || 0) * (e.elite ? EGG.elite : 1);
  if (!chance) return;
  if (!(e.boss || Math.random() < chance || ev.pity + 1 >= EGG.pity)) { ev.pity++; return; }
  if (ev.bag.length >= EGG.carry) {   // the egg is lost; the pity count stays put, so the next kill with room gets one
    if (G.time - fullT > 60) { fullT = G.time; G.ui.toast(`An egg rolls free, but your satchel is full (${EGG.carry}). Bring your eggs to the Kith pen in Lanternrest.`, '', 5); }
    return;
  }
  ev.pity = 0;
  const from = regionHere(e.pos.x, e.pos.z), lean = e.boss ? EGG.lean.boss : e.elite ? EGG.lean.elite : EGG.lean.foe;
  const egg = newEgg(rollEgg(from, lean, e.boss ? 2 : 1), 'found');
  const m = eggMesh(egg, 1.25); fx.burst({ x: e.pos.x, y: e.pos.y + 1, z: e.pos.z }, SHELL[from][1], 14, { speed: 4 });
  spawnPickupObj(e.pos, m, (quiet) => gainEgg(egg, quiet));
}
function gainEgg(egg, quiet) {
  const ev = S(); if (ev.bag.length >= EGG.carry) return;
  ev.bag.push(egg);
  if (!quiet) { audio.sfx('chest'); G.ui.toast(`Found a ${eggName(egg).toLowerCase()} from ${regionName(egg.from)}. (${ev.bag.length} / ${EGG.carry} in your satchel)`, 'gold', 3.5); G.game.tip('egg'); }
  G.game.save();
}

// ---------------------------------------------------------------- the Kith pen
export function settleEggs() {
  const ev = S(), n = Math.min(EGG.nests - ev.pen.length, ev.bag.length);
  if (n <= 0) return 0;
  for (const e of ev.bag.splice(0, n)) { e.penAt = Math.floor(G.save.playtime); ev.pen.push(e); }
  refreshPens(); G.game.save(); return n;
}
export function releaseEgg(id) {
  const ev = S(), i = ev.pen.findIndex((e) => e.id === id); if (i < 0) return;
  ev.pen.splice(i, 1); refreshPens(); G.game.save();
}
export const penLabel = () => { const n = S().bag.length, room = EGG.nests - S().pen.length; return n && room ? `Settle ${Math.min(n, room) === 1 ? 'an egg' : Math.min(n, room) + ' eggs'} in the Kith pen` : 'Look in the Kith pen'; };
export function openPen() {
  const n = settleEggs();
  if (n) { audio.sfx('pickup'); G.ui.toast(`You settle ${n === 1 ? 'an egg' : n + ' eggs'} into the warm straw.`, 'gold', 3); }
  if (S().bag.length) G.ui.toast(`Every nest is taken. ${S().bag.length === 1 ? 'An egg stays' : S().bag.length + ' eggs stay'} in your satchel.`, '', 4);
  G.ui.penMenu();
}

// ---------------------------------------------------------------- Pip's egg crates
const round5 = (v) => Math.round(v / 5) * 5;
export function marketStock() {
  const ev = S();
  if (!ev.stock) {
    // regions open so far; the newest one is twice as likely
    const open = ORDER.filter((b) => b === 'meadow' || G.save.shrines[VEIL_REQ[b]]), list = open.map((b, i) => [b, i === open.length - 1 && i > 0 ? 2 : 1]);
    ev.stock = Array.from({ length: EGG.stock }, () => { const r = rollEgg(weighted(list), EGG.lean.market); return { ...r, price: round5(EGG.price[r.tier] * (1 + EGG.markup * ORDER.indexOf(r.from))), sold: false }; });
  }
  return ev.stock;
}
export function buyEgg(i) {
  const s = G.save, o = marketStock()[i]; if (!o || o.sold || s.motes < o.price || s.eggs.bag.length >= EGG.carry) return false;
  s.motes -= o.price; o.sold = true; s.eggs.bag.push(newEgg(o, 'bought')); G.game.save(); return true;
}
export function restockMarket() { if (G.save && G.save.eggs) G.save.eggs.stock = null; }

// ---------------------------------------------------------------- how an egg looks
const eggGeo = (() => { const g = new THREE.SphereGeometry(1, 16, 12), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const y = p.getY(i), k = 1 - 0.2 * Math.max(0, y); p.setXYZ(i, p.getX(i) * k, y * 1.28, p.getZ(i) * k); } g.computeVertexNormals(); return g; })();
const dotGeo = new THREE.SphereGeometry(1, 6, 4), bandGeo = new THREE.TorusGeometry(1, 0.08, 6, 20);
// a Group sized about 0.6 wide and 0.8 tall at s = 1, resting on y = 0
export function eggMesh(egg, s = 1) {
  const grp = new THREE.Group(), [shell, mark] = SHELL[egg.from] || SHELL.meadow, inner = new THREE.Group(); inner.scale.setScalar(0.3 * s); inner.position.y = 0.38 * s; grp.add(inner);
  const mat = new THREE.MeshLambertMaterial({ color: shell });
  if (egg.tier === 3) { mat.emissive = new THREE.Color(mark); mat.emissiveIntensity = 0.35; }
  inner.add(new THREE.Mesh(eggGeo, mat));
  if (egg.tier >= 2) {
    const dm = new THREE.MeshLambertMaterial({ color: mark });
    for (let i = 0; i < 9; i++) { const a = i * 2.4, y = -0.7 + (i % 5) * 0.4, r = Math.sqrt(Math.max(0.05, 1 - (y / 1.28) ** 2)) * (1 - 0.2 * Math.max(0, y / 1.28)); const d = new THREE.Mesh(dotGeo, dm); d.position.set(Math.cos(a) * r, y, Math.sin(a) * r); d.scale.setScalar(0.17); inner.add(d); }
  }
  if (egg.tier === 3) { const b = new THREE.Mesh(bandGeo, new THREE.MeshBasicMaterial({ color: 0xffd24a })); b.rotation.x = Math.PI / 2; b.scale.setScalar(1.02); inner.add(b); }
  return grp;
}

// The pen's nests and the eggs in them. A pen is drawn wherever one is built (Lanternrest in Vael,
// and the blockout's hub); each registers here under a key and is redrawn when the pen changes.
// ground(x, z) gives the height of the ground at a world spot, relative to the parent.
const views = {};
const nestGeo = new THREE.TorusGeometry(0.4, 0.15, 6, 12), nestMat = new THREE.MeshLambertMaterial({ color: 0xc8a050 });
export function makePen(key, parent, cx, cz, ground) {
  const spots = [];
  for (let i = 0; i < EGG.nests; i++) { const inner = i < 4, a = inner ? i / 4 * Math.PI * 2 + 0.6 : (i - 4) / 8 * Math.PI * 2, r = inner ? 0.95 : 2.05; spots.push([Math.cos(a) * r, Math.sin(a) * r]); }
  for (const [x, z] of spots) { const n = new THREE.Mesh(nestGeo, nestMat); n.rotation.x = Math.PI / 2; n.position.set(x, ground(cx + x, cz + z) + 0.08, z); parent.add(n); }
  const eggs = new THREE.Group(); parent.add(eggs);
  const v = {
    refresh() {
      while (eggs.children.length) { const c = eggs.children.pop(); c.traverse((o) => o.material && o.material !== nestMat && o.material.dispose()); }
      const list = (G.save && G.save.eggs && G.save.eggs.pen) || [];
      list.slice(0, EGG.nests).forEach((e, i) => { const [x, z] = spots[i], m = eggMesh(e, 1.05); m.position.set(x, ground(cx + x, cz + z) + 0.02, z); m.rotation.set(0.12, i * 1.7, 0.08); eggs.add(m); });
    },
  };
  views[key] = v; v.refresh(); return v;
}
export function refreshPens() { for (const k in views) views[k].refresh(); }
