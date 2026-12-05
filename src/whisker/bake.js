// Bakes the sculpt into meshes with everything the shaders need per vertex: smooth field normals,
// occlusion (rays marched through the field, the ground included), thickness (for light through
// thin ears), the wool colour weights, and bone weights for the stop-motion poses.
import { surfaceNets, fieldNormals } from './mesher.js';
import { smoothstep, norm, cross } from './sdf.js';

// cosine-ish set of directions round +z, rotated onto each normal
const AO_DIRS = (() => {
  const d = [[0, 0, 1]];
  for (let i = 0; i < 8; i++) { const a = (i / 8) * Math.PI * 2, s = Math.sin(0.85); d.push([Math.cos(a) * s, Math.sin(a) * s, Math.cos(0.85)]); }
  return d;
})();
const AO_STEPS = [0.06, 0.16, 0.32, 0.55, 0.85, 1.25];

export function bakeMesh(pup, h, { ao = true, thick = true } = {}) {
  const t0 = performance.now();
  const m = surfaceNets(pup.sdf, pup.bounds, h);
  const pos = m.position, nv = pos.length / 3;
  const normal = fieldNormals(pup.sdf, pos, Math.max(0.006, h * 0.12));
  const occ = new Float32Array(nv), thk = new Float32Array(nv), zones = new Float32Array(nv * 4);
  const skinI = new Float32Array(nv * 4), skinW = new Float32Array(nv * 4), fz = new Float32Array(nv).fill(1);
  const gr = new Float64Array(5);
  const world = (x, y, z) => Math.min(pup.sdf(x, y, z), y);   // the pup and the ground it sits on
  for (let v = 0; v < nv; v++) {
    const x = pos[v * 3], y = pos[v * 3 + 1], z = pos[v * 3 + 2];
    const nx = normal[v * 3], ny = normal[v * 3 + 1], nz = normal[v * 3 + 2];
    // occlusion
    if (ao) {
      const N = [nx, ny, nz], T = norm(Math.abs(ny) < 0.9 ? cross([0, 1, 0], N) : cross([1, 0, 0], N)), B = cross(N, T);
      let sum = 0, wsum = 0;
      for (const d of AO_DIRS) {
        const dx = T[0] * d[0] + B[0] * d[1] + N[0] * d[2], dy = T[1] * d[0] + B[1] * d[1] + N[1] * d[2], dz = T[2] * d[0] + B[2] * d[1] + N[2] * d[2];
        let o = 0, sc = 1, ws = 0;
        for (const s of AO_STEPS) { const dd = world(x + dx * s, y + dy * s, z + dz * s); o += sc * Math.max(0, s - dd) / s; ws += sc; sc *= 0.8; }
        const cw = d[2]; sum += (o / ws) * cw; wsum += cw;
      }
      occ[v] = Math.max(0, Math.min(1, 1 - 1.35 * (sum / wsum)));
    } else occ[v] = 1;
    // thickness: march inward until the far side is reached
    if (thick) {
      let t = 0.02, dd = 0;
      for (let i = 0; i < 40 && t < 2.5; i++) { dd = pup.sdf(x - nx * t, y - ny * t, z - nz * t); if (dd > 0) break; t += Math.max(0.025, -dd * 0.9); }
      thk[v] = Math.min(t, 2.5);
    }
    // wool colours and bones
    pup.groups(x, y, z, gr);
    const zc = pup.paint(x, y, z, gr);
    zones[v * 4] = zc[0]; zones[v * 4 + 1] = zc[1]; zones[v * 4 + 2] = zc[2]; zones[v * 4 + 3] = zc[3];
    skin(pup, x, y, z, gr, skinI, skinW, v);
    if (pup.fuzzMask) fz[v] = pup.fuzzMask(x, y, z);
  }
  return {
    position: pos, normal, index: m.index, ao: occ, thick: thk, zones, skinIndex: skinI, skinWeight: skinW, fuzz: fz,
    stats: { verts: nv, tris: m.index.length / 3, ms: Math.round(performance.now() - t0), evals: m.evals },
  };
}

// bone weights from the felted groups: body (split into root and chest by height), head, ears, tail
// (split along its length). A point between two groups gets both, so the neck bends softly.
const BONE = { root: 0, chest: 1, head: 2, earL: 3, earR: 4, tail0: 5, tail1: 6 };
function skin(pup, x, y, z, gr, I, W, v) {
  const tau = 0.16;
  let dmin = Infinity; for (let i = 0; i < 5; i++) dmin = Math.min(dmin, gr[i]);
  const g = [];
  for (let i = 0; i < 5; i++) g.push(Math.exp(-Math.max(0, gr[i] - dmin) / tau));
  const w = new Float64Array(7);
  const chest = smoothstep(1.8, 3.2, y) * smoothstep(-1.6, -0.6, z);
  w[BONE.root] += g[0] * (1 - chest); w[BONE.chest] += g[0] * chest;
  w[BONE.head] += g[1]; w[BONE.earL] += g[2]; w[BONE.earR] += g[3];
  // tail: nearest point along it
  const tp = pup.tailPts; let best = Infinity, bi = 0;
  for (let i = 0; i < tp.length; i++) { const d = (x - tp[i][0]) ** 2 + (y - tp[i][1]) ** 2 + (z - tp[i][2]) ** 2; if (d < best) { best = d; bi = i; } }
  const tt = bi / (tp.length - 1), t1 = smoothstep(0.3, 0.65, tt);
  w[BONE.tail0] += g[4] * (1 - t1); w[BONE.tail1] += g[4] * t1;
  // keep the four largest
  const order = [0, 1, 2, 3, 4, 5, 6].sort((a, b) => w[b] - w[a]).slice(0, 4);
  let s = 0; for (const i of order) s += w[i];
  order.forEach((bi2, k) => { I[v * 4 + k] = bi2; W[v * 4 + k] = w[bi2] / s; });
}

export function bakeAll(pup, { h = 0.05, hShell = 0.1 } = {}) {
  const base = bakeMesh(pup, h);
  const shell = bakeMesh(pup, hShell, { ao: true, thick: false });
  return { base, shell };
}
