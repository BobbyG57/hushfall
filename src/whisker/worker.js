// Sculpts and bakes the pup off the main thread, then hands the typed arrays back.
import { P, buildPup } from './pup.js';
import { bakeAll, bakeMesh } from './bake.js';
import { buildFlame, FLAME } from './flame.js';
import { norm, sub } from './sdf.js';
import { makeStrands } from './strands.js';

function merge(a, b) { for (const k in b) { if (b[k] && typeof b[k] === 'object' && !Array.isArray(b[k]) && a[k]) merge(a[k], b[k]); else a[k] = b[k]; } return a; }

self.onmessage = (e) => {
  try {
    const p = merge(structuredClone(P), e.data.overrides || {});
    const pup = buildPup(p);
    const { base, shell } = bakeAll(pup, e.data.res || {});
    // the nose: its own small mesh, finer, dark felt, on the head bone
    const nosePup = { sdf: pup.noseSdf, bounds: pup.noseBounds, tailPts: pup.tailPts,
      groups: (x, y, z, out) => { out[0] = out[2] = out[3] = out[4] = 9; out[1] = pup.noseSdf(x, y, z); return out[1]; },
      paint: () => [0, 1, 0, 0] };
    const nose = bakeMesh(nosePup, 0.018, { ao: false, thick: false });
    // the flame: a set of replacement sculpts, each glowing from a light inside
    const tp = pup.tailPts, tip = tp[tp.length - 1], dir = norm(sub(tip, tp[tp.length - 3]));
    const flames = [];
    for (let i = 0; i < FLAME.count; i++) {
      const fl = buildFlame(tip, dir, i + 1);
      const fp = { sdf: fl.sdf, bounds: fl.bounds, tailPts: [tip],
        groups: (x, y, z, out) => { out[0] = out[1] = out[2] = out[3] = 9; out[4] = fl.sdf(x, y, z); return out[4]; },
        paint: (x, y) => [Math.max(0, Math.min(1, (y - fl.base[1]) / fl.height)), 0, 0, 1] };
      const m = bakeMesh(fp, 0.028, { ao: false, thick: true });
      for (let v = 0; v < m.skinIndex.length; v += 4) { m.skinIndex[v] = 6; m.skinWeight[v] = 1; m.skinIndex[v + 1] = m.skinIndex[v + 2] = m.skinIndex[v + 3] = 0; m.skinWeight[v + 1] = m.skinWeight[v + 2] = m.skinWeight[v + 3] = 0; }
      m.led = fl.led; m.base = fl.base; m.height = fl.height;
      flames.push(m);
    }
    // stray fibres, rooted on the finished felt
    const strands = makeStrands(base, e.data.strands || {});
    const arrays = (m) => [m.position.buffer, m.normal.buffer, m.index.buffer, m.ao.buffer, m.thick.buffer, m.zones.buffer, m.skinIndex.buffer, m.skinWeight.buffer, m.fuzz.buffer];
    self.postMessage({
      base, shell, nose, flames, strands,
      eyes: pup.eyes, mouthCurves: pup.mouthCurves, tailPts: pup.tailPts, tailR: pup.tailR, pivots: pup.pivots,
      earFrames: pup.earFrames.map((f) => ({ base: f.base, axes: f.axes })), brows: pup.brows, p,
      stats: { base: base.stats, shell: shell.stats, nose: nose.stats, strands: strands.count },
    }, [...arrays(base), ...arrays(shell), ...arrays(nose), ...flames.flatMap(arrays), strands.position.buffer, strands.tangent.buffer, strands.info.buffer, strands.root.buffer, strands.zones.buffer, strands.skinIndex.buffer, strands.skinWeight.buffer, strands.index.buffer]);
  } catch (err) { self.postMessage({ error: String(err.stack || err) }); }
};
