// His colours: blue while he thinks, green while he speaks, flashing red while the PC is overloaded, and the hologram's own colours the rest of the time.
(() => {
  const el = document.querySelector('#status'), body = document.body;
  let red = '', calm = performance.now();
  function paint() {
    const s = el.dataset.s, mood = red ? 'alert' : s === 'speaking' ? 'speaking' : s === 'thinking' ? 'thinking' : '';
    if ((body.dataset.mood || '') !== mood) { if (mood) body.dataset.mood = mood; else delete body.dataset.mood; }
    if (mood && mood !== 'speaking') window.Hologram?.rest();         // he shows himself while he thinks, and to warn
    if (red) el.dataset.why = red; else delete el.dataset.why;
  }
  new MutationObserver(() => { if (!/^(ready|listening)$/.test(el.dataset.s)) calm = performance.now(); paint(); }).observe(el, {attributes: true, attributeFilter: ['data-s']});
  // His own answers make the graphics card busy, too, so other programs are only looked at when he has been quiet for a while.
  async function look() {
    if (document.hidden) return;
    try { const r = await (await fetch('/busy/now?quiet=' + (performance.now() - calm > 8000 ? 1 : 0))).json(); red = String(r.why || ''); } catch { red = ''; }
    paint();
  }
  setInterval(look, 4000); paint();
  window.Mood = {look, get now() { return body.dataset.mood || ''; }};
})();
