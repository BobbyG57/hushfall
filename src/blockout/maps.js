// The crafted map, blocked out. Each map is painted on a grid of 2 x 2 unit cells (grid.js) and is
// meant to be a few minutes of play with one idea of its own. WORLD_DESIGN.md explains the plan.
//
// Cell characters that mean the same on every map:
//   ' ' nothing (out of bounds)    '.' ground          ':' road at ground level
//   '1'..'9' raised ground, that many units up (one unit is a hop, two is a full jump, three needs the double jump)
//   '/' ramp (slopes between the ground at its two ends)   '#' wall          'M' cliff
//   'T' tree   '~' deep water   ',' shallow water   '=' boardwalk   '^' lava (hurts, throws you back)
// Every other character is one of the map's own `keys` (exits, gates, brambles...). Objects that sit on
// a single spot (notes, NPCs, levers, crates...) are placed with p.obj(type, x, z) in cell coordinates.
//
// Puzzle pieces and what wakes them (your blade takes the element of the Kith beside you):
//   bramble: Ember burns it      firewall: Tide puts it out    conduit: Storm powers it (raises a bridge)
//   seed: Verdant wakes it (grows a vine ramp)   brazier: Ember lights it   lantern: any strike, for a while
//   pedestal: its own element   crack: a heavy attack   cool: Tide cools lava into stone, a stride at a time
//   plate: held down by you or a crate   block: a crate you push by walking into it (it sinks into deep water)
//   gate / fog / bridge / vine: open or appear when everything in their `need` list is on
const PI = Math.PI, E = PI / 2;

const NOTE = 'note';
export const MAPS = {
  // ---------------------------------------------------------------- the hub
  hub: {
    name: 'Lanternrest', sub: 'The hub: every road starts at the Lantern Tree', size: [48, 40], palette: 'meadow', seed: 11, lvl: 2,
    keys: {
      n: { type: 'exit', to: 'north', spawn: 'fromHub', label: 'Windstair Foot, to Stormreach' },
      e: { type: 'exit', to: 'east', spawn: 'fromHub', label: 'Cinderwalk, to Emberridge' },
      s: { type: 'exit', to: 'south', spawn: 'fromHub', label: 'Reedmouth, to Mirrormere' },
      w: { type: 'exit', to: 'west', spawn: 'fromHub', label: 'Duskhedge, to Gloamwood' },
      o: { type: 'exit', to: 'stones', spawn: 'fromHub', label: 'The Old Stones, to the Shrine of Roots' },
      '|': { type: 'post' },
      h: { type: 'house', name: "Maren's house", roof: 0x6a4a8a },
      i: { type: 'house', name: "Wren's house", roof: 0x3a8a8a },
      H: { type: 'hut' }, F: { type: 'forge' }, P: { type: 'stall' }, f: { type: 'fence' },
    },
    paint(p) {
      p.fill('.'); p.border(2, 0.45);
      p.scatter('T', 9, 19, 3, 28, 11); p.scatter('T', 16, 26, 27, 45, 37); p.scatter('T', 6, 36, 11, 45, 17);
      // the Lantern Tree on its mound, with a ring road round it
      p.frame(18, 14, 29, 25, ':'); p.rect(20, 16, 27, 23, '1');
      p.rect(23, 15, 24, 15, '/'); p.rect(23, 24, 24, 24, '/'); p.rect(19, 19, 19, 20, '/'); p.rect(28, 19, 28, 20, '/');
      // five roads out, each through a gate you can see from the tree
      p.rect(23, 0, 24, 13, ':'); p.rect(22, 0, 25, 2, ':'); p.rect(22, 0, 25, 0, 'n');
      p.rect(23, 26, 24, 39, ':'); p.rect(22, 37, 25, 39, ':'); p.rect(22, 39, 25, 39, 's');
      p.rect(30, 19, 47, 20, ':'); p.rect(45, 18, 47, 21, ':'); p.rect(47, 18, 47, 21, 'e');
      p.rect(0, 19, 17, 20, ':'); p.rect(0, 18, 2, 21, ':'); p.rect(0, 18, 0, 21, 'w');
      p.path([[18, 14], [12, 12], [6, 7], [5, 2], [5, 0]], 2, ':'); p.rect(4, 0, 6, 0, 'o');
      for (const [x, z] of [[21, 1], [26, 1], [21, 38], [26, 38], [46, 17], [46, 22], [1, 17], [1, 22], [3, 1], [7, 1]]) p.put(x, z, '|');
      // houses: Maren's and Wren's open in place (the roof lifts); the others are solid
      p.house(12, 5, 18, 10, 'h', 's', 15); p.house(29, 5, 35, 10, 'i', 's', 32);
      p.rect(38, 6, 41, 9, 'H'); p.rect(31, 27, 34, 30, 'H'); p.rect(38, 30, 41, 33, 'H'); p.rect(38, 23, 41, 26, 'H'); p.rect(16, 31, 19, 34, 'H');
      p.rect(4, 13, 5, 14, 'F'); p.rect(37, 14, 39, 15, 'P');
      p.frame(3, 27, 13, 36, 'f'); p.rect(7, 27, 9, 27, '.');

      p.obj('bigtree', 23.5, 19.5);
      p.obj('npc', 26, 22, { name: 'Elder Maren', look: 'elder', lines: ['Every road out of Lanternrest is short now, Wren, and every one has a gate you can see from here.', 'Walk one. Come back. The Tree will still be here.'] });
      p.obj('npc', 7, 15, { name: 'Brannoc', look: 'smith', lines: ['Dummies are for swinging at. Try one with a Kith beside you: the blade takes its colour, and so does whatever you hit.'] });
      p.obj('npc', 38, 17, { name: 'Pip', look: 'merchant', menu: 'market', lines: ['Rumour says the east road is on fire, the south road is under water, and the north road goes straight up. Lovely.', 'Eggs! Fresh Kith eggs, from every road I can still walk. I restock whenever you rest.'] });
      p.obj('npc', 8, 30, { name: 'Keeper Oona', look: 'keeper', menu: 'keeper', lines: ['A Kith is a friend first, child. But out there it is also a key. The roost will lend you one of each, while you learn the roads.', 'Bring me any eggs you find. The pen keeps them warm.'] });
      p.obj('pen', 5, 30); p.obj('forage', 10, 25, { id: 'f1' });
      p.obj('dummy', 9, 12); p.obj('dummy', 11, 15); p.obj('dummy', 9, 17); p.obj('dummy', 13, 16, { shield: true });
      p.obj('way', 33, 16); p.obj('well', 15, 23);
      p.obj('roost', 5, 34, { el: 'ember' }); p.obj('roost', 7, 34, { el: 'tide' }); p.obj('roost', 9, 34, { el: 'storm' }); p.obj('roost', 11, 34, { el: 'verdant' });
      p.obj('chest', 33, 7, { label: "Wren's keepsake", reward: 'a wooden practice sword (a story item: something to find in your own home)' });

      p.obj(NOTE, 21, 22, { title: 'The hub', lines: [
        'Lanternrest is the hub. In the crafted map it is small and dense: you cross it in about fifteen seconds, and everything you need between chapters is here.',
        'Five roads leave it, each through a gate you can see from the Lantern Tree. Every gate opens onto a short transition map, and only then the biome itself.',
        'These maps are greyboxes. Colour says what a thing is, floating labels say what it is for, and the yellow ? posts explain the idea. Walk any road out.'] });
      p.obj(NOTE, 21, 4, { title: 'North gate', lines: ['Windstair Foot: switchbacks up a cliff, a vine that grows for a Verdant Kith, and an updraft. Chapter 4, Stormreach.'] });
      p.obj(NOTE, 44, 16, { title: 'East gate', lines: ['Cinderwalk: the meadow dries into ash. Hot springs, the first Brute, Hush-fire that only Tide puts out, then the veil. Chapter 2, Emberridge. Emberridge itself is blocked out too, as three maps.'] });
      p.obj(NOTE, 21, 36, { title: 'South gate', lines: ['Reedmouth: reeds and boardwalks. The first Warder, a drawbridge that wants a Storm jolt, and crates to push into the water. Chapter 3, Mirrormere.'] });
      p.obj(NOTE, 3, 16, { title: 'West gate', lines: ['Duskhedge: the light fails. Lanterns hold back the Hush fog, and the last lock asks for every element. Chapter 5, Gloamwood.'] });
      p.obj(NOTE, 8, 3, { title: 'Old Stones road', lines: ['The Old Stones: chapter 1\'s wild ground and the Shrine of Roots. Burn the brambles with Ember for the short way up, or fight round the long way.'] });
      p.obj(NOTE, 14, 7, { title: 'Walk-in houses', lines: [
        'Small buildings open in place. Walk through the door and the roof lifts away, so the camera never cuts and nothing loads.',
        'Bigger places (the kiln in Cinderwalk, every shrine, caves) are their own small interior maps behind a door.'] });
      p.obj(NOTE, 10, 32, { title: 'Kith eggs', lines: [
        'Kith come from eggs. Every map has nests (some in the open, the rarer ones past a puzzle or up a ledge), beaten monsters sometimes leave one, and Pip sells a few.',
        'The shell shows the region (its colours) and how rare the Kith is (plain, speckled, shimmering), not which Kith is inside. A found egg goes straight to this pen.',
        'Each egg has a recipe: steps walked since you found it, a little food from its home (given here; bushes refill when you rest), and for shimmering eggs a Hearth Stone and its region\'s shrine restored. Warm eggs are ready at once. Ready eggs hatch, in a short scene, the next time you rest at a Waystone. A Kith you already have gives its experience to yours instead.'] });
      p.obj(NOTE, 12, 29, { title: 'Kith roost (blockout tool)', lines: [
        'Element puzzles need the right Kith beside you. These four pedestals lend you one of each element, so every map can be tried from the start.',
        'In the real game this would be your party: chosen at a Waystone before you set out, which makes picking a party part of the puzzle.'] });
      p.spawn('start', 23.5, 28, PI); p.spawn('fromNorth', 23.5, 3, 0); p.spawn('fromEast', 44, 19.5, -E); p.spawn('fromSouth', 23.5, 36, PI); p.spawn('fromWest', 3, 19.5, E); p.spawn('fromStones', 5, 3, 0);
    },
  },

  // ---------------------------------------------------------------- chapter 1: the meadow wilds
  stones: {
    name: 'The Old Stones', sub: 'Chapter 1: the meadow wilds and the Shrine of Roots', size: [40, 36], palette: 'meadow', seed: 23, lvl: 3,
    focus: { x: 7, z: 4, text: 'The Shrine of Roots waits on the plateau, three up. The short way is behind brambles.' },
    keys: {
      h: { type: 'exit', to: 'hub', spawn: 'fromStones', label: 'Lanternrest' },
      b: { type: 'bramble' },
      S: { type: 'hut', roof: 0x4e8f3a, tall: 5, label: 'Shrine of Roots' },
      k: { type: 'house', name: "Rootkeeper's hut", roof: 0x8a6a3a },
    },
    paint(p) {
      p.fill('.'); p.border(2, 0.5);
      p.scatter('T', 24, 16, 20, 37, 33); p.scatter('T', 8, 9, 14, 14, 21);
      p.road([[34, 35], [34, 27], [26, 22], [21, 14], [18, 7]], 2); p.road([[26, 22], [14, 19], [7, 15]], 2);
      // the raised meadow, home of the Kith grove
      p.rect(2, 22, 14, 33, '1'); p.rect(15, 26, 15, 27, '/');
      // the shrine plateau: three up, too high to jump until the double jump
      p.rect(2, 2, 15, 10, '3'); p.rect(5, 2, 9, 3, 'S');
      p.rect(13, 6, 15, 7, '/'); p.rect(16, 6, 16, 7, 'b');    // the short way up, behind brambles
      p.rect(4, 11, 7, 15, '.'); p.rect(5, 11, 6, 13, '/');     // the long way up, past the camp
      p.house(26, 4, 32, 9, 'k', 's', 29);
      p.rect(35, 12, 36, 13, '3');                               // a pillar you cannot climb yet
      p.rect(33, 35, 35, 35, 'h');

      p.obj('shrine', 7, 4, { name: 'Shrine of Roots', lines: [
        'The door leads into the existing shrine rooms.',
        'Proposal: give every shrine one or two puzzle rooms between the fights, using the element its region taught. Here, roots that only burn for an Ember blade.'] });
      for (let k = 0; k < 8; k++) p.obj('post', 24 + Math.cos(k * PI / 4) * 4, 17 + Math.sin(k * PI / 4) * 4, { stone: true });
      p.obj('camp', 7, 17, { list: ['husk', 'husk', 'skitter', 'spitter'], lvl: 3 });
      p.obj('nest', 8, 27, { id: 'n1', tier: 1 }); p.obj('forage', 11, 30, { id: 'f1' });   // the grove's nest, in the open
      p.obj('nest', 12, 5, { id: 'n2', tier: 2 });                                          // on the plateau, past the brambles
      p.obj(NOTE, 12, 24, { title: 'Nests', lines: ['Kith hatch from eggs. The grove\'s nest sits in the open; a rarer one waits on the plateau, the short way past the brambles. Every map should have a nest you can see before you can reach it.'] });
      p.obj('shard', 35.5, 12.5, { label: 'Echo Shard: needs the double jump' });
      p.obj(NOTE, 31, 31, { title: 'The Old Stones', lines: [
        'Chapter 1\'s wild ground, between Lanternrest and the Shrine of Roots. One map, about a minute across.',
        'Three ideas live here: a landmark you see from the start (the stone ring), two ways to the same goal, and a reward you can see but cannot reach yet.'] });
      p.obj(NOTE, 18, 9, { title: 'Two ways up', lines: [
        'The brambles hide the short way. Strike them with an Ember Kith beside you and they burn. That is what Brannoc\'s warm Cinderpup egg is for, and Oona\'s hint.',
        'No Ember? The long way goes round past a Husk camp to the south ramp. Same goal: a fight instead of a key.'] });
      p.obj(NOTE, 33, 15, { title: 'Come back later', lines: ['A shard on a pillar three up. You can see it from the road but you cannot reach it until the Tidewalker Pearl in chapter 3. Every map should have one of these.'] });
      p.obj(NOTE, 14, 3, { title: 'One way down', lines: ['Drop off the east edge of the plateau and you are back on the road in a second. You cannot climb it, so it only works as a way home.'] });
      p.obj(NOTE, 27, 5, { title: 'A room with a story', lines: ['Small houses are where the world tells its story: a diary, a memory, a villager. In this style they cost almost nothing to build.'] });
      p.spawn('fromHub', 34, 32, PI);
    },
  },

  // ---------------------------------------------------------------- east: the transition to Emberridge
  east: {
    name: 'Cinderwalk', sub: 'Transition: the meadow dries into ash', size: [64, 30], palette: 'meadow', blend: { to: 'ember', axis: 'x', a: 0.15, b: 0.85 }, el: 'ember', seed: 31, lvl: 6,
    focus: { x: 48, z: 14, text: 'Hush-fire fills the narrows, the only road on. Wood does not stop it.' },
    keys: {
      h: { type: 'exit', to: 'hub', spawn: 'fromEast', label: 'Lanternrest' },
      x: { type: 'exit', to: 'ember1', spawn: 'fromEast', label: 'Emberridge: Ashfoot' },
      c: { type: 'house', name: "Tamsin's hut", roof: 0x8a5a3a },
      K: { type: 'kilnwall', label: 'The old kiln' },
      B: { type: 'bramble' }, F: { type: 'firewall' }, V: { type: 'veil', shrine: 'roots' },
    },
    paint(p) {
      p.fill('.'); p.border(2, 0.4);
      p.scatter('T', 12, 3, 3, 12, 26); p.scatter('T', 20, 13, 3, 30, 26); p.scatter('T', 7, 31, 17, 44, 26);
      p.road([[0, 15], [10, 15], [16, 12], [26, 12], [32, 16], [44, 16], [50, 14], [62, 14]], 2);
      p.rect(0, 14, 0, 16, 'h');
      // the narrows: Hush-fire fills the only way through
      p.rect(46, 2, 50, 11, 'M'); p.rect(46, 17, 50, 27, 'M'); p.rect(48, 12, 48, 16, 'F');
      // the crest, the veil and the way on
      p.rect(51, 2, 63, 10, 'M'); p.rect(51, 18, 63, 27, 'M'); p.rect(56, 17, 63, 17, 'M');
      p.rect(54, 12, 55, 15, '/'); p.rect(56, 11, 58, 16, '2'); p.rect(59, 12, 60, 15, '/');
      p.rect(61, 11, 61, 16, 'V'); p.rect(62, 11, 62, 16, '.'); p.rect(63, 11, 63, 16, 'x');
      // Tamsin's hut, the kiln, and a high ledge behind more brambles
      p.house(17, 3, 23, 8, 'c', 's', 20); p.rect(26, 3, 30, 7, 'K');
      p.rect(33, 3, 44, 6, '3'); p.rect(33, 7, 34, 9, '/'); p.rect(32, 10, 35, 10, '.'); p.rect(36, 3, 36, 6, 'B');
      // the hot springs
      p.disc(35, 21, 2.2, ','); p.disc(39.5, 23, 1.5, ',');

      p.obj('npc', 24, 10, { name: 'Tamsin, charcoal burner', look: { body: 0x5a4a3a, head: 0xd8b090, limb: 0x4a3a2a, accent: 0x2a2420, hood: 0x3a3028 }, lines: [
        'Road\'s on fire past the springs. Not real fire. Hush-fire. It does not burn wood, and wood does not stop it.',
        'Only thing that ever put it out was water. Water Kith nest in the springs, and their eggs come out warm. Get one hatched at Oona\'s pen and bring it back.'] });
      p.obj('door', 28, 8, { to: 'kiln', spawn: 'fromEast', label: 'Enter the old kiln' });
      p.obj('chest', 43, 4, { label: 'Ledge chest', reward: 'an Echo Shard' });
      p.obj('nest', 37, 22, { id: 'n1', warm: true, table: [['puddlefin', 70], ['shellgar', 30]], from: 'tide' });   // the counter, warm
      p.obj('forage', 40, 20, { id: 'f1' }); p.obj('nest', 40, 4, { id: 'n2', tier: 2 });
      p.obj('way', 33, 13, { id: 'w0', name: 'Hot Springs' });   // rest here and the warm egg hatches, before the narrows                            // a rarer nest on the bramble ledge
      p.obj('camp', 42, 15, { list: ['brute'], lvl: 6 });
      p.obj('way', 52, 13, { name: 'Emberridge Gate' });
      p.obj(NOTE, 4, 12, { title: 'Cinderwalk', lines: [
        'A transition map: about thirty seconds of walking from the meadow to the mountain, with something to do on the way. Ground, trees and sky shift from meadow to ash as you go east.',
        'It holds the first half of the chapter rhythm: arrive (Tamsin), learn (the first Brute, alone), prepare (a warm Tide egg at the springs). The real fights and the shrine come after the veil.'] });
      p.obj(NOTE, 31, 9, { title: 'A door, not a hole', lines: ['The kiln is a building you enter. It loads as its own small map: three rooms with a crate, two braziers and a lever shortcut. A small dungeon with a real reward.'] });
      p.obj(NOTE, 32, 18, { title: 'Prepare', lines: ['Tide beats Ember. A warm Tide egg waits in a nest at the springs, right before the only road on. It goes straight to Oona\'s pen, and resting at the Hot Springs Waystone hatches it. No trip home.'] });
      p.obj(NOTE, 39, 12, { title: 'Learn', lines: ['The first Brute stands alone on the road. Its tip teaches parrying before Brutes come in packs.'] });
      p.obj(NOTE, 45, 12, { title: 'Hush-fire', lines: [
        'Hush-fire fills the narrows. Only a Tide blade puts it out: your Kith\'s element used on the world, not just on enemies.',
        'This is a hard gate on purpose. If that feels too strict, a longer path round would make it optional.'] });
      p.obj(NOTE, 57, 12, { title: 'Vista', lines: ['From the crest the road drops toward the volcano. The next map should always show itself before you reach it.'] });
      p.obj(NOTE, 31, 10, { title: 'Old tricks', lines: ['Brambles again, now on a side path up a ledge. What chapter 1 taught as a key is reused here for a bonus.'] });
      p.spawn('fromHub', 2, 15, E); p.spawn('fromKiln', 28, 9, 0); p.spawn('fromEmber', 62, 13.5, -E);
    },
  },

  // ---------------------------------------------------------------- an interior: the old kiln
  kiln: {
    name: 'The Old Kiln', sub: 'An interior: three rooms behind one door', size: [26, 36], palette: 'interior', interior: true, el: 'ember', seed: 5, lvl: 5,
    keys: {
      x: { type: 'exit', to: 'east', spawn: 'fromKiln', label: 'Back outside' },
      g: { type: 'gate', need: 'p1', label: 'Held open by the plate' },
      G: { type: 'gate', need: 'e1,e2', latch: true, label: 'Opens when both braziers burn' },
      L: { type: 'gate', need: 'lever', latch: true, label: 'Opens from the other side' },
      b: { type: 'bramble' },
    },
    paint(p) {
      p.fill(' ');
      const room = (x0, z0, x1, z1) => { p.rect(x0, z0, x1, z1, '#'); p.rect(x0 + 1, z0 + 1, x1 - 1, z1 - 1, '.'); };
      const hall = (x0, z0, x1, z1) => { p.rect(x0 - 1, z0, x1 + 1, z1, '#'); p.rect(x0, z0, x1, z1, '.'); };
      room(5, 25, 20, 33); room(5, 12, 20, 21); room(5, 1, 20, 9);
      hall(12, 21, 13, 25); p.rect(12, 23, 13, 23, 'g');
      hall(12, 9, 13, 12); p.rect(12, 10, 13, 10, 'G');
      p.rect(1, 15, 5, 19, '#'); p.rect(2, 16, 4, 18, '.'); p.rect(5, 16, 5, 18, 'b');      // an alcove behind brambles
      p.rect(21, 3, 24, 30, '#'); p.rect(22, 4, 23, 29, '.'); p.rect(20, 28, 21, 29, '.'); p.rect(20, 4, 21, 5, 'L');   // the loop back
      p.rect(12, 33, 13, 33, 'x');

      p.obj('block', 9, 29, { id: 'k1' }); p.obj('plate', 15, 26, { id: 'p1' });   // against the wall, so a crate pushed north always stops on it
      p.obj('brazier', 8, 14, { id: 'e1' }); p.obj('brazier', 17, 14, { id: 'e2' });
      p.obj('camp', 12, 17, { list: ['husk', 'husk', 'skitter'], lvl: 5 });
      p.obj('chest', 3, 17, { label: 'Alcove chest', reward: '120 motes' }); p.obj('nest', 2, 18, { id: 'n1', tier: 2 });   // behind the brambles
      p.obj('chest', 12.5, 3, { label: 'Kiln chest', reward: 'an Echo Shard' });
      p.obj('lever', 18, 5, { id: 'lever' });
      p.obj(NOTE, 7, 31, { title: 'Room 1: a crate', lines: ['Push the crate onto the plate. The plate only holds the gate while something sits on it, so standing on it yourself is not enough. If the crate gets stuck, step outside and come back.'] });
      p.obj(NOTE, 7, 19, { title: 'Room 2: fire and a fight', lines: ['Light both braziers with an Ember blade. Fights and puzzles share rooms: the Husks wake when you walk in, and the brambles hide a side alcove.'] });
      p.obj(NOTE, 7, 3, { title: 'Room 3: the loop', lines: ['The reward, and a lever. The lever opens a gate into the side passage that runs back down to the entrance, so next time you can walk straight here.'] });
      p.spawn('fromEast', 12.5, 31, PI);
    },
  },

  // ---------------------------------------------------------------- Emberridge, in three maps
  ember1: {
    name: 'Ashfoot', sub: 'Emberridge, map 1 of 3: the lower slopes', size: [52, 40], palette: 'ember', el: 'ember', seed: 41, lvl: 7,
    focus: { x: 21.5, z: 2, h: 2, text: 'The road to The Flows climbs three terraces.' },
    keys: {
      w: { type: 'exit', to: 'east', spawn: 'fromEmber', label: 'Cinderwalk' },
      n: { type: 'exit', to: 'ember2', spawn: 'fromAsh', label: 'The Flows' },
      G: { type: 'gate', need: 'lever', latch: true, label: 'Shortcut: opens from above' },
      C: { type: 'crack' },
    },
    paint(p) {
      p.fill('.'); p.border(2, 0.2);
      p.scatter('T', 12, 3, 19, 25, 37); p.scatter('T', 10, 30, 14, 49, 37);
      p.road([[0, 22], [10, 22], [18, 30], [27, 31], [32, 26], [38, 18], [37, 8], [30, 6], [22, 4]], 2);
      p.rect(0, 21, 0, 23, 'w');
      // terraces: one up in the east, three up in the north (too high to jump from the bottom)
      p.rect(28, 2, 49, 37, '1'); p.rect(8, 2, 34, 13, '3');
      p.rect(26, 29, 27, 33, '/'); p.rect(35, 6, 36, 9, '/');
      p.rect(20, 1, 23, 1, '3'); p.rect(20, 0, 23, 0, 'n');
      // the shortcut: a ramp from the top terrace straight down to the start, gated at the bottom
      p.rect(12, 14, 14, 17, '/'); p.rect(11, 14, 11, 17, '#'); p.rect(15, 14, 15, 17, '#'); p.rect(12, 18, 14, 18, 'G'); p.rect(11, 19, 15, 20, '.');
      // a cave in the terrace face, sealed by cracked stone
      p.rect(20, 10, 23, 12, '.'); p.rect(20, 13, 23, 13, 'C'); p.rect(19, 14, 24, 15, '.');
      // a lava thread across the bottom (bridged where the road crosses) and a pool of stepping stones up top
      p.path([[17, 15], [19, 24], [18, 39]], 1, '^', '.T'); p.swap(15, 27, 22, 33, '^', '=');
      p.rect(40, 26, 46, 30, '^'); p.rect(41, 28, 41, 28, '2'); p.rect(43, 27, 43, 27, '2'); p.rect(45, 29, 45, 29, '2');

      p.obj('lever', 13, 11, { id: 'lever' });
      p.obj('camp', 38, 22, { list: ['husk', 'husk', 'spitter'], lvl: 7 });
      p.obj('camp', 25, 7, { list: ['brute', 'skitter', 'skitter'], lvl: 8 });
      p.obj('nest', 6, 31, { id: 'n1', tier: 1 }); p.obj('forage', 8, 35, { id: 'f1' });
      p.obj('nest', 10, 4, { id: 'n2', tier: 3 });   // a shimmering egg at the top of the terraces
      p.obj('shard', 21.5, 11, { label: 'Echo Shard' }); p.obj('shard', 43, 27, { label: 'Echo Shard' });
      p.obj(NOTE, 4, 19, { title: 'Emberridge in three maps', lines: [
        'Each biome becomes three maps instead of one big region: Ashfoot (fights and exploring), The Flows (crossing the lava), the Crater (the shrine). A few minutes each, one idea each.',
        'Ashfoot\'s idea is height. Three levels of ground, and the road has to climb them.'] });
      p.obj(NOTE, 17, 20, { title: 'Opens from above', lines: ['This gate opens from the top terrace. Climb the long way once and pull the lever, and from then on the top is ten seconds from the start.'] });
      p.obj(NOTE, 25, 15, { title: 'Cracked stone', lines: ['A heavy attack breaks cracked stone. Secrets should ask for a move you already have, not an item you have to find first.'] });
      p.obj(NOTE, 14, 25, { title: 'Lava threads', lines: ['Thin lava you can hop. It hurts and throws you back to where you last stood, like the crater lake does today.'] });
      p.obj(NOTE, 39, 32, { title: 'Stepping stones', lines: ['A shard on the middle stone. Optional, and a little jumping practice before The Flows asks for it.'] });
      p.spawn('fromEast', 2, 22, E); p.spawn('fromFlows', 21.5, 3, 0);
    },
  },

  ember2: {
    name: 'The Flows', sub: 'Emberridge, map 2 of 3: a river of lava', size: [48, 36], palette: 'ember', el: 'ember', seed: 53, lvl: 8,
    focus: { x: 24, z: 16, text: 'A river of lava. Hop the stones in the west, or cool a path.' },
    keys: {
      s: { type: 'exit', to: 'ember1', spawn: 'fromFlows', label: 'Ashfoot' },
      n: { type: 'exit', to: 'ember3', spawn: 'fromFlows', label: 'The Crater' },
      c: { type: 'cool' },
    },
    paint(p) {
      p.fill('.'); p.border(2, 0.15);
      p.scatter('T', 10, 3, 22, 44, 33); p.scatter('T', 5, 3, 9, 44, 11);
      p.road([[24, 35], [24, 22]], 2); p.road([[24, 11], [31, 10], [31.5, 2]], 2);
      p.rect(23, 35, 25, 35, 's');
      // the river: far too wide to jump
      p.rect(2, 13, 45, 19, '^');
      // west: stepping stones, for good jumpers
      p.rect(5, 18, 6, 18, '1'); p.rect(6, 16, 7, 16, '1'); p.rect(5, 14, 6, 14, '1');
      // the middle: a channel a Tide blade cools into stone, one stride at a time
      p.rect(23, 13, 25, 19, 'c');
      // the north bank climbs toward the crater
      p.rect(2, 2, 45, 8, '2'); p.rect(30, 9, 32, 10, '/'); p.rect(30, 1, 33, 1, '2'); p.rect(30, 0, 33, 0, 'n');

      p.obj('camp', 36, 24, { list: ['spitter', 'spitter', 'husk', 'husk'], lvl: 8 });
      p.obj('camp', 14, 5, { list: ['E:husk', 'skitter', 'skitter'], lvl: 9 });
      p.obj('way', 12, 26, { name: 'The Flows' });
      p.obj('nest', 5, 11, { id: 'n1', tier: 2 }); p.obj('forage', 21, 30, { id: 'f1' });   // seen across the river, reached over the stones (or by cooling and walking round)
      p.obj(NOTE, 20, 24, { title: 'Two ways across', lines: [
        'The river is the whole map. Hop the stones in the west if you jump well, or walk straight over the middle by cooling the lava with a Tide blade, one stride at a time.',
        'Every region should let its counter element do something: Tide in Emberridge, Storm in Mirrormere, Verdant in Stormreach. Your counter Kith is a key as well as a weapon.'] });
      p.spawn('fromAsh', 24, 33, PI); p.spawn('fromCrater', 31.5, 3, 0);
    },
  },

  ember3: {
    name: 'The Crater', sub: 'Emberridge, map 3 of 3: the Shrine of Cinders', size: [44, 44], palette: 'ember', el: 'ember', seed: 67, lvl: 9,
    focus: { x: 21.5, z: 17, h: 3, text: 'The Shrine of Cinders, on its island in the lava lake.' },
    keys: {
      s: { type: 'exit', to: 'ember2', spawn: 'fromCrater', label: 'The Flows' },
      c: { type: 'cool' },
      S: { type: 'hut', roof: 0xff7a3c, tall: 5, label: 'Shrine of Cinders' },
    },
    paint(p) {
      p.fill('M');
      p.disc(21.5, 21.5, 19.5, '.');      // the rim road, inside the crater wall
      p.disc(21.5, 21.5, 15.5, '^');      // the lava lake
      p.disc(21.5, 19.5, 5, '.');         // the island
      p.rect(20, 25, 23, 37, '=');        // the causeway
      p.rect(20, 29, 23, 30, 'c');        // two strides of it are still molten
      p.rect(20, 38, 23, 43, '.'); p.rect(20, 43, 23, 43, 's');
      p.rect(19, 15, 24, 17, 'S');

      p.obj('shrine', 21.5, 18, { name: 'Shrine of Cinders', lines: [
        'The Shrine of Cinders, on its island. The door leads into the existing shrine rooms.',
        'The crater is a set piece, not a field: one ring road, one causeway, one door. Small enough to dress heavily. This is where the felt lava and wool smoke from the lookdev page would go.'] });
      p.obj('way', 31, 35, { name: 'The Crater' });
      p.obj('camp', 5, 18, { list: ['E:brute', 'spitter', 'spitter'], lvl: 9 });
      p.obj(NOTE, 25, 39, { title: 'The Crater', lines: ['The last two strides of the causeway are still molten: one more use of Tide right at the door, so you walk in with the counter Kith beside you.'] });
      p.spawn('fromFlows', 21.5, 41, PI);
    },
  },

  // ---------------------------------------------------------------- south: the transition to Mirrormere
  south: {
    name: 'Reedmouth', sub: 'Transition: reeds, boardwalks and slow water', size: [36, 60], palette: 'meadow', blend: { to: 'tide', axis: 'z', a: 0.12, b: 0.7 }, el: 'tide', seed: 71, lvl: 11,
    focus: { x: 18, z: 33, text: 'The drawbridge is up, and its winch crystal has gone dead.' },
    keys: {
      h: { type: 'exit', to: 'hub', spawn: 'fromSouth', label: 'Lanternrest' },
      x: { type: 'exit', to: null, label: 'Mirrormere', plan: 'Mirrormere would be three maps like Emberridge: the Shore, the Drowned Village, and the Mere Heart with the Shrine of Tides.' },
      f: { type: 'house', name: "The fisher's hut", roof: 0x2f7f8a },
      B: { type: 'bridge', need: 'c1' },
      V: { type: 'veil', shrine: 'cinders' },
    },
    paint(p) {
      p.fill('.'); p.border(2, 0.45);
      p.scatter('T', 14, 3, 3, 32, 9);
      p.road([[17.5, 0], [17.5, 13]], 2); p.rect(16, 0, 19, 0, 'h');
      p.path([[2, 11], [12, 12], [24, 10], [33, 12]], 2, ',');            // a stream you can wade
      // the marsh: deep water with islands, joined by boardwalks
      p.rect(2, 15, 33, 46, '~');
      p.rect(3, 21, 9, 28, '.');            // the crate island
      p.rect(3, 31, 7, 35, '.');            // the shard islet
      p.disc(25.5, 22, 4, '.');             // the fisher's island
      p.disc(17, 40, 4.5, '.');             // the last island before the shore
      p.swap(17, 14, 18, 47, '~', '=');     // the main boardwalk, straight south...
      p.rect(17, 33, 18, 34, 'B');          // ...broken where the drawbridge is up
      p.swap(19, 21, 22, 22, '~', '='); p.swap(10, 24, 16, 25, '~', '='); p.swap(19, 30, 20, 32, '~', '=');
      p.house(23, 19, 28, 24, 'f', 'w', 21);
      // the shore narrows to the veil
      p.scatter('T', 10, 3, 47, 32, 51);
      p.road([[17.5, 47], [17.5, 59]], 2);
      p.rect(2, 52, 13, 57, 'M'); p.rect(22, 52, 33, 57, 'M'); p.rect(14, 54, 21, 54, 'V'); p.rect(14, 55, 21, 59, '.'); p.rect(14, 59, 21, 59, 'x');

      p.obj('npc', 25, 21, { name: 'Fisher Ide', look: { body: 0x3a6a8a, head: 0xe0c0a0, limb: 0x2f5a74, accent: 0xffd24a, hood: 0x2a4a60 }, lines: [
        'Hit it hard, or get behind it! The shield thing on the boardwalk, I mean.',
        'The drawbridge? Its winch crystal went dead with the Hush. Give it a jolt, if you have anything that crackles. A Voltkit nested up by the stream; its egg is still warm.'] });
      p.obj('camp', 17.5, 27, { list: ['warder'], lvl: 11 });
      p.obj('conduit', 19.5, 31, { id: 'c1' });
      p.obj('block', 5, 26, { id: 'b1' }); p.obj('block', 7, 26, { id: 'b2' });
      p.obj('shard', 5, 33, { label: 'Echo Shard', via: 'two crates pushed into the water' });
      p.obj('nest', 7, 6, { id: 'n1', warm: true, sp: 'voltkit', from: 'storm' }); p.obj('forage', 15, 6, { id: 'f1' });   // the counter, warm
      p.obj('way', 21, 13, { id: 'w0', name: 'Reedmouth Stream' });
      p.obj('nest', 14, 42, { id: 'n2', tier: 2, from: 'tide' });   // off the boardwalk, on the far side of the last island
      p.obj('way', 15, 49, { name: 'Mirrormere Shore' });
      p.obj(NOTE, 20, 4, { title: 'Reedmouth', lines: [
        'The south road turns to boardwalk. With the camera looking down, water makes great level design: the paths are drawn right on the surface.',
        'Arrive, learn, prepare: the fisher\'s warning, the first Warder alone on a narrow walk, and a warm Voltkit egg by the stream for the drawbridge.'] });
      p.obj(NOTE, 8, 22, { title: 'Crates and water', lines: ['Push a crate into deep water and it becomes a stepping stone. Two crates make a path to the shard islet. If you get stuck, leave the map and come back: crates reset.'] });
      p.obj(NOTE, 20, 32, { title: 'The drawbridge', lines: ['A Storm jolt wakes the winch crystal and the bridge comes down. Storm beats Tide, so the shrine\'s counter is also the key that gets you there.'] });
      p.obj(NOTE, 20, 51, { title: 'Walking south', lines: ['This map runs toward the camera, so you see less of what is ahead. Maps that run south should stay narrow, or the camera could lean ahead in the direction you walk.'] });
      p.spawn('fromHub', 17.5, 3, 0);
    },
  },

  // ---------------------------------------------------------------- north: the transition to Stormreach
  north: {
    name: 'Windstair Foot', sub: 'Transition: switchbacks up to the storm', size: [40, 56], palette: 'meadow', blend: { to: 'storm', axis: '-z', a: 0.2, b: 0.75 }, el: 'storm', seed: 83, lvl: 16, levels: { C: 12 },
    focus: { x: 19, z: 31, h: 3, text: 'A bare cliff, and a seed pod at its foot.' },
    keys: {
      h: { type: 'exit', to: 'hub', spawn: 'fromNorth', label: 'Lanternrest' },
      x: { type: 'exit', to: null, label: 'Stormreach', plan: 'Stormreach would be three maps: the Stair, the Spires (updrafts between rock towers), and the Summit with the Shrine of Gales.' },
      v: { type: 'vine', need: 's1' }, u: { type: 'updraft' }, V: { type: 'veil', shrine: 'tides' },
    },
    paint(p) {
      p.fill('.'); p.border(2, 0.4);
      p.scatter('T', 14, 3, 44, 36, 53);
      p.road([[19.5, 55], [19.5, 47], [31, 46]], 2); p.rect(18, 55, 21, 55, 'h');
      // terraces four up each: too high for any jump, so the ramps decide the route
      p.rect(2, 30, 37, 41, '4'); p.rect(2, 18, 37, 29, '8'); p.rect(2, 2, 37, 17, 'C');
      p.rect(30, 42, 32, 44, '/'); p.rect(5, 30, 7, 32, '/'); p.rect(30, 18, 32, 20, '/');   // east, west, east
      p.rect(18, 30, 20, 32, 'v');                                                         // the vine, straight up the middle
      p.rect(2, 24, 3, 25, 'C'); p.rect(5, 24, 5, 25, 'u');                                // a pillar only the wind reaches
      // the top: the pass narrows to the veil
      p.rect(2, 2, 13, 9, 'M'); p.rect(26, 2, 37, 9, 'M'); p.rect(14, 4, 25, 4, 'V'); p.rect(14, 0, 25, 3, 'C'); p.rect(14, 0, 25, 0, 'x');

      p.obj('seed', 19, 34, { id: 's1' });
      p.obj('camp', 17, 24, { list: ['wraith'], lvl: 16 });
      p.obj('nest', 28, 36, { id: 'n1', warm: true, sp: 'thornback', from: 'meadow' }); p.obj('forage', 34, 26, { id: 'f1' });   // the counter, warm
      p.obj('way', 33, 38, { id: 'w0', name: 'First Terrace' });
      p.obj('nest', 36, 15, { id: 'n2', tier: 3 });   // a shimmering egg at the summit
      p.obj('way', 20, 12, { name: 'Stormreach Stair' });
      p.obj('shard', 2.5, 24.5, { label: 'Echo Shard: ride the updraft' });
      p.obj('chest', 35, 13, { label: 'Summit chest', reward: '300 motes' });
      p.obj(NOTE, 23, 50, { title: 'Windstair Foot', lines: [
        'The north road climbs. Each terrace is four up, too high for any jump, so the ramps set the route: east, west, east. Each turn shows you the next terrace above.',
        'Arrive, learn, prepare: a warm Verdant egg waits on the first terrace, and the first Wraith waits alone on the second.'] });
      p.obj(NOTE, 22, 35, { title: 'Verdant vine', lines: ['Strike the seed pod with a Verdant blade and a vine climbs the cliff: a straight way up the middle instead of the long switchback west.'] });
      p.obj(NOTE, 7, 26, { title: 'Updraft', lines: ['A traversal toy for Stormreach: the wind throws you up to a ledge no jump reaches. Stormreach itself would build whole maps out of these.'] });
      p.spawn('fromHub', 19.5, 52, PI);
    },
  },

  // ---------------------------------------------------------------- west: the transition to Gloamwood
  west: {
    name: 'Duskhedge', sub: 'Transition: the light fails at the edge of Gloamwood', size: [60, 34], palette: 'meadow', blend: { to: 'gloam', axis: '-x', a: 0.15, b: 0.8 }, el: 'gloam', seed: 97, lvl: 21,
    focus: { x: 23, z: 17, h: 2, text: 'Hush fog seals the road west.' },
    keys: {
      h: { type: 'exit', to: 'hub', spawn: 'fromWest', label: 'Lanternrest' },
      x: { type: 'exit', to: null, label: 'Gloamwood', plan: 'Gloamwood would be three maps: the Hedge Paths, the Sunken Choir (a ruined village under the fog), and the Court with the Hollow King.' },
      F: { type: 'fog', need: 'l1,l2,l3', label: 'Hush fog: light every lantern at once' },
      E: { type: 'gate', need: 'q1,q2,q3,q4', latch: true, label: 'Opens for all four elements' },
      V: { type: 'veil', shrine: 'gales' },
    },
    paint(p) {
      p.fill('.'); p.border(2, 0.55);
      p.scatter('T', 30, 24, 3, 57, 31);
      p.road([[59, 17], [44, 17], [36, 12], [26, 12], [20, 17], [0, 17]], 2); p.rect(59, 15, 59, 18, 'h');
      // hedges that turn the lantern clearing into a loop
      p.rect(30, 4, 31, 9, 'T'); p.rect(30, 15, 31, 27, 'T'); p.rect(36, 19, 44, 20, 'T');
      p.rect(23, 2, 23, 31, 'F');
      // the elemental lock and the veil, in a cliff-walled throat
      p.rect(2, 2, 9, 12, 'M'); p.rect(2, 22, 9, 31, 'M'); p.rect(8, 13, 8, 21, 'E'); p.rect(4, 13, 4, 21, 'V'); p.rect(0, 13, 1, 21, '.'); p.rect(0, 13, 0, 21, 'x');

      p.obj('lantern', 38, 5, { id: 'l1', timer: 20 }); p.obj('lantern', 27, 28, { id: 'l2', timer: 20 }); p.obj('lantern', 26, 6, { id: 'l3', timer: 20 });
      p.obj('pedestal', 12, 14, { id: 'q1', el: 'ember' }); p.obj('pedestal', 18, 14, { id: 'q2', el: 'tide' });
      p.obj('pedestal', 12, 20, { id: 'q3', el: 'storm' }); p.obj('pedestal', 18, 20, { id: 'q4', el: 'verdant' });
      p.obj('npc', 35, 24, { name: 'A grey villager', look: { body: 0x6a6a74, head: 0x9a9aa4, limb: 0x5a5a64, accent: 0x7a7a84 }, lines: [
        '...the lanterns. We lit them for the festival. All at once, or the dark eats them one by one.'] });
      p.obj('camp', 46, 25, { list: ['wraith', 'husk', 'husk'], lvl: 21 });
      p.obj('camp', 34, 13, { list: ['E:husk', 'wraith'], lvl: 22 });
      p.obj('way', 20, 24, { name: 'Gloamwood Edge' });
      p.obj('nest', 14, 28, { id: 'n1', tier: 2 }); p.obj('forage', 26, 22, { id: 'f1' });   // the nest waits past the fog
      p.obj(NOTE, 55, 14, { title: 'Duskhedge', lines: [
        'The last threshold. The meadow darkens into Gloamwood across one map, and the puzzles stop teaching: they ask for what you already know.',
        'A grey villager stands among the hedges: STORY.md\'s idea of Husks that remember, used here to hint at the puzzle.'] });
      p.obj(NOTE, 37, 10, { title: 'Lanterns', lines: ['Three lanterns. Any blade strike lights one, and the Hush snuffs it after twenty seconds. Light all three at once and the fog lifts for good: a route puzzle, find the order that fits the time.'] });
      p.obj(NOTE, 15, 24, { title: 'The elemental lock', lines: [
        'Four pedestals, one per element. They stay lit, so you can leave, swap Kith at a Waystone, and come back.',
        'The final threshold checks that your party can cover everything. In this blockout, borrow Kith from the roost in Lanternrest.'] });
      p.spawn('fromHub', 57, 17, -E);
    },
  },
};
