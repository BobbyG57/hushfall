// Plays the blockout of the crafted map: builds a map when you walk into it, keeps what you solved
// while the page is open (reloading resets every puzzle), and lends Kith for the element puzzles.
import * as THREE from 'three';
import { G } from '../state.js';
import { cut } from '../cutscene.js';
import { KITH, EL, kithName } from '../data.js';
import { addKith, partyMax, summonActive } from '../kith.js';
import { audio } from '../audio.js';
import { MAPS } from './maps.js';
import { paint, CS } from './grid.js';
import { makeArea } from './area.js';

const painted = {}, state = {};
const mapOf = (id) => (painted[id] ||= paint({ id, ...MAPS[id] }));

function create(id, spawn) {
  const m = mapOf(id), A = makeArea(m, (state[id] ||= {}), blockout);
  const s = m.spawns[spawn] || m.spawns.start || Object.values(m.spawns)[0], x = (s.x + 0.5) * CS, z = (s.z + 0.5) * CS;
  A.checkpoint = { x, z };
  return { A, x, z, yaw: s.yaw };
}

// The first time you arrive in a map, the camera leaves you, swings over to the map's focus (its goal, or
// the lock you will need a key for) with a line about it, then comes back. A map sets it with
// focus: { x, z, h, text } in cells (maps.js). Seen once per save.
function arrival(A, id) {
  const f = A.m.focus, s = G.save; if (!f || s.tips['look' + id]) return; s.tips['look' + id] = 1;
  const p = G.player, fx = (f.x + 0.5) * CS, fz = (f.z + 0.5) * CS, target = new THREE.Vector3(fx, A.heightAt(fx, fz) + (f.h || 1.5), fz);
  const dx = fx - p.pos.x, dz = fz - p.pos.z, d = Math.hypot(dx, dz) || 1, ux = dx / d, uz = dz / d, reach = Math.min(d * 0.35, 16);
  const behind = new THREE.Vector3(p.pos.x - ux * 6, p.pos.y + 4.5, p.pos.z - uz * 6), hero = new THREE.Vector3(p.pos.x, p.pos.y + 1.4, p.pos.z);
  const over = new THREE.Vector3(p.pos.x + ux * reach - uz * 4, p.pos.y + 7 + d * 0.05, p.pos.z + uz * reach + ux * 4);
  cut.play([{ shot: { pos: behind, look: hero }, t: 0 }, { shot: { pos: over, look: target }, t: 1.8 }, { card: { sub: f.text }, t: 2.6 }]);
}

export const blockout = {
  maps: MAPS,
  // the first map, straight from the title screen
  begin(id) {
    const { A, x, z, yaw } = create(MAPS[id] ? id : 'hub', 'start');
    G.game.enterArea(A, x, z, yaw); this.banner(A); arrival(A, MAPS[id] ? id : 'hub');
  },
  // said once per blockout save, after the title screen has gone
  intro() {
    if (!G.save.tips.blockout) { G.save.tips.blockout = 1; G.ui.say([
      ['Blockout', 'This is a greybox of the crafted map: Lanternrest as a hub, five short transition maps, Emberridge split into three, and a small interior.'],
      ['Blockout', 'Yellow ? posts explain the idea behind each place. Puzzles react to your blade: its element comes from the Kith beside you.'],
      ['Blockout', 'The roost in Oona\'s grove lends you a Kith of each element. This mode keeps its own save, so your real journey is untouched.'],
    ]); }
  },
  go(id, spawn) {
    if (!MAPS[id]) return;
    G.game.travelTo(() => { const { A, x, z, yaw } = create(id, spawn); G.game.enterArea(A, x, z, yaw); this.banner(A); audio.sfx('gate', 0.6); arrival(A, id); });
  },
  banner(A) { G.ui.banner(A.m.name, A.m.sub, 3.8); },
  // a designer's tool: put a Kith of this element beside you, joining the party if needed
  borrow(el) {
    const s = G.save; let k = s.kith.find((x) => KITH[x.species].el === el);
    if (!k) { const sp = { ember: 'cinderpup', tide: 'puddlefin', storm: 'voltkit', verdant: 'mossling', gloam: 'duskmoth' }[el]; k = addKith(sp, Math.max(3, s.level)).k; }
    if (!s.party.includes(k.id)) { if (s.party.length < partyMax()) s.party.push(k.id); else s.party[Math.min(s.active, s.party.length - 1)] = k.id; }
    s.active = s.party.indexOf(k.id); summonActive(); G.game.save();
    G.ui.toast(`${kithName(k)} walks beside you. Your blade is ${EL[el].name} now.`, 'gold', 3.5);
  },
};
