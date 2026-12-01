"""Subtitle sync: narration ko Whisper se sunke har word ka exact time nikaalo.

Gemini TTS word timings nahi deta, isliye subtitles andaaze se lagte the aur awaaz se
aage-peeche ho jaate the. Yahan faster-whisper (free, Mac pe local chalta hai) audio sunta hai,
phir uske words ko script ke "tts" words se match karke har word ka start time nikaalte hain.
"""
import difflib, re
from .core import cfg, log

_model = None

# ---- phonetic skeleton: Devanagari aur English dono ko ek jaisa banao ("ब्रेन" == "brain" -> "brn") ----
_DEV = {"क": "k", "ख": "k", "ग": "g", "घ": "g", "ङ": "n", "च": "c", "छ": "c", "ज": "j", "झ": "j", "ञ": "n",
        "ट": "t", "ठ": "t", "ड": "d", "ढ": "d", "ण": "n", "त": "t", "थ": "t", "द": "d", "ध": "d", "न": "n",
        "प": "p", "फ": "f", "ब": "b", "भ": "b", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "s",
        "ष": "s", "स": "s", "ह": "h", "ळ": "l", "ड़": "r", "ढ़": "r", "क़": "k", "ख़": "k", "ग़": "g", "ज़": "j",
        "फ़": "f", "अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ए": "e", "ऐ": "e", "ओ": "o",
        "औ": "o", "ऋ": "r", "०": "0", "१": "1", "२": "2", "३": "3", "४": "4", "५": "5", "६": "6", "७": "7",
        "८": "8", "९": "9", "ं": "n", "ँ": "n"}
_LAT = [("ph", "f"), ("th", "t"), ("kh", "k"), ("gh", "g"), ("sh", "s"), ("ch", "c"), ("jh", "j"),
        ("bh", "b"), ("dh", "d"), ("ck", "k"), ("w", "v"), ("z", "j"), ("q", "k"), ("x", "ks")]

def _skel(w):
    """Word ka consonant skeleton. Pehla vowel rakhte hain, baaki vowels/matras hata dete hain."""
    w = w.lower().replace("\u093c", "")
    out = []
    if re.search(r"[\u0900-\u097F]", w):
        for ch in w:
            if ch in _DEV:
                c = _DEV[ch]
                if c in "aeiou" and out:
                    continue
                out.append(c)
    else:
        w = re.sub(r"[^a-z0-9]", "", w)
        w = w.replace("ch", "C")
        w = re.sub(r"c(?=[eiy])", "s", w).replace("c", "k").replace("C", "ch")   # cell=s, scroll=k
        w = re.sub(r"g(?=[ei])", "j", w)                                        # digestion -> dijestion
        for a, b in _LAT:
            w = w.replace(a, b)
        for i, c in enumerate(w):
            if c in "aeiouy" and i > 0:
                continue
            if out and out[-1] == c:      # double letters: "reels" -> "rls"
                continue
            out.append(c)
    return "".join(out)

def _whisper_words(audio, prompt):
    global _model
    from faster_whisper import WhisperModel
    ac = cfg().get("align", {})
    if _model is None:
        log(f"align: Whisper '{ac.get('model', 'small')}' load ho raha hai (pehli baar download hoga)")
        _model = WhisperModel(ac.get("model", "small"), device="cpu", compute_type="int8", cpu_threads=4)
    segs, _ = _model.transcribe(str(audio), language="hi", word_timestamps=True,
                                initial_prompt=prompt[:800], vad_filter=False, beam_size=5)
    return [(w.start, w.end, w.word) for s in segs for w in (s.words or [])]

def align(lines, audio, total):
    """Returns per-line list of start-times, one per tts token. None agar kaam na kare."""
    if not cfg().get("align", {}).get("enabled", True):
        return None
    try:
        heard = _whisper_words(audio, " ".join(l["tts"] for l in lines))
    except Exception as e:
        log(f"align: Whisper nahi chala ({str(e)[:120]}) - andaaze wali timing")
        return None
    log("align: whisper ne suna -> " + " ".join(w for _, _, w in heard[:25]))
    # expected: har akshar ke saath uska word number
    exp_chars, exp_word, owner, n_words = [], [], [], 0
    for i, l in enumerate(lines):
        for w in l["tts"].split():
            sk = _skel(w)
            if not sk:
                continue
            exp_chars += list(sk)
            exp_word += [n_words] * len(sk)
            owner.append(i)
            n_words += 1
    # heard: har akshar ka time (word ke andar barabar baant ke)
    got_chars, got_time = [], []
    for st, en, w in heard:
        sk = _skel(w)
        for k, c in enumerate(sk):
            got_chars.append(c)
            got_time.append(st + (en - st) * k / max(len(sk), 1))
    if not exp_chars or not got_chars:
        return None
    times = [None] * n_words
    sm = difflib.SequenceMatcher(a=exp_chars, b=got_chars, autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            wi = exp_word[a + k]
            if times[wi] is None:
                times[wi] = got_time[b + k]
    matched = sum(t is not None for t in times)
    log(f"align: {matched}/{n_words} words sync hue")
    if matched < 0.4 * n_words:
        return None
    known = [(i, t) for i, t in enumerate(times) if t is not None]
    for i in range(n_words):
        if times[i] is None:
            prev = max(((j, t) for j, t in known if j < i), default=(-1, 0.0))
            nxt = min(((j, t) for j, t in known if j > i), default=(n_words, total))
            times[i] = prev[1] + (nxt[1] - prev[1]) * (i - prev[0]) / (nxt[0] - prev[0])
    for i in range(1, n_words):
        times[i] = max(times[i], times[i - 1])
    per_line = [[] for _ in lines]
    for t, o in zip(times, owner):
        per_line[o].append(t)
    return per_line

def spans_from(per_line, total):
    starts = [ts[0] if ts else None for ts in per_line]
    starts[0] = 0.0
    for i in range(1, len(starts)):
        if starts[i] is None:
            starts[i] = starts[i - 1]
    MIN, out, t = 0.4, [], 0.0
    for i, s in enumerate(starts):
        t = min(max(s, t), total - MIN * (len(starts) - i))
        out.append(max(t, 0.0))
        t += MIN
    out[0] = 0.0
    return list(zip(out, out[1:] + [total]))
