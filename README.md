# Jarvis 1.1

You can talk to him without the internet: he hears you, thinks and answers on this PC.

Gentle mode is on by itself: he goes easy on the graphics card, and waits with films, songs and sound effects while the computer is busy or its NVIDIA card is hot, and stops them safely if the card grows too hot or the memory runs out. His colours tell you what he is doing: blue while he thinks, green while he speaks, flashing red while the computer is too busy. "Gentle mode off", or Settings, Graphics, brings the finest hologram back.

New in 1.1: eight new interfaces, eight new holograms, and typing by voice: ask for any page of the menu, then just speak, and he writes it there. "Done" when you are finished. Lists open and are chosen from by voice, and a missing part shows a button to the page it comes from. Films are made on your NVIDIA or AMD Radeon card, never on Intel graphics.

Since 1.0: a menu you can hide, eight holograms to choose from, a calm British voice made on your own PC; lists and a calendar that stay open until you choose.

A local butler for Windows: a morning briefing, reminders, notes, news, phone calls, texts, files and apps, children's stories, music, sound effects and narration, a screen and voice recorder, streaming and music services, YouTube numbers, films, simulations and 3D objects. He floats on the desktop with no background; his page is http://127.0.0.1:4700.

## Found an error?

You don't need an AI for the first steps: close Jarvis, open him again, and say or type "Check everything". He tests himself and explains what is wrong. If a part is missing, run Jarvis Setup again and tick it.

Still stuck? Ask your own AI assistant to help you fix it, then run Jarvis again. The code is open. Once he is installed, you can improve him your own way, or wait for the next version. A new version replaces his program files, so keep a copy of your own changes.

## STOP: check your computer first

> [!WARNING]
> **DO NOT INSTALL JARVIS 1.1 ON A COMPUTER WITH LOW VIDEO MEMORY (VRAM).**
> With less than 8 GB of VRAM, or without an NVIDIA card, he can be very slow, freeze the screen or crash the computer. He has not been tested on such computers.

| | Minimum | For films, music and sound effects |
|---|---|---|
| Windows | Windows 11, 64-bit, or an up-to-date Windows 10 | the same |
| Memory (RAM) | 16 GB | 32 GB is better |
| Graphics card | NVIDIA with 8 GB of VRAM | NVIDIA with 12 GB of VRAM or more |
| Free space | about 18 GB | up to about 132 GB for everything |

Tested only on one PC: NVIDIA RTX 5080 (16 GB of VRAM), 31 GB of usable memory. Meeting the minimum is no promise that he runs well on yours.

**How to check your VRAM:** press Ctrl+Shift+Esc, choose Performance, then GPU, and read "Dedicated GPU memory". Your RAM is under Memory.

**Know what you are doing.** This is a free hobby project from GitHub, not a shop product, and nobody can promise support. This page holds the program code, for people who can work with Python and Git; everyone else should use the [setup program](https://github.com/AiNubi/jarvis-1.1-setup). Back up your files first. If you are not sure, do not install it, or ask someone who knows computers. **By downloading or installing Jarvis you accept that you do so at your own risk**, as written in the [disclaimer](DISCLAIMER.md).

## Credit

I did not create this Jarvis from scratch. I started by following the channel **Zubair Trabzada | AI Workshop**. I do not take credit for his work. I follow him and learn from him.

## How to use him

- Start: `python start_jarvis.pyw` (or the desktop icon). It needs Python 3.12, Chrome and Ollama.
- Every feature, with what to say: the table at the top of `SETUP_PROMPT.md`.
- A new PC: paste the second half of `SETUP_PROMPT.md` into any AI agent that can run commands there, and it does the rest with you.
- By hand: copy `config.example.json` to `config.json`, set your folders and keys, and make a `notes` folder with one folder of `.md` files per subject.
- Upgrade: Menu, Settings, "Check for upgrades".
- Test: `python preflight.py`
- His hearing (English): `python -m pip install faster-whisper==1.2.1`, then `python -c "from huggingface_hub import snapshot_download as get; get('Systran/faster-whisper-small.en', local_dir='ears')"` (0.5 GB, once). Without it he uses Chrome's hearing, over the internet. `config.json`, "hearing", "engine": "chrome" asks for that on purpose.
- Films: `python setup_ltx.py` says what is missing. Sounds: `python setup_sound.py` does the same, and `--yes` fetches it.

`config.json`, `settings.json`, `contacts.json`, `reminders.json`, `trip.json`, `notes/`, `forgotten/` and the model files are never uploaded.

## Tools and platforms

| What | Used for |
|---|---|
| VideoExpress, Artistly and CloneVoice, by Paul Ponna | Videos, pictures and voices. Jarvis opens them in his Web studio. **Optional. Each needs its own paid subscription or licence to work with Jarvis.** |
| SimpliGen | A video studio on the PC. Jarvis opens it, and can use its MiniMax H3 and Wan 2.2 model files. **Optional. It needs its own paid subscription or licence to work with Jarvis.** |
| LTX 2.5 | Jarvis's own films, free, on this PC |
| MiniMax H3 | Films, on this PC or online (online is paid, with your own key) |
| Wan 2.2 | Silent films, on this PC |
| Higgsfield | Films online (paid, with your own key) |
| ComfyUI | Runs the film and music models |
| Gemma 4 in Ollama | Jarvis's brain, on this PC |
| Whisper small.en, by OpenAI, run by faster-whisper | Jarvis's hearing, on this PC |
| three.js and 3d-force-graph (MIT licence) | His holograms and stars; copies are in `viewer/lib` |
| Claude | Wrote the code with me; can also be his brain, with your own key |
| Kokoro, ACE-Step 1.5 and MOSS-SoundEffect 2.0 | Jarvis's own voice, narration, music and sound effects |
| Wondershare Filmora | Video editing; Jarvis opens it |

These names belong to their owners.

## Licence

Jarvis's own code has the [MIT licence](LICENSE): you may use, change and share it, also in your own work, as long as you keep the copyright and licence text with it. What you do with it is your own responsibility. The licence covers only what is the author's to give. It does not cover other makers' programs, AI models, names or lessons; those keep their own terms.

## Disclaimer

Jarvis is provided "as is", without warranty of any kind. You install and use it at your own risk. To the extent the law allows, the author is not responsible for anything that happens to your computer, files, accounts or data, or for any other loss that comes from installing or using it. Back up important files first.

Version 1.1 was tested on the author's own Windows 11 PC and passed all of its automatic checks there. Other computers differ, so problems are still possible. The AI models, programs and websites Jarvis works with belong to their own makers and have their own terms.

AI makes mistakes: check what matters, and never use Jarvis for emergencies or in place of professional advice. You are responsible for what you make, record and publish with him, and for the costs and terms of other makers' services. Adult mode is optional and only for people of 18 or older. This is an independent hobby project, not connected with Marvel, Disney or any other company named here.

**The full text is in [DISCLAIMER.md](DISCLAIMER.md). By installing or using Jarvis you accept it.**

**Use Jarvis for Love and Peace.**
