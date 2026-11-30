// Plays the blockout of the crafted map: builds a map when you walk into it, keeps what you solved
// while the page is open (reloading resets every puzzle), and lends Kith for the element puzzles.
import { G } from '../state.js';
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

export const blockout = {
  maps: MAPS,
  // the first map, straight from the title screen
  begin(id) {
    const { A, x, z, yaw } = create(MAPS[id] ? id : 'hub', 'start');
    G.game.enterArea(A, x, z, yaw); this.banner(A);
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
    G.game.travelTo(() => { const { A, x, z, yaw } = create(id, spawn); G.game.enterArea(A, x, z, yaw); this.banner(A); audio.sfx('gate', 0.6); });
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
