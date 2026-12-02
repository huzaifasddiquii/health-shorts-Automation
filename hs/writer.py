"""Steps 2-4: pick topic -> write script -> medical fact-check (rewrite loop)."""
import difflib, json, re
from .core import cfg, prompt, log
from .llm import ask_json

def _system():
    c = cfg()["channel"]
    return prompt("system", channel=c["name"], niche=c["niche"], audience=c["audience"], language=c["language"])

STOP = set("the a an of to in on for and or is are why how what your you after before with without from does do kya kyu kaise hai ke ki ka".split())

SYN = {"chai": "tea", "khana": "meal", "meals": "meal", "food": "meal", "eating": "meal", "lunch": "meal", "dinner": "meal",
       "mobile": "phone", "screen": "phone", "scrolling": "phone", "reels": "phone", "neend": "sleep", "sleeping": "sleep",
       "paani": "water", "nashta": "breakfast", "cheeni": "sugar", "sweets": "sugar", "drinking": "drink", "drinks": "drink"}

def _words(t):
    ws = (SYN.get(w, w) for w in re.findall(r"[a-z]+", t.lower()))
    return {w.rstrip("s") if len(w) > 4 else w for w in ws if w not in STOP and len(w) > 2}

def similar_to(topic, done):
    """Pichhle kisi topic se milta-julta? (spelling + keywords dono check)"""
    tw = _words(topic)
    for d in done:
        dw = _words(d)
        ratio = difflib.SequenceMatcher(a=topic.lower(), b=d.lower()).ratio()
        overlap = len(tw & dw) / max(1, min(len(tw), len(dw)))
        if ratio > 0.72 or (overlap >= 0.6 and len(tw & dw) >= 2):
            return d
    return None

def pick_topic(outliers, done):
    slim = [f'{o["title"]} | {o["views"]:,} views | {o["multiple"]}x' for o in outliers] or ["(no data today - use your own judgement)"]
    rejected = []
    for attempt in range(4):
        extra = ("\n\nALSO REJECTED just now as too similar to old videos (pick something clearly DIFFERENT - "
                 "different body part / habit / food):\n" + "\n".join(rejected)) if rejected else ""
        t = ask_json(_system(), prompt("topic", outliers="\n".join(slim), done="\n".join(done[-200:]) or "(none yet)") + extra, 0.95)
        clash = similar_to(t["topic"], done)
        if not clash:
            log(f"topic: {t['topic']}  -  {t['angle']}")
            return t
        log(f"topic: '{t['topic']}' purane '{clash}' jaisa hai - reject, naya")
        rejected.append(t["topic"])
    raise RuntimeError("4 baar bhi naya topic nahi mila - kal dobara try hoga")

def _check_shape(s):
    sc = cfg()["script"]
    lines = s.get("lines") or []
    if not (sc["lines_min"] - 2 <= len(lines) <= sc["lines_max"] + 2):
        raise ValueError(f"script has {len(lines)} lines")
    for l in lines:
        if not all(l.get(k) for k in ("caption", "tts", "image_prompt")):
            raise ValueError("line missing caption/tts/image_prompt")
    for k in ("title", "description"):
        if not s.get(k):
            raise ValueError(f"missing {k}")
    return s

def write_script(topic, trending=None):
    sc = cfg()["script"]
    feedback, best = "", None          # best = (majors, issues, script)
    for attempt in range(sc["max_rewrites"] + 1):
        try:
            s = _check_shape(ask_json(_system(), prompt("script", topic=topic["topic"], angle=topic["angle"],
                                                        feedback=feedback, trending=" ".join(trending or []) or "(no data today)",
                                                        host=(cfg().get("host") or {}).get("name", "the doctor"),
                                                        lines_min=str(sc["lines_min"]),
                                                        lines_max=str(sc["lines_max"])), 0.85))
        except ValueError as e:
            log(f"script #{attempt + 1}: format galat ({e}) - dobara")
            feedback = f"PREVIOUS ATTEMPT WAS INVALID ({e}). Follow the format exactly." + (
                "\n" + feedback if best else "")
            continue
        fc = ask_json(_system(), prompt("factcheck", script=json.dumps(s, ensure_ascii=False, indent=1)), 0.2)
        issues = fc.get("issues", [])
        majors = [i for i in issues if i.get("severity") == "major"]
        log(f"factcheck #{attempt + 1}: {fc.get('verdict')} ({len(majors)} major, {len(issues) - len(majors)} minor, confidence {fc.get('confidence')})")
        s["factcheck"] = fc
        if best is None or (len(majors), len(issues)) < best[:2]:
            best = (len(majors), len(issues), s)
        if not issues:
            return s
        # health channel: minor galti bhi theek karwao
        feedback = ("A MEDICAL FACT-CHECKER REVIEWED THE LAST DRAFT. Rewrite the script and fix EVERY issue below "
                    "(update both caption and tts). Keep the rest of the style:\n" +
                    "\n".join(f"- line {i.get('line')} [{i.get('severity')}]: {i.get('problem')} -> {i.get('fix')}" for i in issues))
    if best and best[0] == 0:
        log(f"script: sabse achha draft liya (0 major, {best[1]} minor) - Telegram pe check kar lena")
        return best[2]
    raise RuntimeError("Script fact-check pass nahi hua (badi galti) - yeh topic skip. Agli baar naya topic aayega.")
