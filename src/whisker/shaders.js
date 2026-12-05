// GLSL for the Cinderpup and its set. Everything is lit by the same small rig, written out here
// rather than borrowed from three's lights, so every term can be tuned by eye:
//   key   a soft window light from the front left, with a soft shadow (PCSS)
//   fill  a sky above and warm felt bounce below, both through the baked occlusion
//   rim   a cool light from behind that makes the fuzz glow at the edges
//   flame the tail's own warm point light, flickering with it

export const SKIN = /* glsl */ `
uniform mat4 uBones[7];
attribute vec4 skinIndex;
attribute vec4 skinWeight;
mat4 skinMat() {
  return uBones[int(skinIndex.x)] * skinWeight.x + uBones[int(skinIndex.y)] * skinWeight.y
       + uBones[int(skinIndex.z)] * skinWeight.z + uBones[int(skinIndex.w)] * skinWeight.w;
}
`;

export const BACKDROP = /* glsl */ `
uniform vec3 uTop;
uniform vec3 uHorizon;
uniform vec3 uBokeh;
// the studio's far wall as seen in direction d: a dusky gradient, warmest at the horizon, with the
// out-of-focus lights of a tiny village far behind (already as blurred as the lens would make them)
float bh(vec2 p) { vec3 p3 = fract(vec3(p.xyx) * .1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }
vec3 backdrop(vec3 d) {
  float e = d.y;
  vec3 c = mix(uHorizon, uTop, smoothstep(0.0, 0.45, e));
  // lights: cells in azimuth and elevation, one soft disc in a few of them, all near the horizon,
  // about the size the lens blurs a far point to (so they agree with the depth of field)
  float az = atan(d.x, -d.z), el = asin(clamp(e, -1.0, 1.0));
  vec2 q = vec2(az, el - 0.01) * 18.0;
  vec2 cell = floor(q);
  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
    vec2 cc = cell + vec2(i, j);
    float h = bh(cc);
    if (h < 0.7 || cc.y < -2.0 || cc.y > 3.0) continue;
    vec2 ctr = cc + vec2(bh(cc + 7.1), bh(cc + 3.7)) * 0.7 + 0.15;
    float r = 0.2 + 0.16 * bh(cc + 1.3);
    float dd = length(q - ctr);
    float disc = 1.0 - smoothstep(r * 0.8, r, dd);
    disc *= 0.7 + 0.3 * smoothstep(r * 0.3, r * 0.95, dd);        // a brighter rim, like real bokeh
    vec3 lc = mix(uBokeh, uBokeh * vec3(1.0, 0.7, 0.45), bh(cc + 9.9));
    c += lc * disc * (0.25 + 0.75 * bh(cc + 5.5) * bh(cc + 2.2)) * (1.0 - smoothstep(0.5, 3.0, cc.y));
  }
  return c;
}
`;

export const LIGHT = /* glsl */ `
uniform vec3 uKeyDir;      // towards the light
uniform vec3 uKeyCol;
uniform vec3 uSky;
uniform vec3 uBounce;
uniform vec3 uRimDir;
uniform vec3 uRimCol;
uniform vec3 uFlamePos;
uniform vec3 uFlameCol;
uniform sampler2D uShadow;
uniform mat4 uShadowMat;
uniform float uShadowSoft;
uniform float uTime;

float hash12(vec2 p) { vec3 p3 = fract(vec3(p.xyx) * .1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }
const vec2 POISSON[16] = vec2[](
  vec2(-0.94201624, -0.39906216), vec2(0.94558609, -0.76890725), vec2(-0.094184101, -0.92938870), vec2(0.34495938, 0.29387760),
  vec2(-0.91588581, 0.45771432), vec2(-0.81544232, -0.87912464), vec2(-0.38277543, 0.27676845), vec2(0.97484398, 0.75648379),
  vec2(0.44323325, -0.97511554), vec2(0.53742981, -0.47373420), vec2(-0.26496911, -0.41893023), vec2(0.79197514, 0.19090188),
  vec2(-0.24188840, 0.99706507), vec2(-0.81409955, 0.91437590), vec2(0.19984126, 0.78641367), vec2(0.14383161, -0.14100790));

// percentage-closer soft shadows: the penumbra widens with the gap between blocker and receiver
float shadowAt(vec3 wp, float bias) {
  vec4 sc = uShadowMat * vec4(wp, 1.0);
  vec3 s = sc.xyz / sc.w * 0.5 + 0.5;
  if (s.x < 0.0 || s.x > 1.0 || s.y < 0.0 || s.y > 1.0 || s.z > 1.0) return 1.0;
  float rot = hash12(gl_FragCoord.xy) * 6.2831853;
  mat2 R = mat2(cos(rot), sin(rot), -sin(rot), cos(rot));
  float search = uShadowSoft * 0.010, blk = 0.0, nb = 0.0;
  for (int i = 0; i < 8; i++) {
    float d = texture2D(uShadow, s.xy + R * POISSON[i * 2 + 1] * search).r;
    if (d < s.z - bias) { blk += d; nb += 1.0; }
  }
  if (nb < 0.5) return 1.0;
  blk /= nb;
  float pen = clamp((s.z - blk) * uShadowSoft * 2.2, 0.0012, 0.012);
  float lit = 0.0;
  for (int i = 0; i < 12; i++) {
    float d = texture2D(uShadow, s.xy + R * POISSON[i] * pen).r;
    lit += d < s.z - bias ? 0.0 : 1.0;
  }
  return lit / 12.0;
}
`;

// ---------------------------------------------------------------- the felt body
export const feltVert = /* glsl */ `
${SKIN}
attribute float ao;
attribute float thick;
attribute vec4 zones;
varying vec3 vWorld;
varying vec3 vNormal;
varying vec3 vRest;
varying vec3 vRestN;
centroid varying float vAo;
centroid varying float vThick;
centroid varying vec4 vZones;
void main() {
  mat4 S = skinMat();
  vec4 wp = modelMatrix * S * vec4(position, 1.0);
  vWorld = wp.xyz;
  vNormal = normalize(mat3(modelMatrix) * mat3(S) * normal);
  vRest = position;
  vRestN = normal;
  vAo = ao; vThick = thick; vZones = zones;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

export const WOOL = /* glsl */ `
uniform sampler2D uFelt;
uniform float uFeltScale;      // tiles per cm
uniform vec3 uPal[18];         // rust, cream, coal, pink, ember: dark, mid, light; then 3 accents
uniform float uBump;
// the felt mat seen from three sides; where the views meet, the fibre lying highest wins
vec4 feltAt(vec3 p, vec3 n) {
  vec3 w = abs(n); w *= w; w *= w;
  vec4 a = texture2D(uFelt, p.zy * uFeltScale + vec2(0.31, 0.73));
  vec4 b = texture2D(uFelt, p.xz * uFeltScale + vec2(0.57, 0.11));
  vec4 c = texture2D(uFelt, p.xy * uFeltScale + vec2(0.19, 0.43));
  vec3 k = w * (0.35 + vec3(a.a * (0.5 + a.r), b.a * (0.5 + b.r), c.a * (0.5 + c.r)));
  k = pow(k, vec3(6.0)); k /= (k.x + k.y + k.z + 1e-6);
  return a * k.x + b * k.y + c * k.z;
}
vec3 pal3(int i, float t) { return t < 0.5 ? mix(uPal[i], uPal[i + 1], t * 2.0) : mix(uPal[i + 1], uPal[i + 2], t * 2.0 - 1.0); }
// the colour of the fibre on top: each fibre decides for itself which wool it is where colours meet
vec3 woolColour(vec4 f, vec4 zn) {
  float sh = f.g, th = mix(0.1, 0.9, f.b);
  float th2 = mix(0.1, 0.9, fract(f.b * 7.31 + 0.13)), th3 = mix(0.1, 0.9, fract(f.b * 13.17 + 0.71)), th4 = mix(0.1, 0.9, fract(f.b * 3.7 + 0.37));
  const float e = 0.09;
  vec3 c = pal3(0, sh);
  if (sh > 0.965) c = uPal[15];                                  // a golden fibre in the rust
  vec3 cr = pal3(3, sh); if (sh < 0.012) cr = uPal[2];          // the odd rust fibre in the cream
  c = mix(c, cr, smoothstep(th - e, th + e, zn.x));
  c = mix(c, pal3(9, sh), smoothstep(th2 - e, th2 + e, zn.z));
  vec3 ck = pal3(6, sh); if (sh > 0.97) ck = uPal[16];           // an ember fibre in the soot
  c = mix(c, ck, smoothstep(th3 - e, th3 + e, zn.y));
  c = mix(c, pal3(12, sh), smoothstep(th4 - e, th4 + e, zn.w));
  return c;
}
// bump from a height in screen space (Mikkelsen's surface gradient)
vec3 bumpNormal(vec3 N, vec3 pos, float h, float k) {
  vec3 dpx = dFdx(pos), dpy = dFdy(pos);
  float dhx = dFdx(h), dhy = dFdy(h);
  vec3 r1 = cross(dpy, N), r2 = cross(N, dpx);
  float det = dot(dpx, r1);
  vec3 g = sign(det) * (dhx * r1 + dhy * r2);
  return normalize(abs(det) * N - k * g);
}
`;

export const feltFrag = /* glsl */ `
${LIGHT}
${WOOL}
uniform float uClay;
uniform float uTint;
varying vec3 vWorld;
varying vec3 vNormal;
varying vec3 vRest;
varying vec3 vRestN;
centroid varying float vAo;
centroid varying float vThick;
centroid varying vec4 vZones;

void main() {
  vec3 Ng = normalize(vNormal);
  vec3 V = normalize(cameraPosition - vWorld);
  if (dot(Ng, V) < -0.2) Ng = -Ng;
  vec4 zn = clamp(vZones, 0.0, 1.0);
  float thick = max(vThick, 0.0);
  float ao = clamp(vAo, 0.0, 1.0);
  // the wool
  vec4 f = feltAt(vRest, normalize(vRestN));
  vec3 alb = woolColour(f, zn);
  float depth = mix(0.72, 1.0, f.r);                // fibres lower in the mat sit in their neighbours' shade
  alb *= mix(0.65, 1.0, f.a) * depth * uTint;
  if (uClay > 0.5) alb = vec3(0.62);
  vec3 N = bumpNormal(Ng, vWorld, f.a * (0.35 + 0.65 * f.r), uBump);
  // key: wrapped diffuse (wool scatters light round the terminator), soft shadow
  float ndl = dot(N, uKeyDir);
  float wrap = 0.4;
  float diff = clamp((ndl + wrap) / (1.0 + wrap), 0.0, 1.0);
  float sh = shadowAt(vWorld + Ng * 0.03, 0.0015);
  vec3 col = alb * uKeyCol * diff * sh * mix(0.55, 1.0, ao);
  // the warm band at the terminator, where light scatters through the fibres
  float term = clamp(1.0 - abs(dot(Ng, uKeyDir)) * 2.5, 0.0, 1.0) * sh;
  col += alb * sqrt(alb) * uKeyCol * term * 0.22;
  // fill: sky from above, felt bounce from below
  float up = N.y * 0.5 + 0.5;
  col += alb * mix(uBounce, uSky, up) * ao;
  // rim: fibres at the edge catch the back light
  float rim = pow(1.0 - max(dot(Ng, V), 0.0), 3.0) * clamp(dot(Ng, uRimDir) * 0.5 + 0.5, 0.0, 1.0);
  col += mix(alb, vec3(dot(alb, vec3(0.33))), 0.3) * uRimCol * rim * ao;
  // light through thin felt (the ears) from the key behind them
  float through = exp(-thick * 4.0) * clamp(-dot(Ng, uKeyDir), 0.0, 1.0);
  col += alb * sqrt(alb) * uKeyCol * through * 0.7;
  // the tail's flame
  vec3 Lf = uFlamePos - vWorld; float df = length(Lf); Lf /= df;
  float fl = clamp((dot(N, Lf) + 0.4) / 1.4, 0.0, 1.0) / (1.0 + df * df * 0.35);
  col += alb * uFlameCol * fl * mix(0.5, 1.0, ao);
  // the felt next to the flame glows with it
  col += alb * uPal[13] * zn.w * zn.w * 1.6;
  gl_FragColor = vec4(col, 1.0);
}
`;

// ---------------------------------------------------------------- the fuzz: shells of loose fibres
// The pup's surface is drawn again, pushed out a little further each time (one instance per shell);
// each shell keeps only the fibres of the 3D fuzz volume that pass through it. Together they make
// the soft halo of loose fibres that every piece of felt has, brightest against the light.
export const shellVert = /* glsl */ `
${SKIN}
uniform sampler2D uShadow;
uniform mat4 uShadowMat;
uniform float uShells;
uniform float uFuzzLen;
attribute float ao;
attribute vec4 zones;
attribute float fuzz;
varying float vFuzz;
varying vec3 vWorld;
varying vec3 vNormal;
varying vec3 vRest;
varying float vT;
varying float vAo;
varying float vShadow;
varying vec4 vZones;
const vec2 PD[8] = vec2[](vec2(-0.7, -0.3), vec2(0.8, -0.6), vec2(-0.1, -0.9), vec2(0.3, 0.3), vec2(-0.8, 0.5), vec2(0.6, 0.8), vec2(-0.3, 0.9), vec2(0.95, 0.1));
void main() {
  float t = (float(gl_InstanceID) + 1.0) / uShells;
  vec3 rp = position + normal * uFuzzLen * t;
  mat4 S = skinMat();
  vec4 wp = modelMatrix * S * vec4(rp, 1.0);
  vWorld = wp.xyz;
  vNormal = normalize(mat3(modelMatrix) * mat3(S) * normal);
  vRest = rp; vT = t; vAo = ao; vZones = zones; vFuzz = fuzz;
  // the key's shadow, looked up per vertex (the fuzz is too fine to need it per pixel)
  vec4 sc = uShadowMat * wp; vec3 sp = sc.xyz / sc.w * 0.5 + 0.5; float lit = 0.0;
  for (int i = 0; i < 8; i++) lit += texture(uShadow, sp.xy + PD[i] * 0.004).r < sp.z - 0.002 ? 0.0 : 1.0;
  vShadow = lit / 8.0;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;
export const shellFrag = /* glsl */ `
uniform vec3 uKeyDir;
uniform vec3 uKeyCol;
uniform vec3 uSky;
uniform vec3 uBounce;
uniform vec3 uRimDir;
uniform vec3 uRimCol;
uniform vec3 uFlamePos;
uniform vec3 uFlameCol;
${WOOL}
uniform highp sampler3D uFuzz;
uniform float uFuzzScale;
uniform vec3 uBoil;
uniform float uFuzzDensity;
uniform vec2 uFuzzEdge;
varying float vFuzz;
varying vec3 vWorld;
varying vec3 vNormal;
varying vec3 vRest;
varying float vT;
varying float vAo;
varying float vShadow;
varying vec4 vZones;
void main() {
  vec4 f = texture(uFuzz, vRest * uFuzzScale + uBoil);
  // each fibre reaches its own height: a fibre's random number says how far out it gets
  // most fibres are short (the felt is firm), a few stand well out
  float r = fract(f.b * 9.17);
  float reach = (0.12 + 0.88 * r * r * r) * clamp(vFuzz, 0.0, 1.0);
  float a = smoothstep(uFuzzEdge.x, uFuzzEdge.y, f.r) * (1.0 - smoothstep(reach * 0.6 - 0.02, reach, vT)) * uFuzzDensity;
  // face-on you look down between the fibres to the felt; edge-on they stack up
  float nv = abs(dot(normalize(vNormal), normalize(cameraPosition - vWorld)));
  a *= mix(1.0, 0.45, nv * nv);
  if (a < 0.02) discard;
  vec4 zn = clamp(vZones, 0.0, 1.0);
  vec3 alb = woolColour(vec4(1.0, f.g, f.b, 1.0), zn);
  vec3 N = normalize(vNormal), V = normalize(cameraPosition - vWorld);
  float ao = clamp(vAo, 0.0, 1.0);
  float root = mix(0.72, 1.0, vT);                 // fibres darker near the felt
  // fibres scatter light all round, and glow when lit from behind
  float diff = clamp((dot(N, uKeyDir) + 0.7) / 1.7, 0.0, 1.0);
  float fwd = pow(clamp(dot(-V, uKeyDir), 0.0, 1.0), 3.0);
  vec3 col = alb * uKeyCol * (diff + fwd * 1.2) * vShadow * root * mix(0.6, 1.0, ao);
  col += alb * mix(uBounce, uSky, N.y * 0.5 + 0.5) * ao * root;
  float rimF = pow(clamp(dot(-V, uRimDir), 0.0, 1.0), 2.0) + 0.35 * pow(1.0 - abs(dot(N, V)), 2.0) * clamp(dot(N, uRimDir) * 0.5 + 0.5, 0.0, 1.0);
  col += mix(alb, vec3(dot(alb, vec3(0.33))), 0.4) * uRimCol * rimF * 1.2 * ao;
  vec3 Lf = uFlamePos - vWorld; float df = length(Lf);
  col += alb * uFlameCol * (0.5 + 0.5 * dot(N, Lf / df)) / (1.0 + df * df * 0.35);
  col += alb * uPal[13] * zn.w * zn.w * 1.6;
  gl_FragColor = vec4(col, a);
}
`;

// the flame's own fuzz: glowing loose fibres, brightest near the light inside
export const flameShellFrag = /* glsl */ `
uniform highp sampler3D uFuzz;
uniform float uFuzzScale;
uniform vec3 uBoil;
uniform vec3 uLed;
uniform float uFlameGain;
uniform vec2 uFuzzEdge;
varying float vFuzz;
varying vec3 vWorld;
varying vec3 vNormal;
varying vec3 vRest;
varying float vT;
varying float vAo;
varying float vShadow;
varying vec4 vZones;
vec3 fireRamp(float g) {
  vec3 c = mix(vec3(0.55, 0.05, 0.02), vec3(1.0, 0.22, 0.03), smoothstep(0.0, 0.35, g));
  c = mix(c, vec3(1.0, 0.55, 0.08), smoothstep(0.3, 0.7, g));
  c = mix(c, vec3(1.0, 0.85, 0.35), smoothstep(0.65, 1.1, g));
  return c;
}
void main() {
  vec4 f = texture(uFuzz, vRest * uFuzzScale * 0.8 + uBoil * 3.0);
  float r = fract(f.b * 9.17);
  float reach = 0.2 + 0.8 * r * r;
  float a = smoothstep(uFuzzEdge.x, uFuzzEdge.y, f.r) * (1.0 - smoothstep(reach * 0.5, reach, vT));
  if (a < 0.02) discard;
  float dl = length(vWorld - uLed);
  float g = 1.3 / (1.0 + dl * dl * 1.1) * mix(1.0, 0.55, vT) + (f.g - 0.5) * 0.2;
  gl_FragColor = vec4(fireRamp(g) * max(g, 0.0) * uFlameGain, a);
}
`;

// ---------------------------------------------------------------- stray fibres
// Each is a ribbon along a curling polyline, turned to face the camera. A wool fibre is about 30
// microns across, far thinner than a pixel at any of these distances, so the ribbon is drawn one
// pixel wide and as transparent as the fibre is thin: it covers the pixel as much as the fibre would.
export const strandVert = /* glsl */ `
${SKIN}
uniform sampler2D uShadow;
uniform mat4 uShadowMat;
uniform float uPx;          // the world size of one pixel, per unit of distance from the camera
uniform float uFibreW;      // the fibre's own width
attribute vec3 tangent;
attribute vec4 info;        // side, how far along, shade, colour threshold
attribute vec4 root;        // the root's surface normal and occlusion
attribute vec4 zones;
varying vec3 vWorld; varying vec3 vT; varying vec4 vInfo; varying vec4 vZones; varying vec4 vRoot;
varying float vShadow; varying float vCover;
const vec2 PD[4] = vec2[](vec2(-0.7, -0.3), vec2(0.8, -0.6), vec2(-0.3, 0.9), vec2(0.6, 0.8));
void main() {
  mat4 S = skinMat();
  vec4 wp = modelMatrix * S * vec4(position, 1.0);
  vec3 T = normalize(mat3(modelMatrix) * mat3(S) * tangent);
  vec3 V = cameraPosition - wp.xyz; float dist = length(V); V /= dist;
  vec3 side = cross(T, V); float sl = length(side);
  side = sl > 1e-4 ? side / sl : vec3(1.0, 0.0, 0.0);
  float w = uFibreW * (1.0 - 0.55 * info.y);
  float ww = max(w, uPx * dist * 1.1);
  vCover = w / ww;
  wp.xyz += side * info.x * ww * 0.5;
  vec4 sc = uShadowMat * wp; vec3 sp = sc.xyz / sc.w * 0.5 + 0.5; float lit = 0.0;
  for (int i = 0; i < 4; i++) lit += texture(uShadow, sp.xy + PD[i] * 0.003).r < sp.z - 0.002 ? 0.0 : 1.0;
  vShadow = lit / 4.0;
  vWorld = wp.xyz; vT = T; vInfo = info; vZones = zones;
  vRoot = vec4(normalize(mat3(modelMatrix) * mat3(S) * root.xyz), root.w);
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;
export const strandFrag = /* glsl */ `
uniform vec3 uKeyDir;
uniform vec3 uKeyCol;
uniform vec3 uSky;
uniform vec3 uBounce;
uniform vec3 uRimDir;
uniform vec3 uRimCol;
uniform vec3 uFlamePos;
uniform vec3 uFlameCol;
uniform float uStrandAlpha;
${WOOL}
varying vec3 vWorld; varying vec3 vT; varying vec4 vInfo; varying vec4 vZones; varying vec4 vRoot;
varying float vShadow; varying float vCover;
void main() {
  vec3 T = normalize(vT), V = normalize(cameraPosition - vWorld);
  float ao = mix(clamp(vRoot.w, 0.0, 1.0), 1.0, vInfo.y * 0.6);      // the tip is out in the open more than the root
  vec4 zn = clamp(vZones, 0.0, 1.0);
  vec3 alb = woolColour(vec4(1.0, vInfo.z, vInfo.w, 1.0), zn);
  // a fibre is a thin cylinder: lit by how square it lies to the light (Kajiya-Kay), and it glows
  // when the light is behind it
  float kt = dot(T, uKeyDir), kd = sqrt(max(0.0, 1.0 - kt * kt));
  float fwd = pow(clamp(dot(-V, uKeyDir), 0.0, 1.0), 4.0);
  vec3 col = alb * uKeyCol * (kd * 0.7 + fwd * 1.6) * vShadow;
  col += alb * mix(uBounce, uSky, vRoot.y * 0.5 + 0.5) * ao;
  float rt = dot(T, uRimDir), rd = sqrt(max(0.0, 1.0 - rt * rt));
  float back = pow(clamp(dot(-V, uRimDir), 0.0, 1.0), 2.0);
  col += mix(alb, vec3(dot(alb, vec3(0.33))), 0.35) * uRimCol * (back * 2.2 + rd * 0.35) * ao;
  vec3 Lf = uFlamePos - vWorld; float df = length(Lf);
  col += alb * uFlameCol * (0.6 + 0.4 * sqrt(max(0.0, 1.0 - pow(dot(T, Lf / df), 2.0)))) / (1.0 + df * df * 0.35);
  col += alb * uPal[13] * zn.w * zn.w * 1.6;
  float a = vCover * uStrandAlpha * smoothstep(0.0, 0.12, vInfo.y) * (1.0 - 0.7 * smoothstep(0.6, 1.0, vInfo.y));
  if (a < 0.004) discard;
  gl_FragColor = vec4(col, a);
}
`;

// ---------------------------------------------------------------- the mouth: embroidery thread
// three plies twisted together, mercerised cotton with a soft sheen along the twist; the ends dive
// into the felt
export const threadVert = /* glsl */ `
${SKIN}
uniform float uRadius;
uniform float uStitches;
varying vec3 vWorld; varying vec3 vNormal; varying vec2 vUv;
void main() {
  float taper = mix(0.25, 1.0, smoothstep(0.0, 0.09, uv.x) * (1.0 - smoothstep(0.91, 1.0, uv.x)));
  // a backstitch: the thread dips into the felt between stitches
  float st = fract(uv.x * uStitches);
  taper *= 1.0 - 0.45 * (1.0 - smoothstep(0.0, 0.12, min(st, 1.0 - st)));
  vec3 centre = position - normal * uRadius;
  vec3 p = centre + normal * uRadius * taper - normal * uRadius * (1.0 - taper) * 1.5;
  mat4 S = skinMat();
  vec4 wp = modelMatrix * S * vec4(p, 1.0);
  vWorld = wp.xyz; vNormal = normalize(mat3(modelMatrix) * mat3(S) * normal); vUv = uv;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;
export const threadFrag = /* glsl */ `
${LIGHT}
uniform vec3 uThreadCol;
uniform float uLength;
varying vec3 vWorld; varying vec3 vNormal; varying vec2 vUv;
void main() {
  vec3 N = normalize(vNormal), V = normalize(cameraPosition - vWorld);
  float twist = vUv.x * uLength / 0.045;             // one turn of the twist every 0.45 mm
  float ph = fract((vUv.y + twist) * 3.0);           // across one ply
  float ply = sin(ph * 3.14159);
  ply = mix(0.55, 1.0, ply);
  float sh = shadowAt(vWorld + N * 0.02, 0.002);
  float diff = max(dot(N, uKeyDir), 0.0);
  vec3 alb = uThreadCol * ply;
  vec3 col = alb * (uKeyCol * diff * sh + uSky * 0.8);
  // sheen along the ply: strongest at the crown of each ply, facing the key
  vec3 H = normalize(uKeyDir + V);
  float spec = pow(max(dot(N, H), 0.0), 18.0) * ply * ply * sh;
  col += vec3(0.6, 0.55, 0.5) * uKeyCol * spec * 0.06;
  gl_FragColor = vec4(col, 1.0);
}
`;

// shadow depth for skinned meshes
export const depthVert = /* glsl */ `
${SKIN}
void main() { gl_Position = projectionMatrix * viewMatrix * modelMatrix * skinMat() * vec4(position, 1.0); }
`;
export const depthVertRigid = /* glsl */ `
uniform mat4 uBone;
void main() { gl_Position = projectionMatrix * viewMatrix * uBone * modelMatrix * vec4(position, 1.0); }
`;
export const depthFrag = /* glsl */ `void main() { gl_FragColor = vec4(1.0); }`;

// ---------------------------------------------------------------- the flame: felt with a light inside
export const flameFrag = /* glsl */ `
${LIGHT}
${WOOL}
uniform vec3 uLed;
uniform float uFlameGain;
varying vec3 vWorld;
varying vec3 vNormal;
varying vec3 vRest;
varying vec3 vRestN;
centroid varying float vAo;
centroid varying float vThick;
centroid varying vec4 vZones;
vec3 fireRamp(float g) {
  vec3 c = mix(vec3(0.55, 0.05, 0.02), vec3(1.0, 0.22, 0.03), smoothstep(0.0, 0.35, g));
  c = mix(c, vec3(1.0, 0.55, 0.08), smoothstep(0.3, 0.7, g));
  c = mix(c, vec3(1.0, 0.85, 0.35), smoothstep(0.65, 1.1, g));
  c = mix(c, vec3(1.0, 0.97, 0.82), smoothstep(1.05, 1.6, g));
  return c;
}
void main() {
  vec3 N = normalize(vNormal), V = normalize(cameraPosition - vWorld);
  if (dot(N, V) < -0.2) N = -N;
  float t = clamp(vZones.x, 0.0, 1.0);
  float thin = exp(-max(vThick, 0.0) * 2.6);
  float dl = length(vWorld - uLed);
  float g = 1.55 / (1.0 + dl * dl * 1.1) * (0.55 + 0.75 * thin);
  float edge = pow(1.0 - clamp(dot(N, V), 0.0, 1.0), 2.0);
  g *= 1.0 + edge * 0.35;
  // it is wool: fibres lying over each other, the ones on top a little brighter
  vec4 f = feltAt(vRest * 1.4, normalize(vRestN));
  g *= mix(0.62, 1.15, f.a * (0.35 + 0.65 * f.r));
  g += (f.g - 0.5) * 0.18;
  vec3 em = fireRamp(g) * max(g, 0.0) * uFlameGain;
  // a little ordinary light on the felt so its form still reads
  vec3 lit = vec3(1.0, 0.45, 0.12) * (uKeyCol * max(dot(N, uKeyDir), 0.0) * 0.12 + uSky * 0.2);
  gl_FragColor = vec4(em + lit, 1.0);
}
`;

// ---------------------------------------------------------------- glass bead eyes
// The studio as the bead sees it: a big window (with its cross bar), a warm floor, a dim room.
export const ENV = /* glsl */ `
uniform vec3 uWinDir;
vec3 studio(vec3 d) {
  vec3 c = mix(vec3(0.05, 0.045, 0.05), vec3(0.16, 0.13, 0.12), smoothstep(-0.3, 0.6, d.y));
  c = mix(c, vec3(0.22, 0.12, 0.07), 1.0 - smoothstep(-0.5, 0.0, d.y));  // warm floor
  // window: a soft-edged rectangle round uWinDir, with a cross bar
  vec3 w = normalize(uWinDir), r = normalize(cross(vec3(0.0, 1.0, 0.0), w)), u = cross(w, r);
  float fw = dot(d, w);
  if (fw > 0.0) {
    vec2 q = vec2(dot(d, r), dot(d, u)) / fw;
    float win = (1.0 - smoothstep(0.36, 0.42, abs(q.x))) * (1.0 - smoothstep(0.48, 0.55, abs(q.y)));
    float bars = smoothstep(0.012, 0.03, abs(q.x)) * smoothstep(0.012, 0.03, abs(q.y - 0.06));
    c += vec3(5.0, 4.7, 4.3) * win * bars;
  }
  return c;
}
`;

export const eyeVert = /* glsl */ `
uniform mat4 uBone;
varying vec3 vWorld; varying vec3 vNormal;
void main() {
  vec4 wp = uBone * modelMatrix * vec4(position, 1.0);     // placed on the face at rest, then carried by the head
  vWorld = wp.xyz; vNormal = normalize(mat3(uBone) * mat3(modelMatrix) * normal);
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;
export const eyeFrag = /* glsl */ `
${LIGHT}
${ENV}
uniform vec3 uBase;
uniform float uGloss;
varying vec3 vWorld; varying vec3 vNormal;
void main() {
  vec3 N = normalize(vNormal), V = normalize(cameraPosition - vWorld);
  vec3 R = reflect(-V, N);
  float f = 0.04 + 0.96 * pow(1.0 - max(dot(N, V), 0.0), 5.0);
  float sh = shadowAt(vWorld + N * 0.02, 0.002);
  vec3 col = uBase * (0.15 + 0.85 * max(dot(N, uKeyDir), 0.0) * sh);
  col += studio(R) * mix(0.06, 1.0, f) * uGloss * mix(0.35, 1.0, sh);
  gl_FragColor = vec4(col, 1.0);
}
`;

// ---------------------------------------------------------------- the ground and the backdrop
export const groundVert = /* glsl */ `
varying vec3 vWorld; varying vec3 vNormal;
void main() { vec4 wp = modelMatrix * vec4(position, 1.0); vWorld = wp.xyz; vNormal = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * wp; }
`;
// the table: charcoal felt, a little lumpy, in patches of lighter and darker wool; the pup's shade on
// it comes from spheres standing in for its body (analytic occlusion)
export const groundFrag = /* glsl */ `
${LIGHT}
${BACKDROP}
${WOOL}
uniform vec3 uGPal[3];
uniform vec4 uOcc[10];
uniform float uGTile;
varying vec3 vWorld; varying vec3 vNormal;
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  float a = hash12(i), b = hash12(i + vec2(1, 0)), c = hash12(i + vec2(0, 1)), d = hash12(i + vec2(1, 1));
  return mix(mix(a, b, f.x), mix(c, d, f.x), f.y); }
void main() {
  vec3 Ng = normalize(vNormal);
  vec4 f = texture2D(uFelt, vWorld.xz / uGTile + vec2(0.13, 0.71));
  float sh0 = f.g;
  vec3 alb = sh0 < 0.5 ? mix(uGPal[0], uGPal[1], sh0 * 2.0) : mix(uGPal[1], uGPal[2], sh0 * 2.0 - 1.0);
  if (sh0 > 0.985) alb = vec3(0.35, 0.08, 0.02);                    // the odd ember-red fibre
  float patchy = vn(vWorld.xz * 0.35) * 0.6 + vn(vWorld.xz * 1.1) * 0.4;
  alb *= mix(0.75, 1.15, patchy) * mix(0.7, 1.0, f.r) * mix(0.7, 1.0, f.a);
  vec3 N = bumpNormal(Ng, vWorld, f.a * (0.3 + 0.7 * f.r), uBump * 1.5);
  // occlusion from the pup
  float occ = 0.0;
  for (int i = 0; i < 10; i++) {
    vec3 d = uOcc[i].xyz - vWorld; float l = length(d); float r = uOcc[i].w;
    occ += clamp(dot(Ng, d / l), 0.0, 1.0) * (r * r) / (l * l);
  }
  float ao = clamp(1.0 - occ * 0.9, 0.0, 1.0);
  float sh = shadowAt(vWorld + Ng * 0.02, 0.0015);
  float ndl = dot(N, uKeyDir);
  vec3 col = alb * uKeyCol * clamp((ndl + 0.3) / 1.3, 0.0, 1.0) * sh * mix(0.6, 1.0, ao);
  col += alb * mix(uBounce, uSky, N.y * 0.5 + 0.5) * ao;
  vec3 Lf = uFlamePos - vWorld; float df = length(Lf);
  col += alb * uFlameCol * max(dot(N, Lf / df), 0.0) / (1.0 + df * df * 0.35) * mix(0.4, 1.0, ao);
  // the table melts into the far wall, as it does through a macro lens
  vec3 vd = normalize(vWorld - cameraPosition);
  float fog = smoothstep(14.0, 70.0, length(vWorld.xz));
  col = mix(col, backdrop(normalize(vec3(vd.x, 0.0, vd.z))), fog);
  gl_FragColor = vec4(col, 1.0);
}
`;

export const backVert = /* glsl */ `
varying vec2 vUv;
void main() { vUv = uv; gl_Position = vec4(position.xy, 0.99999, 1.0); }
`;
export const backFrag = /* glsl */ `
${BACKDROP}
uniform vec3 uCamR; uniform vec3 uCamU; uniform vec3 uCamF; uniform vec2 uTan;
varying vec2 vUv;
void main() {
  vec2 q = vUv * 2.0 - 1.0;
  vec3 d = normalize(uCamF + uCamR * q.x * uTan.x + uCamU * q.y * uTan.y);
  gl_FragColor = vec4(backdrop(d), 1.0);
}
`;

// ---------------------------------------------------------------- post: tone and finish
export const postVert = /* glsl */ `
varying vec2 vUv;
void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;
export const finishFrag = /* glsl */ `
uniform sampler2D tColor;
uniform sampler2D tBloom;
uniform float uBloom;
uniform float uExposure;
uniform vec2 uRes;
uniform float uGrain;
uniform float uFrame;
varying vec2 vUv;
uniform float uSat;
uniform float uContrast;
uniform vec2 uLook;            // AgX look: power and saturation in AgX's own space (1.35, 1.4 is Blender's "Punchy")
// AgX (Troy Sobotka), as three.js has it: a film-like curve that keeps saturated oranges orange
// instead of skewing them yellow the way per-channel curves do
vec3 agxContrast(vec3 x) { vec3 x2 = x * x, x4 = x2 * x2; return 15.5 * x4 * x2 - 40.14 * x4 * x + 31.96 * x4 - 6.868 * x2 * x + 0.4298 * x2 + 0.1191 * x - 0.00232; }
vec3 agx(vec3 c) {
  const mat3 toRec2020 = mat3(vec3(0.6274, 0.0691, 0.0164), vec3(0.3293, 0.9195, 0.0880), vec3(0.0433, 0.0113, 0.8956));
  const mat3 fromRec2020 = mat3(vec3(1.6605, -0.1246, -0.0182), vec3(-0.5876, 1.1329, -0.1006), vec3(-0.0728, -0.0083, 1.1187));
  const mat3 inset = mat3(vec3(0.856627153315983, 0.137318972929847, 0.11189821299995), vec3(0.0951212405381588, 0.761241990602591, 0.0767994186031903), vec3(0.0482516061458583, 0.101439036467562, 0.811302368396859));
  const mat3 outset = mat3(vec3(1.1271005818144368, -0.1413297634984383, -0.14132976349843826), vec3(-0.11060664309660323, 1.157823702216272, -0.11060664309660294), vec3(-0.016493938717834573, -0.016493938717834257, 1.2519364065950405));
  c = inset * (toRec2020 * c);
  c = clamp((log2(max(c, 1e-10)) + 12.47393) / 16.5, 0.0, 1.0);
  c = agxContrast(c);
  c = pow(max(c, 0.0), vec3(uLook.x));
  float lp = dot(c, vec3(0.2126, 0.7152, 0.0722));
  c = lp + uLook.y * (c - lp);
  c = outset * c;
  c = pow(max(c, 0.0), vec3(2.2));
  return clamp(fromRec2020 * c, 0.0, 1.0);
}
float h(vec2 p) { vec3 p3 = fract(vec3(p.xyx) * .1031); p3 += dot(p3, p3.yzx + 33.33); return fract((p3.x + p3.y) * p3.z); }
void main() {
  vec3 c = (texture2D(tColor, vUv).rgb + texture2D(tBloom, vUv).rgb * uBloom) * uExposure;
  c = agx(c);
  float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  c = max(mix(vec3(l), c, uSat), 0.0);
  c = pow(c, vec3(uContrast)) * pow(0.18, 1.0 - uContrast);       // contrast round middle grey
  // vignette
  vec2 q = vUv - 0.5; q.x *= uRes.x / uRes.y;
  c *= 1.0 - 0.35 * smoothstep(0.35, 1.0, length(q));
  c = pow(c, vec3(1.0 / 2.2));
  c += (h(vUv * uRes + uFrame * 17.0) - 0.5) * uGrain;
  gl_FragColor = vec4(c, 1.0);
}
`;
