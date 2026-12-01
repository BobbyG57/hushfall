// Kith eggs: the only way new Kith join you (wild Kith are switched off, see WILD_KITH in data.js).
//
// Where eggs come from: nests placed in the world (a few per region, the rarer ones harder to reach),
// now and then a defeated foe (bosses always), Pip's crates, and gifts in the story. An egg's shell
// shows its region (colours) and rarity (plain, speckled, shimmering), not which Kith is inside; the
// Kith comes from its region's table (KTABLE), so eggs are local, with chance on top.
//
// Hatching: a found egg goes straight to the Kith pen in Lanternrest (the Lantern charm carries it home;
// past EGG.nests the rest wait in Oona's basket). Each egg has its own recipe, drawn from its pattern
// (EGG.hatch): steps walked since it was found, food from its own region (gathered from bushes or bought
// from Pip, given at the pen), and for shimmering eggs a Hearth Stone in its nest and its region's shrine
// restored. Warm eggs (story gifts and warm nests) are ready at once. Ready eggs hatch, each in a short
// scene, the next time you rest at any Waystone or visit the pen. A Kith you already have does not hatch
// twice: your own one gains experience instead (EGG.dupXp).
//
// Save data: G.save.eggs = { pen, next, pity, stock, walk, food, items, nests, picked, gifts } (bag is
// left from when eggs were carried; save.js moves old carried eggs into the pen).
import * as THREE from 'three';
import { G } from './state.js';
import { KITH, KTABLE, KZONES, SPRINGS, BIOME, ORDER, VEIL_REQ, EL, MAX_KITH_LEVEL, kithName, kithXpNext } from './data.js';
import { audio } from './audio.js';
import { fx } from './fx.js';
import { weighted, clamp } from './util.js';
import { spawnPickupObj } from './combat.js';
import { addKith, summonActive, giveKithXp } from './kith.js';
import { makeKithModel, animate } from './models.js';
import { cut, nearHero, besideHero } from './cutscene.js';
import { BLOCKOUT } from './blockout/flag.js';

export const EGG = {
  nests: 12,     // nests in the Kith pen (more eggs wait in Oona's basket)
  // chance that a defeated foe leaves an egg, by type (training dummies and Brannoc never do)
  drop: { husk: 0.03, skitter: 0.02, spitter: 0.03, brute: 0.08, warder: 0.06, wraith: 0.06 },
  elite: 3,      // elites are this many times likelier
  pity: 40,      // after this many eggless kills in a row, the next foe always leaves one
  lean: { foe: 0, elite: 0.8, boss: 2, market: 0.4 },   // how far a draw leans toward rarer Kith (0: the region's own odds)
  stock: 3,      // eggs in Pip's crates; he restocks whenever you rest at a Waystone
  price: [0, 120, 300, 750],   // by pattern (Kith rarity), before the markup
  markup: 0.25,  // +25% for each region further along the journey
  foodPrice: 12, // Pip's price for one piece of food
  hearthPrice: 350,
  stride: 0.75,  // world units in one step
  // what an egg asks for before it hatches, by pattern: steps walked while it sits in the pen (a range),
  // pieces of its own region's food (a range), a Hearth Stone, and its region's shrine restored
  hatch: [null,
    { steps: [300, 450], food: [0, 1] },
    { steps: [600, 850], food: [1, 2] },
    { steps: [1000, 1400], food: [2, 3], item: 'hearth', shrine: true }],
  dupXp: [0, 0.6, 1, 1.6],     // a Kith you already have gains this many of its own levels in experience
  forage: 2,     // food from one bush; bushes refill whenever you rest at a Waystone
  pantry: 20,    // the most of one food you can carry
};
export const PATTERN = ['', 'Plain', 'Speckled', 'Shimmering'];
export const HINT = ['',
  'A plain shell, warm to the touch. The common Kith of its region hatch from eggs like this.',
  'A speckled shell. Uncommon Kith hatch from these.',
  'It shimmers when you turn it in the light. Rare Kith hatch from eggs like this.'];
// one food per region, the one its eggs want
export const FOOD = {
  meadow: { name: 'Sunberries', one: 'Sunberry', color: 0xe0405a, desc: 'Sweet, and warm from the sun. Meadow eggs want them.' },
  ember: { name: 'Cinder Chestnuts', one: 'Cinder Chestnut', color: 0xa8582a, desc: 'Roasted in the rocks of Emberridge. Ember eggs want them.' },
  tide: { name: 'Reed Hearts', one: 'Reed Heart', color: 0x9ee0c0, desc: 'Tender shoots from the mere. Tide eggs want them.' },
  storm: { name: 'Spark Plums', one: 'Spark Plum', color: 0xf0d040, desc: 'They fizz on the tongue. Storm eggs want them.' },
  gloam: { name: 'Glowcaps', one: 'Glowcap', color: 0xb080ff, desc: 'Mushrooms that shine in the dark. Gloamwood eggs want them.' },
};
// special items an egg can ask for
export const ITEMS = {
  hearth: { name: 'Hearth Stone', desc: 'A stone that holds a warmth that never fades. A shimmering egg needs one in its nest. Found in chests and sealed Hush Rifts, and Pip sometimes has one.' },
};
export const REGION_SHRINE = { meadow: 'roots', ember: 'cinders', tide: 'tides', storm: 'gales', gloam: 'hollow' };
const SHRINE_NAME = { roots: 'the Shrine of Roots', cinders: 'the Shrine of Cinders', tides: 'the Shrine of Tides', gales: 'the Shrine of Gales', hollow: 'the Hollow Court' };
// shell colours per region: [shell, pattern]
const SHELL = { meadow: [0xf0f0cc, 0x6fbf4e], ember: [0xf2b48c, 0xc0442a], tide: [0xd2ecf6, 0x2f86c4], storm: [0xe8eaf2, 0xd8a820], gloam: [0xb8a6e2, 0x4e3484] };
const EL_REGION = { verdant: 'meadow', ember: 'ember', tide: 'tide', storm: 'storm', gloam: 'gloam' };

// eggs handed to you in the story: warm, so they hatch as soon as they are settled (main.js talk)
export const GIFTS = {
  brannoc: { npc: 'smith', sp: 'cinderpup', from: 'ember', lv: 2, when: (s) => s.quest >= 1 && !s.kith.some((k) => k.species === 'cinderpup'),
    lines: [['Brannoc', 'One more thing. A Cinderpup laid an egg in my coal and wandered off. It has been warm in there all week.'],
      ['Brannoc', 'I have sent it over to Oona\'s pen. It is ready: rest at a Waystone and it will hatch. Ghorn\'s roots fear fire, and that little one will be all fire.']] },
};

// Nests in Vael: one in every Kith grove (KZONES, same order), plus warm nests that hold the story's
// counter Kith, each appearing in the chapter that needs it. tier: the egg's pattern; sp or table: a
// set Kith; from: the egg's region when it is not the nest's own; quest: the chapter it appears in.
export const VAEL_NESTS = [
  ...KZONES.map((k, i) => ({ id: 'g' + i, x: k.x, z: k.z, tier: [1, 2, 1, 2, 1, 1, 2, 2, 1, 2, 2][i] })),
  { id: 'springs', x: SPRINGS.x - 1, z: SPRINGS.z - 6, warm: true, table: [['puddlefin', 70], ['shellgar', 30]], from: 'tide' },   // Tide, for the Shrine of Cinders
  { id: 'volt', x: KZONES[1].x + 4, z: KZONES[1].z, warm: true, sp: 'voltkit', from: 'storm', quest: 3 },                           // Storm, for the Shrine of Tides
  { id: 'thorn', x: KZONES[0].x + 4, z: KZONES[0].z, warm: true, sp: 'thornback', from: 'meadow', quest: 4 },                       // Verdant, for the Shrine of Gales
];
// food bushes in Vael: one by every grove, one at the hot springs, one by Oona's pen
export const VAEL_FORAGE = [...KZONES.map((k, i) => ({ id: 'f' + i, x: k.x - 4, z: k.z + 3 })), { id: 'fs', x: SPRINGS.x + 6, z: SPRINGS.z - 5 }, { id: 'fv', x: -4, z: 23 }];

const S = () => G.save.eggs;
export const eggName = (e) => `${PATTERN[e.tier]} egg`;
export const regionName = (id) => BIOME[id].name;
export const regionGlyph = (id) => `<span style="color:${EL[BIOME[id].el].css}">${EL[BIOME[id].el].glyph}</span>`;
const save = () => G.game.save();

// the region a spot belongs to, for its egg table and food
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
// a Kith of exactly this rarity from a region (or the nearest rarity it has)
export function rollTier(from, tier) {
  const t = KTABLE[from]; let best = t.filter(([sp]) => KITH[sp].rar === tier);
  if (!best.length) { const d = Math.min(...t.map(([sp]) => Math.abs(KITH[sp].rar - tier))); best = t.filter(([sp]) => Math.abs(KITH[sp].rar - tier) === d); }
  const sp = weighted(best); return { sp, from, tier: KITH[sp].rar };
}
const between = (a, step = 1) => Math.round((a[0] + Math.random() * (a[1] - a[0])) / step) * step;
// what this egg asks for before it hatches
function recipe(tier, from, warm) {
  if (warm) return { steps: 0, food: 0, item: null, shrine: null };
  const h = EGG.hatch[tier];
  return { steps: between(h.steps, 10), food: between(h.food), item: h.item || null, shrine: h.shrine ? REGION_SHRINE[from] : null };
}
function newEgg(r, how) {
  const e = { id: S().next++, sp: r.sp, from: r.from, tier: r.tier, how, at: Math.floor(G.save.playtime), fed: 0, set: false, need: recipe(r.tier, r.from, r.warm) };
  if (r.warm) e.warm = true; if (r.lv) e.lv = r.lv;
  return e;
}
// older eggs (from before recipes) get one when first looked at
const need = (e) => (e.need ||= recipe(e.tier, e.from, e.warm));

// ---------------------------------------------------------------- hatching
export const stepsDone = (e) => (e.penAt == null ? 0 : clamp(Math.floor(S().walk - (e.walk0 || 0)), 0, need(e).steps));
export function isReady(e) {
  const n = need(e);
  return e.penAt != null && stepsDone(e) >= n.steps && (e.fed || 0) >= n.food && (!n.item || e.set) && (!n.shrine || !!G.save.shrines[n.shrine]);
}
// the egg's recipe as a checklist, for the menus: { label, done, note }
export function needsOf(e) {
  const n = need(e), ev = S(), list = [];
  if (e.warm) { list.push({ label: 'Still warm: it hatches the next time you rest', done: true }); return list; }
  list.push({ label: `Walk ${n.steps} steps`, done: stepsDone(e) >= n.steps, note: `${stepsDone(e)} / ${n.steps}` });
  if (n.food) list.push({ label: `${n.food} ${n.food === 1 ? FOOD[e.from].one : FOOD[e.from].name}`, done: (e.fed || 0) >= n.food, note: `fed ${e.fed || 0} / ${n.food}, you carry ${ev.food[e.from] || 0}` });
  if (n.item) list.push({ label: `A ${ITEMS[n.item].name} in its nest`, done: !!e.set, note: e.set ? 'in place' : `you carry ${ev.items[n.item] || 0}` });
  if (n.shrine) list.push({ label: `${SHRINE_NAME[n.shrine][0].toUpperCase() + SHRINE_NAME[n.shrine].slice(1)} restored`, done: !!G.save.shrines[n.shrine] });
  return list;
}
export const canFeed = (e) => e.penAt != null && (e.fed || 0) < need(e).food && (S().food[e.from] || 0) > 0;
export const canSet = (e) => e.penAt != null && !!need(e).item && !e.set && (S().items[need(e).item] || 0) > 0;
export function feedEgg(e) { if (!canFeed(e)) return false; S().food[e.from]--; e.fed = (e.fed || 0) + 1; save(); return true; }
export function setStone(e) { if (!canSet(e)) return false; S().items[need(e).item]--; e.set = true; save(); return true; }
// feed and set stones for every egg in the pen, as far as the pantry goes
export function tendAll() { let n = 0; for (const e of S().pen) { while (feedEgg(e)) n++; if (setStone(e)) n++; } return n; }

// hatch one egg: a new Kith, or experience for the one you already have. The change happens at once;
// hatchScene shows it.
export function hatch(e) {
  const s = G.save, ev = S(); ev.pen = ev.pen.filter((x) => x !== e);
  const sp = e.sp || rollTier(e.from, e.tier).sp, name = KITH[sp].name, have = s.kith.find((k) => k.species === sp);
  let r;
  if (have) {
    giveKithXp(have, kithXpNext(have.level) * EGG.dupXp[e.tier]);
    r = { sp, card: { title: `A little ${name}`, sub: `It bounds straight to your ${kithName(have)}, who grows stronger (Lv ${have.level}).` } };
  } else {
    const lv = clamp(e.lv || Math.max(2, s.level - 1), 1, MAX_KITH_LEVEL), { joined } = addKith(sp, lv);   // hatchlings join a little below your own level
    r = { sp, joined, card: { title: name, sub: joined ? `Lv ${lv}. It walks beside you now.` : `Lv ${lv}. Your party is full, so it waits in Oona's grove.` } };
  }
  refreshViews(); save(); return r;
}
// the hatch, shown: the egg appears in front of Wren, rocks, cracks, and the Kith hops out
function hatchScene(e, r, then) {
  const p = G.player; let egg = null, kith = null, base = null, t = 0;
  cut.play([
    { do: () => { base = nearHero(2.2); egg = eggMesh(e, 1.6); egg.position.copy(base); G.scene.add(egg); } },
    { shot: { pos: besideHero(0.4, 6.2, 2.6), look: besideHero(1.4, 0, 0.8) }, t: 0.6 },   // side on: Wren and the egg both in frame
    { for: 1.5, tick: (k, dt) => { t += dt; egg.rotation.z = Math.sin(t * (8 + 12 * k)) * (0.06 + 0.24 * k); } },
    { do: () => {
      const [shell, mark] = SHELL[e.from] || SHELL.meadow, at = { x: base.x, y: base.y + 0.6, z: base.z };
      fx.burst(at, shell, 26, { speed: 5 }); fx.burst(at, mark, 14, { speed: 4 }); fx.ring(base, 0xfff2c0, 0.3, 2.4, 0.5, true); audio.sfx('bound');
      G.scene.remove(egg); egg = null;
      kith = makeKithModel(r.sp, false); kith.root.position.copy(base); kith.root.rotation.y = Math.atan2(p.pos.x - base.x, p.pos.z - base.z); G.scene.add(kith.root);
    } },
    { for: 0.9, tick: (k, dt) => { t += dt; kith.root.position.y = base.y + Math.abs(Math.sin(k * Math.PI * 2)) * 0.7 * (1 - k); animate(kith, { t, run: 0 }, dt); } },
    { card: r.card, t: 2.6, tick: (k, dt) => { t += dt; animate(kith, { t, run: 0 }, dt); } },
  ], () => {
    if (egg) G.scene.remove(egg); if (kith) G.scene.remove(kith.root);
    if (r.joined && !G.comp) summonActive();
    if (then) then();
  });
}

// ---------------------------------------------------------------- eggs from defeated foes
export function eggOnKill(e) {
  const ev = S(); if (!ev) return;
  const chance = e.boss ? 1 : (EGG.drop[e.type] || 0) * (e.elite ? EGG.elite : 1);
  if (!chance) return;
  if (!(e.boss || Math.random() < chance || ev.pity + 1 >= EGG.pity)) { ev.pity++; return; }
  ev.pity = 0;
  const from = regionHere(e.pos.x, e.pos.z), lean = e.boss ? EGG.lean.boss : e.elite ? EGG.lean.elite : EGG.lean.foe;
  const egg = newEgg(rollEgg(from, lean, e.boss ? 2 : 1), 'found');
  fx.burst({ x: e.pos.x, y: e.pos.y + 1, z: e.pos.z }, SHELL[from][1], 14, { speed: 4 });
  spawnPickupObj(e.pos, eggMesh(egg, 1.25), (quiet) => gainEgg(egg, quiet));
}
// every egg goes straight home to the pen, and its steps count from now
function home(egg) { const ev = S(); egg.penAt = Math.floor(G.save.playtime); egg.walk0 = ev.walk; ev.pen.push(egg); refreshViews(); }
function gainEgg(egg, quiet, extra = '') {
  home(egg);
  if (!quiet) { audio.sfx('chest'); G.ui.toast(`A ${eggName(egg).toLowerCase()} from ${regionName(egg.from)}! It goes straight to Oona's pen.${extra}`, 'gold', 4); G.game.tip('egg'); }
  save(); return true;
}
// a few eggs for testing (window.dbg.egg)
export function debugEgg(n = 1, from = 'meadow', tier) { for (let i = 0; i < n; i++) home(newEgg(tier ? rollTier(from, tier) : rollEgg(from, 1), 'found')); save(); }

// ---------------------------------------------------------------- gifts, nests and food bushes
export const giftDue = (key) => { const g = GIFTS[key], s = G.save; return !!g && !!s && !s.eggs.gifts[key] && g.when(s); };
export function giveGift(key) {
  const g = GIFTS[key], ev = S();
  ev.gifts[key] = 1; gainEgg(newEgg({ sp: g.sp, from: g.from, tier: KITH[g.sp].rar, warm: true, lv: g.lv }, 'gift'), false, ' It is warm: rest at a Waystone and it hatches.'); return true;
}
function takeNest(key, def, from) {
  const ev = S(); if (ev.nests[key]) return;
  const f = def.from || from, sp = def.sp || (def.table && weighted(def.table));
  const r = sp ? { sp, from: f, tier: KITH[sp].rar } : rollTier(f, def.tier || 1);
  ev.nests[key] = 1;
  gainEgg(newEgg({ ...r, warm: !!def.warm, lv: def.lv }, 'nest'), false, def.warm ? ' It is still warm: rest at a Waystone and it hatches.' : '');
  refreshViews();
}
function gather(key, from) {
  const ev = S(); if (ev.picked[key]) return;
  const have = ev.food[from] || 0; if (have >= EGG.pantry) { G.ui.toast(`You cannot carry any more ${FOOD[from].name}.`); audio.sfx('deny'); return; }
  const n = Math.min(EGG.forage, EGG.pantry - have); ev.food[from] = have + n; ev.picked[key] = 1;
  audio.sfx('pickup'); G.ui.toast(`+${n} ${FOOD[from].name} (${ev.food[from]})`, 'gold', 2.5); refreshViews(); save();
}
export function refillForage() { if (G.save && G.save.eggs) { G.save.eggs.picked = {}; refreshViews(); } }

// what a nest or bush in the world looks like; the world (world.js) and the blockout (area.js) place them
const spots = new Map(), nestSets = new Map();   // nestSets: a place's name -> its nest keys, for the progress count
const nestGeo = new THREE.TorusGeometry(0.4, 0.15, 6, 12), nestMat = new THREE.MeshLambertMaterial({ color: 0xc8a050 });
const discGeo = new THREE.CircleGeometry(1, 20), bushGeo = new THREE.IcosahedronGeometry(0.5, 1), berryGeo = new THREE.SphereGeometry(1, 6, 4);
const bushMat = new THREE.MeshLambertMaterial({ color: 0x4f8a3a });
export function addNest(A, parent, key, def, from, x, y, z, place = BIOME[from] ? BIOME[from].name : from) {
  if (!nestSets.has(place)) nestSets.set(place, new Set()); nestSets.get(place).add(key);
  const grp = new THREE.Group(); grp.position.set(x, y, z); parent.add(grp);
  const n = new THREE.Mesh(nestGeo, nestMat); n.rotation.x = Math.PI / 2; n.position.y = 0.1; n.scale.setScalar(1.2); grp.add(n);
  const f = def.from || from, tier = def.tier || KITH[def.sp || (def.table ? def.table[0][0] : 'mossling')].rar;
  const egg = eggMesh({ from: f, tier }, 1.15); egg.position.y = 0.05; grp.add(egg);
  // a soft glow under the egg so it can be spotted from a distance (warm nests glow orange)
  const gm = new THREE.MeshBasicMaterial({ color: def.warm ? 0xffa050 : 0xfff2c0, transparent: true, opacity: 0.4, blending: THREE.AdditiveBlending, depthWrite: false });
  const glow = new THREE.Mesh(discGeo, gm); glow.rotation.x = -Math.PI / 2; glow.position.y = 0.06; glow.scale.setScalar(1.3); grp.add(glow);
  const show = () => !!G.save && !S().nests[key] && (!def.quest || G.save.quest >= def.quest);
  spots.set(key, { kind: 'nest', egg, glow, gm, show, ph: Math.random() * 6 });
  A.interactables.push({ pos: new THREE.Vector3(x, y, z), r: 2.2, label: def.warm ? 'Take the warm egg' : 'Take the egg', cond: show, use: () => takeNest(key, def, from) });
  refreshViews();
}
// nests found per place, for the places built so far (Vael's regions, the blockout's maps)
export const nestProgress = () => [...nestSets].filter(([, keys]) => [...keys][0].startsWith('bo:') === !!BLOCKOUT).map(([name, keys]) => ({ name, total: keys.size, found: [...keys].filter((k) => S().nests[k]).length }));
export function addForage(A, parent, key, from, x, y, z) {
  const grp = new THREE.Group(); grp.position.set(x, y, z); parent.add(grp);
  for (const [bx, bz, s] of [[0, 0, 1.5], [0.6, 0.3, 1.1], [-0.5, 0.4, 1]]) { const b = new THREE.Mesh(bushGeo, bushMat); b.scale.set(s, s * 0.8, s); b.position.set(bx, s * 0.32, bz); grp.add(b); }
  const fruit = new THREE.Group(), fm = new THREE.MeshLambertMaterial({ color: FOOD[from].color }); grp.add(fruit);
  for (let i = 0; i < 9; i++) { const a = i * 2.3, r = 0.55 + (i % 3) * 0.12, m = new THREE.Mesh(berryGeo, fm); m.scale.setScalar(0.12); m.position.set(Math.cos(a) * r, 0.35 + (i % 4) * 0.14, Math.sin(a) * r); fruit.add(m); }
  const show = () => !!G.save && !S().picked[key];
  spots.set(key, { kind: 'forage', fruit, show });
  A.interactables.push({ pos: new THREE.Vector3(x, y, z), r: 2.2, label: `Gather ${FOOD[from].name}`, cond: show, use: () => gather(key, from) });
  refreshViews();
}

// ---------------------------------------------------------------- the Kith pen
export function releaseEgg(id) {
  const ev = S(), i = ev.pen.findIndex((e) => e.id === id); if (i < 0) return;
  ev.pen.splice(i, 1); refreshViews(); save();
}
export const penLabel = () => (S().pen.some(isReady) ? 'Hatch the eggs in the Kith pen' : 'Look in the Kith pen');
// visiting the pen: hatch whatever is ready, then show the nests
export function openPen() { if (!hatchReady(() => G.ui.penMenu())) G.ui.penMenu(); }
// every ready egg hatches, one scene each (resting at a Waystone, visiting the pen); returns how many
export function hatchReady(then) {
  const ready = S().pen.filter(isReady);
  ready.forEach((e, i) => hatchScene(e, hatch(e), i === ready.length - 1 ? then : null));
  return ready.length;
}

// ---------------------------------------------------------------- Pip's crates
const round5 = (v) => Math.round(v / 5) * 5;
export const openRegions = () => ORDER.filter((b) => b === 'meadow' || G.save.shrines[VEIL_REQ[b]]);
export function marketStock() {
  const ev = S();
  if (!ev.stock || Array.isArray(ev.stock)) {
    // regions open so far; the newest one is twice as likely
    const open = openRegions(), list = open.map((b, i) => [b, i === open.length - 1 && i > 0 ? 2 : 1]);
    ev.stock = { hearth: 1, eggs: Array.from({ length: EGG.stock }, () => { const r = rollEgg(weighted(list), EGG.lean.market); return { ...r, price: round5(EGG.price[r.tier] * (1 + EGG.markup * ORDER.indexOf(r.from))), sold: false }; }) };
  }
  return ev.stock;
}
export function buyEgg(i) {
  const s = G.save, o = marketStock().eggs[i]; if (!o || o.sold || s.motes < o.price) return false;
  s.motes -= o.price; o.sold = true; home(newEgg(o, 'bought')); save(); return true;
}
export function buyFood(from, n = 3) {
  const s = G.save, have = s.eggs.food[from] || 0, k = Math.min(n, EGG.pantry - have), cost = k * EGG.foodPrice;
  if (k <= 0 || s.motes < cost) return 0; s.motes -= cost; s.eggs.food[from] = have + k; save(); return k;
}
export function buyHearth() {
  const s = G.save, st = marketStock(); if (!st.hearth || s.motes < EGG.hearthPrice) return false;
  s.motes -= EGG.hearthPrice; st.hearth--; s.eggs.items.hearth = (s.eggs.items.hearth || 0) + 1; save(); return true;
}
export function restockMarket() { if (G.save && G.save.eggs) G.save.eggs.stock = null; }
export function addItem(id, n = 1) { const it = S().items; it[id] = (it[id] || 0) + n; }

// ---------------------------------------------------------------- every frame: steps, and things that move
let lx = null, lz = 0;
export function eggTick(dt, t) {
  const s = G.save, p = G.player;
  if (!s || !s.eggs || !p || G.mode !== 'play' || p.dead) { lx = null; return; }
  if (lx !== null) { const d = Math.hypot(p.pos.x - lx, p.pos.z - lz); if (d < 1.5) s.eggs.walk += d / EGG.stride; }   // bigger jumps are travel, not walking
  lx = p.pos.x; lz = p.pos.z;
  for (const sp of spots.values()) if (sp.kind === 'nest' && sp.egg.visible) { sp.egg.rotation.z = Math.sin(t * 2.2 + sp.ph) * 0.12; sp.gm.opacity = 0.3 + 0.15 * Math.sin(t * 3 + sp.ph); }
  for (const k in views) views[k].tick(t);
}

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
export function makePen(key, parent, cx, cz, ground) {
  const spotsXZ = [];
  for (let i = 0; i < EGG.nests; i++) { const inner = i < 4, a = inner ? i / 4 * Math.PI * 2 + 0.6 : (i - 4) / 8 * Math.PI * 2, r = inner ? 0.95 : 2.05; spotsXZ.push([Math.cos(a) * r, Math.sin(a) * r]); }
  for (const [x, z] of spotsXZ) { const n = new THREE.Mesh(nestGeo, nestMat); n.rotation.x = Math.PI / 2; n.position.set(x, ground(cx + x, cz + z) + 0.08, z); parent.add(n); }
  const eggs = new THREE.Group(); parent.add(eggs); let shown = [];
  const v = {
    refresh() {
      while (eggs.children.length) { const c = eggs.children.pop(); c.traverse((o) => o.material && o.material !== nestMat && o.material.dispose()); }
      const list = (G.save && G.save.eggs && G.save.eggs.pen) || [];
      shown = list.slice(0, EGG.nests).map((e, i) => { const [x, z] = spotsXZ[i], m = eggMesh(e, 1.05); m.position.set(x, ground(cx + x, cz + z) + 0.02, z); m.rotation.set(0.12, i * 1.7, 0.08); eggs.add(m); return { e, m }; });
    },
    // eggs that are ready to hatch rock in their nests
    tick(t) { for (const { e, m } of shown) { const r = isReady(e); m.rotation.z = r ? Math.sin(t * 9 + e.id) * 0.25 : 0.08; } },
  };
  views[key] = v; v.refresh(); return v;
}
// redraw every pen, nest and bush (after the save changes)
export function refreshViews() {
  for (const k in views) views[k].refresh();
  for (const sp of spots.values()) { const on = sp.show(); if (sp.kind === 'nest') { sp.egg.visible = on; sp.glow.visible = on; } else sp.fruit.visible = on; }
}
export const refreshPens = refreshViews;
