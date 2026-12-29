"""Two more film studios for cinema.py. Both film straight from words, with sound.

ltx:     LTX-2.5 on this PC's own graphics card, through a private copy of ComfyUI. Free.
minimax: MiniMax H3 over the internet, on the user's MiniMax key. Paid by the second.
Higgsfield, the third, is in cinema.py itself. config.json, films.provider, says which one is used.
"""
import os
import atexit
import json
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import busy
import local
import model


class StudioError(Exception):
    """str(e) is one plain sentence to speak."""


USUAL = Path(os.environ.get("APPDATA") or "nowhere") / "simpligen/engine/models"       # where SimpliGen keeps its film models


class Cancelled(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _read(opener, req, timeout):
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


# =====================================================================================
#  LTX, on this PC
# =====================================================================================
class Ltx:
    NAME, NEEDS = "ltx", "python setup_ltx.py says what is missing"
    STEPS = ["Writing the shot", "Waking the local studio", "Rolling the camera"]
    FREE, EXT = True, "mp4"
    DEFAULTS = {"dir": "", "port": 8199, "size": "1280x704", "seconds": 5,
                "model": "ltx-2.5-22b-distilled-UD-Q4_K_XL.gguf",
                "text_encoder": "gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors",
                "video_vae": "ltx-2.5-video-vae-conv-bf16.safetensors", "audio_vae": "ltx-2.5-audio-vae-bf16.safetensors",
                "upscaler": "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"}
    FOLDERS = {"model": ("unet", "diffusion_models"), "text_encoder": ("text_encoders",), "video_vae": ("vae",), "audio_vae": ("vae",),
               "upscaler": ("latent_upscale_models",)}
    WAKE_LIMIT, POLL = 240, 2
    _opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    process = None                                                   # the ComfyUI Jarvis started, if he did

    def conf(self):
        home = {k: v for k, v in model.section("ltx").items() if k in ("dir", "port")}         # every local model shares the one ComfyUI
        return {**self.DEFAULTS, **{k: v for k, v in {**home, **model.section(self.NAME)}.items() if v not in (None, "")}}

    @staticmethod
    def more_models():
        """A second folder of models, SimpliGen's by default. Only ever read."""
        given = str(model.section("films").get("extra_models") or "")
        return Path(given).expanduser() if given else USUAL if USUAL.is_dir() else None

    def missing(self):
        """The files that are not there yet."""
        c = self.conf()
        base = Path(c["dir"] or "nowhere").expanduser()
        out = [f for f in ("python_embeded/python.exe", "ComfyUI/main.py", "ComfyUI/custom_nodes/ComfyUI-GGUF/nodes.py") if not (base / f).is_file()]
        for key, folders in self.FOLDERS.items():
            homes = [base / "ComfyUI" / "models"] + ([self.more_models()] if self.more_models() else [])
            if not any((home / f / c[key]).is_file() for home in homes for f in folders):
                out.append(c[key])
        return out

    def ready(self):
        if self.missing():
            raise StudioError("The local film studio is not installed completely, sir; " + self.NEEDS + ".")

    def ask(self, path, body=None, timeout=30):
        req = urllib.request.Request(f"http://127.0.0.1:{int(self.conf()['port'])}{path}", None if body is None else json.dumps(body).encode("utf-8"),
                                     {"Content-Type": "application/json"})
        with self._opener.open(req, timeout=timeout) as r:
            return r.read()

    def awake(self):
        try:
            return b"comfyui_version" in self.ask("/system_stats", timeout=3)
        except OSError:
            return False

    def offers(self):
        """Can the ComfyUI that is running see this model's files?"""
        try:
            seen = self.ask("/object_info/UNETLoader") + self.ask("/object_info/UnetLoaderGGUF")
        except OSError:
            return True
        c = self.conf()
        return all(json.dumps(c[k]).encode() in seen for k in ("model", "high", "low") if k in c)

    @staticmethod
    def strongest():
        """On a PC with several NVIDIA cards the film engine gets the one with the most memory, and sees no other."""
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            cards = [tuple(int(x) for x in line.split(",")) for line in out.splitlines() if line.strip()]
        except (OSError, ValueError, subprocess.SubprocessError):
            cards = []
        return {**os.environ, **({"CUDA_DEVICE_ORDER": "PCI_BUS_ID", "CUDA_VISIBLE_DEVICES": str(max(cards, key=lambda c: c[1])[0])} if cards else {})}

    def real_card(self):
        """Films are made on an NVIDIA or AMD Radeon card, never on Intel graphics or on the processor alone."""
        try:
            seen = json.loads(self.ask("/system_stats")).get("devices") or []
        except (OSError, ValueError, AttributeError):
            return
        if seen and not any(str(d.get("type", "")).lower() == "cuda" and "intel" not in str(d.get("name", "")).lower() for d in seen):      # AMD cards call themselves cuda here too
            self.sleep()
            raise StudioError("Films need an NVIDIA or AMD Radeon card, sir, and the film studio found none it can use. I do not make films on Intel graphics.")

    def leftover(self, base):
        """Stop a ComfyUI an earlier Jarvis left behind: only the one whose number he wrote down, and only if it still holds the port."""
        try:
            pid = int((base / "jarvis-comfyui.pid").read_text())
            table = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            if not re.search(rf"127\.0\.0\.1:{int(self.conf()['port'])}\s+\S+\s+LISTENING\s+{pid}\s", table):
                return
            os.kill(pid, 15)
            for _ in range(20):
                if not self.awake():
                    return
                time.sleep(.5)
        except (OSError, ValueError):
            pass

    def wake(self, job):
        c = self.conf()
        base = Path(c["dir"]).expanduser()
        if self.awake():
            if self.offers():
                self.real_card()
                return
            self.sleep() if Ltx.process else self.leftover(base)
            time.sleep(1)
            if self.awake():
                raise StudioError("An older film studio is still running and cannot see that model, sir. Restart the PC and ask me again.")
        extra, more = [], self.more_models()
        if more and more.is_dir():
            paths = base / "jarvis-extra-models.yaml"
            folders = {"diffusion_models": "diffusion_models", "unet_gguf": "diffusion_models", "text_encoders": "clip", "vae": "vae", "loras": "loras"}
            paths.write_text(f"more:\n  base_path: {json.dumps(more.as_posix())}\n" + "".join(f"  {k}: {v}\n" for k, v in folders.items()), encoding="utf-8")
            extra = ["--extra-model-paths-config", str(paths)]
        with open(base / "jarvis-comfyui.log", "wb") as log:
            Ltx.process = subprocess.Popen(
                [str(base / "python_embeded" / "python.exe"), "-s", str(base / "ComfyUI" / "main.py"), "--listen", "127.0.0.1", "--port", str(int(c["port"])),
                 "--disable-auto-launch", "--disable-api-nodes", "--reserve-vram", "1.5", "--cache-none", *extra],
                cwd=base, stdin=subprocess.DEVNULL, stdout=log, stderr=log, env=self.strongest(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | (busy.LOW if os.name == "nt" and busy.gentle.on() else 0))
        (base / "jarvis-comfyui.pid").write_text(str(Ltx.process.pid))
        atexit.register(self.sleep)
        until = time.time() + self.WAKE_LIMIT
        while not self.awake():
            if job["stop"]:
                raise Cancelled
            if Ltx.process.poll() is not None or time.time() > until:
                self.sleep()
                raise StudioError("The local film studio would not start, sir; the reason is in jarvis-comfyui.log.")
            time.sleep(1)
        self.real_card()

    @staticmethod
    def sleep():
        """Stops only the ComfyUI that Jarvis started himself."""
        p, Ltx.process = Ltx.process, None
        if p and p.poll() is None:
            p.terminate()

    def size(self, vertical, step):
        c = self.conf()
        m = re.fullmatch(r"(\d+)x(\d+)", str(c["size"]).lower().replace(" ", "")) or re.fullmatch(r"(\d+)x(\d+)", self.DEFAULTS["size"])
        w, h = (max(256, round(int(v) / step) * step) for v in m.groups())
        return (min(w, h), max(w, h)) if vertical else (w, h)

    def graph(self, prompt, vertical, fid):
        """The two-stage LTX-2.5 recipe of the official ComfyUI template: 8 steps at half size, upscale, 3 more."""
        c = self.conf()
        m = re.fullmatch(r"(\d+)x(\d+)", str(c["size"]).lower().replace(" ", ""))
        w, h = (int(m.group(1)), int(m.group(2))) if m else (1280, 704)
        if vertical:
            w, h = min(w, h), max(w, h)
        w, h = (max(256, round(v / 64) * 64) // 2 for v in (w, h))    # half size, and a multiple of 32
        frames = 24 * max(2, min(int(c["seconds"]), 20)) + 1
        seed = random.randrange(2 ** 48)

        def node(kind, **inputs):
            return {"class_type": kind, "inputs": inputs}
        return {
            "unet": node("UnetLoaderGGUF", unet_name=c["model"]) if str(c["model"]).endswith(".gguf") else node("UNETLoader", unet_name=c["model"], weight_dtype="default"),
            "clip": node("CLIPLoader", clip_name=c["text_encoder"], type="ltxv", device="default"),
            "vae": node("VAELoader", vae_name=c["video_vae"]), "avae": node("VAELoader", vae_name=c["audio_vae"]),
            "up": node("LatentUpscaleModelLoader", model_name=c["upscaler"]),
            "pos": node("CLIPTextEncode", text=prompt, clip=["clip", 0]),
            "neg": node("CLIPTextEncode", text="video game, cartoon, childish, ugly, text, watermark", clip=["clip", 0]),
            "cond": node("LTXVConditioning", frame_rate=24, positive=["pos", 0], negative=["neg", 0]),
            "video": node("EmptyLTXVLatentVideo", width=w, height=h, length=frames, batch_size=1),
            "audio": node("LTXVEmptyLatentAudio", frames_number=frames, frame_rate=24, batch_size=1, audio_vae=["avae", 0]),
            "av": node("LTXVConcatAVLatent", video_latent=["video", 0], audio_latent=["audio", 0]),
            "noise": node("RandomNoise", noise_seed=seed), "sampler": node("KSamplerSelect", sampler_name="euler_ancestral"),
            "guide": node("CFGGuider", cfg=1, model=["unet", 0], positive=["cond", 0], negative=["cond", 1]),
            "sig1": node("ManualSigmas", sigmas="1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"),
            "one": node("SamplerCustomAdvanced", noise=["noise", 0], guider=["guide", 0], sampler=["sampler", 0], sigmas=["sig1", 0], latent_image=["av", 0]),
            "split1": node("LTXVSeparateAVLatent", av_latent=["one", 0]),
            "bigger": node("LTXVLatentUpsampler", samples=["split1", 0], upscale_model=["up", 0], vae=["vae", 0]),
            "av2": node("LTXVConcatAVLatent", video_latent=["bigger", 0], audio_latent=["split1", 1]),
            "sig2": node("ManualSigmas", sigmas="0.85, 0.7250, 0.4219, 0.0"),
            "two": node("SamplerCustomAdvanced", noise=["noise", 0], guider=["guide", 0], sampler=["sampler", 0], sigmas=["sig2", 0], latent_image=["av2", 0]),
            "split2": node("LTXVSeparateAVLatent", av_latent=["two", 0]),
            "frames": node("VAEDecodeTiled", tile_size=512, overlap=64, temporal_size=64, temporal_overlap=16, samples=["split2", 0], vae=["vae", 0]),
            "sound": node("LTXVAudioVAEDecode", samples=["split2", 1], audio_vae=["avae", 0]),
            "clipout": node("CreateVideo", fps=24, bit_depth=8, images=["frames", 0], audio=["sound", 0]),
            "save": node("SaveVideo", filename_prefix=f"jarvis/film_{fid}", format="auto", codec="auto", video=["clipout", 0]),
        }

    def film(self, cam, job, prompt, vertical, limit):
        job["step"] = 1
        if model.is_local():
            local.release()                                          # the film needs the whole graphics card
        limit += busy.wait(job)                                      # something else may need this PC first
        self.wake(job)
        if job["stop"]:
            raise Cancelled
        job["step"] = 2
        try:
            sent = json.loads(self.ask("/prompt", {"prompt": self.graph(prompt, vertical, job["id"]), "client_id": "jarvis"}))
            ticket = sent["prompt_id"]
        except urllib.error.HTTPError as e:
            print("LTX refused the graph:", e.read().decode("utf-8", "replace")[:3000], file=sys.stderr)
            raise StudioError("The local film studio did not accept the shot, sir; it may need an update.") from None
        except (OSError, ValueError, KeyError):
            raise StudioError("I could not reach the local film studio, sir.") from None
        job["cancel_url"] = ticket
        misses, guard = 0, busy.Guard()
        while True:
            if job["stop"]:
                cam.tell_studio(job)
                raise Cancelled
            why = guard.trouble()
            if why:
                cam.tell_studio(job)
                try:
                    self.ask("/free", {"unload_models": True, "free_memory": True})
                except OSError:
                    pass
                raise StudioError(busy.STOPPED % why)
            if time.time() - job["at"] > limit:
                cam.tell_studio(job)
                raise StudioError("The film has taken more than twenty-five minutes, sir, so I have stopped it.")
            try:
                done, misses = json.loads(self.ask("/history/" + ticket)).get(ticket), 0
            except (OSError, ValueError):                            # it can be deaf for a while when memory is full
                misses += 1
                if misses > 30 or (Ltx.process and Ltx.process.poll() is not None):
                    raise StudioError("The local film studio stopped in the middle, sir, most likely out of memory.") from None
                done = None
            if done:
                break
            time.sleep(self.POLL)
        job["cancel_url"] = None
        if (done.get("status") or {}).get("status_str") == "error":
            why = next((m[1] for m in done["status"].get("messages") or [] if m[0] == "execution_error"), {})
            print("LTX failed:", why.get("node_type"), str(why.get("exception_message"))[:1000], file=sys.stderr)
            if "memory" in str(why).lower():
                raise StudioError("The graphics card ran out of memory for that film, sir; a smaller size in the " + self.NAME + " section of config.json will help.")
            raise StudioError("The local film studio tried and failed to render it, sir.")
        files = [f for node in (done.get("outputs") or {}).values() for group in node.values() if isinstance(group, list)
                 for f in group if isinstance(f, dict) and str(f.get("filename", "")).endswith("." + self.EXT)]
        if not files:
            raise StudioError("The local film studio finished but handed me no film, sir.")
        f = files[0]
        query = urllib.parse.urlencode({"filename": f["filename"], "subfolder": f.get("subfolder", ""), "type": f.get("type", "output")})
        try:
            cam.path(job["id"], self.EXT).write_bytes(self.ask("/view?" + query, timeout=120))
            self.ask("/free", {"unload_models": True, "free_memory": True})
        except OSError:
            if not cam.path(job["id"], self.EXT).exists():
                raise StudioError("The film was made but I could not save it, sir.") from None

    def cancel(self, ticket):
        try:
            self.ask("/queue", {"delete": [ticket]})
            self.ask("/interrupt", {"prompt_id": ticket})
            return True
        except OSError:
            return False


def node(kind, **inputs):
    return {"class_type": kind, "inputs": inputs}


def loader(name):
    return node("UnetLoaderGGUF", unet_name=name) if str(name).endswith(".gguf") else node("UNETLoader", unet_name=name, weight_dtype="default")


class H3Local(Ltx):
    """MiniMax H3's open weights on this PC: free, with sound. The official ComfyUI recipe, 20 steps."""
    NAME, NEEDS = "minimax-local", "its files come from SimpliGen's MiniMax H3 pack"
    DEFAULTS = {"dir": "", "port": 8199, "size": "864x480", "seconds": 5, "steps": 20, "model": "minimax_h3_fl2va_pruned_int8_convrot.safetensors",
                "text_encoder": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "video_vae": "minimax_h3_video_vae_fp16.safetensors",
                "audio_vae": "minimax_h3_audio_vae_fp32.safetensors"}
    FOLDERS = {"model": ("diffusion_models", "unet"), "text_encoder": ("text_encoders", "clip"), "video_vae": ("vae",), "audio_vae": ("vae",)}

    def graph(self, prompt, vertical, fid):
        c = self.conf()
        w, h = self.size(vertical, 32)
        frames = 24 * max(4, min(int(c["seconds"]), 15))
        frames += (5 - frames % 17) % 17                             # the model counts in steps of 17, plus 5
        return {
            "unet": loader(c["model"]), "clip": node("CLIPLoader", clip_name=c["text_encoder"], type="minimax", device="default"),
            "vae": node("VAELoader", vae_name=c["video_vae"]), "avae": node("VAELoader", vae_name=c["audio_vae"]),
            "cond": node("MiniMaxH3ImageToVideo", clip=["clip", 0], vae=["vae", 0], prompt=prompt, width=w, height=h, length=frames),
            "noise": node("RandomNoise", noise_seed=random.randrange(2 ** 48)), "sampler": node("KSamplerSelect", sampler_name="res_multistep"),
            "sig": node("BasicScheduler", model=["unet", 0], scheduler="simple", steps=int(c["steps"]), denoise=1),
            "guide": node("BasicGuider", model=["unet", 0], conditioning=["cond", 0]),
            "one": node("SamplerCustomAdvanced", noise=["noise", 0], guider=["guide", 0], sampler=["sampler", 0], sigmas=["sig", 0], latent_image=["cond", 1]),
            "frames": node("VAEDecode", samples=["one", 0], vae=["vae", 0]), "sound": node("VAEDecodeAudio", samples=["one", 0], vae=["avae", 0]),
            "clipout": node("CreateVideo", fps=24, bit_depth=8, images=["frames", 0], audio=["sound", 0]),
            "save": node("SaveVideo", filename_prefix=f"jarvis/film_{fid}", format="auto", codec="auto", video=["clipout", 0]),
        }


class Wan(Ltx):
    """Wan 2.2 14B on this PC with its four-step helpers: free, silent, 16 pictures a second."""
    NAME, NEEDS = "wan", "its files come from SimpliGen's core pack"
    DEFAULTS = {"dir": "", "port": 8199, "size": "832x480", "seconds": 5, "high": "wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors",
                "low": "wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors", "high_lora": "wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors",
                "low_lora": "wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors", "text_encoder": "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
                "video_vae": "wan_2.1_vae.safetensors"}
    FOLDERS = {"high": ("diffusion_models", "unet"), "low": ("diffusion_models", "unet"), "high_lora": ("loras",), "low_lora": ("loras",),
               "text_encoder": ("text_encoders", "clip"), "video_vae": ("vae",)}

    def graph(self, prompt, vertical, fid):
        c = self.conf()
        w, h = self.size(vertical, 16)
        both = dict(steps=4, cfg=1, sampler_name="euler", scheduler="simple", positive=["pos", 0], negative=["neg", 0])
        return {
            "clip": node("CLIPLoader", clip_name=c["text_encoder"], type="wan", device="default"), "vae": node("VAELoader", vae_name=c["video_vae"]),
            "pos": node("CLIPTextEncode", text=prompt, clip=["clip", 0]), "neg": node("CLIPTextEncode", text="", clip=["clip", 0]),
            "empty": node("EmptyHunyuanLatentVideo", width=w, height=h, length=16 * max(2, min(int(c["seconds"]), 5)) + 1, batch_size=1),
            "high": loader(c["high"]), "hl": node("LoraLoaderModelOnly", model=["high", 0], lora_name=c["high_lora"], strength_model=1),
            "hs": node("ModelSamplingSD3", model=["hl", 0], shift=5),
            "low": loader(c["low"]), "ll": node("LoraLoaderModelOnly", model=["low", 0], lora_name=c["low_lora"], strength_model=1),
            "ls": node("ModelSamplingSD3", model=["ll", 0], shift=5),
            "one": node("KSamplerAdvanced", model=["hs", 0], add_noise="enable", noise_seed=random.randrange(2 ** 48), latent_image=["empty", 0],
                        start_at_step=0, end_at_step=2, return_with_leftover_noise="enable", **both),
            "two": node("KSamplerAdvanced", model=["ls", 0], add_noise="disable", noise_seed=0, latent_image=["one", 0],
                        start_at_step=2, end_at_step=10000, return_with_leftover_noise="disable", **both),
            "frames": node("VAEDecode", samples=["two", 0], vae=["vae", 0]), "clipout": node("CreateVideo", fps=16, images=["frames", 0]),
            "save": node("SaveVideo", filename_prefix=f"jarvis/film_{fid}", format="auto", codec="auto", video=["clipout", 0]),
        }


# =====================================================================================
#  MiniMax H3, over the internet
# =====================================================================================
class MiniMax:
    STEPS = ["Writing the shot", "Rolling the camera"]
    FREE = False
    BASE = "https://api.minimax.io"                                  # the key goes here and nowhere else
    DEFAULTS = {"api_key": "", "model": "MiniMax-H3", "resolution": "768P", "seconds": 6}
    # dollars for a second of film, platform.minimax.io pricing page, December 2026
    PRICE = {("MiniMax-H3", "2K"): .13, ("MiniMax-H3", "768P"): .08, ("MiniMax-H3-Highspeed", "768P"): .06, ("MiniMax-H3-Highspeed", "480P"): .04,
             ("MiniMax-H3-Lite", "768P"): .04, ("MiniMax-H3-Lite", "480P"): .025}
    POLL = 5
    _opener = urllib.request.build_opener(_NoRedirect)

    def conf(self):
        return {**self.DEFAULTS, **{k: v for k, v in model.section("minimax").items() if v not in (None, "")}}

    def key(self):
        key = str(self.conf()["api_key"]).strip()
        if not key or key == model.PLACEHOLDER:
            raise StudioError("The MiniMax key is missing, sir; type it into the minimax line of config.json.")
        return key

    ready = key

    def ask(self, method, path, body=None):
        headers = {"Authorization": "Bearer " + self.key(), "Content-Type": "application/json", "User-Agent": "Jarvis/1.0"}
        try:
            return _read(self._opener, urllib.request.Request(self.BASE + path, None if body is None else json.dumps(body).encode("utf-8"),
                                                              headers, method=method), 60)
        except urllib.error.HTTPError as e:
            say = {401: "MiniMax refused the key in config.json, sir.", 402: "The MiniMax account has no credit left, sir.",
                   429: "MiniMax says we are asking too often, sir; try again in a few minutes.",
                   400: "MiniMax did not accept that shot, sir.", 422: "MiniMax would not film that one, sir."}
            raise StudioError(say.get(e.code, "MiniMax is having trouble, sir; try again later.")) from None
        except StudioError:
            raise
        except (OSError, ValueError):
            raise StudioError("I could not reach MiniMax, sir.") from None

    def film(self, cam, job, prompt, vertical, limit):
        from cinema import download
        c = self.conf()
        seconds = max(4, min(int(c["seconds"]), 15))
        price = self.PRICE.get((c["model"], c["resolution"]))
        if price and not cam.minimax_priced:
            cam.minimax_priced, job["note"] = True, f"MiniMax charges about {price * seconds:.2f} dollars for this film, sir."
        job["step"] = 1
        if job["stop"]:
            raise Cancelled
        ticket = str(self.ask("POST", "/v2/video_generation", {
            "model": c["model"], "content": [{"type": "text", "text": prompt[:7000]}], "resolution": c["resolution"], "duration": seconds,
            "ratio": "9:16" if vertical else "16:9"}).get("task_id") or "")
        if not re.fullmatch(r"[\w-]{1,100}", ticket):
            raise StudioError("MiniMax took the order but gave me no ticket, sir.")
        with cam.lock:
            cam.renders.append(time.time())
        job["cancel_url"], misses = ticket, 0
        while True:
            if job["stop"]:
                cam.tell_studio(job)
                raise Cancelled
            if time.time() - job["at"] > limit:
                raise StudioError("The film has taken more than twenty-five minutes, sir, so I have stopped waiting.")
            try:
                task, misses = self.ask("GET", "/v2/query/video_generation/" + ticket).get("task") or {}, 0
            except StudioError:
                misses += 1
                if misses >= 4:
                    raise
                task = {}
            status = task.get("status")
            if status == "succeeded":
                job["cancel_url"] = None
                return download(task["content"]["url"], cam.path(job["id"], "mp4"))       # a public address: fetched without the key
            if status == "failed":
                raise StudioError("MiniMax tried and failed to render it, sir.")
            if status == "cancelled":
                raise Cancelled
            time.sleep(self.POLL)

    def cancel(self, ticket):
        """Only a film still waiting in the queue can be called back; one already rolling is charged for."""
        try:
            self.ask("DELETE", "/v2/video_generation/" + ticket)
            return True
        except StudioError:
            return False


STUDIOS = {"ltx": Ltx(), "wan": Wan(), "minimax-local": H3Local(), "minimax": MiniMax()}
