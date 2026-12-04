"""Backup image generator: tumhare Mac M1 pe hi (bilkul free, koi quota/limit nahi).

DreamShaper 8 (Pixar/cartoon style SD 1.5) + LCM-LoRA = sirf 6 steps -> M1 pe ~10-20 sec/image.
Pehli baar ~2 GB model download hota hai (Hugging Face cache mein, ek hi baar).
Cloudflare quota atak jaaye tab yeh chalta hai.
"""
from .core import ROOT, cfg, log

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
        _pipe.enable_attention_slicing()                 # kam RAM (M1 8GB pe swap/atakna nahi)
        _pipe.set_progress_bar_config(disable=False)     # Terminal mein steps dikhenge
        log(f"local-image: ready ({dev})")
    return _pipe

_i2i = None
def _img2img():
    """Dr. Nimbu wale scenes: host.jpg se shuru karo (lemon head wahi rahe), sirf pose/background badlo."""
    global _i2i
    if _i2i is None:
        from diffusers import AutoPipelineForImage2Image
        _i2i = AutoPipelineForImage2Image.from_pipe(_load())
    return _i2i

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
        h = cfg().get("host") or {}
        ref = ROOT / "assets" / "host.jpg"
        if h.get("name") and h["name"].lower() in prompt.lower() and ref.exists():
            from PIL import Image
            init = Image.open(ref).convert("RGB").resize((512, 912))
            img = _img2img()(p, image=init, strength=0.45, negative_prompt=NEG + ", human skin face, hair, hairstyle, blond hair",
                             num_inference_steps=8, guidance_scale=1.5, generator=g).images[0]
        else:
            img = pipe(p, negative_prompt=NEG, num_inference_steps=6, guidance_scale=1.5,
                       width=512, height=912, generator=g).images[0]
        img.save(path, quality=92)
        return path
    except Exception as e:
        log(f"local-image: fail - {str(e)[:200]}")
        return None
