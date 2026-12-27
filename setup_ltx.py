"""Says which parts of the free local film studio (LTX-2.5) are still missing, and where each comes from:  python setup_ltx.py
It only looks; it downloads nothing."""
from pathlib import Path

import studios

HF = "https://huggingface.co/"
ltx = studios.STUDIOS["ltx"]
c = ltx.conf()
base = Path(c["dir"]).expanduser()
models = base / "ComfyUI" / "models"
PARTS = {
    "python_embeded/python.exe": ("ComfyUI portable for NVIDIA, 2.0 GB, unpacked so that this file exists", "https://github.com/comfyanonymous/ComfyUI/releases", base),
    "ComfyUI/main.py": ("part of the same ComfyUI download", "https://github.com/comfyanonymous/ComfyUI/releases", base),
    "ComfyUI/custom_nodes/ComfyUI-GGUF/nodes.py": ("the ComfyUI-GGUF add-on, under 1 MB", "https://github.com/city96/ComfyUI-GGUF", base),
    c["model"]: ("the film model, 14.0 GB", HF + "unsloth/LTX-2.5-GGUF/tree/main/distilled", models / "unet"),
    c["text_encoder"]: ("reads the prompt, 15.4 GB", HF + "Lightricks/LTX-2.5/tree/main/text_encoders", models / "text_encoders"),
    c["video_vae"]: ("draws the frames, 1.5 GB", HF + "Lightricks/LTX-2.5/tree/main/vae", models / "vae"),
    c["audio_vae"]: ("makes the sound, 0.4 GB", HF + "Lightricks/LTX-2.5/tree/main/vae", models / "vae"),
    c["upscaler"]: ("doubles the size, 1.0 GB", HF + "Lightricks/LTX-2.5/tree/main/latent_upscale_models", models / "latent_upscale_models"),
}
gone = ltx.missing()
for part, (what, where, folder) in PARTS.items():
    print(("MISSING  " if part in gone else "ok       ") + part)
    if part in gone:
        print(f"         {what}\n         from {where}\n         into {folder}")
print("\nThe local film studio is complete." if not gone else f"\n{len(gone)} of {len(PARTS)} parts are missing.")
