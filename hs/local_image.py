"""Backup image generator: tumhare Mac M1 pe hi (bilkul free, koi quota/limit nahi).

DreamShaper 8 (Pixar/cartoon style SD 1.5) + LCM-LoRA = sirf 6 steps -> M1 pe ~10-20 sec/image.
Pehli baar ~2 GB model download hota hai (Hugging Face cache mein, ek hi baar).
Cloudflare quota atak jaaye tab yeh chalta hai.
"""
from .core import cfg, log

_pipe = None
MODEL = "Lykon/dreamshaper-8"
LCM_LORA = "latent-consistency/lcm-lora-sdv1-5"
NEG = "text, letters, watermark, logo, blurry, deformed, extra limbs, ugly, low quality, nsfw, gore"

def _load():
    global _pipe
    if _pipe is None:
        import torch
        from diffusers import StableDiffusionPipeline, LCMScheduler
        log("local-image: model load ho raha hai (pehli baar ~2 GB download)...")
        dev = "mps" if torch.backends.mps.is_available() else "cpu"
        _pipe = StableDiffusionPipeline.from_pretrained(
            MODEL, torch_dtype=torch.float16 if dev == "mps" else torch.float32,
            safety_checker=None, requires_safety_checker=False)
        _pipe.scheduler = LCMScheduler.from_config(_pipe.scheduler.config)
        _pipe.load_lora_weights(LCM_LORA)
        _pipe.fuse_lora()
        _pipe.to(dev)
        _pipe.set_progress_bar_config(disable=True)
        log(f"local-image: ready ({dev})")
    return _pipe

def generate(prompt, path, seed=None):
    """prompt -> 512x912 vertical image (video mein 1080x1920 tak scale hoti hai). Fail pe None."""
    try:
        import torch
        pipe = _load()
        # CLIP sirf ~77 tokens padhta hai - style pehle, phir scene
        scene, _, looks = prompt.partition(". Characters - ")
        looks = "; ".join(l.split(":", 1)[-1].strip()[:110] for l in looks.split(";") if l.strip())
        p = "pixar style 3d cartoon, vibrant, " + (looks + ". " if looks else "") + scene.replace("ENGLISH:", "")
        g = torch.Generator("cpu").manual_seed(int(seed or 0))
        img = pipe(p, negative_prompt=NEG, num_inference_steps=6, guidance_scale=1.5,
                   width=512, height=912, generator=g).images[0]
        img.save(path, quality=92)
        return path
    except Exception as e:
        log(f"local-image: fail - {str(e)[:200]}")
        return None
