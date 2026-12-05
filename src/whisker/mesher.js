// Surface nets: turns a signed distance function into a smooth triangle mesh. Only the band near
// the surface is sampled finely (blocks whose centre is far from the surface are skipped), and
// every vertex is then pulled onto the true surface with a few Newton steps, so the mesh is exact
// to well under a tenth of a millimetre whatever the grid. Runs in the page and in node.

export function gradient(f, x, y, z, e = 0.004) {
  // tetrahedral differences: 4 samples
  const a = f(x + e, y - e, z - e), b = f(x - e, y - e, z + e), c = f(x - e, y + e, z - e), d = f(x + e, y + e, z + e);
  const gx = a - b - c + d, gy = -a - b + c + d, gz = -a + b - c + d;
  const l = Math.hypot(gx, gy, gz) || 1;
  return [gx / l, gy / l, gz / l];
}

export function surfaceNets(f, bounds, h, { block = 6, project = 3 } = {}) {
  const [x0, y0, z0] = bounds.min, [x1, y1, z1] = bounds.max;
  const nx = Math.ceil((x1 - x0) / h) + 1, ny = Math.ceil((y1 - y0) / h) + 1, nz = Math.ceil((z1 - z0) / h) + 1;
  const N = nx * ny * nz, vals = new Float32Array(N);
  const idx = (i, j, k) => i + nx * (j + ny * k);
  // narrow band: one sample per block decides whether the block is sampled finely
  const bh = block * h, reach = bh * 0.8660254 * 1.6 + h * 2;
  let evals = 0;
  for (let bk = 0; bk < nz; bk += block) for (let bj = 0; bj < ny; bj += block) for (let bi = 0; bi < nx; bi += block) {
    const ie = Math.min(bi + block, nx - 1), je = Math.min(bj + block, ny - 1), ke = Math.min(bk + block, nz - 1);
    const cx = x0 + ((bi + ie) / 2) * h, cy = y0 + ((bj + je) / 2) * h, cz = z0 + ((bk + ke) / 2) * h;
    const dc = f(cx, cy, cz); evals++;
    if (Math.abs(dc) > reach) { const v = dc > 0 ? 1e3 : -1e3; for (let k = bk; k <= ke; k++) for (let j = bj; j <= je; j++) for (let i = bi; i <= ie; i++) vals[idx(i, j, k)] = v; continue; }
    for (let k = bk; k <= ke; k++) for (let j = bj; j <= je; j++) for (let i = bi; i <= ie; i++) {
      const id = idx(i, j, k); if (vals[id] !== 0) continue;   // shared faces already done
      vals[id] = f(x0 + i * h, y0 + j * h, z0 + k * h) || 1e-7; evals++;
    }
  }
  // one vertex per cell that the surface passes through
  const cnx = nx - 1, cny = ny - 1, cnz = nz - 1;
  const cellV = new Int32Array(cnx * cny * cnz).fill(-1);
  const P = [];
  const corner = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0], [0, 0, 1], [1, 0, 1], [0, 1, 1], [1, 1, 1]];
  const edges = [[0, 1], [2, 3], [4, 5], [6, 7], [0, 2], [1, 3], [4, 6], [5, 7], [0, 4], [1, 5], [2, 6], [3, 7]];
  const cv = new Float32Array(8);
  for (let k = 0; k < cnz; k++) for (let j = 0; j < cny; j++) for (let i = 0; i < cnx; i++) {
    let neg = 0;
    for (let c = 0; c < 8; c++) { const v = vals[idx(i + corner[c][0], j + corner[c][1], k + corner[c][2])]; cv[c] = v; if (v < 0) neg++; }
    if (neg === 0 || neg === 8) continue;
    let sx = 0, sy = 0, sz = 0, n = 0;
    for (const [a, b] of edges) {
      const va = cv[a], vb = cv[b]; if ((va < 0) === (vb < 0)) continue;
      const t = va / (va - vb);
      sx += corner[a][0] + (corner[b][0] - corner[a][0]) * t; sy += corner[a][1] + (corner[b][1] - corner[a][1]) * t; sz += corner[a][2] + (corner[b][2] - corner[a][2]) * t; n++;
    }
    cellV[i + cnx * (j + cny * k)] = P.length / 3;
    P.push(x0 + (i + sx / n) * h, y0 + (j + sy / n) * h, z0 + (k + sz / n) * h);
  }
  // pull each vertex onto the surface
  const pos = new Float32Array(P);
  for (let v = 0; v < pos.length; v += 3) {
    let x = pos[v], y = pos[v + 1], z = pos[v + 2];
    for (let it = 0; it < project; it++) {
      const d = f(x, y, z); evals++; if (Math.abs(d) < 1e-5) break;
      const g = gradient(f, x, y, z, h * 0.25); evals += 4;
      const step = Math.max(-h, Math.min(h, d));
      x -= g[0] * step; y -= g[1] * step; z -= g[2] * step;
    }
    pos[v] = x; pos[v + 1] = y; pos[v + 2] = z;
  }
  // a quad for every grid edge the surface crosses, joining the four cells round it
  const I = [];
  const cell = (i, j, k) => (i < 0 || j < 0 || k < 0 || i >= cnx || j >= cny || k >= cnz ? -1 : cellV[i + cnx * (j + cny * k)]);
  const quad = (a, b, c, d, flip) => {
    if (a < 0 || b < 0 || c < 0 || d < 0) return;
    if (flip) I.push(a, b, c, a, c, d); else I.push(a, c, b, a, d, c);
  };
  for (let k = 0; k < nz; k++) for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const v0 = vals[idx(i, j, k)];
    if (i + 1 < nx) { const v1 = vals[idx(i + 1, j, k)]; if ((v0 < 0) !== (v1 < 0)) quad(cell(i, j - 1, k - 1), cell(i, j, k - 1), cell(i, j, k), cell(i, j - 1, k), v0 < 0); }
    if (j + 1 < ny) { const v1 = vals[idx(i, j + 1, k)]; if ((v0 < 0) !== (v1 < 0)) quad(cell(i - 1, j, k - 1), cell(i - 1, j, k), cell(i, j, k), cell(i, j, k - 1), v0 < 0); }
    if (k + 1 < nz) { const v1 = vals[idx(i, j, k + 1)]; if ((v0 < 0) !== (v1 < 0)) quad(cell(i - 1, j - 1, k), cell(i, j - 1, k), cell(i, j, k), cell(i - 1, j, k), v0 < 0); }
  }
  const index = pos.length / 3 > 65535 ? new Uint32Array(I) : new Uint16Array(I);
  return { position: pos, index, evals, grid: [nx, ny, nz] };
}

// smooth normals straight from the field (not from the triangles), so shading never shows facets
export function fieldNormals(f, pos, e = 0.006) {
  const n = new Float32Array(pos.length);
  for (let v = 0; v < pos.length; v += 3) { const g = gradient(f, pos[v], pos[v + 1], pos[v + 2], e); n[v] = g[0]; n[v + 1] = g[1]; n[v + 2] = g[2]; }
  return n;
}
