// ONE WAY IN. Typed and spoken sentences both enter here: routes first, then the stages and gates, then the brain.
let turn = 0;

route('remember', /^(?:please )?(?:remember that|note to self|don'?t let me forget(?: that)?|log this)[\s,:]+(.+)$/is, async m => {
  status('thinking', 'writing it down');
  const r = await post('/remember', {text: m[1]});
  if (r.ok) window.Galaxy?.addNote(r);
  await tell(r.say || 'I could not save that note, sir. It is not remembered.');
});

async function brain(text, mine) {
  const r = await post('/chat', {message: text, session: SESSION});
  if (mine !== turn) return;                                       // you have moved on; so has he
  chip(r.model);
  const used = (r.nodes || []).filter(i => window.Galaxy?.nodes[i]);
  const G = window.Galaxy;
  if (used.length >= 4 && !G.asleep) G.light(used);
  else if (used.length && !G.asleep) G.fly(used[0]);    // no sources: small talk, and the camera stays where it is
  await tell(r.answer);
}

async function ask(text) {
  text = String(text || '').trim();
  if (!text) return;
  const spoken = performance.now() - Ears.spoke < 1500;
  for (const r of ROUTES) {
    const m = r.pattern.exec(text);
    if (m && await r.handler(m, text) !== false) { if (spoken && window.Hud?.asked(text)) window.Typing?.follow(Hud.asked(text)); return idleIfQuiet(); }
  }
  const mine = ++turn;
  cut(); show(''); status('thinking', text);
  try {
    if (await window.Lab?.studyLink(text)) return;
    if (await window.Bench?.take(text, mine)) return;
    if (await window.Lab?.take(text, mine)) return;
    await brain(text, mine);
  } finally { if (mine === turn) idleIfQuiet(); }
}
function idleIfQuiet() { if (!Mouth.talking && !Ears.buffer) idle(); }
STOPPERS.push(() => { turn++; });

$('#bar').onsubmit = e => { e.preventDefault(); const t = $('#say').value; $('#say').value = ''; if (t.trim()) cut(); ask(t); };

// BOOT: one short line, held until your first click because browsers insist.
speak('Hello, sir.');
