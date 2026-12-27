//## Scene
import * as THREE from 'three';
const renderer = new THREE.WebGLRenderer({antialias: true});
renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); renderer.autoClear = false; renderer.setClearColor(0x05070a);
document.body.append(renderer.domElement);
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(50, 1, .1, 100);
const resize = () => { renderer.setSize(innerWidth, innerHeight); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.clear(); };
addEventListener('resize', resize);
//## Controls
const speed = SIM.slider('speed', {label: 'Speed', min: 0, max: 4, value: 1, step: .1, unit: 'x'});
const trails = SIM.toggle('trails', {label: 'Trails', value: true});
SIM.action('reset', {label: 'Start again'}, () => { t = 0; });
SIM.caption('Four thousand particles, each on its own Kepler orbit.');
//## Particles
const N = 4000, r = new Float32Array(N), a = new Float32Array(N), tilt = new Float32Array(N), pos = new Float32Array(3 * N), col = new Float32Array(3 * N), c = new THREE.Color();
for (let i = 0; i < N; i++) { r[i] = 1.2 + Math.random() ** 1.5 * 5; a[i] = Math.random() * 6.283; tilt[i] = (Math.random() - .5) * .16; c.setHSL(.08 + (r[i] - 1.2) * .1, .9, .6); c.toArray(col, 3 * i); }
const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
scene.add(new THREE.Points(geo, new THREE.PointsMaterial({size: .045, vertexColors: true, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false})));
scene.add(new THREE.Mesh(new THREE.SphereGeometry(.42, 48, 32), new THREE.MeshBasicMaterial({color: 0xffe2a8})));
const veil = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.MeshBasicMaterial({color: 0x05070a, transparent: true, opacity: .16, depthTest: false}));
const flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), veilScene = new THREE.Scene(); veilScene.add(veil);
//## Motion
let t = 0, last = performance.now(), first = true;
SIM.readout('Inner orbit', () => speed.value ? (6.283 / (speed.value * Math.pow(1.2, -1.5))).toFixed(1) + ' s' : 'still');
SIM.readout('Time', () => t.toFixed(1) + ' s');
function frame(now) {
  requestAnimationFrame(frame);
  const dt = Math.min((now - last) / 1000, .05); last = now; if (!SIM.paused) t += dt * speed.value;
  for (let i = 0; i < N; i++) { const w = a[i] + t * Math.pow(r[i], -1.5); pos[3 * i] = r[i] * Math.cos(w); pos[3 * i + 1] = r[i] * tilt[i] * Math.sin(w * 1.3); pos[3 * i + 2] = r[i] * Math.sin(w); }
  geo.attributes.position.needsUpdate = true;
  camera.position.set(Math.sin(now / 9000) * 9, 4, Math.cos(now / 9000) * 9); camera.lookAt(0, 0, 0);
  if (trails.value) { renderer.render(veilScene, flat); renderer.clearDepth(); } else renderer.clear();
  renderer.render(scene, camera);
  if (first) { first = false; SIM.ready(); }
}
resize(); requestAnimationFrame(frame);
