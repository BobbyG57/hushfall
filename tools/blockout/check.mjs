// Checks the blockout maps in src/blockout/maps.js: unknown characters, ramps too steep to walk, and
// whether everything on each map can be reached from where you arrive (with every puzzle solved),
// first without the double jump and then with it.
//   node tools/blockout/check.mjs            all maps
//   node tools/blockout/check.mjs east -p    one map, and print its grid
import { MAPS } from '../../src/blockout/maps.js';
import { paint, build, K, CS, JUMP, DOUBLE, STEP, WALKABLE } from '../../src/blockout/grid.js';

const args = process.argv.slice(2), show = args.includes('-p'), only = args.filter((a) => !a.startsWith('-'));
const FIXED = new Set(['hut', 'post', 'forge', 'stall', 'kilnwall', 'fence', 'stones']);   // solid for good
let problems = 0;

for (const id of Object.keys(MAPS)) {
  if (only.length && !only.includes(id)) continue;
  const m = paint({ id, ...MAPS[id] }), g = build(m), { C, R } = g, n = C * R;
  const objAt = new Map(); for (const o of g.objs) if (o.cells) for (const q of o.cells) objAt.set(q, o);
  // with every puzzle solved: what can you stand on, and how high is it at each edge
  const stand = new Uint8Array(n);
  for (let q = 0; q < n; q++) {
    const k = g.kind[q], o = objAt.get(q);
    if (o) stand[q] = FIXED.has(o.type) ? 0 : 1;
    else stand[q] = WALKABLE(k) || k === K.LAVA ? 1 : 0;
  }
  for (let q = 0; q < n; q++) if (objAt.get(q)?.type === 'vine') g.rampOn[q] = 1;
  const edgeH = (q, dx, dz) => {
    const i = q % C, j = (q / C) | 0, x = (i + 0.5 + dx * 0.49) * CS, z = (j + 0.5 + dz * 0.49) * CS, ax = g.rampAxis[q];
    if (ax && g.rampOn[q]) { const t = Math.min(1, Math.max(0, ((ax === 1 ? x : z) - g.rampA[q]) / g.rampLen[q])); return g.rampH0[q] + (g.rampH1[q] - g.rampH0[q]) * t; }
    return g.H[q];
  };
  const lava = (q) => g.kind[q] === K.LAVA && !objAt.get(q);
  const reach = (dj) => {
    const seen = new Uint8Array(n), spawn = Object.values(m.spawns)[0], s0 = Math.floor(spawn.z) * C + Math.floor(spawn.x), st = [s0]; seen[s0] = 1;
    const up = dj ? DOUBLE + STEP : JUMP + STEP;
    while (st.length) {
      const q = st.pop(), i = q % C, j = (q / C) | 0;
      for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        // a plain step, or a jump over one or two cells of lava
        for (let gap = 0; gap <= 2; gap++) {
          const ii = i + dx * (gap + 1), jj = j + dz * (gap + 1); if (ii < 0 || jj < 0 || ii >= C || jj >= R) break;
          const w = jj * C + ii; if (!stand[w]) break;
          if (gap > 0 && lava(w)) continue; if (lava(w) && gap === 0) continue;
          let ok = true; for (let k = 1; k <= gap; k++) if (!lava((j + dz * k) * C + i + dx * k)) ok = false;
          if (!ok) break;
          const rise = edgeH(w, -dx, -dz) - edgeH(q, dx, dz);
          if (rise <= up && !seen[w]) { seen[w] = 1; st.push(w); }
          break;
        }
      }
      // updrafts throw you about six units up
      const o = objAt.get(q);
      if (o && o.type === 'updraft') for (let jj = j - 3; jj <= j + 3; jj++) for (let ii = i - 3; ii <= i + 3; ii++) { if (ii < 0 || jj < 0 || ii >= C || jj >= R) continue; const w = jj * C + ii; if (stand[w] && !lava(w) && g.H[w] <= g.H[q] + 6 && !seen[w]) { seen[w] = 1; st.push(w); } }
    }
    return seen;
  };
  const a = reach(false), b = reach(true), out = [];
  const cellOf = (o) => (o.cells ? o.cells : [Math.floor(o.z / CS) * C + Math.floor(o.x / CS)]);
  const nearOk = (seen, o) => cellOf(o).some((q) => { const i = q % C, j = (q / C) | 0; for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) { const w = (j + dj) * C + i + di; if (i + di >= 0 && j + dj >= 0 && i + di < C && j + dj < R && seen[w]) return true; } return false; });
  for (const o of g.objs) {
    if (['post', 'hut', 'house', 'kilnwall', 'forge', 'stall', 'fence'].includes(o.type)) continue;
    const name = `${o.type}${o.label ? ' "' + o.label + '"' : o.title ? ' "' + o.title + '"' : o.name ? ' "' + o.name + '"' : ''} at ${Math.floor(o.x / CS)},${Math.floor(o.z / CS)}`;
    if (!nearOk(b, o)) out.push(o.via ? `  reached by ${o.via}: ${name}` : '  UNREACHABLE  ' + name);
    else if (!nearOk(a, o)) out.push('  needs the double jump: ' + name);
  }
  for (const sp in m.spawns) { const s = m.spawns[sp]; if (!b[Math.floor(s.z) * C + Math.floor(s.x)]) out.push(`  UNREACHABLE spawn ${sp}`); }
  for (const w of g.warn) out.push('  WARNING ' + (typeof w === 'string' && w.length === 1 ? `unknown character "${w}"` : w));
  // exits must point at maps and spawns that exist
  for (const o of g.objs) if (o.type === 'exit' || o.type === 'door') { if (o.to && !MAPS[o.to]) out.push(`  WARNING ${o.type} to missing map ${o.to}`); else if (o.to && !paint({ id: o.to, ...MAPS[o.to] }).spawns[o.spawn]) out.push(`  WARNING ${o.type} to ${o.to} has no spawn ${o.spawn}`); }
  const bad = out.filter((l) => l.includes('UNREACHABLE') || l.includes('WARNING')).length; problems += bad;
  console.log(`${id} (${m.name}): ${C} x ${R} cells, ${g.objs.length} objects${bad ? `, ${bad} problem(s)` : ''}`);
  for (const l of out) console.log(l);
  if (show) for (const r of m.rows) console.log('  ' + r);
}
process.exit(problems ? 1 : 0);
