// Stray fibres: the few long wisps that stand out of every piece of needle felt and catch the light
// at its edges. Each is a short curling polyline rooted on the surface, drawn as a ribbon that turns
// to face the camera, never thinner than a pixel (thinner fibres are drawn fainter instead).
import { rng, norm, cross, add, scl } from './sdf.js';

export function makeStrands(base, { count = 3000, seed = 23, minLen = 0.1, maxLen = 0.5, segs = 6, creamKeep = 0.35 } = {}) {
  const R = rng(seed);
  const P = base.position, N = base.normal, Z = base.zones, SI = base.skinIndex, SW = base.skinWeight, FZ = base.fuzz, AO = base.ao;
  const nv = P.length / 3;
  const pts = segs + 1, vPer = pts * 2;
  const pos = new Float32Array(count * vPer * 3), tan = new Float32Array(count * vPer * 3);
  const info = new Float32Array(count * vPer * 4);        // side, t along, shade, threshold random
  const root = new Float32Array(count * vPer * 4);        // the root's normal and occlusion, for the fill light
  const zones = new Float32Array(count * vPer * 4), si = new Float32Array(count * vPer * 4), sw = new Float32Array(count * vPer * 4);
  const idx = [];
  let made = 0, tries = 0;
  while (made < count && tries < count * 20) {
    tries++;
    const v = Math.floor(R() * nv);
    const fz = FZ ? FZ[v] : 1;
    if (R() > fz * fz) continue;                          // fewer where the felt was worked tight
    if (Z[v * 4] > 0.5 && R() > creamKeep) continue;      // white wool shows every stray: keep the cream tidier
    const n = [N[v * 3], N[v * 3 + 1], N[v * 3 + 2]];
    if (P[v * 3 + 1] < 0.12) continue;                     // not from under the paws
    // start out of the surface, leaning over, curling as it goes
    const t0 = norm(cross(n, Math.abs(n[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0])), t1 = cross(n, t0);
    const a = R() * Math.PI * 2, lean = 0.5 + R() * 0.9;
    let d = norm(add(scl(n, Math.cos(lean)), scl(add(scl(t0, Math.cos(a)), scl(t1, Math.sin(a))), Math.sin(lean))));
    const curlAxis = norm([R() - 0.5, R() - 0.5, R() - 0.5]), curl = (R() - 0.5) * 2.4;
    const L = minLen + (maxLen - minLen) * Math.pow(R(), 2.2);
    const shade = R(), thr = R();
    let p = [P[v * 3] - n[0] * 0.01, P[v * 3 + 1] - n[1] * 0.01, P[v * 3 + 2] - n[2] * 0.01];
    const line = [p.slice()], dirs = [];
    for (let k = 0; k < segs; k++) {
      // bend d about the curl axis, and a little towards the surface (gravity of the felt)
      const ang = (curl / segs) * (0.6 + R() * 0.8);
      const c = Math.cos(ang), s = Math.sin(ang), ax = curlAxis;
      const dd = add(add(scl(d, c), scl(cross(ax, d), s)), scl(ax, (ax[0] * d[0] + ax[1] * d[1] + ax[2] * d[2]) * (1 - c)));
      d = norm(add(dd, [0, -0.04, 0]));
      dirs.push(d);
      p = add(p, scl(d, L / segs)); line.push(p.slice());
    }
    dirs.push(d);
    for (let k = 0; k < pts; k++) for (const side of [-1, 1]) {
      const o = (made * vPer + k * 2 + (side > 0 ? 1 : 0));
      pos.set(line[k], o * 3); tan.set(dirs[k], o * 3);
      info.set([side, k / segs, shade, thr], o * 4);
      root.set([n[0], n[1], n[2], AO ? AO[v] : 1], o * 4);
      zones.set([Z[v * 4], Z[v * 4 + 1], Z[v * 4 + 2], Z[v * 4 + 3]], o * 4);
      si.set([SI[v * 4], SI[v * 4 + 1], SI[v * 4 + 2], SI[v * 4 + 3]], o * 4);
      sw.set([SW[v * 4], SW[v * 4 + 1], SW[v * 4 + 2], SW[v * 4 + 3]], o * 4);
    }
    const b = made * vPer;
    for (let k = 0; k < segs; k++) { const i0 = b + k * 2; idx.push(i0, i0 + 1, i0 + 2, i0 + 1, i0 + 3, i0 + 2); }
    made++;
  }
  const n = made * vPer;
  return { position: pos.slice(0, n * 3), tangent: tan.slice(0, n * 3), info: info.slice(0, n * 4), root: root.slice(0, n * 4), zones: zones.slice(0, n * 4), skinIndex: si.slice(0, n * 4), skinWeight: sw.slice(0, n * 4), index: new Uint32Array(idx), count: made };
}
