// THE HANDS, page side: the words that start him, the card that shows him, and the voice that narrates.
(() => {
let waiting = false, watching = false, next = null, talking = null;

function narrate(text) {                                           // a newer phrase replaces one still waiting
  next = text;
  talking ||= (async () => { while (next !== null) { const t = next; next = null; await speak(t); } talking = null; })();
}
async function watch() {
  if (watching) return; watching = true;
  let since = 0, seen = '', misses = 0;
  const t0 = performance.now(); let base = 0, clock = 0;
  const paint = () => { const s = Math.floor(base + (performance.now() - clock) / 1000); $('#drive-time').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
  const timer = setInterval(paint, 500); clock = t0;
  $('#drive-log').replaceChildren(); $('#drive').hidden = false;
  try {
    for (;;) {
      const s = await get(`/hands/state?since=${since}&seen=${seen}`);
      if (!s) { if (++misses < 8) { await new Promise(r => setTimeout(r, 1000)); continue; } next = null; return tell('I have lost touch with my hands, sir.'); }
      misses = 0;
      if (s.status === 'idle') return;
      seen = s.status; since += s.log.length; base = s.secs; clock = performance.now(); paint();
      $('#drive-model').textContent = s.model; chip(s.model);
      for (const l of s.log) {
        const li = document.createElement('li'); li.className = l.kind; li.textContent = l.text; $('#drive-log').append(li);
        if (l.kind === 'say') narrate(l.text);
      }
      while ($('#drive-log').childElementCount > 200) $('#drive-log').firstChild.remove();
      $('#drive-log').scrollTop = 1e9;
      if (s.status !== 'running') {
        if (s.status === 'stopped') { next = null; cut(); }
        await talking;                                             // the closing line waits for the narration
        return tell(s.say);
      }
    }
  } finally { clearInterval(timer); watching = false; setTimeout(() => { if (!watching) $('#drive').hidden = true; }, 6000); }
}
async function begin(url, body) {
  waiting = false;
  const r = await post(url, body);
  const said = tell(r.say);
  if (r.ok) { talking = said.then(() => { talking = null; if (next !== null) { const t = next; next = null; narrate(t); } }); watch(); }
}
const P = '^\\W*(?:(?:ok|okay|now|please|jarvis)[\\s,]+)*';
const ask = async (task, where) => { const r = await post('/hands/ask', {task, where}); waiting = !!r.ok; await tell(r.say); }, task = m => ask(m[1].trim());
route('take over', new RegExp(P + 'take over(?:\\s+and|\\s*,|\\s*:)?\\s+(.+)$', 'is'), task);
route('do this for me', new RegExp(P + 'do this for me(?:\\s*[,:.]|\\s+and)?\\s+(.+)$', 'is'), task);
route('go ahead', /^\W*(?:(?:yes|ok|okay|right|jarvis|please)[\s,]+)*go ahead(?:[\s,]+(?:please|jarvis|now|then))*\W*$/i, () => waiting ? begin('/hands/go', {}) : false);
route('never mind', /^\W*(?:never ?mind|forget it|don'?t|no(?: thanks?| thank you)?|cancel(?: (?:it|that))?)\W*$/i, async () => { if (!waiting) return false; waiting = false; await post('/hands/drop'); await tell('Very good, sir. I shall leave it alone.'); });

const N = {twelve: 12, 'twenty-four': 24, 'twenty four': 24, 'forty-eight': 48, 'forty eight': 48};
const pieces = t => { const m = /\b(\d{1,3})\b|\b(twelve|twenty[- ]four|forty[- ]eight)\b/i.exec(t); return m ? (m[1] ? +m[1] : N[m[2].toLowerCase()]) : 24; };
route('solve puzzle', new RegExp(P + '(?:solve|finish|do|complete)\\b[^.]{0,40}\\b(?:puzzle|jigsaw)\\b', 'i'), (m, text) => begin('/hands/solve', {n: pieces(text)}));
route('open puzzle', new RegExp(P + '(?:open|give me|show me|start|bring up|get me|i want)\\b[^.]{0,40}\\b(?:puzzle|jigsaw)\\b', 'i'), async (m, text) => tell((await post('/hands/puzzle', {n: pieces(text)})).say));

const stop = () => { if (watching) post('/hands/stop'); if (waiting) { waiting = false; post('/hands/drop'); } };
STOPPERS.push(stop); $('#drive-stop').onclick = stop;
get('/hands/state?since=0').then(s => { if (s?.status === 'running') watch(); });   // a reloaded page picks the drive up again
window.Takeover = {watch, ask, narrate, pieces, get waiting() { return waiting; }, get watching() { return watching; }};
})();
