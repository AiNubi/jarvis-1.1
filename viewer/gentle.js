// GENTLE MODE: at most thirty pictures a second for everything on this page, whoever draws it. window.Gentle turns it on and off at once.
(() => {
  const ask = window.requestAnimationFrame.bind(window), GAP = 30; let waiting = new Map(), running = new Map(), n = 0, last = -1e9, asked = false;
  const next = () => { if (!asked) { asked = true; ask(go); } };
  function go(now) {
    asked = false; if (!waiting.size) return;
    if (window.Gentle && now >= last && now - last < GAP) return next();
    last = now; running = waiting; waiting = new Map();
    for (const [id, f] of running) { if (!running.delete(id)) continue; try { f(now); } catch (e) { reportError(e); } }
  }
  window.requestAnimationFrame = f => { if (typeof f !== 'function') throw new TypeError('requestAnimationFrame needs a function'); waiting.set(++n, f); next(); return n; };
  window.cancelAnimationFrame = id => { waiting.delete(id); running.delete(id); };
})();
