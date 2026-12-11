"""Step 6: visuals for every line.

Order (config.yaml -> visuals.order):
  pexels / pixabay  -> free stock VIDEO clips (key chahiye)
  cloudflare        -> free AI IMAGE (FLUX) from Cloudflare Workers AI, ~100 images/day free
  pollinations      -> AI image from Pollinations (ab key/credits maangta hai)
Kuch na mile toh renderer colour card banata hai.
"""
import base64, hashlib, json, random, time, urllib.parse
import requests
from pathlib import Path
from .core import cfg, env, log

PEXELS = "https://api.pexels.com/videos/search"
PIXABAY = "https://pixabay.com/api/videos/"
POLLINATIONS = "https://image.pollinations.ai/prompt/"

def _download(url, path, timeout=120):
    with requests.get(url, stream=True, timeout=timeout) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return path

# ---------------- stock video ----------------
def _pexels(query, key, used):
    r = requests.get(PEXELS, headers={"Authorization": key},
                     params={"query": query, "orientation": "portrait", "size": "medium", "per_page": 15}, timeout=30)
    if r.status_code != 200:
        return None
    vids = [v for v in r.json().get("videos", []) if v["id"] not in used and v.get("duration", 0) >= 3]
    top = vids[:6]
    random.shuffle(top)
    for v in top:
        files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and f.get("height")]
        portrait = [f for f in files if f["height"] >= f["width"]] or files
        if portrait:
            return v["id"], min(portrait, key=lambda f: abs(f["height"] - 1920))["link"]
    return None

def _pixabay(query, key, used):
    r = requests.get(PIXABAY, params={"key": key, "q": query[:100], "video_type": "film",
                                      "safesearch": "true", "per_page": 20}, timeout=30)
    if r.status_code != 200:
        return None
    hits = [h for h in r.json().get("hits", []) if h["id"] not in used and h.get("duration", 0) >= 3]
    hits.sort(key=lambda h: (h["videos"]["medium"]["height"] < h["videos"]["medium"]["width"], -h.get("likes", 0)))
    top = hits[:6]
    random.shuffle(top)
    for h in top:
        for size in ("large", "medium", "small"):
            f = h["videos"].get(size) or {}
            if f.get("url") and f.get("width"):
                return h["id"], f["url"]
    return None

def _stock(query, used):
    for q in (query, " ".join(query.split()[:2])):
        for name, fn, key in (("pexels", _pexels, env("PEXELS_API_KEY")), ("pixabay", _pixabay, env("PIXABAY_API_KEY"))):
            if key and name in cfg()["visuals"]["order"]:
                hit = fn(q, key, used)
                if hit:
                    return hit
    return None

# ---------------- free AI image: Cloudflare Workers AI ----------------
# FLUX.2 [klein] 9B: vertical 9:16 + host reference image (same chehra har scene mein)
# FLUX.1 schnell   : backup (square, no reference)
_dead_models = set()
QUOTA_HIT = False          # Cloudflare ka daily quota khatam hua is run mein?

def _cf_call(model, prompt, ref=None):
    acc, tok = env("CF_ACCOUNT_ID"), env("CF_API_TOKEN")
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model}"
    hdr = {"Authorization": f"Bearer {tok}"}
    if "flux-2" in model:
        v = cfg()["video"]
        form = {"prompt": (None, prompt[:2000]), "width": (None, str(cfg()["visuals"].get("width", 1088))),
                "height": (None, str(cfg()["visuals"].get("height", 1920)))}
        if ref is not None and ref.exists():
            small = ref.with_name(ref.stem + "_small.jpg")
            if not small.exists():
                import subprocess
                subprocess.run(["ffmpeg", "-v", "quiet", "-y", "-i", str(ref), "-vf", "scale=512:-2", str(small)])
            use = small if small.exists() else ref
            form["input_image_0"] = (use.name, use.read_bytes(), "image/jpeg")
        return requests.post(url, headers=hdr, files=form, timeout=150)
    p = "Characters centered in the middle third of the frame, full body visible. " + prompt
    return requests.post(url, headers=hdr, json={"prompt": p[:2000], "steps": 8}, timeout=120)

def _cf_image(prompt, path, seed=None, ref=None, models=None):
    acc, tok = env("CF_ACCOUNT_ID"), env("CF_API_TOKEN")
    if not (acc and tok):
        log("broll: ⚠️ CF_ACCOUNT_ID / CF_API_TOKEN .env mein nahi hai - AI images nahi banengi")
        return None
    vc = cfg()["visuals"]
    full = f"{prompt}, {vc['ai_style']}"
    if ref is not None and ref.exists():
        full = ("Use the character from image 0 with the same lemon head, face, round glasses and doctor outfit, "
                "but in a NEW lively pose and expression that acts out this scene, in a new background. " + full)
    for model in (models or vc.get("cf_models", ["@cf/black-forest-labs/flux-1-schnell"])):
        if model in _dead_models:
            continue
        for attempt in range(2):
            try:
                r = _cf_call(model, full, ref if "flux-2" in model else None)
            except requests.RequestException as e:
                log(f"broll: {model.split('/')[-1]} timeout ({str(e)[:60]})")
                continue
            if r.status_code == 200:
                try:
                    img = (r.json().get("result") or {}).get("image")
                except ValueError:
                    img = None
                if img:
                    if img.startswith("http"):
                        path.write_bytes(requests.get(img, timeout=60).content)
                    else:
                        path.write_bytes(base64.b64decode(img.split(",")[-1]))
                    return path
            log(f"broll: {model.split('/')[-1]} {r.status_code} {r.text[:140]}")
            if r.status_code == 429 or "neuron" in r.text.lower():
                global QUOTA_HIT
                QUOTA_HIT = True
            if r.status_code in (400, 401, 403, 404, 429) or "neuron" in r.text.lower():
                if not any(w in r.text.lower() for w in ("nsfw", "flagged", "8007")):
                    _dead_models.add(model)           # is run mein agla model try karo
                break
            time.sleep(3)
    return None

def host_ref(folder):
    """Host character ki ek reference image (ek baar banti hai, assets/ mein save) - har scene mein same look."""
    h = cfg().get("host") or {}
    if not h.get("name"):
        return None
    from .core import ROOT
    ref = ROOT / "assets" / "host.jpg"
    if ref.exists() and ref.stat().st_size > 20000:
        return ref
    p = (f"Full body character design of {h['name']}: {h['look']}, standing, friendly pose, facing camera, "
         f"plain soft pastel background")
    got = _cf_image(p, ref)
    if got:
        log(f"broll: host '{h['name']}' ki reference image bani -> assets/host.jpg (pasand na aaye toh delete karke dobara)")
    return got

# ---------------- AI image: Pollinations (backup) ----------------
_last_ai = 0.0
def _ai_image(prompt, path, seed):
    global _last_ai
    vc = cfg()["visuals"]
    full = f"{prompt}, {vc['ai_style']}"
    url = POLLINATIONS + urllib.parse.quote(full[:900])
    params = {"width": 1080, "height": 1920, "nologo": "true", "seed": seed, "model": vc.get("ai_model", "flux")}
    for attempt in range(3):
        wait = vc.get("ai_gap_seconds", 16) - (time.time() - _last_ai)   # free tier: ~1 image / 15s
        if wait > 0:
            time.sleep(wait)
        _last_ai = time.time()
        try:
            headers = {"Authorization": f"Bearer {env('POLLINATIONS_KEY')}"} if env("POLLINATIONS_KEY") else {}
            r = requests.get(url, params=params, headers=headers, timeout=150)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image") and len(r.content) > 20000:
                path.write_bytes(r.content)
                return path
            log(f"broll: Pollinations {r.status_code}")
            if r.status_code in (401, 402, 403):   # key/credits chahiye - retry bekaar
                return None
        except requests.RequestException as e:
            log(f"broll: AI image timeout ({str(e)[:80]}), retry")
    return None

# ---------------- main ----------------
_pollinations_dead = False
def _mark_pollinations_dead():
    """Ek baar fail = is run mein dobara try mat karo (time bachao)."""
    global _pollinations_dead
    _pollinations_dead = True

def _scene_prompt(line, characters):
    """Scene + har character ka fixed look, taaki har image mein woh same dikhe."""
    scene = line.get("image_prompt") or line.get("broll", "")
    h = cfg().get("host") or {}
    if h.get("name"):            # host ka look hamesha config se - script wala look ignore
        characters = [c for c in characters if c.get("name", "").lower() != h["name"].lower()] \
                     + [{"name": h["name"], "look": h["look"]}]
    looks = [f'{c["name"]}: {c["look"]}' for c in characters if c.get("name", "").lower() in scene.lower()]
    return scene + (". Characters - " + "; ".join(looks) if looks else "")

def _models_for(use_ref):
    """Quota bachao: flux-2-klein ~1400 neurons/image, flux-1-schnell ~100. Free limit 10,000/din - zyada hua toh
    Cloudflare ~24 ghante band. Isliye sirf host (Dr. Nimbu) wale scenes klein se, baaki schnell se."""
    ms = cfg()["visuals"].get("cf_models", [])
    klein = [m for m in ms if "flux-2" in m]
    cheap = [m for m in ms if "flux-2" not in m]
    return (klein + cheap) if use_ref is not None else (cheap + klein)

def get_visuals(lines, folder, characters=None):
    """Returns list of (kind, path) where kind is 'video' | 'image' | None."""
    characters = characters or []
    folder.mkdir(parents=True, exist_ok=True)
    order = cfg()["visuals"]["order"]
    used, out, stats = set(), [], {"video": 0, "image": 0, "none": 0}
    index = folder / "index.json"                       # kaunsi image kis prompt se bani
    done = json.loads(index.read_text()) if index.exists() else {}
    seed = random.randint(1, 10**6)
    href = host_ref(folder) if "cloudflare" in order else None
    hname = (cfg().get("host") or {}).get("name", "").lower()
    _redo = {"left": int(cfg()["visuals"].get("ai_check_max_redo", 4))}
    for i, line in enumerate(lines):
        got = None
        old_img, old_clip = folder / f"img{i:02d}.jpg", folder / f"clip{i:02d}.mp4"
        key = hashlib.md5(_scene_prompt(line, characters).encode()).hexdigest()
        # resume: image tabhi reuse jab scene ka prompt bilkul same ho (script badli = nayi image)
        if old_img.exists() and done.get(old_img.name) == key:
            got = ("image", old_img)
        elif old_clip.exists() and done.get(old_clip.name) == key:
            got = ("video", old_clip)
        for src in ([] if got else order):
            if src in ("pexels", "pixabay") and got is None and line.get("broll"):
                hit = _stock(line["broll"], used)
                if hit:
                    used.add(hit[0])
                    got = ("video", _download(hit[1], folder / f"clip{i:02d}.mp4"))
            elif src == "cloudflare" and got is None:
                sp = _scene_prompt(line, characters)
                use_ref = href if (hname and hname in sp.lower()) else None
                p = _cf_image(sp, folder / f"img{i:02d}.jpg", seed, use_ref, _models_for(use_ref))
                if not p and cfg()["visuals"].get("local_fallback", True):   # Cloudflare atka -> Mac pe khud banao
                    from . import local_image
                    p = local_image.generate(sp, folder / f"img{i:02d}.jpg", seed)
                    if p:
                        log(f"broll: scene {i} Mac pe bani (local)")
                if p:
                    got = ("image", p)
            elif src in ("ai", "pollinations") and got is None and not _pollinations_dead:
                p = _ai_image(_scene_prompt(line, characters), folder / f"img{i:02d}.jpg", seed)
                if p:
                    got = ("image", p)
                else:
                    _mark_pollinations_dead()
            if got:
                break
        if not got and "cloudflare" in order and not QUOTA_HIT:      # prompt flag hua? simple family-friendly version try karo
            names = [c["name"] for c in characters + [{"name": (cfg().get("host") or {}).get("name", "")}]
                     if c.get("name") and c["name"].lower() in (line.get("image_prompt", "") or "").lower()]
            safe = (f"Cute wholesome family-friendly cartoon scene, {', '.join(names) or 'happy cartoon organ characters'} "
                    f"smiling inside a bright colorful cartoon control room")
            sp = _scene_prompt({"image_prompt": safe}, characters)
            use_ref = href if (hname and hname in sp.lower()) else None
            p = _cf_image(sp, folder / f"img{i:02d}.jpg", seed, use_ref, _models_for(use_ref))
            if p:
                got = ("image", p)
                log(f"broll: scene {i} safe prompt se bani")
        if not got and not QUOTA_HIT:                # (sirf flagged prompt pe) pichhli image dobara use karo
            prev = next((o for o in reversed(out) if o[0]), None)
            if prev:
                out.append(prev)
                stats[prev[0]] += 1
                log(f"broll: scene {i} ki image nahi bani - pichhli image reuse (colour card nahi)")
                continue
        # nayi bani image ko AI se check karo; galat ho toh ek baar dobara (har video mein max 4 dobara)
        if (got and got[0] == "image" and done.get(Path(got[1]).name) != key and _redo["left"] > 0
                and cfg()["visuals"].get("ai_check", True)):
            from . import vision_check
            ok, issue = vision_check.check(got[1], line.get("image_prompt", ""), line.get("caption", ""))
            if not ok:
                _redo["left"] -= 1
                log(f"vision: scene {i} galat ({issue}) - dobara bana raha hoon")
                sp2 = _scene_prompt(line, characters) + f". Avoid: {issue}"
                use_ref = href if (hname and hname in sp2.lower()) else None
                p2 = _cf_image(sp2, folder / f"img{i:02d}.jpg", (seed or 0) + 777 + i, use_ref, _models_for(use_ref))
                if not p2 and cfg()["visuals"].get("local_fallback", True):
                    from . import local_image
                    p2 = local_image.generate(sp2, folder / f"img{i:02d}.jpg", (seed or 0) + 777 + i)
                if p2:
                    got = ("image", p2)
        if got and got[1] is not None:
            done[Path(got[1]).name] = key
            index.write_text(json.dumps(done, indent=1))
        out.append(got or (None, None))
        stats[got[0] if got else "none"] += 1
    log(f"visuals: {stats['video']} stock videos, {stats['image']} AI images, {stats['none']} colour cards")
    return out
