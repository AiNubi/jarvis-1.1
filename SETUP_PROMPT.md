# Set up Jarvis 1.1 on a new PC

## What Jarvis can do

Jarvis is a personal assistant that floats on the Windows desktop as a moving hologram. You talk or type to him, and he answers aloud. His brain, films, music and voices run on your own PC, free and without paid keys.

| Feature | What it does | Say, for example |
| --- | --- | --- |
| Talking | Answers questions, by voice or typing. Hands-free listening is optional. | "What is a black hole?" |
| Morning briefing | Weather, calendar and news in one go. | "Good morning" |
| Reminders and timers | Speaks and pops up when it is time. | "Remind me in 20 minutes to check the oven" |
| News | Headlines by subject. | "Show me the news" |
| Phone calls and texts | Prepares calls and texts through Windows Phone Link. You press Call or Send. | "Call Ana" |
| Files and apps | Finds files by name and opens programs. | "Find my latest thumbnail" |
| Story studio | Writes children's stories in scenes, films them and joins the scenes. | "Write a story about a shy dragon" |
| Holograms | Eight to choose from, each with a live sample: Voice core, Reactor, Mind, World, Hypercube, Black hole, DNA and Eye. | "Show me the holograms", "next hologram", "switch to the black hole" |
| Hide the menu | The menu, or every button, can be hidden and brought back. F2 and Shift+F2 do the same. | "Hide the menu", "hide everything", "show everything" |
| Sound studio | Music, songs, sound effects and narration in eight voices. | "Make music for a bedtime story" |
| Typing for you | On every page with a box to type in: ask for the page ("open the story studio"), then just speak, and he writes your words there. Or press the small microphone in the box. | "Type a shy dragon", "type Ana in the name box", "new line", "delete that", "send it", "done" |
| Lists by voice | On an open page: open a pull-down list and choose from it. What is missing gets a button to the page it comes from. | "Open the list", "choose sound effect", "pick 12 scenes" |
| Changing what he typed | Erases, replaces, adds, undoes and rewrites the words in the box when you ask. | "Delete the last word", "change dragon to whale", "add blue after shy", "undo", "fix the spelling", "make it shorter" |
| Recorder | Records the screen, your voice, or both. | "Record my voice" |
| Make a film | Short films from a description, or in the style of a video link you paste. | "Make a cinematic film of a lighthouse in a storm" |
| YouTube | Views of your channels, and ideas for new videos. | "Give me video ideas" |
| Web studio | Opens CloneVoice, Artistly and VideoExpress inside Jarvis, and works in them with you. | "In Artistly, make a poster of a red kite" |
| Entertainment | ESPN, Netflix, YouTube, Spotify, Tubi, Pluto TV and other services inside Jarvis. | "Play jazz on Spotify" |
| Simulations | Builds moving models you can play with. | "Simulate the solar system" |
| 3D objects | Designs objects and saves them for 3D printing. | "Make me a 3D model of a box with a lid" |
| Notes and memory | Keeps what you tell him, in files on your PC. | "What do you remember about me?" |
| My trip | Keeps your flights and hotel at hand. | "My trip" |
| Take over | Uses the mouse and keyboard for a task, after you press Go ahead. | "Take over and open the calculator" |
| Adult mode | An uncensored chat brain for adults. Off, and not installed, unless you ask. | Menu, Adult mode, and press the button. "Adult mode off" |
| Health check | Tests every part, repairs what is safe to repair and explains the rest. | "Check everything" |

**The window.** Full screen or small, without background or outlines. **Night** puts black behind him. **PC screen** hides him behind a round J button.

**What stays with you.** Jarvis never types passwords or card numbers. Paying, publishing, deleting and accepting terms on websites are yours to press. In Entertainment he only places the window and cannot see or press anything in it.

**What uses the internet.** News, weather, your calendar, YouTube numbers, websites and upgrades. Talking to Jarvis does not, once his hearing is installed; without it Chrome turns your speech into text through Google. Claude, MiniMax online and Higgsfield are paid extras that stay off until you add a key.

## Disclaimer

Jarvis is provided "as is", without warranty of any kind. You install and use it at your own risk. To the extent the law allows, the author is not responsible for anything that happens to your computer, files, accounts or data, or for any other loss that comes from installing or using it. Back up important files first.

Version 1.1 was tested on the author's own Windows 11 PC and passed all of its automatic checks there. Other computers differ, so problems are still possible. The AI models, programs and websites Jarvis works with belong to their own makers and have their own terms.

## How to use this document

Open an AI agent that can run commands on the new Windows PC (Claude Code, Codex, Gemini CLI, Cursor or any other), paste everything below the line, and answer its questions. The repository is private, so you must sign in to GitHub yourself when Git asks.

---

You are setting up Jarvis, a local assistant for Windows, on this computer. Work through the steps in order. Use PowerShell. After each step, check that it worked before you go on, and tell me in one plain sentence what you did.

## Rules

1. Before you install or download anything, list it with its size and wait for my yes. One yes may cover the whole list.
2. Never ask me to paste a password, key or token into this chat, and never print one. I sign in to websites and type keys into files myself.
3. I accept licences myself. Show me the name and the link. Before step 1, show me this and wait until I accept it: "Jarvis is provided as is, without warranty. You install and use it at your own risk, and to the extent the law allows, its author is not responsible for anything that happens to your computer, files, accounts or data. The full text is in DISCLAIMER.md."
4. Never overwrite an existing `config.json`, `contacts.json`, `settings.json`, `reminders.json`, `trip.json` or `notes` folder. Never upload them.
5. Do not change program code to get past an error. Show me the error and suggest a fix.
6. Do not delete anything or stop programs that you did not start.

## Step 1: look at the computer

Report the Windows version, graphics card and its memory, main memory, and free disk space. Say which of these are present: Python 3.12, Git, Google Chrome, Ollama.

- Jarvis was built and tested on Windows 11 with an NVIDIA RTX 5080 (16 GB). Films and music need an NVIDIA card.
- With less than 12 GB of graphics memory, tell me that the brain in step 4 will be slow, and offer a smaller Ollama model that supports tools. If I choose one, put its name in `config.json` under `ollama`, `model`.

Then ask me which parts I want:

| Part | Download | Needs |
| --- | --- | --- |
| Jarvis with his brain | about 8 GB, plus missing programs | always |
| Narration | about 0.4 GB | nothing more |
| Local film engine (ComfyUI) | about 2 GB | NVIDIA card |
| Films (LTX 2.5) | about 32 GB | the film engine |
| Music and songs | about 10 GB | the film engine |
| Sound effects | about 17 GB | NVIDIA card |
| 3D objects (Sculta) | small | nothing more |

## Step 2: programs

Install only what is missing, after my yes:

```powershell
winget install --id Python.Python.3.12 -e
winget install --id Git.Git -e
winget install --id Google.Chrome -e
winget install --id Ollama.Ollama -e
```

Open a new PowerShell afterwards so that the new programs are found. `py -3.12 --version` must print 3.12. Use `py -3.12` wherever this guide says `python`, unless `python --version` also prints 3.12.

## Step 3: Jarvis himself

```powershell
cd "$HOME\Downloads"
git clone https://github.com/AiNubi/jarvis-1.1.git my-jarvis
cd my-jarvis
python -m pip install pillow
if (-not (Test-Path config.json)) { Copy-Item config.example.json config.json }
New-Item -ItemType Directory -Force notes\Welcome
```

If Git opens a sign-in window, wait while I sign in. If `my-jarvis` already exists, stop and ask me.

If `notes` holds no `.md` file yet, write `notes\Welcome\Hello.md` with one friendly sentence. Then run `python build.py`.

In `config.json`:

- Leave every `PUT-YOUR-KEY-HERE` as it is. Jarvis works without paid keys. If I want Claude, MiniMax or Higgsfield, I type the key into the file myself.
- Set `adult_model` to `""`. It names an uncensored brain for adults only (about 23 GB). Leave it off unless I ask for it.

## Step 4: his hearing and his brain

```powershell
python -m pip install faster-whisper==1.2.1
python -c "from huggingface_hub import snapshot_download as get; get('Systran/faster-whisper-small.en', local_dir='ears')"
```

This is about 0.6 GB, once. After that he understands English speech without the internet.

```powershell
ollama pull gemma4:12b
```

`ollama list` must show it.

## Step 5: only the parts I chose

**Film engine.** Download the ComfyUI portable package for NVIDIA from https://github.com/comfyanonymous/ComfyUI/releases (tested with version 0.50.0). Unpack it so that this file exists: `%USERPROFILE%\jarvis-ltx\ComfyUI_windows_portable\python_embeded\python.exe`. Then, inside `ComfyUI_windows_portable`:

```powershell
git clone https://github.com/city96/ComfyUI-GGUF ComfyUI\custom_nodes\ComfyUI-GGUF
.\python_embeded\python.exe -s -m pip install -r ComfyUI\custom_nodes\ComfyUI-GGUF\requirements.txt
```

You do not need to start ComfyUI. Jarvis starts and stops it.

**Films.** In the `my-jarvis` folder, `python setup_ltx.py` lists each missing file, where it comes from and which folder it belongs in. Show me the licence on each page, download the files after my yes, and run it again until it says the studio is complete.

**Narration, music and sound effects.** `python setup_sound.py` says what is missing. Add `--yes` and the parts I chose, and it downloads, checks and installs them:

```powershell
python setup_sound.py --yes voice music effect
```

With `voice` installed, Jarvis also speaks with it himself: British George, calm. Without it he uses the Windows voice. To change this, set `"speech"` in `config.json`: `"voice"` (`"windows"` for the Windows voice) and `"speed"`.

All three models use the Apache 2.0 licence: Kokoro (`voice`), ACE-Step 1.5 (`music`, needs the film engine) and MOSS-SoundEffect 2.0 (`effect`, gets a Python folder of its own).

**3D objects.** `git clone https://github.com/wrong-nebula/sculta "$HOME\jarvis-bench\sculta"` (GPL 3.0).

## Step 6: the desktop icon

Run this inside the `my-jarvis` folder:

```powershell
$here = (Get-Location).Path
$python = (py -3.12 -c "import sys, pathlib; print(pathlib.Path(sys.executable).with_name('pythonw.exe'))")
$link = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop') + '\Jarvis.lnk')
$link.TargetPath = $python
$link.Arguments = '"' + $here + '\start_jarvis.pyw"'
$link.WorkingDirectory = $here
$link.IconLocation = $here + '\jarvis.ico,0'
$link.Save()
```

## Step 7: prove it works

1. `python preflight.py --offline` runs the tests with pretend services. It costs nothing and does not touch the mouse. Checks for parts I did not choose may fail; name those, and look into any other failure.
2. Double-click the Jarvis icon, or run `python start_jarvis.pyw`. Jarvis should float on the desktop.
3. `Invoke-RestMethod http://127.0.0.1:4700/update/state` must show a version that starts with 1.1.
4. Ask me to say or type "check everything" to him. Go through whatever he reports.

## Step 8: tell me what is left for me

- Jarvis allows the microphone for his own page by himself. If Chrome still asks, I click Allow.
- Phone calls and texts: I pair my phone in Windows Phone Link.
- Morning briefing: I enter my city and calendar address on its menu page.
- SimpliGen, VideoExpress, CloneVoice and Artistly are optional and not part of Jarvis. Each needs its own paid subscription or licence before it works with him; everything else works without them.
- Web studio: I sign in to CloneVoice, Artistly and VideoExpress myself.
- Later upgrades: Menu, Settings, "Check for upgrades".

Finish with a short list: what works, what failed, and what I still have to do.
