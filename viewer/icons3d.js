// THE MENU ICONS, as real 3D objects. One small renderer draws them all; if 3D cannot start, the flat icons simply stay.
import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';

const SIZE = 112, still = matchMedia('(prefers-reduced-motion:reduce)');
const mat = (color, metalness = .2, roughness = .28, glow = 0) => new THREE.MeshPhysicalMaterial({color, metalness, roughness, clearcoat: .7, clearcoatRoughness: .2, emissive: color, emissiveIntensity: glow});
const GOLD = mat(0xf0b04a, .85, .25), WHITE = mat(0xeef2f7, .05, .35), DARK = mat(0x27303d, .5, .35), CYAN = mat(0x16a8ee, .1, .25, .3), RED = mat(0xef4a4a, .15, .3, .12), BLUE = mat(0x3f74f2, .2, .28, .12), GREEN = mat(0x37cf8a, .1, .3, .15), PURPLE = mat(0x9a6bff, .2, .25, .2);
const mesh = (geo, m, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); return o; };
const box = (w, h, d, m, x, y, z, r = .06) => mesh(new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.01, h / 2.01, d / 2.01)), m, x, y, z);
const group = (...kids) => { const g = new THREE.Group(); g.add(...kids); return g; };
const turn = (o, x = 0, y = 0, z = 0) => { o.rotation.set(x, y, z); return o; };
const slab = (shape, depth, m, bevel = .05) => { const g = new THREE.ExtrudeGeometry(shape, {depth, bevelEnabled: true, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 3, curveSegments: 24}); g.center(); return mesh(g, m); };
const poly = pts => new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y)));
const hole = (x, y, r) => new THREE.Path().absarc(x, y, r, 0, Math.PI * 2, true);
const disc = (r, holes) => { const s = new THREE.Shape(); s.absarc(0, 0, r, 0, Math.PI * 2); s.holes.push(...holes); return s; };
const ring = (n, r, f) => Array.from({length: n}, (_, i) => f(Math.cos(i / n * Math.PI * 2) * r, Math.sin(i / n * Math.PI * 2) * r, i));

function badge(text) {
  const c = document.createElement('canvas'); c.width = c.height = 256;
  const x = c.getContext('2d'); x.fillStyle = '#d93636'; x.fillRect(0, 0, 256, 256);
  x.fillStyle = '#fff'; x.font = '800 118px system-ui,sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(text, 128, 136);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  return new THREE.MeshPhysicalMaterial({map: t, roughness: .3, clearcoat: .7});
}
function gear() {
  const pts = [], n = 8;
  for (let i = 0; i < n; i++) for (const [at, r] of [[-.30, .74], [-.18, 1], [.18, 1], [.30, .74]]) { const a = (i + at) / n * Math.PI * 2; pts.push([Math.cos(a) * r, Math.sin(a) * r]); }
  const s = poly(pts); s.holes.push(hole(0, 0, .36)); return s;
}
const PI2 = Math.PI / 2, at = (o, x, y, z = 0) => { o.position.set(x, y, z); return o; };
const MODELS = {
  briefing: () => group(at(mesh(new THREE.SphereGeometry(.58, 32, 20), GOLD), 0, 0), ...ring(8, .9, (x, y, i) => at(turn(box(.12, .3, .12, GOLD, 0, 0, 0, .05), 0, 0, i * Math.PI / 4 + Math.PI / 2), x, y)), at(box(1.5, .5, .5, WHITE, 0, 0, 0, .25), .15, -.5, .5), at(mesh(new THREE.SphereGeometry(.36, 24, 16), WHITE), .3, -.28, .5)),
  reminders: () => group(turn(mesh(new THREE.CylinderGeometry(.8, .8, .34, 40), RED), Math.PI / 2), turn(mesh(new THREE.CylinderGeometry(.66, .66, .38, 40), WHITE), Math.PI / 2), box(.09, .5, .08, DARK, 0, .2, .22), turn(box(.09, .38, .08, DARK, .15, -.03, .22), 0, 0, -1.3), at(mesh(new THREE.SphereGeometry(.26, 20, 14), GOLD), -.6, .72), at(mesh(new THREE.SphereGeometry(.26, 20, 14), GOLD), .6, .72), turn(box(.14, .36, .14, DARK, -.5, -.82, 0), 0, 0, -.5), turn(box(.14, .36, .14, DARK, .5, -.82, 0), 0, 0, .5)),
  finder: () => group(box(1.7, 1.15, .3, GOLD, 0, -.1, 0, .1), box(.7, .3, .3, GOLD, -.45, .52, 0, .08), at(mesh(new THREE.TorusGeometry(.34, .09, 14, 36), WHITE), .3, -.1, .35), at(turn(mesh(new THREE.CylinderGeometry(.08, .08, .5, 14), DARK), 0, 0, .8), .72, -.52, .35)),
  story: () => group(turn(box(.95, 1.25, .1, WHITE, -.46, 0, .06), 0, .32, 0), turn(box(.95, 1.25, .1, WHITE, .46, 0, .06), 0, -.32, 0), turn(box(1.05, 1.4, .08, BLUE, -.48, 0, -.06), 0, .32, 0), turn(box(1.05, 1.4, .08, BLUE, .48, 0, -.06), 0, -.32, 0), ...[.3, .05, -.2].flatMap(y => [turn(box(.6, .07, .05, DARK, -.46, y, .13), 0, .32, 0), turn(box(.6, .07, .05, DARK, .46, y, .13), 0, -.32, 0)])),
  sound: () => group(at(turn(mesh(new THREE.SphereGeometry(.34, 24, 18), CYAN), 0, 0, .3), -.5, -.62), at(turn(mesh(new THREE.SphereGeometry(.34, 24, 18), CYAN), 0, 0, .3), .56, -.42), box(.13, 1.35, .13, CYAN, -.23, .05, 0), box(.13, 1.35, .13, CYAN, .83, .25, 0), turn(box(1.2, .3, .15, GOLD, .3, .82, 0), 0, 0, .19)),
  youtube: () => group(box(1.9, 1.3, .32, RED, 0, 0, 0, .3), at(slab(poly([[-.26, -.34], [.36, 0], [-.26, .34]]), .1, WHITE, .03), .04, 0, .22)),
  memory: () => group(...[[-.32, .3, 0, .46], [.32, .3, 0, .46], [-.5, -.15, 0, .42], [.5, -.15, 0, .42], [-.22, -.2, .2, .46], [.22, -.2, .2, .46], [0, .15, -.25, .5]].map(([x, y, z, r]) => at(mesh(new THREE.SphereGeometry(r, 24, 18), PURPLE), x, y, z)), box(.07, 1, .3, CYAN, 0, .05, .5)),
  record: () => group(turn(mesh(new THREE.CapsuleGeometry(.38, .62, 10, 28), WHITE), 0, 0, 0), at(mesh(new THREE.TorusGeometry(.62, .08, 12, 40, Math.PI), CYAN), 0, -.1).rotateZ(Math.PI), box(.12, .4, .12, CYAN, 0, -.86, 0), box(.7, .12, .3, CYAN, 0, -1.04, 0), at(mesh(new THREE.SphereGeometry(.3, 24, 18), RED), .7, .68, .25)),
  fun: () => group(box(1.9, 1.25, .22, DARK, 0, .12, 0, .1), box(1.68, 1.03, .1, PURPLE, 0, .12, .1, .05), at(slab(poly([[-.22, -.3], [.32, 0], [-.22, .3]]), .1, WHITE, .03), .02, .12, .2), turn(box(.12, .6, .12, WHITE, -.32, -.78, 0), 0, 0, -.5), turn(box(.12, .6, .12, WHITE, .32, -.78, 0), 0, 0, .5)),
  web: () => group(mesh(new THREE.SphereGeometry(.82, 24, 18), BLUE), turn(mesh(new THREE.TorusGeometry(.84, .05, 10, 40), WHITE), Math.PI / 2), mesh(new THREE.TorusGeometry(.84, .05, 10, 40), WHITE), turn(mesh(new THREE.TorusGeometry(.84, .05, 10, 40), WHITE), 0, Math.PI / 2)),
  health: () => { const h = new THREE.Shape(); h.moveTo(0, -.85); h.bezierCurveTo(-1.5, .1, -.85, 1.05, 0, .4); h.bezierCurveTo(.85, 1.05, 1.5, .1, 0, -.85); return group(slab(h, .3, RED, .07), box(.62, .17, .1, WHITE, 0, 0, .28), box(.17, .62, .1, WHITE, 0, 0, .28)); },
  trip: () => group(turn(group(at(turn(mesh(new THREE.CapsuleGeometry(.2, 1.3, 8, 20), WHITE), 0, 0, Math.PI / 2), 0, 0), slab(poly([[.3, 0], [-.35, .95], [-.6, .95], [-.2, 0], [-.6, -.95], [-.35, -.95]]), .07, BLUE, .03), at(turn(slab(poly([[.1, 0], [-.3, .5], [-.45, .5], [-.3, 0]]), .07, RED, .03), Math.PI / 2), -.68, .24)), -1.05, 0, .5)),
  news: () => group(box(1.5, 1.75, .2, WHITE), box(1.5, 1.75, .12, mat(0xb9c3d0), .13, -.1, -.18), box(1.2, .24, .08, DARK, 0, .6, .11), box(.54, .52, .08, BLUE, -.33, .08, .11), ...[.26, .08, -.1].map(y => box(.5, .09, .06, DARK, .35, y, .11)), ...[-.38, -.58].map(y => box(1.2, .09, .06, DARK, 0, y, .11))),
  phone: () => {
    const cup = x => turn(group(mesh(new THREE.CylinderGeometry(.36, .42, .34, 32), GREEN), mesh(new THREE.CylinderGeometry(.33, .33, .06, 32), DARK, 0, -.18, 0)), 0, 0, x * -.12);
    const a = cup(-1), b = cup(1); a.position.set(-.72, -.2, 0); b.position.set(.72, -.2, 0);
    return group(turn(group(box(1.95, .34, .42, GREEN, 0, .14, 0, .16), a, b), .15, 0, .75));
  },
  texts: () => { const b = (w, h, m) => slab(poly([[-w, -h], [-w * .55, -h], [-w * .75, -h - .42], [-w * .05, -h], [w, -h], [w, h], [-w, h]]), .22, m, .08); const a = b(.86, .5, CYAN); a.position.y = -.05; return group(a, ...[-.42, 0, .42].map(x => mesh(new THREE.SphereGeometry(.13, 20, 14), WHITE, x, .15, .2))); },
  films: () => { const bar = group(box(1.8, .3, .26, DARK, .9, 0, 0), ...[.25, .75, 1.25, 1.62].map(x => turn(box(.2, .34, .28, WHITE, x, 0, 0, .02), 0, 0, -.35))); bar.position.set(-.9, .5, 0); bar.rotation.z = .24; return group(box(1.8, 1.2, .24, DARK, 0, -.3, 0), bar, (o => (o.position.set(.04, -.3, .17), o))(slab(poly([[-.26, -.34], [.36, 0], [-.26, .34]]), .1, GOLD, .03))); },
  library: () => group(slab(disc(.95, [hole(0, 0, .13), ...ring(5, .55, (x, y) => hole(x, y, .2))]), .12, GOLD), (o => (o.position.z = -.3, o))(slab(disc(.95, [hole(0, 0, .13), ...ring(5, .55, (x, y) => hole(x, y, .2))]), .08, GOLD)), turn(mesh(new THREE.CylinderGeometry(.74, .74, .16, 40), DARK, 0, 0, -.16), Math.PI / 2)),
  sims: () => group(mesh(new THREE.SphereGeometry(.3, 28, 20), GOLD), ...[0, 1, 2].map(i => turn(group(mesh(new THREE.TorusGeometry(.95, .045, 12, 60), CYAN), mesh(new THREE.SphereGeometry(.13, 18, 12), WHITE, .95, 0, 0)), 1.2, 0, 0)).map((o, i) => turn(group(o), 0, 0, i * Math.PI / 3))),
  objects: () => { const k = .62, bars = []; for (const a of [-k, k]) for (const b of [-k, k]) bars.push(box(2 * k + .16, .15, .15, PURPLE, 0, a, b), box(.15, 2 * k + .16, .15, PURPLE, a, 0, b), box(.15, .15, 2 * k + .16, PURPLE, a, b, 0)); return group(...bars, mesh(new THREE.IcosahedronGeometry(.45, 0), GOLD)); },
  notes: () => {
    const pen = turn(group(mesh(new THREE.CylinderGeometry(.1, .1, 1.05, 6), BLUE), mesh(new THREE.ConeGeometry(.1, .24, 6).rotateX(Math.PI), WHITE, 0, -.64, 0), mesh(new THREE.CylinderGeometry(.105, .105, .14, 12), RED, 0, .58, 0)), 0, 0, -.6);
    pen.position.set(.52, -.3, .32);
    return group(box(1.35, 1.75, .2, mat(0xffd867, .05, .4)), box(1.35, .3, .26, GOLD, 0, .74, 0), ...[.3, .02, -.26].map(y => box(.95, .08, .05, DARK, 0, y, .11)), pen);
  },
  hologram: () => group(turn(mesh(new THREE.CylinderGeometry(.8, .95, .22, 36), DARK), 0, 0, 0).translateY(-.85), turn(mesh(new THREE.TorusGeometry(.72, .05, 12, 48), CYAN, 0, -.72, 0), PI2), mesh(new THREE.IcosahedronGeometry(.5, 0), mat(0x16a8ee, .1, .2, .7), 0, .3, 0), turn(mesh(new THREE.TorusGeometry(.82, .04, 12, 60), GOLD, 0, .3, 0), 1.2, .4, 0)),
  looks: () => group(box(1.9, 1.25, .16, DARK, 0, .18, 0, .1), box(1.7, 1.05, .08, BLUE, 0, .18, .08, .05), at(mesh(new THREE.TorusGeometry(.32, .07, 14, 40), CYAN), 0, .2, .18), at(mesh(new THREE.SphereGeometry(.13, 20, 14), GOLD), 0, .2, .18), box(.2, .4, .14, DARK, 0, -.62, 0), box(.9, .12, .4, DARK, 0, -.84, 0)),
  hearing: () => group(...[.5, 1.1, 1.7, 1.1, .5].map((h, i) => box(.2, h, .2, i % 2 ? GOLD : CYAN, (i - 2) * .38, 0, 0, .1))),
  hands: () => slab(poly([[-.6, .95], [-.6, -.72], [-.2, -.36], [.06, -.98], [.36, -.85], [.1, -.24], [.64, -.24]]), .26, CYAN, .06),
  adult: () => group(mesh(new THREE.TorusGeometry(.92, .12, 16, 48), WHITE), turn(mesh(new THREE.CylinderGeometry(.9, .9, .2, 48), [RED, badge('18+'), badge('18+')]), Math.PI / 2, Math.PI / 2)),
  settings: () => group(slab(gear(), .3, mat(0xaebccd, .85, .28)), mesh(new THREE.TorusGeometry(.42, .07, 12, 40), GOLD, 0, 0, .2))
};

try {
  const nav = document.querySelector('#menu'), gl = new THREE.WebGLRenderer({antialias: true, alpha: true});
  gl.setPixelRatio(1); gl.setSize(SIZE, SIZE); gl.toneMapping = THREE.NeutralToneMapping; gl.toneMappingExposure = 1;
  const scene = new THREE.Scene(), eye = new THREE.PerspectiveCamera(28, 1, .1, 20);
  eye.position.set(0, .5, 5.3); eye.lookAt(0, 0, 0);
  scene.environment = new THREE.PMREMGenerator(gl).fromScene(new RoomEnvironment(), .04).texture; scene.environmentIntensity = .4;
  const key = new THREE.DirectionalLight(0xffffff, 1.7), rim = new THREE.DirectionalLight(0x58c8ff, 1.1);
  key.position.set(-2, 3, 4); rim.position.set(3, -1, -2); scene.add(key, rim);

  const icons = [...nav.querySelectorAll('button')].filter(b => MODELS[b.dataset.page]).map((b, i) => {
    const c = Object.assign(document.createElement('canvas'), {width: SIZE, height: SIZE}); c.setAttribute('aria-hidden', 'true');
    const model = MODELS[b.dataset.page](); model.visible = false; scene.add(model); b.prepend(c);
    const icon = {b, model, pen: c.getContext('2d'), sway: i * .7, spin: 0, hot: false};
    for (const [on, off] of [['pointerenter', 'pointerleave'], ['focus', 'blur']]) { b.addEventListener(on, () => { icon.hot = true; }); b.addEventListener(off, () => { icon.hot = false; }); }
    return icon;
  });
  const draw = (o, dt) => {
    const move = !still.matches;
    if (move) { o.sway += dt; o.spin = o.hot ? o.spin + dt * 4 : o.spin + (Math.ceil(o.spin / (Math.PI * 2) - .001) * Math.PI * 2 - o.spin) * Math.min(1, dt * 5); }   // finish the turn, then settle
    o.model.rotation.set(.12, -.42 + (move ? Math.sin(o.sway) * .3 : 0) + o.spin, 0);
    o.model.visible = true; gl.render(scene, eye); o.model.visible = false;
    o.pen.clearRect(0, 0, SIZE, SIZE); o.pen.drawImage(gl.domElement, 0, 0);
  };
  icons.forEach(o => draw(o, 0)); nav.classList.add('solid');
  let last = performance.now(), frames = 0;
  const loop = now => {
    requestAnimationFrame(loop);
    if (now - last < 32) return;                                     // thirty a second is plenty
    const dt = Math.min(.1, (now - last) / 1000); last = now;
    if (still.matches || !nav.offsetWidth || !icons[0]?.b.firstElementChild.offsetWidth) return;                   // hidden,                   // folded away behind a film: no work at all
    frames++; for (const o of icons) draw(o, dt);
  };
  requestAnimationFrame(loop);
  window.Icons3D = {get state() { return {count: icons.length, frames, spin: icons.map(o => o.spin)}; }};
} catch (e) { console.warn('3D menu icons are off:', e.message); }
