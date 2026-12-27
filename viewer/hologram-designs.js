// THE HOLOGRAMS TO CHOOSE FROM. Each is a scene of light, about three units in radius, that moves with t (time) and v (his voice, 0 to 1).
// A new one: add it to DESIGNS with an id, a name, a line about it, the words that call it, and make(), which returns {group, move(t, v)}.
import * as THREE from 'three';

const TAU = Math.PI * 2, C = hex => new THREE.Color(hex), CYAN = C('#5cdcff'), ICE = C('#d6f6ff'), BLUE = C('#2f7bff'), GOLD = C('#ffb84d'), VIOLET = C('#a06bff'), PINK = C('#ff5fa8'), GREEN = C('#4dffb8');
const ADD = {transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending};
const light = (color, opacity) => new THREE.MeshBasicMaterial({color, opacity, side: THREE.DoubleSide, ...ADD});
const wire = (color, opacity) => new THREE.LineBasicMaterial({color, opacity, ...ADD});
const group = (...kids) => { const g = new THREE.Group(); g.add(...kids.filter(Boolean)); return g; };
const arc = (radius, wide, from, long, color, alpha) => new THREE.Mesh(new THREE.RingGeometry(radius, radius + wide, Math.max(8, Math.ceil(long * 48)), 1, from, long), light(color, alpha));
const dice = seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647;      // the same shape every time
const NOISE = `float hash(vec3 p) { p = fract(p * .3183099 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float noise(vec3 x) { vec3 i = floor(x), f = fract(x); f = f * f * (3. - 2. * f);
    return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y), mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z); }
  float fbm(vec3 p) { return noise(p) * .55 + noise(p * 2.1) * .28 + noise(p * 4.3) * .17; }`;

let soft = null;
function glow(color, size) {
  if (!soft) {
    const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'), r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    r.addColorStop(0, '#fff'); r.addColorStop(.18, 'rgba(255,255,255,.5)'); r.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = r; g.fillRect(0, 0, 128, 128); soft = new THREE.CanvasTexture(c);
  }
  const s = new THREE.Sprite(new THREE.SpriteMaterial({map: soft, color, ...ADD})); s.scale.setScalar(size); return s;
}
// Points of light. `where` is GLSL that sets p (place), heat (0 to 1, towards the second colour) and big (size) from position, seed and extra.
function dots(n, fill, where, a = CYAN, b = GOLD) {
  const at = new Float32Array(n * 3), seed = new Float32Array(n), extra = new Float32Array(n * 3), rnd = dice(n + 7);
  for (let i = 0; i < n; i++) { const [p, e = [0, 0, 0]] = fill(i, rnd); at.set(p, i * 3); extra.set(e, i * 3); seed[i] = rnd(); }
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(at, 3)); geo.setAttribute('seed', new THREE.BufferAttribute(seed, 1)); geo.setAttribute('extra', new THREE.BufferAttribute(extra, 3));
  const m = new THREE.Points(geo, new THREE.ShaderMaterial({...ADD, uniforms: {t: {value: 0}, v: {value: 0}, px: {value: 1}, a: {value: a}, b: {value: b}},
    vertexShader: `uniform float t, v, px; attribute float seed; attribute vec3 extra; varying float hot, front; ${NOISE}
      void main() { vec3 p = position; float heat = 0., big = 1.; ${where}
        vec4 m = modelViewMatrix * vec4(p, 1.); hot = clamp(heat, 0., 1.); front = smoothstep(-12.6, -7.8, m.z);
        gl_Position = projectionMatrix * m; gl_PointSize = px * big * 2.6 * 9.9 / -m.z; }`,
    fragmentShader: `uniform vec3 a, b; varying float hot, front; void main() { float d = length(gl_PointCoord - .5); if (d > .5) discard; gl_FragColor = vec4(mix(a, b, hot) * (.5 + hot), (1. - d * 2.) * (.12 + 1.1 * front)); }`}));
  m.frustumCulled = false; return m;
}
// A flat picture made of light, drawn by a shader. uv runs from -1 to 1.
const sheet = (size, body, extra = '') => new THREE.Mesh(new THREE.PlaneGeometry(size, size), new THREE.ShaderMaterial({...ADD, side: THREE.DoubleSide, uniforms: {t: {value: 0}, v: {value: 0}, a: {value: CYAN}, b: {value: GOLD}},
  vertexShader: 'varying vec2 at; void main() { at = uv * 2. - 1.; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
  fragmentShader: `uniform float t, v; uniform vec3 a, b; varying vec2 at; ${NOISE} ${extra} void main() { vec2 uv = at; vec3 col = vec3(0.); float r = length(uv), an = atan(uv.y, uv.x); ${body} gl_FragColor = vec4(col, 1.); }`}));
// A line is always one drawn dot wide, so the finer the drawing, the thinner it gets: `thin` gives its light back.
const run = (g, t, v, px, thin = 1) => g.traverse(o => {
  const m = o.material, u = m?.uniforms; if (u?.t) { u.t.value = t; u.v.value = v; if (u.px) u.px.value = px; if (u.thin) u.thin.value = thin; }
  if (o.isLine && m.isLineBasicMaterial) { m.userData.color ||= m.color.clone(); m.color.copy(m.userData.color).multiplyScalar(thin); }
});

// the ring of voice bars, with a fine scale outside it
function dial(radius = 2.44, cold = CYAN, warm = GOLD) {
  const N = 144, bars = new THREE.InstancedMesh(new THREE.PlaneGeometry(.026, 1), light(0xffffff, .85), N), ticks = new THREE.InstancedMesh(new THREE.PlaneGeometry(.009, .06), light(cold, .5), 180), m = new THREE.Object3D(), tint = new THREE.Color();
  const put = (mesh, i, n, r, tall) => { const a = i / n * TAU; m.position.set(Math.cos(a) * r, Math.sin(a) * r, 0); m.rotation.z = a - Math.PI / 2; m.scale.set(1, tall, 1); m.updateMatrix(); mesh.setMatrixAt(i, m.matrix); };
  for (let i = 0; i < 180; i++) put(ticks, i, 180, radius + .5, i % 15 ? 1 : 2.4);
  const g = group(bars, ticks);
  g.move = (t, v) => {
    for (let i = 0; i < N; i++) {
      const s = Math.min(i, N - i) / (N / 2), wave = Math.abs(Math.sin(s * 9 + t * 5.1) * .5 + Math.sin(s * 23 - t * 7.3) * .3 + Math.sin(s * 41 + t * 11) * .2), tall = .03 + v * wave * (.95 - s * .4);
      put(bars, i, N, radius + tall / 2, tall); bars.setColorAt(i, tint.copy(cold).lerp(warm, Math.min(1, tall * 1.6)));
    }
    bars.instanceMatrix.needsUpdate = true; bars.instanceColor.needsUpdate = true; ticks.rotation.z = -t * .08;
  };
  return g;
}
// the projector underneath: rings on the floor and a cone of light rising from them
function projector(color, y = -2.72) {
  const floor = group(arc(.5, .03, 0, TAU, color, .8), arc(.95, .012, 0, TAU, color, .6), ...[0, 1, 2, 3].map(i => arc(1.12, .09, i * TAU / 4, 1.1, color, .55)), arc(1.5, .015, 0, TAU, color, .45), ...Array.from({length: 24}, (_, i) => arc(1.6, .06, i * TAU / 24, .05, color, .6)));
  const cone = new THREE.Mesh(new THREE.CylinderGeometry(2.3, .55, 4.4, 128, 1, true), new THREE.ShaderMaterial({...ADD, side: THREE.DoubleSide, uniforms: {t: {value: 0}, v: {value: 0}, a: {value: color}},
    vertexShader: 'varying vec2 at; void main() { at = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `uniform float t, v; uniform vec3 a; varying vec2 at; ${NOISE} void main() { float ray = noise(vec3(at.x * 90., t * .6, 2.)) * noise(vec3(at.x * 31., t * .3, 9.)); gl_FragColor = vec4(a * pow(max(0., 1. - at.y), 2.2) * (.015 + ray * (.17 + v * .35)), 1.); }`}));
  floor.rotation.x = -Math.PI / 2; cone.position.y = 2.2; const g = group(floor, cone); g.position.y = y; g.move = t => { floor.rotation.z = t * .25; }; return g;
}
const sway = (g, t, x = .14, y = .24) => g.rotation.set(Math.sin(t * .31) * x, Math.cos(t * .26) * y, 0);

// ---- 1. THE VOICE CORE ----
function core() {
  const ball = dots(5200, i => { const y = 1 - 2 * (i + .5) / 5200, r = Math.sqrt(1 - y * y), a = i * 2.399963; return [[r * Math.cos(a), y, r * Math.sin(a)]]; },
    `float n = sin(p.x * 5. + t * 1.7) * sin(p.y * 6. - t * 1.3) * sin(p.z * 5. + t * 1.1) + .5 * sin(p.y * 13. + t * 3.) * sin(p.x * 11. - t * 2.);
     heat = n * .8 + v * .5 - .1; p *= 1.04 + n * (.05 + v * .42) + v * .1 + step(.965, seed) * (.2 + v * .8) * fract(seed * 91. + t * .22); big = .8 + heat * .8;`);
  const cage = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(.6, 1)), wire(GOLD, .6)), shell = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(1.42, 2)), wire(BLUE, .28)), heart = glow(CYAN, 1.6), d = dial();
  const rings = [[1.56, .03, [[0, 2.3], [2.6, 1.1], [4.1, 1.7]], CYAN, .8, .5, .2, .5], [1.68, .01, [[0, TAU]], CYAN, .5, .5, .2, 0], [1.86, .06, [[.3, .9], [2.4, .5], [3.5, 1.4]], GOLD, .75, -.9, .5, -.8], [2.0, .012, [[0, 5.2]], GOLD, .5, -.9, .5, .35], [2.22, .04, [[0, 1.2], [1.5, .3], [3.1, 1.9]], CYAN, .65, 1.05, -.6, .6]]
    .map(([r, w, arcs, color, alpha, x, y, speed]) => { const turn = group(...arcs.map(([from, long]) => arc(r, w, from, long, color, alpha))), tilt = group(turn); return {tilt, turn, x, y, speed}; });
  return {group: group(ball, cage, shell, heart, d, ...rings.map(r => r.tilt)), move(t, v) {
    ball.rotation.y = t * .35; cage.rotation.set(t * .5, t * .7, 0); cage.scale.setScalar(1 + v * .5); shell.rotation.set(-t * .12, t * .2, 0); shell.scale.setScalar(1 + v * .06); heart.scale.setScalar(1.5 + v * 1.8); heart.material.opacity = .25 + v * .5;
    for (const r of rings) { r.turn.rotation.z = t * r.speed; r.tilt.rotation.set(r.x + Math.sin(t * .4 + r.y) * .16, r.y + Math.cos(t * .33 + r.x) * .22, 0); }
    sway(d, t); d.move(t, v);
  }};
}

// ---- 2. THE REACTOR ----
function reactor() {
  const solid = (inner, outer, from, long, deep) => { const s = new THREE.Shape(); s.absarc(0, 0, outer, from, from + long, false); s.absarc(0, 0, inner, from + long, from, true); const g = new THREE.ExtrudeGeometry(s, {depth: deep, bevelEnabled: false, curveSegments: 16}); g.translate(0, 0, -deep / 2); return g; };
  const block = (geo, color, line, fill) => group(new THREE.Mesh(geo, light(color, fill)), new THREE.LineSegments(new THREE.EdgesGeometry(geo, 24), wire(color, line)));
  const ring = (n, inner, outer, gap, deep, color, line, fill) => group(...Array.from({length: n}, (_, i) => block(solid(inner, outer, i * TAU / n + gap / 2, TAU / n - gap, deep), color, line, fill)));
  const heart = sheet(2.1, `float swirl = fbm(vec3(cos(an + r * 3. - t * 1.4) * 2.2, sin(an + r * 3. - t * 1.4) * 2.2, r * 3. - t)); float edge = smoothstep(1., .82, r);
    col = mix(a, vec3(1.), exp(-r * (4.6 - v * 1.6))) * (pow(swirl, 3.) * 2. + exp(-r * 6.) * (1. + v * 2.)) * edge + a * exp(-abs(r - .86) * 42.) * (.7 + v);`);
  const coils = ring(10, 1.12, 1.56, .16, .42, CYAN, .8, .07), wind = group(...Array.from({length: 10}, (_, i) => group(...[-1, 0, 1].map(k => arc(1.2 + (k + 1) * .13, .035, i * TAU / 10 + .14, TAU / 10 - .28, GOLD, .75)))));
  const teeth = ring(36, 1.72, 1.82, .07, .14, ICE, .55, .1), plates = ring(6, 1.94, 2.2, .14, .2, CYAN, .6, .05), outer = group(arc(2.28, .012, 0, TAU, CYAN, .7), arc(2.34, .045, .2, 1.1, GOLD, .9), arc(2.34, .045, 3.3, 1.6, GOLD, .9)), d = dial(2.48);
  const hex = group(...[0, 1, 2].map(i => new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(Array.from({length: 6}, (_, k) => new THREE.Vector3(Math.cos(k * TAU / 6) * (.5 + i * .12), Math.sin(k * TAU / 6) * (.5 + i * .12), 0))), wire(ICE, .8 - i * .2))));
  heart.position.z = -.1; hex.position.z = .3; teeth.position.z = .12; plates.position.z = -.16; wind.position.z = .24;
  const all = group(heart, coils, wind, teeth, plates, outer, d, hex);
  return {group: all, move(t, v) {
    sway(all, t, .3, .48); teeth.rotation.z = t * .5; plates.rotation.z = -t * .16; outer.rotation.z = t * .8; hex.rotation.z = -t * .6; hex.position.z = .3 + v * .35; hex.scale.setScalar(1 + v * .4); coils.rotation.z = wind.rotation.z = t * .04;
    wind.children.forEach((c, i) => c.children.forEach((m, k) => { m.material.opacity = .22 + .5 * Math.max(0, Math.sin(t * 4 - i * TAU / 10 * 2)) + v * (.5 + k * .3); })); d.move(t, v);
  }};
}

// ---- 3. THE MIND ----
function mind() {
  const rnd = dice(41), places = [];
  const at = (side, u, w) => {                                     // a point on one half of a brain: folded, flat underneath, longer than it is wide
    const y = 1 - 2 * u, r = Math.sqrt(1 - y * y), a = w * Math.PI - Math.PI / 2, x = Math.abs(r * Math.cos(a)), z = r * Math.sin(a), fold = 1 + .07 * Math.sin(9 * z + 4 * Math.sin(5 * y + side)) * Math.cos(7 * y + 3 * x) + .035 * Math.sin(21 * z - 13 * y);
    return new THREE.Vector3(side * (.09 + x * 1.24 * fold), (y > 0 ? y * 1.32 : y * .86) * fold + .3, z * 1.72 * fold);
  };
  const cloud = dots(7000, (i, r) => {
    if (i > 6300) { const a = r() * TAU, u = r(), R = .34 - u * .12; return [[Math.cos(a) * R, -.55 - u * 1.15, -.55 + Math.sin(a) * R - u * .25]]; }      // the stem
    if (i > 5300) { const y = 1 - 2 * r(), R = Math.sqrt(1 - y * y), a = r() * TAU; return [[R * Math.cos(a) * .92, -.62 + y * .42 + .03 * Math.sin(y * 40), -1.02 + R * Math.sin(a) * .55]]; }
    const p = at(i % 2 ? 1 : -1, r(), r()); return [[p.x, p.y, p.z]];
  }, 'float n = noise(p * 2.4 + vec3(0., 0., t * .7)); heat = smoothstep(.6 - v * .25, .85, n); big = .55 + heat * (1. + v); p *= 1. + v * .05 * n;', C('#3fa8ff'), PINK);
  for (let i = 0; i < 620; i++) places.push(at(i % 2 ? 1 : -1, rnd(), rnd()).multiplyScalar(.6 + .4 * Math.sqrt(rnd())));
  const line = [], along = [], seed = [];
  places.forEach((p, i) => places.map((q, k) => [p.distanceToSquared(q), k]).sort((x, y) => x[0] - y[0]).slice(1, 5).forEach(([d, k]) => { if (k < i || d > .8) return; const q = places[k], s = rnd(); line.push(p.x, p.y, p.z, q.x, q.y, q.z); along.push(0, 1); seed.push(s, s); }));
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(line, 3)); geo.setAttribute('along', new THREE.Float32BufferAttribute(along, 1)); geo.setAttribute('seed', new THREE.Float32BufferAttribute(seed, 1));
  const nerves = new THREE.LineSegments(geo, new THREE.ShaderMaterial({...ADD, uniforms: {thin: {value: 1}, t: {value: 0}, v: {value: 0}, a: {value: CYAN}, b: {value: ICE}},
    vertexShader: 'attribute float along, seed; varying float s, e; void main() { s = along; e = seed; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: 'uniform float t, v, thin; uniform vec3 a, b; varying float s, e; void main() { float k = fract(t * (.35 + e * .5) + e * 17.) * 1.6 - .3, spark = exp(-abs(s - k) * 9.) * step(.55 - v * .5, fract(e * 57.)); gl_FragColor = vec4((a * (.13 + v * .16) + b * spark * (1.1 + v * 1.6)) * thin, 1.); }'}));
  const base = projector(CYAN), scan = group(arc(1.95, .012, 0, TAU, CYAN, .8), ...[0, 1, 2].map(i => arc(2.03, .05, i * TAU / 3, .7, PINK, .7))); scan.rotation.x = -Math.PI / 2; const brain = group(cloud, nerves); brain.scale.setScalar(1.18);
  return {group: group(brain, base, scan), move(t, v) { brain.rotation.set(.12, t * .32, 0); brain.position.y = .28 + Math.sin(t * .7) * .05; scan.position.y = .35 + Math.sin(t * .55) * 1.5; scan.rotation.z = t * .5; scan.scale.setScalar(1.12 + v * .12); base.move(t); }};
}

// ---- 4. THE WORLD ----
// Coastlines, roughly: longitude, latitude. Drawn as points of light, this is all the eye needs.
const LAND = [
  [-168,66,-162,70,-156,71,-141,70,-128,70,-115,68,-108,68,-95,72,-88,69,-82,69,-82,64,-88,64,-94,61,-94,58,-88,56,-82,55,-80,51,-78,54,-77,60,-73,62,-68,59,-65,59,-61,55,-56,52,-60,50,-66,50,-65,48,-61,46,-66,44,-70,43,-70,41,-74,40,-76,36,-81,31,-80,26,-82,28,-84,30,-90,29,-97,27,-97,21,-94,18,-91,19,-90,21,-87,21,-88,16,-84,15,-83,10,-80,9,-78,8,-82,8,-86,11,-92,14,-96,15,-105,20,-106,23,-110,28,-114,31,-110,24,-112,26,-117,33,-121,35,-124,40,-124,47,-128,51,-133,56,-140,60,-148,60,-153,58,-160,56,-158,59,-162,59,-166,62,-161,64],
  [-73,78,-60,82,-32,83,-18,79,-20,72,-26,68,-38,65,-43,60,-49,62,-53,67,-54,71,-60,75], [-90,78,-85,82,-65,82,-78,76], [-118,72,-105,73,-102,69,-116,69], [-88,73,-72,72,-62,66,-66,62,-74,65,-80,70], [-85,22,-80,23,-74,20,-78,20], [-74,20,-69,20,-69,18,-74,18],
  [-78,8,-72,12,-62,10,-52,5,-50,0,-44,-3,-35,-6,-35,-9,-39,-14,-39,-18,-42,-23,-48,-26,-49,-29,-53,-33,-57,-35,-58,-38,-62,-39,-65,-42,-66,-46,-69,-50,-68,-54,-72,-54,-75,-50,-74,-44,-73,-37,-71,-30,-70,-19,-76,-14,-80,-7,-81,-3,-80,1,-78,3],
  [-6,36,-9,33,-10,29,-16,24,-17,15,-15,11,-12,7,-7,4,-2,5,4,6,9,4,9,-1,12,-5,14,-11,12,-17,15,-27,18,-34,25,-34,31,-29,33,-26,35,-24,35,-20,40,-16,40,-10,39,-5,43,0,48,5,51,11,44,11,42,13,37,20,34,27,33,30,30,31,22,32,20,31,20,33,15,32,11,34,10,37,2,37], [44,-25,47,-25,50,-15,49,-12,44,-17],
  [-9,37,-9,43,-2,43,-1,46,-5,48,2,51,8,54,8,57,11,57,10,54,20,54,24,59,30,60,25,60,21,61,25,65,22,66,17,61,16,57,13,55,11,59,5,59,5,62,14,68,25,71,40,67,34,66,40,64,44,68,55,69,68,69,70,73,80,73,87,75,104,78,113,74,128,73,140,73,160,70,170,70,180,69,180,65,177,62,170,60,163,59,162,55,157,51,156,58,162,61,155,59,143,59,135,55,141,52,140,48,135,43,130,42,128,39,129,36,126,35,126,38,121,40,118,39,122,37,119,35,122,31,120,26,114,22,108,21,106,18,109,13,107,10,105,9,105,11,101,13,100,9,104,2,101,3,98,8,98,16,94,16,92,22,88,22,85,19,80,15,80,10,77,8,74,14,73,20,70,21,67,25,57,25,56,27,50,30,48,30,51,25,54,24,56,26,59,22,55,17,45,13,43,13,39,21,35,28,34,32,36,36,31,36,27,37,27,40,30,41,41,41,39,44,47,45,50,46,53,46,50,43,49,38,54,37,53,42,50,45,39,47,35,45,31,46,28,42,24,41,24,38,22,37,20,40,19,42,13,45,14,42,18,40,16,38,12,42,9,44,3,43,0,40,0,38,-2,37,-5,36],
  [-5,50,1,51,1,53,-2,55,-2,57,-5,58,-6,56,-3,54,-5,52], [-10,52,-6,52,-6,55,-9,54], [-24,65,-22,64,-15,64,-14,66,-20,66], [130,31,132,34,136,34,140,35,142,39,141,41,137,37,131,34], [140,42,145,43,142,45], [80,9,82,7,80,6], [95,5,98,4,104,-2,106,-6,102,-4], [105,-6,114,-8,114,-7,106,-6], [109,1,113,3,117,7,119,5,117,0,116,-4,111,-3], [119,0,125,1,121,-1,123,-5,120,-5], [120,18,122,18,124,13,125,7,122,7,121,13], [131,-1,141,-3,147,-6,150,-10,143,-9,138,-8,133,-4],
  [114,-22,122,-18,126,-14,130,-12,136,-12,136,-15,140,-18,142,-11,146,-19,153,-26,153,-31,150,-37,146,-39,140,-38,136,-35,131,-31,124,-33,118,-35,115,-34], [145,-41,148,-41,147,-43], [173,-35,178,-38,175,-41,174,-39], [172,-41,174,-42,169,-47,167,-46], [-156,20,-155,19.500,-155.500,19], [-180,69,-172,67,-170,66,-175,64,-180,65]];
const inside = (x, y, p) => { let hit = false; for (let i = 0, j = p.length - 2; i < p.length; j = i, i += 2) if ((p[i + 1] > y) !== (p[j + 1] > y) && x < (p[j] - p[i]) * (y - p[i + 1]) / (p[j + 1] - p[i + 1]) + p[i]) hit = !hit; return hit; };
const onGlobe = (lon, lat, r) => { const a = lat * TAU / 360, o = lon * TAU / 360; return new THREE.Vector3(Math.cos(a) * Math.sin(o) * r, Math.sin(a) * r, Math.cos(a) * Math.cos(o) * r); };
function world() {
  const R = 1.72, land = [], N = 26000, rnd = dice(12);
  for (let i = 0; i < N; i++) { const y = 1 - 2 * (i + .5) / N, lat = Math.asin(y) * 360 / TAU, lon = ((i * 137.50776 + 180) % 360) - 180; if (lat < -72 || LAND.some(p => inside(lon, lat, p))) land.push(onGlobe(lon, lat, R)); }
  const ground = dots(land.length, i => [[land[i].x, land[i].y, land[i].z]], 'float n = noise(p * 3. + t * .4); heat = smoothstep(.7 - v * .2, .95, n) * .8; big = 1.15 + heat * .5; p *= 1. + v * .05 * n;', CYAN, GOLD);
  const net = new THREE.LineSegments(new THREE.BufferGeometry(), wire(BLUE, .16)), pts = [];
  for (let lat = -75; lat <= 75; lat += 15) for (let lon = 0; lon < 360; lon += 5) pts.push(onGlobe(lon, lat, R * .995), onGlobe(lon + 5, lat, R * .995));
  for (let lon = 0; lon < 360; lon += 15) for (let lat = -75; lat < 75; lat += 5) pts.push(onGlobe(lon, lat, R * .995), onGlobe(lon, lat + 5, R * .995));
  net.geometry.setFromPoints(pts);
  const air = new THREE.Mesh(new THREE.SphereGeometry(R * 1.05, 64, 40), new THREE.ShaderMaterial({...ADD, uniforms: {t: {value: 0}, v: {value: 0}, a: {value: CYAN}}, vertexShader: 'varying vec3 n, e; void main() { vec4 m = modelViewMatrix * vec4(position, 1.); n = normalize(normalMatrix * normal); e = normalize(-m.xyz); gl_Position = projectionMatrix * m; }',
    fragmentShader: 'uniform float v; uniform vec3 a; varying vec3 n, e; void main() { float f = pow(max(0., 1. - max(0., dot(n, e))), 3.4); gl_FragColor = vec4(a * f * (.75 + v * .9), 1.); }'}));
  const CITY = [[-158, 21], [-118, 34], [-74, 41], [-0.1, 51.5], [2, 49], [31, 30], [55, 25], [77, 28], [104, 1], [121, 14], [140, 36], [151, -34], [-47, -23], [18, -34], [-99, 19], [37, 56]], flights = [];
  for (let i = 0; i < 16; i++) {
    const from = CITY[i], to = CITY[(i * 5 + 3) % 16], a = onGlobe(...from, R), b = onGlobe(...to, R), top = a.clone().add(b); if (top.length() < .3) continue; top.normalize().multiplyScalar(R + a.distanceTo(b) * .62);
    const path = new THREE.QuadraticBezierCurve3(a, top, b).getPoints(60), g = new THREE.BufferGeometry().setFromPoints(path); g.setAttribute('along', new THREE.Float32BufferAttribute(path.map((_, k) => k / 60), 1));
    const l = new THREE.Line(g, new THREE.ShaderMaterial({...ADD, uniforms: {thin: {value: 1}, t: {value: 0}, v: {value: 0}, a: {value: i % 3 ? GOLD : ICE}, o: {value: rnd()}}, vertexShader: 'attribute float along; varying float s, f; void main() { s = along; vec4 m = modelViewMatrix * vec4(position, 1.); f = smoothstep(-10.6, -9., m.z); gl_Position = projectionMatrix * m; }',
      fragmentShader: 'uniform float t, v, o, thin; uniform vec3 a; varying float s, f; void main() { float k = fract(t * .22 + o) * 1.5 - .1, d = k - s; gl_FragColor = vec4(a * (.12 + v * .2 + step(0., d) * exp(-d * 7.) * 2.2) * f * thin, 1.); }'}));
    const pin = glow(GOLD, .2); pin.position.copy(a); flights.push(l, pin);
  }
  const globe = group(ground, net, ...flights), d = dial(2.5), moons = [[2.06, .5, .3, .9, CYAN], [2.24, -.75, -.2, -.6, GOLD]].map(([r, x, y, s, color]) => { const spark = glow(color, .3); spark.position.x = r; const turn = group(arc(r, .008, 0, TAU, color, .45), arc(r - .02, .045, -.5, .5, color, .6), spark), tilt = group(turn); tilt.rotation.set(1.25 + x * .5, y, x); return {turn, tilt, s}; });
  return {group: group(globe, air, d, ...moons.map(m => m.tilt)), move(t, v) { globe.rotation.set(.32, 1.2 + t * .24, 0, 'XYZ'); sway(d, t, .1, .16); d.move(t, v); for (const m of moons) m.turn.rotation.z = t * m.s; }};
}

// ---- 5. THE HYPERCUBE ----
function hypercube() {
  const corners = Array.from({length: 16}, (_, i) => [0, 1, 2, 3].map(b => i >> b & 1 ? 1 : -1)), edges = [];
  for (let i = 0; i < 16; i++) for (let b = 0; b < 4; b++) if (!(i >> b & 1)) edges.push([i, i | 1 << b, b]);
  const bars = new THREE.InstancedMesh(new THREE.CylinderGeometry(1, 1, 1, 8), light(0xffffff, .8), 32), fat = new THREE.InstancedMesh(new THREE.CylinderGeometry(1, 1, 1, 8, 1, true), light(0xffffff, .1), 32), sparks = corners.map(() => glow(CYAN, .4)), m = new THREE.Object3D(), up = new THREE.Vector3(0, 1, 0), tint = new THREE.Color(), at = corners.map(() => new THREE.Vector3());
  bars.frustumCulled = fat.frustumCulled = false;
  const dust = dots(1600, (i, r) => { const s = () => r() * 2 - 1; return [[s(), s(), s()], [r(), r(), r()]]; }, 'p *= 1.05 + v * .5; p += .12 * vec3(sin(t + extra.x * 20.), cos(t * .8 + extra.y * 20.), sin(t * .9 + extra.z * 20.)); heat = extra.x * .6 + v * .4; big = .35 + .5 * extra.y;', VIOLET, ICE);
  const heart = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.OctahedronGeometry(.36)), wire(ICE, .9)), light_ = glow(VIOLET, 1.5), base = projector(VIOLET), frame = group(...[0, 1, 2, 3].flatMap(i => { const a = i * TAU / 4 + TAU / 8; return [arc(2.86, .035, a - .3, .6, CYAN, .8), arc(2.96, .01, a - .42, .84, CYAN, .5)]; })), box = group(bars, fat, dust, heart, light_, ...sparks); box.position.y = .16;
  const spin = (p, i, j, a) => { const c = Math.cos(a), s = Math.sin(a), x = p[i], y = p[j]; p[i] = x * c - y * s; p[j] = x * s + y * c; };
  let deep = 0, was = 0;
  return {group: group(box, base, frame), move(t, v) {
    deep += Math.min(.2, Math.max(0, t - was)) * (1 + v * 3); was = t;
    corners.forEach((c, i) => { const p = [...c]; spin(p, 0, 3, deep * .55); spin(p, 1, 3, deep * .31); spin(p, 0, 2, t * .3); spin(p, 1, 2, .42); const k = 2.35 / (2.9 - p[3]) * (1 + v * .12); at[i].set(p[0] * k, p[1] * k, p[2] * k); sparks[i].position.copy(at[i]); sparks[i].scale.setScalar(.22 + k * .16 + v * .35); });
    edges.forEach(([a, b, way], i) => { const long = at[a].distanceTo(at[b]); m.position.copy(at[a]).add(at[b]).multiplyScalar(.5); m.quaternion.setFromUnitVectors(up, at[b].clone().sub(at[a]).normalize()); tint.copy([CYAN, BLUE, VIOLET, PINK][way]);
      for (const [mesh, w] of [[bars, .012 + v * .012], [fat, .05 + v * .05]]) { m.scale.set(w, long, w); m.updateMatrix(); mesh.setMatrixAt(i, m.matrix); mesh.setColorAt(i, tint); } });
    for (const mesh of [bars, fat]) { mesh.instanceMatrix.needsUpdate = true; mesh.instanceColor.needsUpdate = true; }
    heart.rotation.set(t, t * 1.3, 0); heart.scale.setScalar(1 + v * .9); light_.scale.setScalar(1.1 + v * 2); frame.rotation.z = Math.sin(t * .2) * .3; base.move(t);
  }};
}

// ---- 6. THE BLACK HOLE ---- light really bends here: every ray is followed past the hole, step by step
function hole() {
  const plane = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({...ADD, uniforms: {t: {value: 0}, v: {value: 0}}, vertexShader: 'varying vec2 at; void main() { at = position.xy; gl_Position = vec4(position.xy, 0., 1.); }',
    fragmentShader: `uniform float t, v; varying vec2 at; ${NOISE}
      void main() {
        float roll = .32 + .06 * sin(t * .13), lean = .17 + .07 * sin(t * .21); vec2 uv = mat2(cos(roll), -sin(roll), sin(roll), cos(roll)) * at * 1.04;
        vec3 p = vec3(0., sin(lean), cos(lean)) * 12., f = normalize(-p), r = normalize(cross(f, vec3(0., 1., 0.))), u = cross(r, f), d = normalize(f * 1.62 + uv.x * r + uv.y * u), h = cross(p, d), col = vec3(0.); float h2 = dot(h, h), left = 1., close = 99.;
        for (int i = 0; i < 170; i++) {
          float R = length(p); close = min(close, R); if (R < 1.) break; if (R > 13. && dot(p, d) > 0.) break;
          float s = clamp(R * .09, .035, .7); vec3 q = p + d * s; d += -1.5 * h2 * p / pow(R, 5.) * s;
          if (p.y * q.y < 0.) {
            vec3 c = mix(p, q, p.y / (p.y - q.y)); float D = length(c.xz);
            if (D > 2.2 && D < 7.) {
              float an = atan(c.z, c.x) + D * .75 - t * .8, n = fbm(vec3(cos(an) * 2.6, sin(an) * 2.6, D * 3.4)), band = .55 + .45 * sin(D * 9. + n * 5.), dens = smoothstep(2.2, 2.7, D) * smoothstep(7., 3.6, D) * (.25 + n * band * 1.5);
              float wave = .5 + .5 * sin(D * 5. - t * 9.), turn = dot(normalize(vec3(-c.z, 0., c.x)), normalize(d)); vec3 warm = mix(vec3(1., .84, .6), vec3(1., .3, .06), smoothstep(2.3, 5.4, D)); warm = mix(warm, vec3(.15, .55, 1.), smoothstep(4.4, 6.8, D));
              col += left * warm * dens * (.5 + v * 1.1 * wave) * pow(max(.05, 1. + .52 * turn), 3.); left *= 1. - min(.75, dens * .8);
            }
          }
          p = q;
        }
        col += vec3(.35, .7, 1.) * exp(-abs(close - 1.52) * 16.) * .7 * left;
        float jet = exp(-abs(uv.x) * (15. - v * 6.)) * smoothstep(.12, .3, abs(uv.y)) * smoothstep(1., .25, abs(uv.y)); col += vec3(.3, .65, 1.) * jet * (.1 + v * 1.3) * (.6 + .4 * noise(vec3(uv.y * 14. - sign(uv.y) * t * 7., 1., 2.)));
        gl_FragColor = vec4(col, 1.); }`})); plane.frustumCulled = false;
  const rim = group(arc(2.96, .01, 0, TAU, CYAN, .5), ...[0, 1, 2].map(i => arc(3.02, .05, i * TAU / 3, .55, i ? CYAN : GOLD, .75)), ...Array.from({length: 72}, (_, i) => arc(2.88, i % 6 ? .03 : .06, i * TAU / 72, .008, CYAN, .7)));
  return {group: group(plane, rim), dense: 1, move(t, v) { rim.rotation.z = t * .12; rim.scale.setScalar(1 + v * .02); }};
}

// ---- 7. THE HELIX ----
function helix() {
  const per = 3400, rungs = 46, each = 34;
  const strand = dots(per * 2 + rungs * each, (i, r) => i < per * 2 ? [[0, 0, 0], [(i >> 1) / per, i % 2, r()]] : [[1, 0, 0], [(Math.floor((i - per * 2) / each) + .5) / rungs, ((i - per * 2) % each + .5) / each, r()]],
    `float u = extra.x, an = u * 14.5 + t * .55, rad = .98 + v * .3 * sin(u * 22. - t * 7.), y = u * 5. - 2.42; vec2 one = vec2(cos(an), sin(an)) * rad, two = vec2(cos(an + 2.5), sin(an + 2.5)) * rad;
     float scan = exp(-abs(y - sin(t * .55) * 2.3) * 5.);
     if (position.x < .5) { vec2 c = extra.y < .5 ? one : two; float j = seed * 6.283, w = .075 * sqrt(extra.z); p = vec3(c.x + cos(j) * w, y + sin(j) * w, c.y + sin(j * 3.) * w); heat = scan * .8 + (extra.y < .5 ? 0. : .25); big = .8 + scan; }
     else { float s = extra.y; vec2 c = mix(one, two, s); p = vec3(c.x, y, c.y); float gap = smoothstep(.0, .04, abs(s - .5)); heat = step(.5, s) * .95; big = gap * (.75 + v * .6 + scan * .8); }`, CYAN, PINK);
  const mist = dots(900, (i, r) => { const a = r() * TAU, R = 1.2 + r() * 1.1; return [[Math.cos(a) * R, r() * 5 - 2.4, Math.sin(a) * R]]; }, 'p.y = mod(p.y + 2.4 + t * (.1 + seed * .25), 5.) - 2.4; heat = seed * .5; big = .3 + .5 * seed;', BLUE, ICE);
  const scan = group(arc(1.42, .015, 0, TAU, ICE, .9), ...[0, 1, 2, 3].map(i => arc(1.5, .06, i * TAU / 4, .5, CYAN, .7)), new THREE.Mesh(new THREE.CircleGeometry(1.42, 160), light(CYAN, .06))); scan.rotation.x = -Math.PI / 2;
  const code = side => {                                             // the letters of the code running past
    const c = document.createElement('canvas'), W = 96, H = 640; c.width = W * 3; c.height = H * 3; const pen = c.getContext('2d'), tex = new THREE.CanvasTexture(c), rnd = dice(side + 9), letters = Array.from({length: 27}, () => 'ACGT'[Math.floor(rnd() * 4)] + 'ACGT'[Math.floor(rnd() * 4)] + 'ACGT'[Math.floor(rnd() * 4)]); pen.scale(3, 3); tex.anisotropy = 8;
    const o = new THREE.Mesh(new THREE.PlaneGeometry(.6, 4), new THREE.MeshBasicMaterial({map: tex, opacity: .85, ...ADD})); o.position.set(side * 2.25, 0, .3); o.rotation.y = -side * .5; let next = -1;
    o.move = t => { if (t < next && t > next - 1) return; next = t + .16; letters.push(letters.shift()); pen.fillStyle = '#000'; pen.fillRect(0, 0, W, H); pen.font = '600 19px Bahnschrift, Consolas, monospace'; letters.forEach((w, i) => { pen.fillStyle = i % 9 === 4 ? '#ff7ab8' : '#4fb9dc'; pen.globalAlpha = Math.sin((i + .5) / 27 * Math.PI); pen.fillText(w, 20, 20 + i * 23.7); }); tex.needsUpdate = true; };
    return o;
  };
  const left = code(-1), right = code(1), base = projector(CYAN, -2.8), all = group(strand, mist, scan); all.rotation.z = -.16;
  return {group: group(all, base, left, right), move(t, v) { scan.position.y = Math.sin(t * .55) * 2.3; scan.rotation.z = t; left.move(t); right.move(t); base.move(t); all.rotation.x = .1 + Math.sin(t * .3) * .06; }};
}

// ---- 8. THE EYE ----
function eye() {
  const iris = sheet(4, `float R = r * 2., pup = .62 + v * .34 + .03 * sin(t * .9), hole = smoothstep(pup, pup + .06, R), rim = smoothstep(1.8, 1.7, R), in01 = clamp((R - pup) / (1.75 - pup), 0., 1.);
      float fibre = fbm(vec3(cos(an) * 9., sin(an) * 9., R * 1.4 - t * .12)), fine = noise(vec3(cos(an) * 34., sin(an) * 34., R * 2.));
      vec3 tone = mix(b, a, smoothstep(.0, .42, in01 + fibre * .3)); col = tone * hole * rim * (pow(fibre, 4.) * 2.6 + pow(fine, 5.) * .7) * (.5 + v * .6);
      float cells = 60., id = floor((an + 3.1416) / 6.2832 * cells), row = floor(R * 14.), on = step(.72, hash(vec3(id, row, floor(t * 1.6 + hash(vec3(id, row, 1.)) * 5.)))); float cell = step(.16, fract((an + 3.1416) / 6.2832 * cells)) * step(.25, fract(R * 14.));
      col += a * on * cell * smoothstep(1.2, 1.3, R) * smoothstep(1.66, 1.58, R) * (.5 + v);
      col += b * exp(-abs(R - pup) * 34.) * (.9 + v) + a * exp(-abs(R - 1.76) * 30.) * .9 + mix(a, vec3(1.), .5) * exp(-R * 9.) * (.7 + v * 1.6);`);
  const blades = group(...Array.from({length: 9}, (_, i) => { const a = i * TAU / 9, s = new THREE.Shape(); s.moveTo(1.86, 0); s.lineTo(2.18, .1); s.lineTo(2.18 * Math.cos(.62), 2.18 * Math.sin(.62)); s.lineTo(1.86 * Math.cos(.5), 1.86 * Math.sin(.5)); s.closePath(); const g = new THREE.ShapeGeometry(s), o = group(new THREE.Mesh(g, light(CYAN, .1)), new THREE.LineSegments(new THREE.EdgesGeometry(g), wire(CYAN, .7))); o.rotation.z = a; return o; }));
  const aim = group(...[0, 1, 2, 3].map(i => arc(.36, .02, i * TAU / 4 + .3, .97, ICE, .9)), ...[0, 1, 2, 3].map(i => { const l = new THREE.Mesh(new THREE.PlaneGeometry(.2, .014), light(ICE, .9)); l.position.set(Math.cos(i * TAU / 4) * .47, Math.sin(i * TAU / 4) * .47, 0); l.rotation.z = i * TAU / 4; return l; }));
  const ringA = group(arc(2.26, .02, 0, 4.4, GOLD, .8), arc(2.26, .06, 4.8, .8, GOLD, .9)), ringB = group(arc(2.36, .01, 0, TAU, CYAN, .6)), d = dial(2.46), all = group(iris, blades, aim, ringA, ringB, d);
  aim.position.z = .55; blades.position.z = -.12; ringA.position.z = -.25; d.position.z = -.35; let look = [0, 0], to = [0, 0], next = 0, was = 0;
  return {group: all, move(t, v) {
    const dt = Math.min(.1, Math.max(0, t - was)); was = t; if (t > next || t < next - 6) { next = t + 1.2 + Math.random() * 2.6; to = Math.random() < .4 ? [0, 0] : [(Math.random() - .5) * .9, (Math.random() - .5) * .5]; }
    look = look.map((x, i) => x + (to[i] - x) * Math.min(1, dt * 7)); all.rotation.set(look[1], look[0], 0); aim.position.x = look[0] * .25; aim.position.y = -look[1] * .25;
    blades.rotation.z = -t * .2; blades.children.forEach(o => o.scale.setScalar(1 - v * .05)); aim.rotation.z = t * .7; aim.scale.setScalar(1 + v * .5); ringA.rotation.z = t * .5; d.move(t, v);
  }};
}

// ---- 9 TO 16. THE CORES OF THE INTERFACES ---- flat instruments, seen from the front, each in the colours of its own interface
const many = (n, f) => Array.from({length: n}, (_, i) => f(i / n * TAU, i));
const spokes = (n, r, long, wide, color, alpha, skip = () => false) => {
  const all = [...Array(n).keys()].filter(i => !skip(i)), o = new THREE.InstancedMesh(new THREE.PlaneGeometry(wide, 1), light(color, alpha), all.length), m = new THREE.Object3D();
  all.forEach((i, k) => { const a = i / n * TAU, l = typeof long === 'function' ? long(i) : long; m.position.set(Math.cos(a) * (r + l / 2), Math.sin(a) * (r + l / 2), 0); m.rotation.z = a - Math.PI / 2; m.scale.set(1, l, 1); m.updateMatrix(); o.setMatrixAt(k, m.matrix); }); return o;
};
const plate = (pts, color, alpha) => new THREE.Mesh(new THREE.ShapeGeometry(new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y)))), light(color, alpha));
const line = (pts, wide, color, alpha, closed = true) => {               // a line with a width, mitred at its corners
  const n = pts.length, at = i => pts[(i + n) % n], out = [], idx = [];
  pts.forEach((p, i) => { const a = closed || i ? at(i - 1) : p, b = closed || i < n - 1 ? at(i + 1) : p, d1 = Math.atan2(p[1] - a[1], p[0] - a[0]), d2 = Math.atan2(b[1] - p[1], b[0] - p[0]), one = !closed && !i ? d2 : d1, two = !closed && i === n - 1 ? d1 : d2, half = Math.atan2(Math.sin(two - one), Math.cos(two - one)) / 2, dir = one + half + Math.PI / 2, w = wide / 2 / Math.max(.35, Math.cos(half));
    out.push(p[0] + Math.cos(dir) * w, p[1] + Math.sin(dir) * w, 0, p[0] - Math.cos(dir) * w, p[1] - Math.sin(dir) * w, 0); });
  for (let i = 0; i < (closed ? n : n - 1); i++) { const a = i * 2, b = (i + 1) % n * 2; idx.push(a, a + 1, b, b, a + 1, b + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(out, 3)); g.setIndex(idx); return new THREE.Mesh(g, light(color, alpha));
};
const round = (w, h, r) => [[1, 1, 0], [-1, 1, 1], [-1, -1, 2], [1, -1, 3]].flatMap(([x, y, q]) => Array.from({length: 9}, (_, i) => { const a = (q + i / 8) * Math.PI / 2; return [x * (w - r) + Math.cos(a) * r, y * (h - r) + Math.sin(a) * r]; }));
const tube = (pts, color, closed) => group(line(pts, .1, color, .8, closed), line(pts, .022, C('#ffffff'), .6, closed));      // coloured gas with a white-hot thread in it
const letter = (text, size, color, y = 0, font = '600 90px Bahnschrift, "Segoe UI", sans-serif', gap = 14) => {
  const c = document.createElement('canvas'), g = c.getContext('2d'); c.width = 1024; c.height = 160; g.font = font; g.letterSpacing = gap + 'px'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = '#fff'; g.fillText(text, 512 + gap / 2, 84);
  const tex = new THREE.CanvasTexture(c); tex.anisotropy = 8; const o = new THREE.Mesh(new THREE.PlaneGeometry(size, size * .15625), new THREE.MeshBasicMaterial({map: tex, color, ...ADD})); o.position.set(0, y, .1); return o;
};
const instrument = (parts, move, tilt = .07) => { const all = group(...parts.flat()); return {group: all, move(t, v) { move(t, v); all.rotation.set(Math.sin(t * .31) * tilt, Math.cos(t * .26) * tilt * 1.5, 0); }}; };
// bars round a circle that rise with his voice
function crown(n, r, tall, wide, a, b, rest = .04) {
  const o = new THREE.InstancedMesh(new THREE.PlaneGeometry(wide, 1), light(0xffffff, .9), n), m = new THREE.Object3D(), tint = new THREE.Color();
  o.move = (t, v) => { for (let i = 0; i < n; i++) { const s = i / n * TAU, w = Math.pow(Math.abs(Math.sin(s * 3 + t * 1.3) * .5 + Math.sin(s * 7 - t * 2.1) * .3 + Math.sin(s * 17 + t * 4.7) * .3), 1.6), l = rest + tall * w * (.22 + v); m.position.set(Math.cos(s) * (r + l / 2), Math.sin(s) * (r + l / 2), 0); m.rotation.z = s - Math.PI / 2; m.scale.set(1, l, 1); m.updateMatrix(); o.setMatrixAt(i, m.matrix); o.setColorAt(i, tint.copy(a).lerp(b, Math.min(1, l / tall * 1.4))); } o.instanceMatrix.needsUpdate = true; o.instanceColor.needsUpdate = true; };
  o.move(0, 0); return o;
}
function command() {
  const c = C('#35cfff'), o = C('#ff8a2b'), deep = C('#0a5fb4'), ball = sheet(3, 'float d = smoothstep(1., .0, r); col = a * (pow(d, 1.4) * .5 + smoothstep(.06, 0., abs(r - .97)) * .4) * (.75 + v * .9) * (.88 + .12 * fbm(vec3(uv * 5., t * .4)));'); ball.material.uniforms.a.value = deep;
  const inner = group(arc(1.5, .035, .2, 1.6, c, .95), arc(1.5, .035, 2.5, 1.3, c, .95), arc(1.5, .035, 4.3, 1.5, c, .95)), mid = group(arc(1.74, .012, .4, 3.6, c, .7), arc(1.74, .012, 4.6, 1.2, c, .7)), outer = group(arc(2.16, .014, 0, 2.2, c, .8), arc(2.16, .014, 2.9, 2.4, c, .8), arc(2.34, .02, 5.3, 1.7, o, .85)), ticks = spokes(120, 1.9, i => i % 10 ? .05 : .13, .012, c, .7, i => i % 10 === 5), hot = spokes(12, 1.9, .15, .03, o, .95, i => i % 3), faint = spokes(24, 1.5, 1.1, .005, c, .18), name = letter('J.A.R.V.I.S', 2.3, C('#c9f4ff'), .06), state = letter('ONLINE', 1.35, o, -.3), bars = crown(90, 2.42, .42, .02, c, o, .015);
  return instrument([ball, inner, mid, outer, ticks, hot, faint, name, state, bars], (t, v) => { inner.rotation.z = t * .35; mid.rotation.z = -t * .22; outer.rotation.z = t * .12; ticks.rotation.z = hot.rotation.z = -t * .05; inner.scale.setScalar(1 + v * .05); bars.move(t, v); name.material.opacity = .85 + v * .15; });
}
function ignition() {
  const o = C('#ff5a12'), w = C('#fff1e2'), y = C('#ffb347'), rays = spokes(150, 2.02, i => .5 + .08 * Math.sin(i * .7), .018, w, .62, i => i % 38 < 2), hub = group(arc(.98, .5, .15, 4.35, o, .72), arc(.98, .5, 4.7, .45, o, .3), arc(.93, .02, 0, TAU, w, .8), arc(1.5, .02, .15, 4.35, w, .7)), swirl = group(arc(.44, .17, .8, 4, o, .95), arc(.22, .06, 3, 4.4, y, .8)), heart = glow(o, 2.6);
  const blocks = group(...[[.15, .8, o], [1.15, .5, w], [1.8, .75, o], [2.75, .35, y], [3.25, .85, o], [4.3, .5, w], [4.95, .9, o], [5.95, .25, y]].map(([a, l, c]) => arc(1.64, .2, a, l, c, c === o ? .85 : .7))), edge = group(...many(16, a => arc(1.9, .07, a, .2, o, .6))), knobs = group(...[.35, 1.5, 2.35, 3.6, 4.4, 5.6].map(a => { const m = new THREE.Mesh(new THREE.CircleGeometry(.07, 32), light(w, .95)); m.position.set(Math.cos(a) * 2.02, Math.sin(a) * 2.02, .05); return m; })), sparks = dots(420, (i, r) => { const a = r() * TAU, R = 1.55 + r() * 1.1; return [[Math.cos(a) * R, Math.sin(a) * R, .1], [a, R, r()]]; }, 'float R = mix(1.5, 2.75, fract(extra.z + t * (.08 + seed * .12))), an = extra.x + t * .12; p = vec3(cos(an) * R, sin(an) * R, .1); heat = seed; big = .5 + seed * (.6 + v);', o, y);
  return instrument([rays, hub, swirl, heart, blocks, edge, knobs, sparks], (t, v) => { rays.rotation.z = t * .05; hub.rotation.z = -t * .28; swirl.rotation.z = t * .9; blocks.rotation.z = t * .16; edge.rotation.z = -t * .1; knobs.rotation.z = t * .05; rays.scale.setScalar(1 + v * .09); heart.material.opacity = .22 + v * .6; swirl.scale.setScalar(1 + v * .12); });
}
function pulse() {
  const b = C('#1a55ff'), c = C('#49b6ff'), w = C('#d8f1ff'), g = C('#1fd6a0'), disc = sheet(5.2, 'float band = smoothstep(.62, .7, r) * smoothstep(1., .93, r), k = floor((an + 3.1416) * 11.) , s = hash(vec3(k, floor(r * 26.), 2.)); col = a * band * (.16 + .34 * step(.55, s)) + b * smoothstep(.55, .0, r) * (.1 + .12 * fbm(vec3(uv * 6., t * .5)) + v * .3);'); disc.material.uniforms.a.value = b; disc.material.uniforms.b.value = C('#0a7a66');
  const outer = group(...many(9, (a, i) => arc(2.36, i % 2 ? .24 : .12, a, .5, b, .75))), ring = group(arc(1.34, .1, 0, TAU, c, .8), arc(1.38, .03, 0, TAU, w, .95), arc(1.24, .02, 0, TAU, c, .7)), spikes = crown(132, 1.46, .95, .035, c, w, .05), inside = crown(96, .98, .22, .014, g, c, .06), aim = group(arc(.72, .012, 0, TAU, g, .7), arc(.5, .012, 0, TAU, g, .6), arc(.28, .02, .4, 2, c, .9), arc(.28, .02, 3.6, 2, c, .9), spokes(4, .5, .3, .012, g, .8)), heart = glow(c, 1.1);
  return instrument([disc, outer, ring, spikes, inside, aim, heart], (t, v) => { outer.rotation.z = t * .14; spikes.move(t, v); inside.move(-t * 1.4, v); spikes.rotation.z = -t * .1; aim.rotation.z = t * .4; ring.scale.setScalar(1 + v * .045); heart.material.opacity = .35 + v * .65; });
}
function neon() {
  const a = C('#12dff0'), b = C('#ff4a1c'), frame = tube(round(1.95, 1.95, .42), a), circle = tube(many(96, s => [Math.cos(s) * 1.36, Math.sin(s) * 1.36]), b), tri = tube([[-.42, .7], [.78, 0], [-.42, -.7]], a), wide = group(...many(4, s => { const m = group(tube([[2.32, -.55], [2.32, .55]], b, false), tube([[2.52, -.28], [2.52, .28]], a, false)); m.rotation.z = s; return m; })), wash = glow(a, 6), warm = glow(b, 3), bars = crown(60, 1.5, .3, .035, b, C('#ffd9c9'), .02);
  let bad = 0; return instrument([frame, circle, tri, wide, wash, warm, bars], (t, v) => { bad = Math.sin(t * 1.7) * Math.sin(t * 4.1) > .93 ? .45 : 1; const lit = (g, f) => g.traverse(m => { if (m.material) { m.material.userData.full ??= m.material.opacity; m.material.opacity = m.material.userData.full * f; } }); lit(frame, .9 + v * .1); lit(circle, bad * (.8 + v * .2)); lit(tri, .75 + .25 * Math.sin(t * 1.4) ** 2); lit(wide, .5 + .5 * Math.max(v, Math.sin(t * .8) ** 2)); tri.scale.setScalar(1 + v * .12); wash.material.opacity = .02 + v * .08; warm.material.opacity = .05 + v * .3; bars.move(t, v); }, .16);
}
function stealth() {
  const r = C('#ff1f33'), w = C('#ffd9dc'), hex = (R, turn = 0) => many(6, a => [Math.cos(a + turn) * R, Math.sin(a + turn) * R]), out = line(hex(2.5), .035, r, .9), mid = group(line(hex(1.95, Math.PI / 6), .02, r, .7), ...many(6, a => { const m = plate([[1.95, -.16], [2.2, 0], [1.95, .16]], r, .9); m.rotation.z = a; return m; })), fins = group(...many(3, a => { const m = group(plate([[.62, -.36], [1.6, -.12], [1.72, .12], [.74, .3]], r, .4), line([[.62, -.36], [1.6, -.12], [1.72, .12], [.74, .3]], .018, w, .8)); m.rotation.z = a; return m; })), eye = group(line(hex(.52, Math.PI / 6), .05, w, .95), plate(hex(.3), r, .95)), cross = spokes(4, 2.56, .3, .03, w, .9), rays = spokes(72, 2.2, i => i % 6 ? .04 : .1, .012, r, .7), sweep = arc(1.78, .1, 0, 1, r, .6), bars = crown(72, 1.0, .5, .02, r, w, .01), heart = glow(r, 2);
  return instrument([out, mid, fins, eye, cross, rays, sweep, bars, heart], (t, v) => { out.rotation.z = t * .08; mid.rotation.z = -t * .22; fins.rotation.z = t * .5; fins.scale.setScalar(1 + v * .16); sweep.rotation.z = -t * 1.6; eye.rotation.z = -t * .3; rays.rotation.z = t * .1; bars.move(t, v); heart.material.opacity = .18 + v * .6; });
}
function ghost() {
  const g = C('#2bff83'), w = C('#d9ffe6'), y = C('#d4ff5a'), field = sheet(4.8, `float in_ = smoothstep(1., .985, r), turn_ = mod(an - t * .9, 6.2832) / 6.2832, trail = pow(turn_, 5.) * in_; vec2 q = abs(fract(uv * 8.) - .5); float grid = smoothstep(.47, .5, max(q.x, q.y)) * in_;
      float cell = floor(uv.x * 26.), fall = fract(uv.y * .5 + hash(vec3(cell, 1., 3.)) + t * (.12 + hash(vec3(cell, 5., 2.)) * .25)), glyph = step(.5, hash(vec3(cell, floor(uv.y * 26.), floor(t * 3.)))) * step(.2, fract(uv.x * 26.)) * step(.25, fract(uv.y * 26.));
      col = a * (trail * .8 + grid * .16 + glyph * pow(fall, 7.) * in_ * (.5 + v)); for (int i = 0; i < 6; i++) { float k = float(i), s = floor(t * .14 + k * .37); vec2 p = vec2(hash(vec3(k, s, 1.)), hash(vec3(k, s, 2.))) * 1.3 - .65; float age = mod(atan(p.y, p.x) - t * .9, 6.2832) / 6.2832; col += b * smoothstep(.035, .0, length(uv - p)) * pow(age, 2.) * 1.6; col += b * smoothstep(.006, 0., abs(length(uv - p) - (1. - age) * .16)) * pow(age, 3.) * .5; }`); field.material.uniforms.a.value = g; field.material.uniforms.b.value = y;
  const rings = group(...[.6, 1.2, 1.8].map(R => arc(R, .01, 0, TAU, g, .5)), arc(2.4, .035, 0, TAU, g, .95), spokes(4, 0, 2.4, .008, g, .5)), scale = spokes(72, 2.48, i => i % 6 ? .06 : .14, .014, g, .85), bars = crown(120, 2.66, .3, .02, g, w, .01), marks = group(...many(4, a => arc(2.72, .03, a - .12, .24, w, .8)));
  return instrument([field, rings, scale, bars, marks], (t, v) => { scale.rotation.z = -t * .04; marks.rotation.z = Math.floor(t * 2) * .13; bars.move(t, v); }, .04);
}
function aurora() {
  const a = C('#8f62ff'), p = C('#ff62b8'), c = C('#4fd8ff'), veil = sheet(6, `for (int i = 0; i < 7; i++) { float k = float(i), R = .56 + k * .022 + (.05 + v * .1) * sin(an * (2. + mod(k, 3.)) + t * (.5 + k * .09) + k * 1.3) + .035 * sin(an * 5. - t * .8 + k * 2.1); float d = abs(r - R), up = smoothstep(.0, .26, r - R) ; vec3 tone = mix(mix(a, b, .5 + .5 * sin(an + t * .4 + k * .5)), vec3(.31, .85, 1.), .5 + .5 * sin(an * 2. - t * .3 + k)); col += tone * (exp(-d * 150.) * .75 + exp(-d * 16.) * .07) ; } float ray = noise(vec3(cos(an) * 9., sin(an) * 9., t * .35)); col += mix(a, b, .5 + .5 * sin(an + t * .3)) * pow(ray, 3.) * smoothstep(.55, .72, r) * smoothstep(1., .66, r) * (.55 + v * 1.4); col += mix(a, b, .5) * exp(-r * 5.) * (.3 + v * .9) * (.8 + .2 * fbm(vec3(uv * 4., t * .3)));`); veil.material.uniforms.a.value = a; veil.material.uniforms.b.value = p;
  const mist = dots(1300, (i, r) => { const s = r() * TAU, R = r(); return [[0, 0, 0], [s, R, r()]]; }, 'float R = .3 + extra.y * 2.5, an = extra.x + t * (.05 + .12 / (.4 + R)); p = vec3(cos(an) * R, sin(an) * R, (extra.z - .5) * 1.2 + sin(t * .5 + seed * 6.) * .15); heat = extra.y; big = .25 + seed * (.5 + v * .8);', c, p), rim = group(arc(2.7, .01, .3, 2.2, c, .7), arc(2.7, .01, 3.4, 2, p, .7)), ball = glow(C('#ffffff'), .9), halo = glow(a, 3.2);
  return instrument([veil, mist, rim, ball, halo], (t, v) => { rim.rotation.z = t * .2; ball.material.opacity = .5 + v * .5; ball.scale.setScalar(.8 + v * .7); halo.material.opacity = .16 + v * .4; }, .2);
}
function titan() {
  const g = C('#f0b63a'), w = C('#fff0c4'), dim = C('#a8781c'), face = group(arc(2.5, .1, 0, TAU, g, .7), arc(2.66, .015, 0, TAU, w, .8), arc(2.44, .015, 0, TAU, w, .6), spokes(60, 2.26, i => i % 5 ? .08 : .17, .02, g, .9), ...many(12, a => { const m = plate([[2.02, 0], [2.12, .05], [2.22, 0], [2.12, -.05]], w, .9); m.rotation.z = a; return m; })), ring = (R, wide, tooth) => group(arc(R, wide, 0, TAU, g, .75), arc(R - .03, .01, 0, TAU, w, .8), ...tooth ? [spokes(tooth, R + wide, .07, .05, g, .7)] : []), one = ring(1.78, .1), two_ = ring(1.4, .09), three = ring(1.04, .08), wheel = ring(.56, .07, 18), star = group(...many(8, (a, i) => { const m = plate([[0, .07], [i % 2 ? .3 : .5, 0], [0, -.07]], i % 2 ? dim : w, .9); m.rotation.z = a; return m; })), hand = group(plate([[-.3, .025], [1.95, .008], [1.95, -.008], [-.3, -.025]], w, .95)), bars = crown(96, 2.7, .28, .02, g, w, .01), dust = dots(500, (i, r) => { const a = r() * TAU, R = .7 + r() * 1.7; return [[Math.cos(a) * R, Math.sin(a) * R, (r() - .5) * 1.4]]; }, 'p.y += sin(t * .4 + seed * 6.) * .1; heat = seed; big = .25 + seed * (.4 + v);', g, w), heart = glow(g, 2);
  return instrument([face, one, two_, three, wheel, star, hand, bars, dust, heart], (t, v) => { one.rotation.set(t * .33, .5, 0); two_.rotation.set(.6, t * .45, .3); three.rotation.set(t * .6, t * .27, 0); wheel.rotation.z = -t * .5; star.rotation.z = t * .25; hand.rotation.z = -t * .4; star.scale.setScalar(1 + v * .4); bars.move(t, v); heart.material.opacity = .22 + v * .6; }, .1);
}

const bloom = (strength, radius = .08) => ({strength, radius});
export const DESIGNS = [
  {id: 'core', name: 'Voice core', about: 'A sphere of light inside turning rings, with a ring of voice bars.', words: /\b(?:voice )?core\b|\bsphere\b|\boriginal\b|\bclassic\b/i, bloom: bloom(.42), make: core},
  {id: 'reactor', name: 'Reactor', about: 'A machine of glowing coils. The power runs round it and flares as he speaks.', words: /\b(?:arc )?reactor\b/i, bloom: bloom(.34), make: reactor},
  {id: 'mind', name: 'Mind', about: 'A brain of light. Thoughts spark along the nerves.', words: /\bmind\b|\bbrain\b|\bneural\b/i, bloom: bloom(.42), make: mind},
  {id: 'world', name: 'World', about: 'The Earth in points of light, with signals flying between cities.', words: /\bworld\b|\bearth\b|\bglobe\b|\bplanet\b/i, bloom: bloom(.38), make: world},
  {id: 'cube', name: 'Hypercube', about: 'A cube with four dimensions, turning through itself.', words: /\b(?:hyper ?)?cube\b|\btesseract\b/i, bloom: bloom(.6), make: hypercube},
  {id: 'hole', name: 'Black hole', about: 'Burning gas round a black hole, with its light bent by gravity.', words: /\bblack ?hole\b|\bsingularity\b/i, bloom: bloom(.22, .2), make: hole},
  {id: 'helix', name: 'DNA', about: 'A double helix above a projector, scanned from end to end.', words: /\bd\.? ?n\.? ?a\b|\bhelix\b/i, bloom: bloom(.45), make: helix},
  {id: 'eye', name: 'Eye', about: 'A machine eye that looks about. The pupil opens with his voice.', words: /\beye\b|\biris\b/i, bloom: bloom(.3), make: eye},
  {id: 'command', name: 'Command ring', about: 'The core of the Command interface: his name in a ring of thin blue lines.', words: /\bcommand\b/i, bloom: bloom(.3), make: command},
  {id: 'ignition', name: 'Ignition', about: 'An orange engine with white rays, sparks and turning plates.', words: /\bignition\b|\bengine\b/i, bloom: bloom(.24), make: ignition},
  {id: 'pulse', name: 'Pulse ring', about: 'An electric blue ring whose spikes jump with every word.', words: /\bpulse\b/i, bloom: bloom(.32), make: pulse},
  {id: 'neon', name: 'Neon sign', about: 'Glass tubes of turquoise and red light, flickering a little.', words: /\bneon\b/i, bloom: bloom(.42, .12), make: neon},
  {id: 'stealth', name: 'Target', about: 'Red blades and hexagons, locked on.', words: /\bstealth\b|\btarget\b/i, bloom: bloom(.3), make: stealth},
  {id: 'ghost', name: 'Radar', about: 'A green radar sweep over falling code.', words: /\bghost\b|\bradar\b/i, bloom: bloom(.3), make: ghost},
  {id: 'aurora', name: 'Aurora', about: 'Ribbons of violet and pink northern light round a white star.', words: /\baurora\b|\bnorthern lights?\b/i, bloom: bloom(.4, .2), make: aurora},
  {id: 'titan', name: 'Astrolabe', about: 'Golden rings turning inside each other, like an old star clock.', words: /\btitan\b|\bastrolabe\b|\bstar clock\b/i, bloom: bloom(.28), make: titan},
];
export const drive = (made, t, v, px, thin) => { made.move(t, v); run(made.group, t, v, px, thin); };
