// HIS OWN EARS. The same manners as Chrome's SpeechRecognition, which sends your voice to Google; this one sends it to the server on this PC (ears.py).
// It decides when you start and stop talking; the server turns each sentence into text. While you talk it peeks every half second, so that "stop" and talking over him work at once.
const LocalEars = (() => {
  const RATE = 16000, BLOCK = 512, BEFORE = 12, PAUSE = 17, LONG = 28 * RATE / BLOCK, PEEK = 450;      // blocks of 32 ms: 0.4 s kept from before you began, 0.55 s of silence ends a sentence
  const TAP = `registerProcessor('tap', class extends AudioWorkletProcessor { constructor() { super(); this.b = new Float32Array(${BLOCK}); this.n = 0; }
    process(i) { const c = i[0][0]; if (c) for (const v of c) { this.b[this.n++] = v; if (this.n === ${BLOCK}) { this.port.postMessage(this.b.slice()); this.n = 0; } } return true; } });`;
  const pack = blocks => {
    const out = new Int16Array(blocks.length * BLOCK); blocks.forEach((b, i) => { for (let k = 0; k < BLOCK; k++) out[i * BLOCK + k] = Math.max(-1, Math.min(1, b[k])) * 32767; });
    const bytes = new Uint8Array(out.buffer); let s = ''; for (let i = 0; i < bytes.length; i += 32768) s += String.fromCharCode(...bytes.subarray(i, i + 32768)); return btoa(s);
  };
  return class {
    static async ready() { try { const r = await fetch('/ears/state'); return r.ok ? await r.json() : {own: false, why: 'my server is older than this page'}; } catch { return {own: false, why: 'my server does not answer'}; } }
    async start(track) {
      if (this.on) throw new DOMException('already listening', 'InvalidStateError');
      const turn = this.turn = (this.turn || 0) + 1; this.on = true; this.sent = Promise.resolve(); this.reset(); this.past = []; this.floor = -60; this.quiet = 0; let own = null;
      try {
        if (!track) { own = await navigator.mediaDevices.getUserMedia({audio: true}); track = own.getAudioTracks()[0]; }
        const ctx = this.ctx = new AudioContext({sampleRate: RATE, latencyHint: 'playback'}), url = URL.createObjectURL(new Blob([TAP], {type: 'text/javascript'}));
        await ctx.audioWorklet.addModule(url); URL.revokeObjectURL(url);
        if (turn !== this.turn || !this.on) { own?.getTracks().forEach(t => t.stop()); ctx.close().catch(() => {}); return; }
        const tap = new AudioWorkletNode(ctx, 'tap', {numberOfOutputs: 1, channelCount: 1, channelCountMode: 'explicit'}); let first = true;
        tap.port.onmessage = e => { if (turn !== this.turn || !this.on) return; if (first) { first = false; this.onaudiostart?.(); } this.block(e.data); };
        ctx.createMediaStreamSource(new MediaStream([track])).connect(tap).connect(ctx.destination);      // the tap itself is silent
        this.close = () => { ctx.close().catch(() => {}); own?.getTracks().forEach(t => t.stop()); };
        track.addEventListener('ended', () => { if (turn === this.turn && this.on) this.finish(); }, {once: true});
        if (ctx.state !== 'running') ctx.resume().catch(() => {});
      } catch (e) {
        own?.getTracks().forEach(t => t.stop()); if (turn !== this.turn) return;
        this.onerror?.({error: e.name === 'NotAllowedError' ? 'not-allowed' : 'audio-capture'}); this.finish();
      }
    }
    stop() { if (this.on) this.finish(); }
    abort() { this.stop(); }
    finish() { this.on = false; this.turn++; this.close?.(); this.close = null; this.reset(); this.onend?.(); }
    reset() { this.talk = null; this.hits = 0; this.still = 0; this.talking = false; }
    // Louder than the room: the room's own level is followed, slowly up and quickly down, so that a fan or a distant television does not count as you.
    block(b) {
      let e = 0; for (const v of b) e += v * v; const db = 10 * Math.log10(e / b.length + 1e-10), loud = db > Math.max(this.floor + 9, -52), on = db > Math.max(this.floor + 6, -55);
      this.floor = db < this.floor ? this.floor * .8 + db * .2 : Math.min(this.floor + (this.talk ? .02 : .06), -30);
      if (!this.talk) {
        this.past.push(b); if (this.past.length > BEFORE) this.past.shift();
        this.hits = loud ? this.hits + 1 : Math.max(0, this.hits - .5);
        if (++this.quiet === Math.round(8 * RATE / BLOCK)) this.onerror?.({error: 'no-speech'});
        if (this.hits < 3) return;
        this.talk = {blocks: this.past.splice(0), peeked: performance.now(), his: !!this.during?.()}; this.still = 0; this.quiet = 0; this.talking = true; this.onspeechstart?.(); return;
      }
      const t = this.talk; t.blocks.push(b); this.still = on ? 0 : this.still + 1; t.his ||= !!this.during?.();
      if (this.still >= PAUSE || t.blocks.length >= LONG) { this.reset(); this.sent = this.sent.then(() => this.send(t, true)); return; }
      if (!t.waiting && performance.now() - t.peeked > PEEK) { t.waiting = true; this.send(t, false).finally(() => { t.waiting = false; t.peeked = performance.now(); }); }
    }
    async send(t, final) {
      const turn = this.turn; this.reading = (this.reading || 0) + (final ? 1 : 0); let r = null;
      try { r = await (await fetch('/ears/hear', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({sound: pack(t.blocks), final}), signal: AbortSignal.timeout(20000)})).json(); } catch {}
      if (final) this.reading--;
      if (turn !== this.turn || !this.on || !final && this.talk !== t) return;      // he was switched off, or the whole sentence is already on its way
      if (!r?.ok) { if (final) { this.onerror?.({error: 'network'}); } return; }
      if (r.text) this.onresult?.({resultIndex: 0, his: t.his, results: [Object.assign([{transcript: r.text}], {isFinal: final})]});
    }
    get busy() { return this.on && (this.talking || this.reading > 0); }               // you are talking, or your last words are being read
  };
})();
