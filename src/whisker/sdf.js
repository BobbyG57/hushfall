// Signed distance shapes, the clay the Cinderpup is sculpted from. Plain numbers, no DOM: the same
// module runs in the page and in node (tools/whisker/). Units are centimetres, y up, the pup faces +z.

export const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);
export const mix = (a, b, t) => a + (b - a) * t;
export const smoothstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

// quadratic smooth min / max (Inigo Quilez): k is the width of the felted join, in cm
export function smin(a, b, k) {
  if (k <= 0) return a < b ? a : b;
  const h = Math.max(k - Math.abs(a - b), 0) / k;
  return (a < b ? a : b) - h * h * k * 0.25;
}
export const smax = (a, b, k) => -smin(-a, -b, k);
export const ssub = (a, b, k) => smax(a, -b, k);   // a with b carved out

// ---------------------------------------------------------------- frames
// A frame is a centre and three unit axes. Shapes are written in their own frame.
export function v3(x, y, z) { return [x, y, z]; }
export const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
export const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const scl = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
export const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const len = (a) => Math.hypot(a[0], a[1], a[2]);
export const norm = (a) => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
export const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const lerp3 = (a, b, t) => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)];

// rotation about x, then y, then z (radians), as three axis vectors
export function eulerAxes(rx = 0, ry = 0, rz = 0) {
  const cx = Math.cos(rx), sx = Math.sin(rx), cy = Math.cos(ry), sy = Math.sin(ry), cz = Math.cos(rz), sz = Math.sin(rz);
  // columns of Rz*Ry*Rx
  const m = [
    [cz * cy, sz * cy, -sy],
    [cz * sy * sx - sz * cx, sz * sy * sx + cz * cx, cy * sx],
    [cz * sy * cx + sz * sx, sz * sy * cx - cz * sx, cy * cx],
  ];
  return m;   // m[0] = local x axis in world, m[1] = local y, m[2] = local z
}
// axes from a "main" direction (local y) and a hint for local z
export function axesFromY(y, zHint) {
  const Y = norm(y); let X = norm(cross(Y, zHint)); if (!isFinite(X[0])) X = [1, 0, 0];
  const Z = cross(X, Y); return [X, Y, Z];
}

// ---------------------------------------------------------------- primitives: each returns (x,y,z)=>d
export function sphere(c, r) {
  const [cx, cy, cz] = c;
  return (x, y, z) => Math.hypot(x - cx, y - cy, z - cz) - r;
}

// ellipsoid, optionally rotated (axes = [X,Y,Z] unit vectors). IQ's bound, exact on the surface.
export function ellipsoid(c, r, axes = null) {
  const [cx, cy, cz] = c, [rx, ry, rz] = r;
  if (!axes) return (x, y, z) => {
    const px = x - cx, py = y - cy, pz = z - cz;
    const k0 = Math.hypot(px / rx, py / ry, pz / rz), k1 = Math.hypot(px / (rx * rx), py / (ry * ry), pz / (rz * rz));
    return k1 > 1e-9 ? (k0 * (k0 - 1)) / k1 : -Math.min(rx, ry, rz);
  };
  const [X, Y, Z] = axes;
  return (x, y, z) => {
    const qx = x - cx, qy = y - cy, qz = z - cz;
    const px = qx * X[0] + qy * X[1] + qz * X[2], py = qx * Y[0] + qy * Y[1] + qz * Y[2], pz = qx * Z[0] + qy * Z[1] + qz * Z[2];
    const k0 = Math.hypot(px / rx, py / ry, pz / rz), k1 = Math.hypot(px / (rx * rx), py / (ry * ry), pz / (rz * rz));
    return k1 > 1e-9 ? (k0 * (k0 - 1)) / k1 : -Math.min(rx, ry, rz);
  };
}

export function capsule(a, b, r) {
  const [ax, ay, az] = a, bax = b[0] - a[0], bay = b[1] - a[1], baz = b[2] - a[2], bb = bax * bax + bay * bay + baz * baz;
  return (x, y, z) => {
    const pax = x - ax, pay = y - ay, paz = z - az;
    const h = clamp((pax * bax + pay * bay + paz * baz) / bb, 0, 1);
    return Math.hypot(pax - bax * h, pay - bay * h, paz - baz * h) - r;
  };
}

// a cone with rounded ends: sphere r1 at a, sphere r2 at b (IQ, exact)
export function roundCone(a, b, r1, r2) {
  const bax = b[0] - a[0], bay = b[1] - a[1], baz = b[2] - a[2];
  const l2 = bax * bax + bay * bay + baz * baz, rr = r1 - r2, a2 = l2 - rr * rr, il2 = 1 / l2;
  return (x, y, z) => {
    const pax = x - a[0], pay = y - a[1], paz = z - a[2];
    const yy = pax * bax + pay * bay + paz * baz, zz = yy - l2;
    const qx = pax * l2 - bax * yy, qy = pay * l2 - bay * yy, qz = paz * l2 - baz * yy;
    const x2 = qx * qx + qy * qy + qz * qz, y2 = yy * yy * l2, z2 = zz * zz * l2;
    const k = Math.sign(rr) * rr * rr * x2;
    if (Math.sign(zz) * a2 * z2 > k) return Math.sqrt(x2 + z2) * il2 - r2;
    if (Math.sign(yy) * a2 * y2 < k) return Math.sqrt(x2 + y2) * il2 - r1;
    return (Math.sqrt(x2 * a2 * il2) + yy * rr) * il2 - r1;
  };
}

// a shape squashed along one of its own axes: f is written in a local frame (axes), and the local z
// is scaled by sz (sz < 1 flattens it). The distance is scaled back by sz, a safe underestimate.
export function inFrame(c, axes, f, sz = 1) {
  const [X, Y, Z] = axes, [cx, cy, cz] = c;
  return (x, y, z) => {
    const qx = x - cx, qy = y - cy, qz = z - cz;
    const lx = qx * X[0] + qy * X[1] + qz * X[2], ly = qx * Y[0] + qy * Y[1] + qz * Y[2], lz = qx * Z[0] + qy * Z[1] + qz * Z[2];
    return f(lx, ly, lz / sz) * Math.min(1, sz);
  };
}

// a smooth tube through a list of points with radii: round cones joined end to end
export function tube(points, radii, k = 0) {
  const parts = [];
  for (let i = 0; i < points.length - 1; i++) parts.push(roundCone(points[i], points[i + 1], radii[i], radii[i + 1]));
  return (x, y, z) => { let d = 1e9; for (const f of parts) d = smin(d, f(x, y, z), k); return d; };
}

// Catmull-Rom through control points, sampled into n points (for tubes, threads and tails)
export function spline(ctrl, n) {
  const out = [];
  const P = (i) => ctrl[clamp(i, 0, ctrl.length - 1)];
  for (let s = 0; s < n; s++) {
    const t = (s / (n - 1)) * (ctrl.length - 1), i = Math.min(Math.floor(t), ctrl.length - 2), u = t - i;
    const p0 = P(i - 1), p1 = P(i), p2 = P(i + 1), p3 = P(i + 2), u2 = u * u, u3 = u2 * u;
    out.push([0, 1, 2].map((j) => 0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * u + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * u2 + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * u3)));
  }
  return out;
}

// ---------------------------------------------------------------- noise (hash based, deterministic)
function hash3(ix, iy, iz, seed) {
  let h = (ix * 374761393 + iy * 668265263 + iz * 2147483647 + seed * 1442695041) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967295;
}
// smooth value noise in [-1, 1]
export function vnoise(x, y, z, seed = 0) {
  const ix = Math.floor(x), iy = Math.floor(y), iz = Math.floor(z);
  const fx = x - ix, fy = y - iy, fz = z - iz;
  const ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy), uz = fz * fz * (3 - 2 * fz);
  const a = hash3(ix, iy, iz, seed), b = hash3(ix + 1, iy, iz, seed), c = hash3(ix, iy + 1, iz, seed), d = hash3(ix + 1, iy + 1, iz, seed);
  const e = hash3(ix, iy, iz + 1, seed), f = hash3(ix + 1, iy, iz + 1, seed), g = hash3(ix, iy + 1, iz + 1, seed), h = hash3(ix + 1, iy + 1, iz + 1, seed);
  const k0 = mix(mix(a, b, ux), mix(c, d, ux), uy), k1 = mix(mix(e, f, ux), mix(g, h, ux), uy);
  return mix(k0, k1, uz) * 2 - 1;
}
export function fbm(x, y, z, oct = 3, seed = 0) {
  let s = 0, a = 0.5, f = 1;
  for (let i = 0; i < oct; i++) { s += a * vnoise(x * f, y * f, z * f, seed + i * 17); f *= 2.03; a *= 0.5; }
  return s;
}
export function rng(seed) {
  let s = seed >>> 0 || 1;
  return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
}
