"""Prompts 05 to 08 offline: the sealed window, the builder, the conversation and the shelf."""
import io
import re

from bench_kit import *
from cdp import Chrome
import simlab

FIXTURE = (HERE / "fixture_particles.js").read_text(encoding="utf-8")
PROBE = """
const seen = {fetch: 'waiting', parent: 'waiting', image: 'waiting', storage: 'waiting'};
fetch('%s/graph-data.js').then(() => seen.fetch = 'OPEN', () => seen.fetch = 'refused');
try { parent.document.title; seen.parent = 'OPEN'; } catch { seen.parent = 'refused'; }
const i = new Image(); i.onload = () => seen.image = 'OPEN'; i.onerror = () => seen.image = 'refused'; i.src = '%s/sim/pic?id=x';
try { localStorage.x = 1; seen.storage = 'OPEN'; } catch { seen.storage = 'refused'; }
for (const k in seen) SIM.readout(k, () => seen[k]);
const c = document.createElement('canvas'); document.body.append(c); c.getContext('2d'); requestAnimationFrame(() => SIM.ready());
"""
BROKEN = "//## One\nconst mass = SIM.slider('mass', {label: 'Mass', min: 0, max: 10, value: 5, step: 1, unit: 'suns'});\nboom();\nconst c = document.createElement('canvas'); document.body.append(c); c.getContext('2d');\nrequestAnimationFrame(() => SIM.ready());"
SHADER = """import * as THREE from 'three'; const r = new THREE.WebGLRenderer(); document.body.append(r.domElement);
const m = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({fragmentShader: 'void main(){ gl_FragColor = nonsense; }'}));
const s = new THREE.Scene(); s.add(m); r.render(s, new THREE.PerspectiveCamera(50, innerWidth / innerHeight, .1, 10)); SIM.ready();"""


def reply(title, code, say="Behold, sir."):
    return f"TITLE: {title}\nSAY: {say}\nTRY: Faster | Slower | Hide the trails | Start again\nSTEPS: Scene | Controls | Particles | Motion\n<<<CODE\n{code}\nCODE>>>"


talk = {"next": []}
builds = []


def brain(body):
    names, q = tool_names(body), user_text(body)
    if body.get("stream"):
        builds.append((body["model"], q))
        if "email" in q:
            return "PASS"
        if "tornado" in q:
            return {"content": [{"type": "text", "text": reply("Tornado Forming", FIXTURE)}], "slow": 1.2}
        if "cut short" in q and body["model"].endswith("5-6"):
            return {"content": [{"type": "text", "text": reply("Half", FIXTURE)[:900]}], "stop_reason": "max_tokens"}
        return reply("Particle Orbits", FIXTURE)
    if "on_the_shelf" in names:
        m = re.search(r"([0-9a-f]{12}) \| Particle Orbits", q)
        return ("on_the_shelf", {"id": m.group(1)}) if "circling" in q and m else ("not_on_the_shelf", {})
    if names == {"change"}:
        return ("change", {"edits": [{"find": "boom();", "replace": ""}], "say": ""})
    if names:
        return talk["next"].pop(0) if talk["next"] else ("not_for_the_lab", {})
    return "NOTES: none\nThe main brain speaks."


w = World(brain)
lab = w.lab


def parser():
    full = reply("Black Hole", "//## Scene\nlet a = 1;\n//## Particles\nlet b = 2;")
    for cut in range(0, len(full), 7):
        p = simlab.parse(full[:cut])
        assert not p["complete"] and p["title"] in ("", "Black Hole"), (cut, p)      # never half a line
    p = simlab.parse(full, finished=True)
    eq((p["title"], p["complete"], p["steps"][2], p["step"], p["tries"][1]), ("Black Hole", True, "Particles", 2, "Slower"))
    eq(p["code"], "//## Scene\nlet a = 1;\n//## Particles\nlet b = 2;")
    assert simlab.parse("PASS", finished=True)["passed"] and not simlab.parse("PASS")["passed"]


def edits():
    code = "let a = 1;\nlet b = 1;\n"
    new, why = simlab.apply_edits(code, [{"find": "let a = 1;", "replace": "let a = 2;"}, {"find": " = 1", "replace": " = 3"}])
    eq((new, why), ("let a = 2;\nlet b = 3;\n", None))
    for bad in ([{"find": "= 1", "replace": "= 9"}], [{"find": "let a = 1;", "replace": "x"}, {"find": "gone", "replace": ""}], [], [{"find": ""}], None):
        new, why = simlab.apply_edits(code, bad)
        assert new is None and why, bad


def twice_missed():
    rec = lab.add("Edits", "let a = 1;\nlet b = 1;\n", "", [], "edits test", "m")
    n = len(w.claude.seen)
    talk["next"] = [("change", {"edits": [{"find": "= 1", "replace": "= 9"}], "say": "Done."})] * 2
    r = w.post("/sim/ask", {"q": "change it", "id": rec["id"], "controls": []})
    eq((r["kind"], rec["code"], rec["v"], len(w.claude.seen) - n), ("answer", "let a = 1;\nlet b = 1;\n", 1, 2))
    back = w.claude.seen[-1]["messages"][-1]["content"][0]
    assert back["is_error"] and "occurs 2 times" in back["content"], back
    assert "exactly as it was" in r["say"]
    b = w.claude.seen[-1]
    assert "cache_control" in b["system"][1] and rec["code"] in b["system"][1]["text"] and b["system"][2]["text"] == "Call exactly one tool." and "tool_choice" not in b
    eq(len(b["tools"]), 10)
    (lab.dir() / f"sim_{rec['id']}.json").unlink(), lab.sims.pop(rec["id"])


def page_head():
    rec = lab.add("Tag", "const s = '</script><script>alert(1)</script>';", "", [], "tag", "m")
    status, head, data = w.raw(f"/sim/w/{rec['id']}?v=1")
    eq(head["Content-Security-Policy"], simlab.CSP)
    for part in ("default-src 'none'", "connect-src 'none'", "sandbox allow-scripts allow-pointer-lock", "frame-ancestors 'self'", "form-action 'none'"):
        assert part in head["Content-Security-Policy"], part
    assert b"</script><script>alert" not in data and data.count(b"</script>") == 4 and b"three@0.188.0/" in data, data.count(b"</script>")
    (lab.dir() / f"sim_{rec['id']}.json").unlink(), lab.sims.pop(rec["id"])


check("P06 the parser reads only finished lines, and PASS", parser)
check("P07 an edit whose find occurs twice changes nothing", edits)
check("P07 a missed edit is told to the model once, then left alone; code is cached", twice_missed)
check("P05 the window's security header is exact and a closing script tag cannot escape", page_head)


def adopt_file(title, code, q):
    return simlab.Lab.public(lab.add(title, code, "", [], q, "claude-test"))


def centre(page):
    """Where the sun in the middle of the fixture sits on screen (needs Pillow)."""
    from PIL import Image
    im = Image.open(io.BytesIO(page.shot(quality=95))).convert("RGB").crop((300, 0, 1000, 640))
    hits = [(i % im.width, i // im.width) for i, (r, g, b) in enumerate(zip(*[iter(im.tobytes())] * 3)) if r > 246 and 216 < g < 236 and 156 < b < 180]
    assert len(hits) > 200, f"the sun is not on screen ({len(hits)})"
    xs, ys = sorted(x for x, _ in hits), sorted(y for _, y in hits)
    return xs[len(xs) // 2] + 300, ys[len(ys) // 2]


with Chrome() as chrome, Chrome(800, 600) as other:             # a tab in the background draws nothing, so each has its own
    p = chrome.page(w.url + "/?mute=1")
    slow = other.page(w.url + "/?mute=1")
    for x in (p, slow):
        x.until("!!(window.Lab && window.Galaxy && window.Bench)", 40, "the page")
    never = adopt_file("Never Ready", "document.body.append(document.createElement('canvas'));", "never ready")
    slow.js(f"openLab({json.dumps(never)}); window.__fix = []; const _p = post; post = async (u, b) => u === '/sim/fix' ? (__fix.push(b.error), {{ok: false, say: 'no'}}) : _p(u, b); window.__t0 = performance.now(); 0")

    def gate():
        yes = ["Show me how a black hole bends light", "teach me why the sky is blue", "show me what happens when two galaxies collide", "simulate a tornado",
               "Can you show me how our solar system moves", "run a simulation of the tides", "show me how our galaxy spins", "show me how my heart pumps blood"]
        no = ["show me how to write a cold email", "show me how many clients we have", "show me how much rent we pay", "show me how my business is doing",
              "show me how our sales grew", "simulate my calendar", "what is on my calendar?", "show me the rent review", "why is the rent rising", "show me how my inbox works"]
        eq(p.js(f"{json.dumps(yes + no)}.filter(t => Lab.gate(t))"), yes)
        films = p.js("""['show me a cinematic black hole','make a cinematic website','a cinematic intro for my channel','give me a vertical cinematic shot of a nebula','make it cinematic'].map(t => { const f = Lab.filmGate(t); return f && [f.subject, f.vertical]; })""")
        eq(films, [["black hole", False], None, None, ["nebula", True], ["", False]])

    def names():
        shelf = [{"id": "1", "title": "Solar System", "q": "show me how our solar system moves"}, {"id": "2", "title": "Tornado Forming", "q": "show me how a tornado forms"}, {"id": "3", "title": "Northern Lights", "q": "teach me why the northern lights glow"}]
        said = ["pull up the solar system", "open the tornado one", "show me the northern lights again", "open my email", "pull up my calendar", "open the window", "what is the system for returns", "show me the lights in the shop window display"]
        eq(p.js(f"{json.dumps(said)}.map(t => Lab.named(t, {json.dumps(shelf)})?.sim.id ?? null)"), ["1", "2", "3", None, None, None, None, None])

    def stage():
        s = adopt_file("Particle Swarm", FIXTURE, "swarm fixture")
        p.js(f"openLab({json.dumps(s)}); 0")
        p.until("Lab.state.ready && Lab.state.controls.length === 3 && !!document.querySelector('.reads b')", 25, "the fixture")
        assert p.js("Galaxy.asleep"), "the galaxy still animates"
        eq(p.js("document.querySelector('#lab iframe').getAttribute('sandbox')"), "allow-scripts allow-pointer-lock")
        eq(p.js("document.querySelector('#lab h1').textContent + '|' + document.querySelector('#lab .chip').textContent"), "Particle Swarm|claude-test")
        slow_t = p.js("document.querySelector('.reads b').textContent")
        p.js("const i = document.querySelector('#lab input[type=range]'); i.value = 3; i.dispatchEvent(new Event('input')); 0")
        p.until(f"document.querySelector('.reads b').textContent !== {json.dumps(slow_t)}")
        eq(p.js("document.querySelector('.reads b').textContent"), "2.8 s")          # computed inside the window from my slider
        p.js("Lab.cmd({cmd: 'set', values: {speed: 99, nonsense: 4, trails: 'maybe'}}); 0")
        p.until("Lab.state.values.speed === 4")
        eq(p.js("Lab.state.values"), {"speed": 4, "trails": True})
        p.shot(str(w.tmp / "stage.jpg"))

    def slide():
        x0, y0 = centre(p)
        p.drag(640, 330, 840, 260, "right")
        p.until("Lab.state.view && Math.abs(Lab.state.view.x - 400 / innerWidth) < .02")
        time.sleep(1.2)
        x1, y1 = centre(p)
        assert abs(x1 - x0 - 200) < 25 and abs(y1 - y0 + 70) < 25, (x0, y0, x1, y1)
        p.double(640, 330, "right")
        p.until("Lab.state.view.x === 0 && Lab.state.view.y === 0")
        time.sleep(1.2)
        x2, _ = centre(p)
        assert abs(x2 - x0) < 25, (x0, x2)

    def sealed():
        s = adopt_file("Probe", PROBE % (w.url, w.url), "probe fixture")
        p.js(f"openLab({json.dumps(s)}); 0")
        p.until("document.querySelectorAll('.reads b').length === 4 && !document.querySelector('.reads').textContent.includes('waiting')", 15)
        eq(p.js("[...document.querySelectorAll('.reads b')].map(b => b.textContent)"), ["refused"] * 4)
        # words from a simulation are text, never HTML
        s = adopt_file("<img src=x onerror=window.__pwned=1>", "SIM.caption('<img src=x onerror=window.__pwned=1>'); SIM.slider('<b>', {label: '<img src=x onerror=window.__pwned=1>', min: 0, max: 1, value: 0}); SIM.ready();", "html fixture")
        p.js(f"openLab({json.dumps(s)}); 0")
        p.until("Lab.state.ready && Lab.state.controls.length")
        time.sleep(.3)
        eq(p.js("[window.__pwned ?? null, document.querySelectorAll('#lab img').length]"), [None, 0])

    def repairs():
        s = adopt_file("Broken", BROKEN, "broken fixture")
        n = len(w.claude.seen)
        p.js(f"openLab({json.dumps(s)}); 0")
        p.until("Lab.state.ready && Lab.state.sim.v === 2", 15)
        asked = user_text(w.claude.seen[n])
        assert "THE ERROR (line 3)" in asked and "boom is not defined" in asked, asked[-500:]
        s = adopt_file("Bad Shader", SHADER, "shader fixture")
        p.js(f"window.__e = null; const _q = post; window.__fixes = []; post = async (u, b) => u === '/sim/fix' ? (__fixes.push(b.error), {{ok: false, say: 'I cannot.'}}) : _q(u, b); openLab({json.dumps(s)}); 0")
        p.until("__fixes.length", 20)
        assert "nonsense" in p.js("__fixes[0]"), p.js("__fixes")
        p.js("post = _q; Lab.close(); 0")
        eq(p.js("Galaxy.asleep"), False)

    def build():
        del builds[:]
        p.js("ask('Show me how particles orbit a star'); 0")
        p.until("Lab.state.ready && Lab.state.sim?.title === 'Particle Orbits'", 25)
        eq(builds, [("claude-opus-5-6", "Show me how particles orbit a star")])
        eq(p.js("[...document.querySelectorAll('.tries button')].map(b => b.textContent)"), ["Faster", "Slower", "Hide the trails", "Start again"])
        eq(p.js("document.querySelector('#chip').textContent"), "claude-opus-5-6")
        p.until("document.querySelector('#answer').textContent === 'Behold, sir.'")
        b = next(x for x in w.claude.seen if x.get("stream"))
        eq((b["max_tokens"], b["output_config"]), (64000, {"effort": "low"}))

    def talking():
        talk["next"] = [("set", {"values": {"speed": 2}, "say": "Twice the pace, sir."})]
        p.js("ask('double the speed'); 0")
        p.until("Lab.state.values.speed === 2 && document.querySelector('#answer').textContent === 'Twice the pace, sir.'")
        seen = user_text(w.claude.seen[-1])
        assert '"name": "speed"' in seen and '"value": 1' in seen and "ON THE SHELF" in seen, seen[:600]
        n = len(w.claude.seen)
        p.js("ask('Pause it.'); 0")
        p.until("Lab.state.paused")
        p.js("ask('resume'); 0")
        p.until("!Lab.state.paused")
        eq(len(w.claude.seen), n)                                       # fast words cost nothing
        # a change is an edit, and what was dialled in survives the reload
        p.js("Lab.cmd({cmd: 'set', values: {speed: 3.5, trails: false}}); 0")
        p.until("Lab.state.values.speed === 3.5")
        talk["next"] = [("change", {"edits": [{"find": "Math.random() ** 1.5 * 5", "replace": "Math.random() ** 1.5 * 7"}], "try": ["Closer"], "say": "A wider disc, sir."})]
        p.js("ask('make the disc wider'); 0")
        p.until("Lab.state.sim.v === 2 && Lab.state.ready && Lab.state.values.speed === 3.5 && Lab.state.values.trails === false", 20)
        time.sleep(.5)
        eq(p.js("Lab.state.values"), {"speed": 3.5, "trails": False})
        eq(p.js("document.querySelector('.reads b').textContent"), "2.4 s")   # the new window really runs at 3.5
        eq(p.js("document.querySelector('.tries').textContent"), "Closer")
        p.js("ask('What is on my calendar?'); 0")
        p.until("document.querySelector('#answer').textContent === 'The main brain speaks.'")
        assert p.js("Lab.state.open")

    def stays_with_brain():
        p.js("ask('close the lab'); 0")
        p.until("!Lab.state.open")
        n = len(builds)
        p.js("document.querySelector('#answer').textContent = ''; ask('show me how to write a cold email'); 0")
        p.until("document.querySelector('#answer').textContent === 'The main brain speaks.'")
        eq(len(builds), n)
        p.js("document.querySelector('#answer').textContent = ''; ask('simulate an email, somehow'); 0")       # through the gate, and PASS hands it back
        p.until("document.querySelector('#answer').textContent === 'The main brain speaks.'")
        eq((len(builds), p.js("Lab.state.open")), (n + 1, False))

    def wait_shows_work():
        p.js("ask('simulate how a tornado forms'); 0")
        p.until("document.querySelector('.steps .now') && document.querySelector('.work pre').textContent.includes('=')", 10)
        assert re.match(r"\d+ lines · 0:0\d", p.js("document.querySelector('.work .meta').textContent"))
        p.shot(str(w.tmp / "wait.jpg"))
        p.until("Lab.state.ready && Lab.state.sim.title === 'Tornado Forming'", 20)

    def fallback():
        r = w.post("/sim/ask", {"q": "simulate something cut short"})
        for _ in range(100):
            j = w.get("/sim/job?id=" + r["job"])
            if j["status"] != "running":
                break
            time.sleep(.1)
        eq((j["status"], j["model"], j["sim"]["model"]), ("done", "claude-opus-5-5", "claude-opus-5-5"))
        for rec in list(lab.sims.values()):
            if rec["q"].endswith("cut short"):
                (lab.dir() / f"sim_{rec['id']}.json").unlink(), lab.sims.pop(rec["id"])

    def shelf():
        for rec in list(lab.sims.values()):
            if "fixture" in rec["q"] or rec["q"] == "never ready":
                (lab.dir() / f"sim_{rec['id']}.json").unlink(), lab.sims.pop(rec["id"])
        w.restart()                                                     # nothing left in memory
        n, L = len(builds), w.lab
        eq(sorted(r["title"] for r in L.sims.values()), ["Particle Orbits", "Tornado Forming"])
        p.js("Lab.close(); 0")
        p.js("Lab.refresh()")
        t = time.time()
        p.js("ask('Particle orbits'); 0")
        p.until("document.querySelector('#answer').textContent === 'Pulling it up now, sir.' && Lab.state.loading")
        p.until("Lab.state.ready && !Lab.state.loading && Lab.state.sim.title === 'Particle Orbits'", 15)
        assert time.time() - t >= 1.9, "it snapped in too soon"
        p.js("Lab.close(); ask('simulate the bright things circling round the middle'); 0")        # only the model can match this
        p.until("Lab.state.ready && !Lab.state.loading && Lab.state.sim?.title === 'Particle Orbits'", 15)
        p.js("ask('Go back to the previous one.'); 0")
        p.until("Lab.state.ready && !Lab.state.loading && Lab.state.sim?.title === 'Tornado Forming'", 15)
        p.js("ask('go back to the previous one'); 0")
        p.until("Lab.state.ready && !Lab.state.loading && Lab.state.sim?.title === 'Particle Orbits'", 15)
        w.restart()                                                     # with a simulation on the stage
        talk["next"] = [("answer", {"say": "Particles, sir."})]
        p.js("ask('what am I looking at'); 0")
        p.until("document.querySelector('#answer').textContent === 'Particles, sir.'")
        p.js("Lab.close(); ask('pull up the tornado forming'); 0")
        p.until("Lab.state.ready && !Lab.state.loading && Lab.state.sim?.title === 'Tornado Forming'", 15)
        eq(len(builds), n)
        p.js("ask('build a brand new one'); 0")
        p.until("Lab.state.building")
        p.until("Lab.state.ready && !Lab.state.building", 20)
        eq(len(builds), n + 1)
        assert "tornado" in builds[-1][1]

    def picture():
        p.until("Lab.state.ready")
        for _ in range(140):
            r = w.lab.get(p.js("Lab.state.sim.id"))
            if r.get("thumb"):
                break
            time.sleep(.1)
        s, h, data = w.raw("/sim/pic?id=" + r["id"])
        assert s == 200 and data[:2] == b"\xff\xd8" and len(data) > 3000, len(data)
        p.js("ask('open the simulation lab'); 0")
        p.until("document.querySelectorAll('.shelf button').length === 3 && !!document.querySelector('.shelf img')")
        p.shot(str(w.tmp / "shelf.jpg"))
        p.js("[...document.querySelectorAll('.shelf button')].at(-1).click(); 0")
        p.until("Lab.state.ready && !!Lab.state.sim")

    def stopping():
        p.js("Lab.close(); ask('simulate a tornado on the sea'); 0")
        p.until("Lab.state.building")
        n = len(w.lab.sims)
        p.js("ask('stop'); 0")
        p.until("!Lab.state.building && !Lab.state.open")
        time.sleep(1.6)
        eq(len(w.lab.sims), n)

    def never_ready():
        slow.until("__fix.length", 25)
        assert "SIM.ready" in slow.js("__fix[0]") and 14000 < slow.js("performance.now() - __t0"), slow.js("__fix")

    check("P06/09 the gate: nature goes to the lab, your own things and how-to do not", gate)
    check("P08 names on the shelf are recognised from anywhere; my email never is", names)
    check("P05 the stage: title, my controls, clamping, live readouts, sleeping galaxy", stage)
    check("P05 right-drag slides the picture, two right clicks put it back", slide)
    check("P05 the room is sealed: fetch, parent page, images and storage all refused; words stay text", sealed)
    check("P06 an error names its line and is mended; a broken shader is reported", repairs)
    check("P06 one sentence builds, opens and introduces a simulation", build)
    check("P07 set, pause, change by edit, settings survive the reload, the brain keeps its own", talking)
    check("P06 how-to stays with the main brain and PASS hands back", stays_with_brain)
    check("P06 the wait shows steps, code, lines and a timer", wait_shows_work)
    check("P06 an answer cut short is written by the fallback, which is named", fallback)
    check("P08 after a restart: title, loose words, previous, pull up, and only a brand new one builds", shelf)
    check("P08 the shelf takes a picture and shows cards", picture)
    check("P06 stop ends a build and keeps nothing", stopping)
    check("P06 no ready within 15 seconds asks for a repair", never_ready)
    if os.environ.get("JARVIS_KEEP_SHOTS"):
        print("shots in", w.tmp)
done()
