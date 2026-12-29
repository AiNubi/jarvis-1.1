// THE BENCH. Claude writes a script, Sculta (WebAssembly, served unchanged from its own folder) builds it here.
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
let engine = null, session = null, stage = null, ui = {}, scene, three = null, model = null, apart = false, working = 0;

const gate = t => !/\bsimulat/i.test(t) && /\b(?:design|model) me\b|\bmake me an? (?:3-?d|three[- ]d(?:imensional)?) model of\b/i.test(t);

// ---- PULL IT APART ------------------------------------------------------------------------
// In: Sculta's parts, millimetres, Z up. Out: how far each piece moves. No model call, just boxes.
export function explode(parts) {
  const P = Object.entries(parts).map(([name, p]) => ({name, lo: p.bbox_min, hi: p.bbox_max, size: p.size, mid: p.bbox_min.map((v, i) => (v + p.bbox_max[i]) / 2)}));
  const out = Object.fromEntries(P.map(p => [p.name, [0, 0, 0]]));
  if (P.length < 2) return out;
  const LO = [0, 1, 2].map(i => Math.min(...P.map(p => p.lo[i]))), HI = [0, 1, 2].map(i => Math.max(...P.map(p => p.hi[i])));
  const big = Math.max(...HI.map((h, i) => h - LO[i])), gap = big * .12, vol = p => p.size[0] * p.size[1] * p.size[2];
  const base = P.filter(p => p.lo[2] <= LO[2] + (HI[2] - LO[2]) * .02).sort((a, b) => vol(b) - vol(a))[0];   // the lowest stays on the table
  const lap = (a, b, i) => Math.max(0, Math.min(a.hi[i], b.hi[i]) - Math.max(a.lo[i], b.lo[i]));
  const stacked = [], beside = [];
  for (const p of P) {
    if (p === base) continue;
    const order = [0, 1, 2].sort((a, b) => p.size[b] - p.size[a]), long = order[0];
    const shares = long !== 2 && p.size[long] >= 2.2 * p.size[order[1]] && P.some(o => o !== p && lap(p, o, long) >= .3 * Math.min(p.size[long], o.size[long]) &&
      order.slice(1).every(i => p.lo[i] >= o.lo[i] - .01 && p.hi[i] <= o.hi[i] + .01));
    if (shares) { out[p.name][long] = HI[long] - p.lo[long] + gap; continue; }     // a pin in its knuckles leaves along its own length; an upright peg simply lifts, in its turn
    const under = P.some(o => o !== p && o.lo[2] <= p.lo[2] && o.hi[2] <= p.hi[2] + .01 && lap(p, o, 0) * lap(p, o, 1) >= .4 * Math.min(p.size[0] * p.size[1], o.size[0] * o.size[1]));
    (under ? stacked : beside).push(p);
  }
  stacked.sort((a, b) => a.hi[2] - b.hi[2] || a.lo[2] - b.lo[2]);
  const levels = [];
  for (const p of stacked) {                                       // four feet or four screws at one height rise together
    const l = levels.at(-1);
    if (l && l.every(o => Math.abs(o.hi[2] - p.hi[2]) < .5 && Math.abs(o.lo[2] - p.lo[2]) < .5 && !(lap(o, p, 0) * lap(o, p, 1)))) l.push(p); else levels.push([p]);
  }
  let step = gap, top = base.hi[2];
  for (const l of levels) { step = Math.max(step, top - Math.min(...l.map(p => p.lo[2])) + gap); top = Math.max(...l.map(p => p.hi[2])); }
  levels.forEach((l, k) => l.forEach(p => { out[p.name][2] = step * (k + 1); }));   // each one a step more
  const rank = {};
  beside.map(p => { const d = [p.mid[0] - base.mid[0], p.mid[1] - base.mid[1]], i = Math.abs(d[0]) >= Math.abs(d[1]) ? 0 : 1; return {p, i, s: Math.sign(d[i]) || 1, far: Math.abs(d[i])}; })
    .sort((a, b) => a.far - b.far).forEach(({p, i, s}) => { const k = i + ':' + s; rank[k] = (rank[k] || 0) + 1; out[p.name][i] = s * gap * 2.5 * rank[k]; });
  return out;
}

// ---- THE STAGE ----------------------------------------------------------------------------
function openBench() {
  if (stage) return;
  window.Lab?.close();
  stage = el('section', 'stage'); stage.id = 'bench'; stage.style.background = '#14161a';
  const canvas = el('canvas', 'view'), head = el('div', 'head');
  ui = {canvas, title: el('h1', '', 'The bench'), chip: el('span', 'chip'), side: el('div', 'side'), busy: el('div', 'busy'), tries: el('div', 'tries'), apart: el('button', '', 'Pull it apart'), save: el('button', '', 'Save for printing')};
  ui.chip.hidden = ui.busy.hidden = ui.tries.hidden = true;
  head.append(ui.title, ui.chip); ui.tries.append(ui.apart, ui.save);
  const x = el('button', 'close', 'Close'); x.onclick = close;
  ui.apart.onclick = () => pull(!apart); ui.save.onclick = () => save('3mf');
  stage.append(canvas, head, ui.side, ui.tries, ui.busy, x); $('#stages').append(stage); $('#panel').hidden = true;
  window.Galaxy?.sleep('bench');

  const r = new THREE.WebGLRenderer({canvas, antialias: true});
  r.setPixelRatio(Math.min(devicePixelRatio, window.Gentle ? 1 : 2)); r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.05; r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
  scene = new THREE.Scene(); scene.background = new THREE.Color('#1b1e23');
  const pm = new THREE.PMREMGenerator(r); scene.environment = pm.fromScene(new RoomEnvironment(), .04).texture; scene.environmentIntensity = .55;
  const key = new THREE.DirectionalLight('#fff3e2', 2.4); key.position.set(1.6, 3, 1.9); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 6; key.shadow.bias = -.0004; key.shadow.normalBias = .01;
  Object.assign(key.shadow.camera, {left: -3, right: 3, top: 3, bottom: -3, far: 12}); scene.add(key);
  const rim = new THREE.DirectionalLight('#a9c6ff', .8); rim.position.set(-2, 1.4, -2); scene.add(rim);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.ShadowMaterial({opacity: .38})); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  const cam = new THREE.PerspectiveCamera(32, innerWidth / innerHeight, .01, 60); cam.position.set(1.7, 1.35, 2.2);
  const orbit = new OrbitControls(cam, canvas); orbit.enableDamping = true; orbit.autoRotate = !still; orbit.autoRotateSpeed = .8; orbit.maxPolarAngle = 1.52;
  const size = () => { r.setSize(innerWidth, innerHeight, false); cam.aspect = innerWidth / innerHeight; cam.updateProjectionMatrix(); };
  addEventListener('resize', size); size();
  three = {r, cam, orbit, pm, size, goal: null};
  let last = performance.now();
  r.setAnimationLoop(now => {
    const k = 1 - Math.exp(-(now - last) / (still ? 1 : 260)); last = now;
    if (model) for (const p of model.pieces) p.node.position.lerp(p.goal, k);
    if (three.goal) {                                              // step back until everything is in frame, then let go
      orbit.target.lerp(three.goal.at, k);
      const v = cam.position.clone().sub(orbit.target), d = v.length(), to = d + (three.goal.dist - d) * k;
      cam.position.copy(orbit.target).addScaledVector(v.normalize(), to);
      if (Math.abs(to - three.goal.dist) < .004) three.goal = null;
    }
    orbit.update(); r.render(scene, cam);
  });
  orbit.addEventListener('start', () => { three.goal = null; });
}
function close() {
  if (!stage) return;
  working++; removeEventListener('resize', three.size); three.r.setAnimationLoop(null); three.orbit.dispose(); drop(); three.pm.dispose(); three.r.dispose();
  stage.remove(); stage = scene = three = null; session?.free(); session = null;
  window.Galaxy?.wake('bench');
}
function drop() {
  if (!model) return;
  scene.remove(model.group); model.group.traverse(o => { o.geometry?.dispose(); o.material?.dispose?.(); }); model = null; apart = false;
}
function frame() {
  const box = new THREE.Box3();
  for (const p of model.pieces) { const b = p.box.clone(); b.translate(p.goal); box.union(b); }
  const s = model.group.scale.x, at = box.getCenter(new THREE.Vector3()).multiplyScalar(s), rad = box.getSize(new THREE.Vector3()).length() * s / 2;
  const half = Math.atan(Math.tan(THREE.MathUtils.degToRad(three.cam.fov / 2)) * Math.min(1, three.cam.aspect * .8));
  at.y -= rad * .12;                                               // leave room for the bar at the bottom
  three.goal = {at, dist: rad * 1.16 / Math.sin(half)};
}
async function evaluate(code) {                                    // -> {parts, glb, session} or throws the engine's own words
  if (!engine) {
    const {loadSculta} = await import('/sculpt/lib/edge.mjs');
    engine = await loadSculta(fetch('/sculpt/lib/sculta.wasm'));
  }
  const s = engine.createSession();
  try {
    const obs = s.eval(code, {strict: true});
    if (!obs.ok) throw new Error(obs.error?.message || obs.error || obs.text || 'The engine refused the script.');
    if (!Object.keys(obs.parts || {}).length) throw new Error('The script made no named parts.');
    return {parts: obs.parts, glb: s.exportSceneBytes('glb'), session: s};
  } catch (e) { s.free(); throw e; }
}
async function put(name, code, by, built) {
  const gltf = await new GLTFLoader().parseAsync(built.glb.buffer.slice(built.glb.byteOffset, built.glb.byteOffset + built.glb.byteLength), '');
  if (!stage) { built.session.free(); return; }
  drop(); session?.free(); session = built.session;
  const group = gltf.scene, whole = new THREE.Box3().setFromObject(group), d = whole.getSize(new THREE.Vector3());
  group.traverse(o => { if (o.isMesh) o.castShadow = o.receiveShadow = true; });
  const pieces = group.children.map(node => ({name: node.name, node, box: new THREE.Box3().setFromObject(node), goal: new THREE.Vector3()}));
  group.scale.setScalar(1 / Math.max(d.x, d.y, d.z)); scene.add(group);
  model = {name, code, parts: built.parts, group, pieces, moves: explode(built.parts)};
  ui.title.textContent = name; if (by) { ui.chip.textContent = by; ui.chip.hidden = false; chip(by); }
  const mm = v => String(+v.toFixed(1));
  ui.side.replaceChildren(...Object.entries(built.parts).map(([n, p]) => { const r = el('div', 'ctl'), l = el('label', '', n.replace(/_/g, ' ')); r.append(l, el('output', '', p.size.map(mm).join(' × ') + ' mm')); return r; }));
  ui.tries.hidden = false; ui.apart.hidden = pieces.length < 2; ui.apart.textContent = 'Pull it apart'; frame();
}
function pull(on) {
  if (!model) return false;
  apart = on;
  for (const p of model.pieces) { const m = on ? model.moves[p.name] || [0, 0, 0] : [0, 0, 0]; p.goal.set(m[0] / 1000, m[2] / 1000, -m[1] / 1000); }   // mm, Z up -> metres, Y up
  ui.apart.textContent = on ? 'Put it back together' : 'Pull it apart'; frame();
}
function save(format = '3mf') {
  if (!model) return false;
  const bytes = session.exportSceneBytes(format), a = el('a');
  a.href = URL.createObjectURL(new Blob([bytes])); a.download = (model.name.replace(/[^\w -]/g, '').trim() || 'model') + '.' + format; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  Bench.saved = {name: a.download, size: bytes.length};
  return true;
}

// ---- THE CONVERSATION ---------------------------------------------------------------------
async function take(text, mine) {
  if (/\bsimulat/i.test(text) || (!stage && !gate(text))) return false;
  if (stage && window.Lab?.filmGate(text)?.subject) return false;
  const fresh = !stage; openBench();
  const me = ++working, t0 = performance.now(), tick = () => { if (stage && me === working) { ui.busy.hidden = false; ui.busy.textContent = `At the bench · ${Math.round((performance.now() - t0) / 1000)} s`; } };
  const timer = setInterval(tick, 500); if (!model) { tick(); tell('Let me find the calipers, sir.'); }
  const over = () => !stage || me !== working || mine !== turn;
  try {
    let r = await post('/sculpt/ask', {q: text, session: SESSION, code: model?.code || ''});
    for (;;) {
      if (over()) return true;
      if (r.model) chip(r.model);
      if (r.kind === 'brain') { if (fresh || !model) close(); return false; }
      if (r.kind === 'close') { close(); await tell(r.say); return true; }
      if (r.kind === 'save') { await tell(save(r.format) ? r.say : 'There is nothing on the bench to save yet, sir.'); return true; }
      if (r.kind !== 'model') { if (!model) close(); await tell(r.say || 'Something went wrong on my side, sir.'); return true; }
      try {
        const built = await evaluate(r.code);
        if (over()) { built.session.free(); return true; }
        await put(r.name, r.code, r.model, built); clearInterval(timer); if (stage) ui.busy.hidden = true;
        await tell(r.say); return true;
      } catch (e) {
        if (over()) return true;
        r = await post('/sculpt/fix', {q: text, session: SESSION, code: r.code, error: String(e.message || e)});
      }
    }
  } finally { clearInterval(timer); if (stage && me === working) ui.busy.hidden = true; }
}

const P = '^\\W*(?:(?:ok|okay|now|please|jarvis)[\\s,]+)*', Z = '(?:[\\s,]+(?:please|now|jarvis|sir))*\\W*$', R = s => new RegExp(P + s + Z, 'i');
route('pull apart', R('(?:(?:pull|take) (?:it|this|that|them) apart|explode (?:it|this|that)|show me how (?:it|this|that|they|the parts) (?:all )?(?:fits?|goes?) together)'), async () => model ? (pull(true), void await tell('There it is in pieces, sir.')) : false);
route('put back', R('put (?:it|this|that|them) (?:all )?back(?: together)?'), async () => model ? (pull(false), void await tell('Whole again, sir.')) : false);
route('save model', R('(?:save|export|download)\\b.*\\b(?:print(?:ing|er)?|3mf|stl|step|obj|glb|downloads?)'), async (m, text) => {
  if (!model) return false;
  const f = (/\b(3mf|stl|step|obj|glb)\b/i.exec(text) || [, '3mf'])[1].toLowerCase();
  save(f); await tell(`Saved as ${f === '3mf' ? 'a 3MF file, ready for your slicer' : 'a ' + f.toUpperCase() + ' file'}, sir.`);
});
route('close bench', R('close(?: (?:the|this))? ?(?:bench|it)'), () => { if (!stage) return false; close(); show(''); });
STOPPERS.push(word => { if (stage && /stop/i.test(word)) { working++; ui.busy.hidden = true; if (!model) close(); } });

const Bench = window.Bench = {take, gate, explode, evaluate, put, pull, save, close, open: openBench, saved: null,
  get state() { return {open: !!stage, apart, name: model?.name, code: model?.code, parts: model?.parts, moves: model?.moves,
    at: model && Object.fromEntries(model.pieces.map(p => [p.name, p.node.position.toArray().map(v => +(v * 1000).toFixed(2))])), settled: !!three && !three.goal}; }};
window.openBench = openBench;
