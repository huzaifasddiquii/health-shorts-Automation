"""Step 7: visuals + voice + music + animated captions -> 1080x1920 MP4 (FFmpeg).

- AI images par smooth Ken-Burns zoom/pan (har line alag direction)
- har scene ke beech soft crossfade transition
- poori narration ek continuous track (koi atak nahi)
"""
import os, random, re
from pathlib import Path
from .core import ROOT, cfg, run, duration, log

CARD_COLORS = ["#1b998b", "#2d3047", "#e84855", "#3a86ff", "#8338ec", "#ff8c42"]
FONT = "Poppins ExtraBold"
XF = 0.35                                  # transition length (seconds)
MOVES = ["in", "out", "left", "right", "up"]

def _ts(t):
    h, rem = divmod(max(t, 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"

def _clean(text):
    return re.sub(r"[{}\\]", "", text).replace("\n", " ").strip()

def _chunks(caption, n):
    words = caption.split()
    return [" ".join(words[i:i + n]) for i in range(0, len(words), n)] or [caption]

def build_ass(script, spans, path, total, word_times=None):
    v = cfg()["video"]
    W, H = v["width"], v["height"]
    cs = int(v.get("caption_size", 62))
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{FONT},{cs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,5,2,2,80,80,300,1
Style: Hot,{FONT},{cs},&H0000E5FF,&H0000E5FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,5,2,2,80,80,300,1
Style: Hook,{FONT},84,&H00000000,&H00000000,&H0000E5FF,&H0000E5FF,-1,0,0,0,100,100,0,0,3,18,0,8,80,80,260,1
Style: Small,{FONT},34,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,0,2,60,60,90,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    n = v["caption_words_per_chunk"]
    for li, (line, (s, e)) in enumerate(zip(script["lines"], spans) if v.get("captions", True) else []):
        words = _clean(line["caption"]).split()
        parts = _chunks(" ".join(words), n)
        wt = (word_times or [None] * len(spans))[li]
        if wt:
            # caption ke word k ko awaaz ke us hisse se jodo jahan line ka utna hissa bola gaya
            starts, k = [], 0
            for p in parts:
                idx = min(int(k * len(wt) / max(len(words), 1)), len(wt) - 1)
                starts.append(max(wt[idx], s))
                k += len(p.split())
            starts = [max(a, b) for a, b in zip(starts, [s] + starts[:-1])]
            times = list(zip(starts, starts[1:] + [e]))
        else:
            tot = sum(len(p) for p in parts) or 1
            times, ct = [], s
            for p in parts:
                pd = (e - s) * len(p) / tot
                times.append((ct, ct + pd))
                ct += pd
        for p, (a, b) in zip(parts, times):
            if b - a < 0.05:
                continue
            cw = p.upper().split()
            if not v.get("karaoke", True):
                pop = r"{\fscx70\fscy70\t(0,90,\fscx100\fscy100)}"
                ev.append(f"Dialogue: 1,{_ts(a)},{_ts(b)},Cap,,0,0,0,,{pop}{' '.join(cw)}")
                continue
            # word-by-word: jo shabd bola ja raha hai woh peela + thoda bada (pop)
            wl = [len(w) + 2 for w in cw]
            tot_w, ct = sum(wl), a
            for wi, w in enumerate(cw):
                wa = ct
                wb = b if wi == len(cw) - 1 else ct + (b - a) * wl[wi] / tot_w
                ct = wb
                txt = []
                for k, x in enumerate(cw):
                    if k == wi:
                        txt.append(r"{\c&H0000E5FF&\fscx118\fscy118\t(0,80,\fscx112\fscy112)}" + x + r"{\r}")
                    else:
                        txt.append(x)
                intro = r"{\fscx80\fscy80\t(0,90,\fscx100\fscy100)}" if wi == 0 else ""
                ev.append(f"Dialogue: 1,{_ts(wa)},{_ts(wb)},Cap,,0,0,0,,{intro}{' '.join(txt)}")
    hook = _clean(script.get("hook_text", ""))
    if hook:
        ev.append(f"Dialogue: 2,{_ts(0)},{_ts(min(3.0, total))},Hook,,0,0,0,,{{\\fad(0,250)}}{hook.upper()}")
    small = " • ".join(x for x in (_clean(v.get("disclaimer", "")), _clean(cfg()["channel"].get("handle", ""))) if x)
    if small:
        ev.append(f"Dialogue: 0,{_ts(0)},{_ts(total)},Small,,0,0,0,,{small}")
    path.write_text(head + "\n".join(ev) + "\n", encoding="utf-8")

def _sfx_plan(script, spans, total):
    """(sound, kab, volume): shuru mein pop, har scene change pe whoosh, chillane/shock pe boing,
    fact/tip pe ding, aakhri CTA pe pop. Awaaz ke neeche halke."""
    plan = [("pop", 0.0, 0.5)]
    host = ((cfg().get("host") or {}).get("name") or "").lower()
    for i, (line, (s, e)) in enumerate(zip(script["lines"], spans)):
        cap = line.get("caption", "").lower()
        if re.search(r"chilla|chikh|roya|bachao|arre|baap re|aag|panic|shock", cap):
            plan.append(("boing", s + 0.15, 0.30))
        elif re.search(r"research|study|\d|tip|zaroor", cap) or (host and host in cap and i not in (0, len(spans) - 1)):
            plan.append(("ding", s + 0.1, 0.25))
    if spans:
        plan.append(("pop", spans[-1][0] + 0.05, 0.45))
    return [(n, a, vol) for n, a, vol in plan if a < total - 0.2]

def _kenburns(move, frames, W, H):
    """Smooth zoom/pan: image ko 2x bada karke dheere dheere move karo (jitter nahi hota)."""
    z0, z1 = (1.0, 1.18) if move != "out" else (1.18, 1.0)
    z = f"{z0}+({z1}-{z0})*on/{frames}"
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if move == "left":
        z, cx = "1.15", f"(iw-iw/zoom)*(1-on/{frames})"
    elif move == "right":
        z, cx = "1.15", f"(iw-iw/zoom)*on/{frames}"
    elif move == "up":
        z, cy = "1.15", f"(ih-ih/zoom)*(1-on/{frames})"
    return (f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
            f"zoompan=z='{z}':x='{cx}':y='{cy}':d={frames}:s={W}x{H}:fps={cfg()['video']['fps']}")

def _segment(kind, path, dur, out, i):
    v = cfg()["video"]
    W, H, fps = v["width"], v["height"], v["fps"]
    look = f"fps={fps},eq=brightness=-0.05:saturation=1.12,setsar=1,format=yuv420p"
    if kind == "video":
        cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(path), "-t", f"{dur:.3f}",
               "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},{look}"]
    elif kind == "image":
        frames = max(int(dur * fps) + 1, 2)
        cmd = ["ffmpeg", "-y", "-loop", "1", "-i", str(path), "-t", f"{dur:.3f}",
               "-vf", f"{_kenburns(MOVES[i % len(MOVES)], frames, W, H)},{look}"]
    else:
        color = CARD_COLORS[i % len(CARD_COLORS)]
        cmd = ["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c={color}:s={W}x{H}:d={dur:.3f}:r={fps}", "-vf", look]
    run(cmd + ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-g", str(fps), str(out)])

def render(script, spans, visuals, ep_dir, word_times=None):
    ep_dir = Path(ep_dir)
    work = ep_dir / "work"
    work.mkdir(parents=True, exist_ok=True)
    narration = ep_dir / "voice" / "narration.mp3"
    total = duration(narration)
    lens = [e - s for s, e in spans]
    n = len(lens)
    # 1) scenes (har scene thoda lamba, taaki crossfade overlap ho sake)
    segs = []
    for i, ((kind, path), d) in enumerate(zip(visuals, lens)):
        out = work / f"seg{i:02d}.mp4"
        _segment(kind, path, d + XF + 0.05, out, i)
        segs.append(out)
    # 2) crossfades: scene i+1 exactly line i+1 ke start pe aata hai
    ins = []
    for s in segs:
        ins += ["-i", str(s)]
    if n == 1:
        filt, last = "[0:v]null[vx]", "vx"
    else:
        filt, prev, offset = "", "0:v", 0.0
        for i in range(1, n):
            offset += lens[i - 1]
            tag = f"x{i}"
            filt += f"[{prev}][{i}:v]xfade=transition=fade:duration={XF}:offset={max(offset - XF / 2, 0.01):.3f}[{tag}];"
            prev = tag
        filt, last = filt.rstrip(";"), prev
    run(["ffmpeg", "-y", *ins, "-filter_complex", filt, "-map", f"[{last}]", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", str(work / "video.mp4")])
    # 3) captions
    build_ass(script, spans, work / "subs.ass", total, word_times)
    # 4) final mix (music optional, voice ke peeche dheemi)
    v = cfg()["video"]
    music = sorted((ROOT / "assets" / "music").glob("*.mp3")) + sorted((ROOT / "assets" / "music").glob("*.m4a"))
    fonts = os.path.relpath(ROOT / "assets" / "fonts", work).replace(" ", r"\ ")
    cmd = ["ffmpeg", "-y", "-i", "video.mp4", "-i", str(narration.resolve())]
    mix_in, idx, afilt = ["[n]"], 2, "[1:a]volume=1.0[n];"
    if music and v.get("music_volume", 0) > 0:
        cmd += ["-stream_loop", "-1", "-i", str(random.choice(music))]
        afilt += f"[{idx}:a]volume={v['music_volume']},afade=t=out:st={max(total - 1.5, 0):.2f}:d=1.5[m];"
        mix_in.append("[m]")
        idx += 1
    for name, at, vol in _sfx_plan(script, spans, total) if v.get("sfx", True) else []:
        f = ROOT / "assets" / "sfx" / f"{name}.wav"
        if not f.exists():
            continue
        cmd += ["-i", str(f)]
        ms = int(at * 1000)
        afilt += f"[{idx}:a]volume={vol},adelay={ms}|{ms}[s{idx}];"
        mix_in.append(f"[s{idx}]")
        idx += 1
    if len(mix_in) > 1:
        afilt += f"{''.join(mix_in)}amix=inputs={len(mix_in)}:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5[a]"
    else:
        afilt = "[1:a]loudnorm=I=-14:TP=-1.5[a]"
    final = ep_dir / "short.mp4"
    cmd += ["-filter_complex", f"[0:v]subtitles=subs.ass:fontsdir={fonts}[v];{afilt}",
            "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}",
            "-movflags", "+faststart", str(final.resolve())]
    cwd = os.getcwd()
    try:
        os.chdir(work)
        run(cmd)
    finally:
        os.chdir(cwd)
    log(f"render: {final.name} ready ({duration(final):.1f}s)")
    return final
