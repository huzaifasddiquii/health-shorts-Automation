"""Step 5: Hinglish voice-over.

Engine 1 (default): Gemini TTS - natural, expressive, energetic (free tier, same GEMINI_API_KEY).
Engine 2 (backup) : Microsoft Edge-TTS - free, no key, thoda robotic.

Poori script EK hi take mein bolwaate hain taaki flow natural rahe. Phir har line kab
shuru hui woh nikaalte hain (Edge: word timings; Gemini: awaaz ke pauses dhoondh ke).
"""
import asyncio, base64, re, subprocess
import requests
from .core import cfg, env, duration, log, run

GEMINI = "https://generativelanguage.googleapis.com/v1beta"

# ------------------------------------------------------------------ helpers
def _norm(w):
    return re.sub(r"[^\wऀ-ॿ]", "", w.lower())

def _proportional(lines, total):
    lens = [max(len(l["tts"]), 1) for l in lines]
    tot, acc, out = sum(lens), 0.0, []
    for n in lens:
        out.append(acc)
        acc += total * n / tot
    return out

def _silences(path):
    """Awaaz mein chhote pause (seconds) - inhi pe line boundaries snap karenge."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "silencedetect=noise=-32dB:d=0.12",
                        "-f", "null", "-"], capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", p.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", p.stderr)]
    return [(a + b) / 2 for a, b in zip(starts, ends)]

def _finish(starts, total):
    """Order sahi, har line kam se kam 0.4s, sab audio ke andar."""
    MIN, fixed, t = 0.4, [], 0.0
    for i, st in enumerate(starts):
        t = min(max(st, t), total - MIN * (len(starts) - i))
        fixed.append(max(t, 0.0))
        t += MIN
    fixed[0] = 0.0
    return list(zip(fixed, fixed[1:] + [total]))

# ------------------------------------------------------------------ engine 1: Gemini TTS
_tts_model = None
def _gemini_tts_model(key):
    global _tts_model
    if _tts_model:
        return _tts_model
    want = cfg()["voice"].get("gemini_model", "auto")
    if want != "auto":
        _tts_model = [want]
        return _tts_model
    r = requests.get(f"{GEMINI}/models", params={"key": key, "pageSize": 200}, timeout=30)
    r.raise_for_status()
    names = [m["name"].split("/", 1)[1] for m in r.json().get("models", []) if "tts" in m["name"]]
    # flash (free tier) pehle, pro (paid) baad mein
    names.sort(key=lambda n: ("pro" in n, "lite" in n, [-float(x) for x in re.findall(r"\d+\.\d+", n)[:1]] or [0]))
    _tts_model = names or ["gemini-3.1-flash-tts-preview"]
    log(f"voice: Gemini TTS models = {', '.join(_tts_model[:3])}")
    return _tts_model

def _gemini_speak(text, out):
    key = env("GEMINI_API_KEY")
    v = cfg()["voice"]
    # sirf audio tag (square brackets) - Gemini ise bolta nahi, bas andaaz badalta hai.
    # Lambi instruction mat do: model use script samajh ke padh deta hai.
    tag = v.get("style_tag", "").strip()
    body = {
        "contents": [{"parts": [{"text": f"{tag} {text}" if tag else text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v.get("gemini_voice", "Puck")}},
                             "languageCode": v.get("language_code", "hi-IN")},   # warna chhoti line pe Bengali/galat bhasha
        },
    }
    from .llm import _post_deadline
    last = None
    for model in _gemini_tts_model(key)[:3]:
        try:
            r = _post_deadline(f"{GEMINI}/models/{model}:generateContent", params={"key": key}, json=body, timeout=60)
        except requests.RequestException as e:
            last = f"{model}: timeout {str(e)[:80]}"
            continue
        if r.status_code == 400 and "languageCode" in r.text and "languageCode" in body["generationConfig"]["speechConfig"]:
            body["generationConfig"]["speechConfig"].pop("languageCode")      # model ne field nahi maana - bina iske dobara
            r = _post_deadline(f"{GEMINI}/models/{model}:generateContent", params={"key": key}, json=body, timeout=60)
        if r.status_code != 200:
            last = f"{model}: {r.status_code} {r.text[:200]}"
            log(f"voice: Gemini TTS {model} -> {r.status_code}")
            continue
        parts = r.json()["candidates"][0]["content"]["parts"]
        data = next((p["inlineData"] for p in parts if "inlineData" in p), None)
        if not data:
            last = f"{model}: no audio"
            continue
        pcm = out.with_suffix(".pcm")
        pcm.write_bytes(base64.b64decode(data["data"]))
        rate = re.search(r"rate=(\d+)", data.get("mimeType", "")) or None
        sr = rate.group(1) if rate else "24000"
        speed = float(v.get("speed", 1.0))
        af = f"atempo={speed}," if abs(speed - 1.0) > 0.01 else ""
        # shuru/end ki khaamoshi + aakhri garbage/click kaato, phir halka fade-in/out (join pe "chat-chat" nahi)
        clean = (f"{af}highpass=f=70,"
                 f"silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.02,areverse,"
                 f"silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.06,areverse,"
                 f"afade=t=in:d=0.02,areverse,afade=t=in:d=0.06,areverse")
        codec = ["-c:a", "pcm_s16le"] if out.suffix == ".wav" else ["-c:a", "libmp3lame", "-q:a", "2"]
        run(["ffmpeg", "-y", "-f", "s16le", "-ar", sr, "-ac", "1", "-i", str(pcm), "-af", clean,
             "-ar", "44100", *codec, str(out)])
        pcm.unlink(missing_ok=True)
        return True
    raise RuntimeError(f"Gemini TTS fail: {last}")

def _trim_tail_burst(path):
    """Gemini TTS kabhi line ke end mein ~0.1-0.2s ki 'cheeerr' (static) jod deta hai: khaamoshi ke BAAD ek chhota
    tez noise. Sirf tab kaato jab woh tukda chhota (<=250ms) AUR static jaisa ho (bahut zyada zero-crossings) -
    asli bola hua shabd kabhi nahi katega. Original .orig.wav mein safe rehta hai."""
    import wave, array, shutil
    orig = path.with_suffix(".orig.wav")
    if not orig.exists():
        shutil.copyfile(path, orig)
    try:
        with wave.open(str(orig), "rb") as w:
            sr, n, ch, sw = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
            if ch != 1 or sw != 2:
                return False
            a = array.array("h", w.readframes(n))
    except Exception:
        return False
    f = int(sr * 0.02)
    frames = [a[s:s + f] for s in range(0, len(a) - f + 1, f)]
    rms = [(sum(x * x for x in seg) / f) ** 0.5 / 32768 for seg in frames]
    zcr = [sum(1 for i in range(1, f) if (seg[i] >= 0) != (seg[i - 1] >= 0)) / f for seg in frames]
    # aakhir se peeche: last >=100ms khaamoshi dhundo; uske baad ka hissa = burst (beech mein chhote dip chalenge)
    k = len(rms) - 1
    while k >= 0 and rms[k] < 0.01:
        k -= 1
    end_burst = k
    gap_end = None
    run_len = 0
    j = end_burst
    while j >= max(0, end_burst - 20):                   # sirf aakhri ~0.4s mein dekho
        if rms[j] < 0.01:
            run_len += 1
            if run_len >= 5:
                gap_end = j + run_len - 1               # khaamoshi ka aakhri frame
                break
        else:
            run_len = 0
        j -= 1
    if end_burst < 0 or gap_end is None:
        return False
    start_burst = gap_end + 1
    loud = [i for i in range(start_burst, end_burst + 1) if rms[i] >= 0.01]
    if not loud or (end_burst - start_burst + 1) * 0.02 > 0.3:
        return False
    bz = sum(zcr[i] for i in loud) / len(loud)
    if bz < 0.17:                                        # static nahi lagta (asli awaaz) - mat chhedo
        return False
    silent = 5
    keep = (start_burst - silent + 3) * f                # khaamoshi ka 60ms rakho
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(a[:keep].tobytes())
    return True

def _gemini_spans(lines, out, total):
    est = _proportional(lines, total)
    pauses = _silences(out)
    starts, used = [0.0], set()
    for b in est[1:]:
        near = [p for p in pauses if abs(p - b) < 1.2 and p not in used]
        if near:
            best = min(near, key=lambda p: abs(p - b))
            used.add(best)
            starts.append(best)
        else:
            starts.append(b)
    return _finish(starts, total)

# ------------------------------------------------------------------ engine 2: Edge-TTS
async def _edge_speak(text, out):
    import edge_tts
    v = cfg()["voice"]
    com = edge_tts.Communicate(text, v["name"], rate=v["rate"], pitch=v["pitch"], boundary="WordBoundary")
    words = []
    with open(out, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append((chunk["offset"] / 1e7, chunk["text"]))
    return words

def _edge_spans(lines, words, total):
    expected = []
    for i, l in enumerate(lines):
        expected += [(i, _norm(w)) for w in l["tts"].split() if _norm(w)]
    first = [None] * len(lines)
    p = matched = 0
    for start, text in words:
        t = _norm(text)
        if not t:
            continue
        for k in range(p, min(p + 4, len(expected))):
            if expected[k][1] == t or expected[k][1].startswith(t) or t.startswith(expected[k][1]):
                if first[expected[k][0]] is None:
                    first[expected[k][0]] = start
                p, matched = k + 1, matched + 1
                break
    if matched < 0.5 * len(expected):
        return _finish(_proportional(lines, total), total)
    for i in range(1, len(first)):
        if first[i] is None:
            first[i] = first[i - 1]
    return _finish([0.0] + first[1:], total)

# ------------------------------------------------------------------ Gemini: har line alag (exact sync)
def _gemini_per_line(lines, folder):
    """Har line alag bolwao -> exact line timings. Phir chhote gap ke saath jodo."""
    import hashlib, json, time
    gap = float(cfg()["voice"].get("line_gap", 0.07))
    v = cfg()["voice"]
    index_f = folder / "index.json"
    index = json.loads(index_f.read_text()) if index_f.exists() else {}
    script_f = folder.parent / "script.json"
    legacy = not index_f.exists()        # purane run ki files (index se pehle bani) - ek baar loop se pehle decide
    parts = []
    for i, l in enumerate(lines):
        out = folder / f"line{i:02d}.wav"          # wav: mp3 joints pe click/pop aata hai
        key = hashlib.md5(f"{l['tts'].strip()}|{v.get('gemini_voice')}|{v.get('speed')}|{v.get('style_tag')}".encode()).hexdigest()
        legacy_ok = (legacy and out.exists() and script_f.exists()
                     and out.stat().st_mtime > script_f.stat().st_mtime)   # purana run, same script
        if out.exists() and (index.get(out.name) == key or legacy_ok):
            parts.append(out)                          # same line pehle bol chuki - quota bachao
            index[out.name] = key
            continue
        for attempt in range(4):
            try:
                _gemini_speak(l["tts"].strip(), out)
                break
            except RuntimeError as e:
                if attempt == 3:
                    raise
                wait = 20 * (attempt + 1)
                log(f"voice: line {i + 1} retry {wait}s baad ({str(e)[:80]})")
                time.sleep(wait)
        parts.append(out)
        index[out.name] = key
        index_f.write_text(json.dumps(index, indent=1))
    index_f.write_text(json.dumps(index, indent=1))
    fixed = sum(1 for p in parts if _trim_tail_burst(p))
    if fixed:
        log(f"voice: {fixed} lines ke end se 'cheeerr' noise kaata")
    durs = [duration(p) for p in parts]
    ins, filt = [], ""
    for i, p in enumerate(parts):
        ins += ["-i", str(p)]
        pad = f",apad=pad_dur={gap}" if i < len(parts) - 1 else ""
        filt += f"[{i}:a]aformat=sample_fmts=s16:sample_rates=44100:channel_layouts=mono{pad}[a{i}];"
    filt += "".join(f"[a{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[out]"
    run(["ffmpeg", "-y", *ins, "-filter_complex", filt, "-map", "[out]", "-c:a", "libmp3lame", "-q:a", "2",
         str(folder / "narration.mp3")])
    spans, t = [], 0.0
    for i, d in enumerate(durs):
        end = t + d + (gap if i < len(durs) - 1 else 0)
        spans.append((t, end))
        t = end
    total = duration(folder / "narration.mp3")
    spans[-1] = (spans[-1][0], total)
    return spans, total

# ------------------------------------------------------------------ main
def make_voice(lines, folder):
    folder.mkdir(parents=True, exist_ok=True)
    text = " ".join(l["tts"].strip() for l in lines)
    out = folder / "narration.mp3"
    engine = cfg()["voice"].get("engine", "gemini")
    if engine == "gemini" and env("GEMINI_API_KEY") and cfg()["voice"].get("per_line", True):
        try:
            spans, total = _gemini_per_line(lines, folder)
            log(f"voice: Gemini TTS har line alag ({cfg()['voice'].get('gemini_voice', 'Puck')}), {total:.1f}s - exact sync")
            return spans
        except Exception as e:
            if not cfg()["voice"].get("fallback_edge", False):
                raise RuntimeError("Gemini awaaz ka aaj ka free quota khatam / busy. Jo lines bani hain woh save hain - "
                                   "baad mein 'resume' chalao (robot wali awaaz se video nahi banayi).") from e
            log(f"voice: Gemini per-line nahi chala ({str(e)[:150]}) -> Edge-TTS backup")
    elif engine == "gemini" and env("GEMINI_API_KEY"):
        try:
            _gemini_speak(text, out)
            total = duration(out)
            log(f"voice: Gemini TTS ({cfg()['voice'].get('gemini_voice', 'Puck')}), {total:.1f}s")
            return _gemini_spans(lines, out, total)
        except Exception as e:
            log(f"voice: Gemini TTS nahi chala ({str(e)[:150]}) -> Edge-TTS backup")
    for attempt in range(3):
        try:
            words = asyncio.run(_edge_speak(text, out))
            break
        except Exception as e:
            if attempt == 2:
                raise RuntimeError(f"Edge-TTS fail: {e}")
    total = duration(out)
    log(f"voice: Edge-TTS, {total:.1f}s")
    return _edge_spans(lines, words, total)
