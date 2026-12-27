"""Makes sound effects with MOSS-SoundEffect 2.0. Run by sound.py with that model's own Python: python effects.py <folder of the model> <out.wav>, with the wish as JSON on its input."""
import json
import os
import sys
import wave

os.environ.update(TORCHDYNAMO_DISABLE="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")      # nothing is fetched from the internet
home, out = sys.argv[1], sys.argv[2]
wants = json.loads(sys.stdin.buffer.read())

import torch  # noqa: E402
from moss_soundeffect_v2 import MossSoundEffectPipeline  # noqa: E402

pipe = MossSoundEffectPipeline.from_pretrained(home, torch_dtype=torch.bfloat16, device="cuda")
for i, want in enumerate(wants if isinstance(wants, list) else [wants]):
    audio = pipe(prompt=want["text"], seconds=float(want["seconds"]), num_inference_steps=int(want.get("steps", 100)), cfg_scale=4.0, seed=int(want.get("seed", 0)))
    x = torch.as_tensor(audio).float().cpu()
    x = x.reshape(-1, x.shape[-1])[:2]
    x = x * min(8, .8 / max(float(x.abs().max()), 1e-6))                # a quiet one is raised, and none is louder than the speakers can play
    to = out if not isinstance(wants, list) else out.replace(".wav", f"{i}.wav")
    with wave.open(to + ".part", "wb") as f:
        f.setnchannels(x.shape[0]), f.setsampwidth(2), f.setframerate(48000)
        f.writeframes((x.T.contiguous() * 32767).short().numpy().tobytes())
    os.replace(to + ".part", to)
    print(to, flush=True)
