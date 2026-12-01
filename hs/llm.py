"""Free LLM brain: Gemini (free tier) first, Groq as backup. Always returns parsed JSON."""
import json, re, threading, time
import requests
from .core import cfg, env, log

GEMINI = "https://generativelanguage.googleapis.com/v1beta"
_gemini_models = None
_busy = set()
DEADLINE = 120          # seconds - isse zyada koi bhi model nahi lega

def _post_deadline(url, **kw):
    """requests.post with a REAL total time limit (requests ka timeout sirf 'chup' rehne pe lagta hai)."""
    box = {}
    def run():
        try:
            box["r"] = requests.post(url, **kw)
        except Exception as e:
            box["e"] = e
    th = threading.Thread(target=run, daemon=True)
    th.start()
    th.join(DEADLINE)
    if th.is_alive():
        raise requests.exceptions.Timeout(f"no answer in {DEADLINE}s")
    if "e" in box:
        raise box["e"]
    return box["r"]   # is run mein jo models busy mile

def _gemini_candidates(key):
    """Ordered list of Gemini models to try. 'auto' = all available Flash text models, newest first."""
    global _gemini_models
    if _gemini_models:
        return _gemini_models
    wanted = cfg()["llm"].get("gemini_model", "auto")
    r = requests.get(f"{GEMINI}/models", params={"key": key, "pageSize": 200}, timeout=30)
    r.raise_for_status()
    names = [m["name"].split("/", 1)[1] for m in r.json().get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    bad = ("image", "tts", "audio", "live", "exp", "embedding", "robotics", "computer")
    flash = [n for n in names if "flash" in n and not any(x in n for x in bad)]
    def score(n):
        nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", n)[:1]] or [0]
        return ("preview" not in n, nums[0], "lite" not in n)
    pool = sorted(flash, key=score, reverse=True) or names
    if wanted != "auto":
        pool = [wanted] + [n for n in pool if n != wanted]
    if not pool:
        raise RuntimeError("Gemini: koi model nahi mila is key pe")
    _gemini_models = pool[:8]
    log(f"llm: Gemini models (order) = {', '.join(_gemini_models)}")
    return _gemini_models

def _gemini(system, user, temperature):
    key = env("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing")
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
    }
    last = None
    tries = [m for m in _gemini_candidates(key) if m not in _busy]   # is round mein jo busy nahi mile
    for model in tries:   # busy / limit ho toh agla model
        try:
            r = _post_deadline(f"{GEMINI}/models/{model}:generateContent", params={"key": key}, json=body, timeout=60)
        except requests.RequestException as e:
            last = f"Gemini timeout on {model}: {str(e)[:150]}"
            log(f"llm: {model} timeout -> agla model")
            _busy.add(model)
            continue
        if r.status_code in (429, 500, 503, 404):
            _busy.add(model)
            last = f"Gemini {r.status_code} on {model}: {r.text[:200]}"
            log(f"llm: {model} busy/limit ({r.status_code}) -> agla model")
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"Gemini {r.status_code} on {model}: {r.text[:300]}")
        parts = r.json()["candidates"][0]["content"]["parts"]
        if _gemini_models and _gemini_models[0] != model:   # jo chala, agli baar pehle wahi
            _gemini_models.remove(model)
            _gemini_models.insert(0, model)
        return "".join(p.get("text", "") for p in parts)
    raise RuntimeError(last or "Gemini: saare models busy (503)")

_groq_model = None
def _groq_pick(key):
    """Groq models badalte rehte hain - config wala na mile toh available list se sabse bada chuno."""
    global _groq_model
    if _groq_model:
        return _groq_model
    want = cfg()["llm"].get("groq_model", "auto")
    try:
        r = requests.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {key}"}, timeout=30)
        ids = [m["id"] for m in r.json().get("data", []) if m.get("active", True)]
    except Exception:
        ids = []
    if want != "auto" and (want in ids or not ids):
        _groq_model = want
    else:
        bad = ("whisper", "guard", "tts", "playai", "orpheus", "prompt", "safeguard", "embed", "vision", "compound")
        text = [i for i in ids if not any(b in i.lower() for b in bad)]
        def score(i):
            n = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)b", i.lower())] or [0]
            return (any(k in i.lower() for k in ("gpt-oss", "llama", "qwen", "kimi", "deepseek")), max(n))
        _groq_model = max(text, key=score) if text else want
    log(f"llm: Groq model = {_groq_model}")
    return _groq_model

def _groq(system, user, temperature):
    key = env("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY missing")
    r = _post_deadline("https://api.groq.com/openai/v1/chat/completions",
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": _groq_pick(key), "temperature": temperature,
                            "response_format": {"type": "json_object"},
                            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
                      timeout=120)
    if r.status_code >= 400:
        raise RuntimeError(f"Groq {r.status_code}: {r.text[:300]}")
    return r.json()["choices"][0]["message"]["content"]

PROVIDERS = {"gemini": _gemini, "groq": _groq}

def _parse(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise

def ask_json(system, user, temperature=0.8):
    """Har round: saare Gemini models -> Groq. Sab busy/limit -> ruko, phir agla round (max 3)."""
    errors = []
    for rnd in range(3):
        for name in cfg()["llm"]["provider_order"]:
            try:
                return _parse(PROVIDERS[name](system, user, temperature))
            except RuntimeError as e:
                errors.append(f"{name}: {str(e)[:200]}")
            except (json.JSONDecodeError, KeyError, IndexError) as e:
                errors.append(f"{name}: bad output ({e})")
            except requests.RequestException as e:
                errors.append(f"{name}: network ({str(e)[:150]})")
        if rnd < 2:
            wait = 60 * (rnd + 1)
            log(f"llm: sab AI abhi busy - {wait}s ruk ke round {rnd + 2}")
            _busy.clear()
            time.sleep(wait)
    raise RuntimeError("Saare AI providers fail hue:\n" + "\n".join(errors[-4:]))
