"""Image accuracy check: Gemini (free text model, image padh sakta hai) dekhta hai ki image line se match karti hai
ya nahi - galat haath/ungli, likha hua text, galat character, ajeeb scene. Galat ho toh broll dobara banata hai."""
import base64, json, subprocess
import requests
from .core import env, log
from . import llm

PROMPT = """You check one frame of a funny Pixar-style health cartoon for a YouTube Short.
Scene must show: {scene}
Narration line: "{line}"
Reply JSON only: {{"ok": true/false, "issue": "<short English reason if not ok>"}}
Mark ok=false ONLY for a clear problem: the image does not show the described scene at all; misplaced/extra human
hands or fingers; ANY visible written words, letters, numbers or signs; a scary, gory or disgusting look; badly
broken anatomy.{host_rule}
Small style differences are fine."""

def _small_jpeg(path):
    """Image ko 448px tak chhota karo (kam tokens)."""
    out = subprocess.run(["ffmpeg", "-v", "quiet", "-i", str(path), "-vf", "scale=448:-2", "-f", "image2",
                          "-vcodec", "mjpeg", "-q:v", "5", "-"], capture_output=True).stdout
    return base64.b64encode(out or open(path, "rb").read()).decode()

def _host_rule(scene):
    from .core import cfg
    h = cfg().get("host") or {}
    if h.get("name") and h["name"].lower() in scene.lower():
        return (f" If {h['name']} is in the scene he MUST look like: {h['look']} - bright YELLOW lemon head "
                f"(not green, no hair), round black glasses. Different colour/hair/glasses = ok false.")
    return ""

def check(path, scene, line):
    """(ok, issue). Koi bhi error = ok maan lo (check ki wajah se video kabhi na ruke)."""
    key = env("GEMINI_API_KEY")
    if not key:
        return True, ""
    body = {"contents": [{"role": "user", "parts": [
                {"text": PROMPT.format(scene=scene[:500], line=line[:200], host_rule=_host_rule(scene))},
                {"inlineData": {"mimeType": "image/jpeg", "data": _small_jpeg(path)}}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}}
    try:
        models = [m for m in llm._gemini_candidates(key) if m not in llm._busy][:3]
        for m in models:
            r = requests.post(f"{llm.GEMINI}/models/{m}:generateContent", params={"key": key}, json=body, timeout=60)
            if r.status_code != 200:
                continue
            txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
            j = llm._parse(txt)
            return bool(j.get("ok", True)), str(j.get("issue", ""))[:160]
    except Exception as e:
        log(f"vision: check skip ({str(e)[:80]})")
    return True, ""
