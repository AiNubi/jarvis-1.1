// How long he waits after you pause before he decides you have finished. Raise to 1200 if he cuts you off.
const FINISH_MS = 700;

const APP = new URLSearchParams(location.search).get('app') === '1';      // his own window, not a browser tab
const MUTED = new URLSearchParams(location.search).get('mute') === '1';
const $ = s => document.querySelector(s);

// ---- status: which of us the machine thinks is talking ------------------------------------
function status(state, text) {
  const el = $('#status'); el.dataset.s = state;
  el.lastElementChild.textContent = text ? `${state}: ${text}` : state;
}
function idle() { Ears.on ? status('listening', Ears.free ? 'just speak' + (Mic.name ? ` (${Mic.name})` : '') : '') : status('ready'); }

// ---- ONE MOUTH ----------------------------------------------------------------------------
// Everything Jarvis ever says goes through speak(). It resolves when the line has been spoken.
const Mouth = {talking: 0, said: '', texts: [], endedAt: -1e9, touched: APP, away: false, waiting: [], pending: new Set(), voice: null};
function pickVoice() {
  const all = window.speechSynthesis ? speechSynthesis.getVoices() : [];
  const gb = all.filter(v => /en[-_]GB/i.test(v.lang));
  Mouth.voice = gb.find(v => /male|george|ryan|daniel|thomas/i.test(v.name) && !/female/i.test(v.name)) || gb[0] || all.find(v => /^en/i.test(v.lang)) || null;
}
if (window.speechSynthesis) { pickVoice(); speechSynthesis.addEventListener?.('voiceschanged', pickVoice); }

const voice = (kind, more) => dispatchEvent(new CustomEvent('jarvis-voice', {detail: {kind, ...more}}));   // the hologram listens to this
function speak(text) {
  text = String(text || '').trim();
  if (MUTED || Mouth.away || !text) return Promise.resolve();        // nothing can route around this
  if (!Mouth.touched) return new Promise(done => Mouth.waiting.push([text, done]));   // browsers allow sound only after a click
  if (Own.on) return Own.speak(text);
  return windows(text);
}
function begins(text) {                                            // remembered, so that his ears can tell his own voice from yours
  if (!Mouth.talking && performance.now() - Mouth.endedAt > 3000) Mouth.said = '';
  Mouth.said = (Mouth.said + ' ' + text).slice(-1500); Mouth.texts = [...Mouth.texts, text].slice(-20);
}
function ends(end) {
  Mouth.pending.delete(end); Mouth.talking = Mouth.pending.size;
  if (!Mouth.talking) { Mouth.endedAt = performance.now(); idle(); voice('end'); }
}
function windows(text) {                                           // the voice that comes with Windows: his spare one
  if (!window.speechSynthesis) return Promise.resolve();
  return new Promise(done => {
    const u = new SpeechSynthesisUtterance(text);
    if (!Mouth.voice) pickVoice();
    if (Mouth.voice) u.voice = Mouth.voice;
    u.lang = Mouth.voice?.lang || 'en-GB';
    begins(text);
    let over = false;
    const end = () => {
      if (over) return; over = true;
      clearTimeout(guard); ends(end); done();
    };
    const guard = setTimeout(end, 8000 + text.length * 120 * (Mouth.pending.size + 1));   // Chrome sometimes forgets to say it finished
    u.onstart = () => { status('speaking'); voice('start', {text}); };
    u.onboundary = e => { if (e.name !== 'sentence') voice('word', {text, at: e.charIndex, long: e.charLength}); };
    u.onend = u.onerror = end;
    end.u = u;                                                     // keep it alive: a collected utterance never ends
    Mouth.pending.add(end); Mouth.talking = Mouth.pending.size;
    speechSynthesis.speak(u);
  });
}
// HIS OWN VOICE, made by the server on this PC. One line after another, sentence by sentence, so that a long answer starts as soon as a short one.
// Whatever fails here is said by the Windows voice instead, from the sentence where it failed.
const Own = {
  on: true, line: Promise.resolve(), ctx: null, name: '',
  parts(text) {
    const out = [];
    for (const s of text.replace(/\s+/g, ' ').match(/.+?(?:[.!?\u2026]+["'\u201d\u2019)]*(?=\s|$)|$)/g) || []) {
      const t = s.trim(), last = out.at(-1); if (!t) continue;
      if (last && (last.length + t.length < 60 || /\b(?:mr|mrs|ms|dr|st|vs|no|a\.m|p\.m|e\.g|i\.e)\.$/i.test(last))) out[out.length - 1] = last + ' ' + t;   // very short ones sound better together
      else out.push(t);
    }
    const c = out[0]?.length > 70 && /^.{18,70}?[,;:](?=\s)/.exec(out[0]); if (c) out.splice(0, 1, c[0], out[0].slice(c[0].length).trim());      // a long first sentence starts with its first half, so that you wait less
    return out.flatMap(t => t.length > 400 ? t.match(/.{1,400}(?:\s|$)|.{1,400}/g).map(x => x.trim()) : [t]).filter(t => /[\p{L}\p{N}]/u.test(t));
  },
  async fetch(text, signal) {
    const r = await fetch('/voice/say', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({text}), signal: AbortSignal.any([signal, AbortSignal.timeout(12000)])});
    if (!r.ok || !/audio/.test(r.headers.get('Content-Type'))) { if (r.status === 404 || (await r.json().catch(() => ({}))).gone) Own.on = false; throw new Error('no voice'); }
    Own.ctx ||= new AudioContext();
    return Own.ctx.decodeAudioData(await r.arrayBuffer());
  },
  speak(text) {
    begins(text);
    const parts = Own.parts(text), stop = new AbortController(), before = Own.line; let over = false, finish;
    const said = new Promise(f => { finish = f; }), end = () => { if (over) return; over = true; stop.abort(); ends(end); finish(); };
    Mouth.pending.add(end); Mouth.talking = Mouth.pending.size;
    Own.line = said;
    (async () => {
      let next = parts.length ? Own.fetch(parts[0], stop.signal) : null, i = 0; next?.catch(() => {});
      await before;
      try {
        for (; i < parts.length && !over; i++) {
          const sound = await next; next = i + 1 < parts.length ? Own.fetch(parts[i + 1], stop.signal) : null; next?.catch(() => {});
          if (!over) await Own.play(parts[i], sound, stop.signal);
        }
      } catch { if (!over) { await windows(parts.slice(i).join(' ')); } }
      end();
    })();
    return said;
  },
  async play(text, sound, signal) {
    const ctx = Own.ctx; if (ctx.state !== 'running') await Promise.race([ctx.resume(), new Promise(f => setTimeout(f, 600))]);
    if (ctx.state !== 'running') throw new Error('no sound');        // Chrome wants a click first
    if (signal.aborted) return;
    const node = ctx.createBufferSource(), timers = []; node.buffer = sound; node.connect(ctx.destination);
    status('speaking'); voice('start', {text});
    // he does not report his words as the Windows voice does, so they are laid along the length of the sound by their syllables
    const words = [...text.matchAll(/\S+/g)], size = w => (w.toLowerCase().match(/[aeiouy]+|\d/g) || ['']).length + .6 + (/[.,;:!?]$/.test(w) ? 1.4 : 0), all = words.reduce((n, w) => n + size(w[0]), 0);
    let at = 0; for (const w of words) { timers.push(setTimeout(() => voice('word', {text, at: w.index, long: w[0].length}), at / all * sound.duration * 1000)); at += size(w[0]); }
    await new Promise(f => {
      const guard = setTimeout(f, sound.duration * 1000 + 3000); timers.push(guard);
      node.onended = f; signal.addEventListener('abort', () => { try { node.stop(); } catch {} f(); }, {once: true}); node.start();
    });
    timers.forEach(clearTimeout); node.disconnect();
  },
};
function cut() {
  for (const [, done] of Mouth.waiting.splice(0)) done();
  if (window.speechSynthesis) speechSynthesis.cancel();
  for (const end of [...Mouth.pending]) end();
}
function firstTouch(e) {
  if (Mouth.touched || !e.isTrusted) return;
  Mouth.touched = true;
  for (const [text, done] of Mouth.waiting.splice(0)) speak(text).then(done);
}
for (const t of ['pointerup', 'keydown']) addEventListener(t, firstTouch, true);
addEventListener('keydown', e => { if (e.key === 'Escape' && Mouth.talking) { cut(); idle(); } });      // Escape: quiet

// ---- LISTENING ----------------------------------------------------------------------------
const ADULT_OFF = /^\W*(?:(?:hey|ok|okay|please|jarvis)[\s,]+)*(?:(?:turn |switch )?off (?:the )?adult (?:mode|brain)|(?:turn |switch )?(?:the )?adult (?:mode|brain) off)(?:[\s,]+(?:please|now|jarvis|sir))*\W*$/i;
const INTERRUPT = new RegExp(`^(?:(?:hey|hi|hello|ok|okay|no|please)[ ,]+)*(?:(?:jarvis|jervis|jarvus|jarves|javis|travis)[ ,]+)?(stop|wait|enough|hold on|(?:be )?quiet|shut up|hush|silence)(?: (?:it|there|now|talking|please|jarvis))*[.!]?$`, 'i');
const NAME = /^\s*(?:(?:hey|hi|hello|ok|okay|a|hay)[\s,]+)?(?:jarvis|jervis|jarvus|jarves|javis|travis)\b[\s,.:!?]*/i;   // his name is optional; this drops it, and what Chrome mishears it as
const FILLER = /^(?:u+[mh]+|h*m+|a+h+|e+r+m*|oh)[.!?]?$/i;
const words = t => t.toLowerCase().match(/[a-z0-9']+/g) || [];
function echo(text) {                                              // mostly words he has just said himself
  const his = new Set(words(Mouth.said)), w = words(text);
  return w.length > 0 && w.filter(x => his.has(x)).length / w.length >= .6;
}

// Are these YOUR words, while he is speaking? Then he falls silent at once. His own words coming back out of the speakers must not do that.
function yours(text, final) {
  const now = Mouth.texts.slice(-Mouth.pending.size - 1).join(' '), w = words(text), said = words(now), his = new Set(said);      // what is being said now, and the line before it
  if (NAME.test(text) && !his.has('jarvis')) return true;          // his name, which he has not just said himself
  const fresh = w.filter(x => !his.has(x)).length, line = ` ${said.join(' ')} `, pairs = w.slice(1).filter((x, i) => line.includes(` ${w[i]} ${x} `)).length;
  return fresh >= (final ? 2 : 3) && fresh / w.length >= .5 || w.length >= 4 && pairs / (w.length - 1) < .34;
}

// ---- WHICH MICROPHONE -----------------------------------------------------------------------
// Windows may offer Chrome a sleeping webcam. So listen to each for a moment and take the one that is alive.
const Mic = {
  track: null, name: '', levels: {},
  open(id, more) { return navigator.mediaDevices.getUserMedia({audio: {...(id ? {deviceId: {exact: id}} : {}), ...more}}); },
  // Noise cancelling. "all" takes away everything this PC plays, his own voice too, not only the voices of a call; voice isolation is used where the PC has it.
  async clean(id) {
    const wish = {autoGainControl: true, noiseSuppression: true, echoCancellation: {ideal: 'all'}, voiceIsolation: {ideal: true}};
    const s = await this.open(id, wish).catch(() => this.open(id, {autoGainControl: true, noiseSuppression: true, echoCancellation: true}));      // an older Chrome, or a microphone that will not have it
    return s.getAudioTracks()[0];
  },
  get cleaning() {                                                 // what Chrome really does with it, not what was asked for
    const s = this.track?.readyState === 'live' && this.track.getSettings(); if (!s) return '';
    return [s.noiseSuppression ? 'background noise is reduced' : 'background noise is NOT reduced', s.echoCancellation === 'all' ? 'everything this PC plays is removed' : s.echoCancellation ? 'my own voice is removed' : 'my own voice is NOT removed', ...(s.voiceIsolation ? ['voices are singled out'] : [])].join(', ');
  },
  release() { this.track?.stop(); this.track = null; this.name = ''; },
  async peaks(list) {                                              // the loudest sample each one gives in 1.2 seconds, in dB
    const ctx = new AudioContext(), streams = [];
    try {
      await Promise.race([ctx.resume(), new Promise(r => setTimeout(r, 400))]);
      if (ctx.state !== 'running') return null;                    // Chrome wants a click first
      const taps = (await Promise.all(list.map(async d => {
        try {
          const s = await this.open(d.deviceId, {autoGainControl: false, noiseSuppression: false, echoCancellation: false}); streams.push(s);
          const a = ctx.createAnalyser(); a.fftSize = 8192; ctx.createMediaStreamSource(s).connect(a);
          return {d, a, buf: new Float32Array(8192), peak: 0};
        } catch { return null; }
      }))).filter(Boolean);
      for (let i = 0; i < 14; i++) {
        await new Promise(r => setTimeout(r, 100));
        if (i > 1) for (const t of taps) { t.a.getFloatTimeDomainData(t.buf); for (const v of t.buf) t.peak = Math.max(t.peak, Math.abs(v)); }
      }
      return taps.map(t => ({d: t.d, db: t.peak ? 20 * Math.log10(t.peak) : -200}));
    } finally { streams.forEach(s => s.getTracks().forEach(t => t.stop())); ctx.close(); }
  },
  async pick() {
    if (this.track?.readyState === 'live') return;
    this.release();
    if (!navigator.mediaDevices?.getUserMedia) return;
    (await this.open()).getTracks().forEach(t => t.stop());        // asks permission once, and unlocks the names
    const all = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'audioinput' && !['default', 'communications'].includes(d.deviceId));
    const wireless = d => /bluetooth|hands-?free|headset/i.test(d.label);   // opening one of these spoils its music, so they go last
    let best = null, old = ''; try { old = localStorage.getItem('jarvis-mic') || ''; } catch {}
    for (const group of [all.filter(d => !wireless(d)), all.filter(wireless)]) {
      if (!group.length) continue;
      const got = await this.peaks(group);
      if (!got) { best = all.find(d => d.deviceId === old); break; }
      for (const g of got) this.levels[g.d.label] = Math.round(g.db);
      const top = got.sort((a, b) => b.db - a.db)[0];
      if (top?.db > -80) { best = top.d; break; }                  // -90 is a microphone that is asleep
    }
    this.track = await this.clean(best?.deviceId);                // none stood out: the usual one, but cleaned too
    if (!best) { this.name = ''; return; }
    this.name = best.label.replace(/^(?:microphone|headset)\s*\((.+?)\).*$/i, '$1');
    try { localStorage.setItem('jarvis-mic', best.deviceId); } catch {}
  }
};
const Ears = {
  on: false, free: false, tainted: false, buffer: '', timer: 0, rec: null, last: 0, heardAt: -1e9,
  busy() { return !!this.buffer || !!this.rec?.busy || performance.now() - this.heardAt < 1200; },   // you are still talking

  heard: [], guesses: [],                                          // the last few sentences, for the My hearing page: only in memory, gone when he closes
  barged: -1e9,

  // The part everyone gets wrong: a "final" result only means a pause. Buffer it and wait FINISH_MS.
  hear(text, final) {
    text = text.trim();
    if (!text) return;
    if (this.free && (window.Web?.show || window.Rec?.rec) && !this.buffer && !NAME.test(text) && !window.Typing?.on && !(final && !window.Rec?.rec && window.Hud?.opens(text))) return;      // a film is playing or a recording runs: only his name counts, or the words for the box he types in, or "open the notes"
    if (INTERRUPT.test(text)) {                                    // never buffered, not even waiting for "final"
      const now = performance.now();
      this.clear(); if (final) this.tainted = false;
      if (now - this.last > 1200) { this.last = now; ask(text.replace(NAME, '')); }
      return;
    }
    if (Mouth.talking && yours(text, final)) { this.barged = performance.now(); cut(); status('hearing you'); }      // talk over him, any time
    if (ADULT_OFF.test(text) && final && Mouth.talking) cut();       // this order always counts, also over him or right after he spoke of it
    const sure = performance.now() - this.barged < 8000 || ADULT_OFF.test(text) || NAME.test(text) && !echo(text); if (final) this.barged = -1e9;
    if (Mouth.talking || performance.now() - Mouth.endedAt < 700) this.tainted = true;   // it began while he was speaking
    const tainted = this.tainted; if (final) this.tainted = false;
    if (!sure && (Mouth.talking || tainted && (!final || echo(text)))) return;   // that is his own voice coming back
    if (this.free && !this.buffer && FILLER.test(text)) return;
    this.heardAt = performance.now();
    if (!final) { if (this.buffer) this.arm(); return; }           // still talking: hold the sentence open
    this.buffer = (this.buffer + ' ' + text).trim();
    status('heard', this.buffer);
    this.arm();
  },
  arm() { clearTimeout(this.timer); this.timer = setTimeout(() => this.finish(), FINISH_MS); },
  clear() { clearTimeout(this.timer); this.buffer = ''; },
  finish() {
    if (this.buffer && this.rec?.busy) return this.arm();          // you went on talking, or your last words are still being read
    let said = this.buffer; this.clear();
    if (!said) return;
    this.said = {text: said, other: this.guesses.splice(0)}; this.heard = [this.said, ...this.heard].slice(0, 10);      // shown on the My hearing page; never written down
    if (window.Typing?.on && Typing.hear(said)) return;            // he is typing for you: your words go into the box
    said = said.replace(NAME, '').trim();
    if (!said) { speak('Sir?'); return; }
    if (this.free) cut();
    status('heard', said); this.spoke = performance.now();
    if (!this.free) this.stop();                                   // the button is one sentence at a time
    ask(said);
  },
  start(free) {
    if (Mouth.away) return;
    this.free = free; this.on = true; this.tainted = false; this.clear();
    if (this.rec) return this.listen();
    this.choose().then(R => { if (!this.on || this.rec) return this.on && this.listen(); if (!R) { this.stop(); show('This browser has no speech recognition; Chrome does.'); return; } this.listen(R); });
    status('listening'); this.paint();
  },
  // His own ears, on this PC. Chrome's, which need the internet, only when his own are missing or the settings ask for them.
  own: false, why: '', spoke: -1e9,                               // when you last SAID something to him, as against typing it
  async choose() {
    const mine = window.CHROME_EARS ? {own: false, why: 'a test asks for Chrome\u2019s hearing'} : await LocalEars.ready(); this.own = mine.own; this.why = mine.why;
    return mine.own ? LocalEars : window.SpeechRecognition || window.webkitSpeechRecognition;
  },
  listen(R) {
    const free = this.free;
    if (R) {
      const r = this.rec = new R(); r.during = () => Mouth.talking > 0 || performance.now() - Mouth.endedAt < 400;
      r.continuous = true; r.interimResults = true; r.maxAlternatives = 5; r.lang = /^en/i.test(navigator.language) ? navigator.language : 'en-US';
      r.onresult = e => { if (e.his) this.tainted = true; for (let i = e.resultIndex; i < e.results.length; i++) { const all = [...e.results[i]].map(a => a.transcript.trim()); if (e.results[i].isFinal) this.guesses = [...this.guesses, ...all.slice(1)].slice(-8); this.hear(all[0], e.results[i].isFinal); } };
      r.onerror = e => {
        if (e.error === 'not-allowed' || e.error === 'service-not-allowed') { this.stop(); show('I am not allowed to use the microphone, sir. Close me, then double-click my desktop icon: I allow it when I open.'); }
        else if (e.error === 'audio-capture') { this.stop(); show('I cannot find a microphone.'); }
        else if (e.error === 'network') { this.stop(); if (this.own) { this.rec = null; show('My hearing stopped working, sir. Try the microphone again; if it stays silent, start me again.'); return; } show('I cannot reach Chrome\u2019s speech service. Check the internet, then try again.'); }
        else if (e.error === 'language-not-supported') { this.stop(); show('Chrome cannot understand this language by voice.'); }
        else if (e.error === 'no-speech' && !this.free && !window.Typing?.on) { this.stop(); show('I heard nothing, sir. Is your microphone on, and not muted?'); }
      };
      r.onaudiostart = () => { this.live = true; };
      r.onspeechstart = () => { if (this.buffer) this.arm(); if (!Mouth.talking) status('hearing you'); };
      r.onend = () => { if (this.on) setTimeout(() => { if (this.on) this.begin(); }, 250); };   // Chrome ends a long silence by itself
    }
    this.live = false; clearTimeout(this.watch);
    status('listening', 'finding your microphone');
    this.begin().then(() => { if (this.on && !Mouth.talking) idle(); });
    this.watch = setTimeout(() => { if (this.on && !this.live) show('No sound is reaching me, sir. Close me, then double-click my desktop icon. If that does not help, check that your microphone is on.'); }, 9000);
    try { localStorage.setItem('jarvis-hands-free', free ? '1' : ''); } catch {}
    this.paint();
  },
  async begin() {
    const go = this.go = (this.go || 0) + 1;
    try { await Mic.pick(); } catch {}                             // refused or missing: the recogniser says so itself
    if (go !== this.go) return;
    if (!this.on) { Mic.release(); return; }
    try { Mic.track ? this.rec.start(Mic.track) : this.rec.start(); }
    catch (e) { if (e.name !== 'InvalidStateError' || Mic.track?.readyState === 'ended') { Mic.release(); try { this.rec.start(); } catch {} } }
  },
  stop() { clearTimeout(this.watch); this.on = false; this.free = false; try { this.rec?.stop(); } catch {} Mic.release(); this.paint(); idle(); window.Typing?.end(); },
  paint() { $('#mic').classList.toggle('on', this.on && !this.free); $('#wake').setAttribute('aria-pressed', String(this.on && this.free)); }
};
$('#mic').onclick = () => { if (Ears.on && !Ears.free) return Ears.stop(); cut(); Ears.start(false); };
const forgetHandsFree = () => { try { localStorage.removeItem('jarvis-hands-free'); } catch {} };
$('#wake').onclick = () => { if (Ears.on && Ears.free) { Ears.stop(); forgetHandsFree(); } else Ears.start(true); };
// Hands-free stays on from one visit to the next, but only in one tab: two would both answer.
(async () => {
  let was = ''; try { was = localStorage.getItem('jarvis-hands-free'); } catch {}
  if (MUTED || !navigator.locks) return;
  navigator.locks.request('jarvis-ears', {ifAvailable: true}, async lock => {
    if (!lock) { if (was) show('Another Jarvis tab is open and listening. Close one of them.'); return; }
    if (was && (await navigator.permissions?.query({name: 'microphone'}).catch(() => null))?.state === 'granted') Ears.start(true);
    await new Promise(() => {});                                   // held until this tab closes
  });
})();

// ---- shared by everything below -----------------------------------------------------------
const SESSION = (crypto.randomUUID?.() || String(Math.random())).slice(0, 36);
function show(text) { $('#answer').textContent = text || ''; }
function tell(text) { show(text); return speak(text); }            // on screen and out loud
function chip(id) { if (id) { const c = $('#chip'); c.textContent = id; c.hidden = false; } }
const OLD = 'I have new parts, sir, but I must be restarted before they work. Close my window on the taskbar, then double-click my desktop icon.';
async function post(url, body) {
  try {
    const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})}), got = await r.json();
    if (r.status === 404 && !got.say) return {...got, ok: false, say: OLD, answer: OLD};      // new page, old server
    return got;
  } catch { return {error: 'offline', kind: 'error', ok: false, say: 'I have lost touch with my server, sir. Is it still running?', answer: 'I have lost touch with my server, sir. Is it still running?'}; }
}
async function get(url) { try { const r = await fetch(url); return r.ok ? await r.json() : null; } catch { return null; } }

// ---- VOICE ROUTES: a pattern and a handler, checked before any model. A handler may return false to pass. ----
const ROUTES = [];
function route(name, pattern, handler) { ROUTES.push({name, pattern, handler}); }
const STOPPERS = [];                                               // what "stop" also stops
route('stop', INTERRUPT, m => { cut(); STOPPERS.forEach(f => f(m[1])); show(''); idle(); });
