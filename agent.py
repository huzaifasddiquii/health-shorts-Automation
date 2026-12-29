#!/usr/bin/env python3
"""Health Shorts Agent - free, automatic Hinglish health YouTube Shorts.

  python agent.py check            kya connected hai
  python agent.py make             naya short banao (research -> script -> fact-check -> voice -> clips -> render -> Telegram)
  python agent.py tick             Telegram approvals padho + approved videos upload/schedule karo
  python agent.py list             saare episodes ka status
  python agent.py approve e001     bina Telegram ke approve
  python agent.py reject  e001
  python agent.py resume  e001     beech mein fail hua episode wahin se continue
  python agent.py login            YouTube login (ek baar)
  python agent.py telegram-id      apna Telegram chat id nikalo
  python agent.py schedule         Mac pe roz automatic chalao (launchd)
  python agent.py unschedule
"""
import datetime as dt, json, os, plistlib, shutil, subprocess, sys, time
from zoneinfo import ZoneInfo

from hs.core import ROOT, EPISODES, cfg, env, log, load_state, save_state, next_episode_id

# ------------------------------------------------------------------ make
def _lock():
    """Ek time pe ek hi video bane (2 run saath chale toh dono dheeme aur kharab)."""
    f = ROOT / "data" / "make.lock"
    if f.exists():
        try:
            pid, ts = f.read_text().split()
            os.kill(int(pid), 0)                              # process zinda hai?
            if (dt.datetime.now().timestamp() - float(ts)) < 3 * 3600:
                return None
        except Exception:
            pass
    f.write_text(f"{os.getpid()} {dt.datetime.now().timestamp()}")
    return f

def make(ep=None):
    lock = _lock()
    if lock is None:
        log("make: ek video pehle se ban rahi hai - yeh run skip")
        return
    try:
        _make(ep)
    finally:
        lock.unlink(missing_ok=True)

def _make(ep=None):
    from hs import research, writer, voice, broll, render, telegram, align
    s = load_state()
    if ep is None:
        ep = next_episode_id(s)
        s["episodes"][ep] = {"status": "making", "created": dt.datetime.now().isoformat(timespec="seconds")}
        save_state(s)
    d = EPISODES / ep
    d.mkdir(parents=True, exist_ok=True)
    log(f"===== {ep}: shuru =====")
    try:
        sf = d / "script.json"
        if sf.exists():
            script = json.loads(sf.read_text(encoding="utf-8"))
        else:
            topic = writer.pick_topic(research.find_outliers(), s["topics_done"])
            s = load_state()
            s["topics_done"].append(topic["topic"])        # turant yaad rakho - fail hua toh bhi repeat nahi
            save_state(s)
            script = writer.write_script(topic, research.TRENDING_TAGS)
            script["topic"] = topic
            sf.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
        lines = script["lines"]
        spans = voice.make_voice(lines, d / "voice")
        narration = d / "voice" / "narration.mp3"
        word_times = align.align(lines, narration, spans[-1][1])     # subtitles ko awaaz se sync karo
        if word_times:
            spans = align.spans_from(word_times, spans[-1][1])
        visuals = broll.get_visuals(lines, d / "clips", script.get("characters"))
        blank = sum(1 for k, _ in visuals if k is None)
        if blank and broll.QUOTA_HIT:
            raise RuntimeError(f"Cloudflare quota: {blank}/{len(visuals)} images baaki - jo bani woh save hain, "
                               f"har 20 min khud dobara try hoga (quota aate hi video banegi)")
        if blank > len(visuals) // 2:
            raise RuntimeError(f"{blank}/{len(visuals)} images nahi bani - colour-card video nahi bhejunga")
        video = render.render(script, spans, visuals, d, word_times)
        s = load_state()
        if script["topic"]["topic"] not in s["topics_done"]:
            s["topics_done"].append(script["topic"]["topic"])
        s["episodes"][ep].update(status="awaiting_approval", title=script["title"], video=str(video.relative_to(ROOT)))
        if not cfg()["publish"]["require_approval"]:
            s["episodes"][ep]["status"] = "approved"
        save_state(s)
        if telegram.enabled() and s["episodes"][ep]["status"] == "awaiting_approval":
            telegram.send_for_approval(ep, video, script)
        elif s["episodes"][ep]["status"] == "awaiting_approval":
            log(f"{ep}: video ready -> {video}   approve: python agent.py approve {ep}")
        log(f"===== {ep}: done =====")
    except Exception as e:
        s = load_state()
        s["episodes"][ep]["status"] = "failed"
        s["episodes"][ep]["error"] = str(e)[:500]
        wait = dt.timedelta(hours=1)
        if "quota" in str(e).lower():        # quota ki koshish ginti mein nahi; har 20 min try (jaldi khule toh jaldi bane)
            s["episodes"][ep]["tries"] = max(0, s["episodes"][ep].get("tries", 1) - 1)
            wait = dt.timedelta(minutes=20)
        s["episodes"][ep]["retry_after"] = (dt.datetime.now() + wait).isoformat(timespec="seconds")
        save_state(s)
        log(f"{ep} FAILED: {e}\n   dobara try: python agent.py resume {ep}")
        if "quota" not in str(e).lower():    # quota wala intezaar chupchaap - Telegram pe baar baar 'fail' nahi
            _notify(f"❌ {ep} fail hua: {str(e)[:300]}")
        raise SystemExit(1)

def _after_make_time():
    h, m = map(int, cfg()["schedule"]["make_at"].split(":"))
    now = dt.datetime.now()
    return (now.hour, now.minute) >= (h, m)

def _retry_failed():
    """tick se: fail hui video (jaise image quota) 1 ghante baad apne aap dobara banao, max 3 koshish."""
    if not _after_make_time():
        return
    s = load_state()
    now = dt.datetime.now().isoformat(timespec="seconds")
    for ep, e in sorted(s["episodes"].items()):
        if e["status"] == "failed" and e.get("tries", 0) < 3 and e.get("retry_after", "9999") <= now \
                and e.get("created", "") >= (dt.datetime.now() - dt.timedelta(days=3)).isoformat():
            e["tries"] = e.get("tries", 0) + 1
            e["status"] = "making"
            save_state(s)
            log(f"retry: {ep} dobara bana raha hoon (koshish {e['tries']}/3)")
            try:
                make(ep)
            except SystemExit:
                pass
            return

def daily():
    """Schedule se chalta hai: aaj ki video pehle se bani hai toh kuch mat karo."""
    s = load_state()
    today = dt.date.today().isoformat()
    if not _after_make_time():
        log(f"daily: abhi {dt.datetime.now():%H:%M} - video {cfg()['schedule']['make_at']} ke baad banegi (AI quota tab reset hota hai)")
        return
    # pehle koi adhoori (failed) video ho toh use poora karo - naya topic nahi
    now = dt.datetime.now().isoformat(timespec="seconds")
    failed = [k for k, e in sorted(s["episodes"].items()) if e["status"] == "failed" and e.get("tries", 0) < 3
              and e.get("created", "") >= (dt.datetime.now() - dt.timedelta(days=3)).isoformat()]
    waiting = [k for k in failed if s["episodes"][k].get("retry_after", "") > now]
    if waiting:          # adhoori video baad mein khud retry hogi (tick) - naya topic abhi mat shuru karo
        log(f"daily: {waiting[-1]} retry ka intezaar ({s['episodes'][waiting[-1]]['retry_after']}) - naya topic nahi")
        return
    if failed:
        ep = failed[-1]
        s["episodes"][ep]["tries"] = s["episodes"][ep].get("tries", 0) + 1
        s["episodes"][ep]["status"] = "making"
        save_state(s)
        log(f"daily: {ep} adhoori thi - wahin se resume (koshish {s['episodes'][ep]['tries']}/3)")
        make(ep)
        return
    if any(e.get("created", "").startswith(today) for e in s["episodes"].values()
           if e["status"] not in ("failed", "rejected")):
        log("daily: aaj ki video pehle se bani hai - skip")
        return
    make()

# ------------------------------------------------------------------ publish
def _next_slot(s):
    p = cfg()["publish"]
    tz = ZoneInfo(p["timezone"])
    hh, mm = map(int, p["post_time"].split(":"))
    taken = {e["publish_date"] for e in s["episodes"].values() if e.get("publish_date")}
    day = dt.date.today() + dt.timedelta(days=1)
    if p.get("start_date"):
        day = max(day, dt.date.fromisoformat(p["start_date"]))
    now = dt.datetime.now(tz)
    while True:
        when = dt.datetime.combine(day, dt.time(hh, mm), tz)
        if day.isoformat() not in taken and when > now + dt.timedelta(minutes=30):
            return day.isoformat(), when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        day += dt.timedelta(days=1)

def tick():
    from hs import telegram, youtube
    s = load_state()
    if telegram.enabled():
        pending = {k for k, e in s["episodes"].items() if e["status"] == "awaiting_approval"}
        decisions = {}
        for attempt in range(3):         # internet ka jhatka (connection reset) - turant 2 baar aur try
            try:
                decisions, s["telegram_offset"] = telegram.poll(s.get("telegram_offset", 0), pending)
                break
            except Exception as ex:
                if attempt == 2:
                    log(f"tick: Telegram check fail 3 baar ({str(ex)[:80]}) - 5 min baad dobara")
                else:
                    time.sleep(10 * (attempt + 1))
        for ep, a in decisions.items():
            if ep in s["episodes"] and s["episodes"][ep]["status"] == "awaiting_approval":
                s["episodes"][ep]["status"] = "approved" if a == "ok" else "rejected"
                log(f"{ep}: {s['episodes'][ep]['status']} (Telegram)")
        save_state(s)
    if not youtube.logged_in():
        return
    for ep, e in sorted(s["episodes"].items()):
        if e["status"] != "approved":
            continue
        day, iso = _next_slot(s)
        script = json.loads((EPISODES / ep / "script.json").read_text(encoding="utf-8"))
        try:
            vid = youtube.upload(ROOT / e["video"], script, iso)
        except Exception as ex:
            log(f"{ep}: upload fail - {ex}")
            msg = str(ex)[:300]
            if e.get("upload_error") != msg:         # same error ka message sirf ek baar (har 5 min spam nahi)
                e["upload_error"] = msg
                save_state(s)
                hint = ("\n👉 YouTube login expire ho gaya. Terminal mein chalao: python agent.py login"
                        if "invalid_grant" in msg else "")
                _notify(f"⚠️ {ep} upload fail: {msg}{hint}")
            continue
        e.update(status="scheduled", youtube_id=vid, publish_date=day, publish_at=iso)
        save_state(s)
        shutil.rmtree(EPISODES / ep / "work", ignore_errors=True)
        shutil.rmtree(EPISODES / ep / "clips", ignore_errors=True)
        _notify(f"🚀 {ep} upload ho gaya: https://youtu.be/{vid}\nPublic: {day} {cfg()['publish']['post_time']} IST")
    _retry_failed()

def set_status(ep, status):
    s = load_state()
    if ep not in s["episodes"]:
        raise SystemExit(f"{ep} nahi mila")
    s["episodes"][ep]["status"] = status
    save_state(s)
    print(f"{ep} -> {status}")

def _notify(text):
    try:
        from hs import telegram
        telegram.notify(text)
    except Exception:
        pass

# ------------------------------------------------------------------ info
def check():
    ok = lambda b: "✅" if b else "❌"
    print(f"{ok(shutil.which('ffmpeg'))} ffmpeg            (brew install ffmpeg)")
    print(f"{ok(env('GEMINI_API_KEY'))} GEMINI_API_KEY    (script likhne ke liye - zaroori)")
    print(f"{ok(env('GROQ_API_KEY'))} GROQ_API_KEY      (backup AI - optional)")
    print(f"{ok(env('CF_ACCOUNT_ID') and env('CF_API_TOKEN'))} CF_ACCOUNT_ID + CF_API_TOKEN (free AI cartoon images - zaroori)")
    print(f"{ok(env('PIXABAY_API_KEY') or env('PEXELS_API_KEY'))} PIXABAY/PEXELS key (stock videos - optional backup)")
    print(f"{ok(env('YT_API_KEY'))} YT_API_KEY        (trending research - optional)")
    from hs import telegram, youtube
    print(f"{ok(telegram.enabled())} Telegram          (phone approval - optional)")
    print(f"{ok((ROOT / 'client_secret.json').exists())} client_secret.json (YouTube upload)")
    print(f"{ok(youtube.logged_in())} YouTube login     (python agent.py login)")
    music = list((ROOT / 'assets' / 'music').glob('*.mp3'))
    print(f"{ok(music)} Background music  ({len(music)} files in assets/music - optional)")

def insta_caption(ep):
    """Instagram caption print karo + Telegram pe bhejo (manual Reel upload ke liye)."""
    from hs import telegram
    script = json.loads((EPISODES / ep / "script.json").read_text(encoding="utf-8"))
    text = telegram.insta_caption(script)
    print(text)
    if telegram.enabled():
        telegram._api("sendMessage", data={"chat_id": telegram._chat(), "parse_mode": "HTML",
                      "text": f"📸 Instagram caption ({ep}):\n\n<pre>{telegram._esc(text)}</pre>"[:4000]})
        print("\nTelegram pe bhi bhej diya ✅")

def list_eps():
    s = load_state()
    if not s["episodes"]:
        print("Abhi koi episode nahi. Chalao: python agent.py make")
    for ep, e in sorted(s["episodes"].items()):
        extra = f"https://youtu.be/{e['youtube_id']} @ {e.get('publish_date')}" if e.get("youtube_id") else e.get("error", "")
        print(f"{ep}  {e['status']:<18} {e.get('title', '')[:50]:<50} {extra}")

def telegram_id():
    from hs import telegram
    if not env("TELEGRAM_BOT_TOKEN"):
        raise SystemExit("Pehle .env mein TELEGRAM_BOT_TOKEN daalo, phir bot ko Telegram pe koi bhi message bhejo.")
    cid, name = telegram.find_chat_id()
    print(f"TELEGRAM_CHAT_ID={cid}" if cid else "Bot ko pehle Telegram pe 'hi' bhejo, phir dobara chalao.")

# ------------------------------------------------------------------ schedule (macOS)
LA = os.path.expanduser("~/Library/LaunchAgents")
JOBS = {"com.healthshorts.make": "daily", "com.healthshorts.tick": "tick"}

def schedule():
    if sys.platform != "darwin":
        raise SystemExit("Yeh command Mac ke liye hai. Linux pe cron use karo (README dekho).")
    os.makedirs(LA, exist_ok=True)
    sc = cfg()["schedule"]
    hh, mm = map(int, sc["make_at"].split(":"))
    path = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
    for label, cmd in JOBS.items():
        # Desktop/Documents/Downloads macOS-protected hain: launchd wahan log nahi likh sakta (error 78).
        # Isliye logs ~/Library/Logs/healthshorts mein; folder ka kaam python khud karta hai (Full Disk Access).
        logs = os.path.expanduser("~/Library/Logs/healthshorts")
        os.makedirs(logs, exist_ok=True)
        plist = {"Label": label, "ProgramArguments": [sys.executable, str(ROOT / "agent.py"), cmd],
                 "EnvironmentVariables": {"PATH": path},
                 "StandardOutPath": os.path.join(logs, f"{cmd}.out.log"),
                 "StandardErrorPath": os.path.join(logs, f"{cmd}.err.log")}
        if cmd == "daily":
            plist["StartCalendarInterval"] = {"Hour": hh, "Minute": mm}
            plist["RunAtLoad"] = True      # laptop on/login hote hi bhi check: aaj ki video bani? nahi toh banao
        else:
            plist["StartInterval"] = int(sc["tick_every_minutes"]) * 60
        f = os.path.join(LA, f"{label}.plist")
        (ROOT / "data").mkdir(exist_ok=True)
        with open(f, "wb") as fh:
            plistlib.dump(plist, fh)
        subprocess.run(["launchctl", "unload", f], capture_output=True)
        subprocess.run(["launchctl", "load", f], check=True)
    print(f"✅ Scheduled: roz {sc['make_at']} pe naya short (laptop baad mein on hua toh tab), "
          f"har {sc['tick_every_minutes']} min pe approval/upload check.")
    print("   Din mein ek hi video banegi. Band karne ke liye: python agent.py unschedule")

def unschedule():
    for label in JOBS:
        f = os.path.join(LA, f"{label}.plist")
        if os.path.exists(f):
            subprocess.run(["launchctl", "unload", f], capture_output=True)
            os.remove(f)
    print("Schedule hata diya.")

# ------------------------------------------------------------------ main
if __name__ == "__main__":
    os.chdir(ROOT)
    a = sys.argv[1:] or ["help"]
    cmd = a[0]
    if cmd == "make": make()
    elif cmd == "resume" and len(a) > 1: make(a[1])
    elif cmd == "daily": daily()
    elif cmd == "tick": tick()
    elif cmd == "approve" and len(a) > 1: set_status(a[1], "approved")
    elif cmd == "reject" and len(a) > 1: set_status(a[1], "rejected")
    elif cmd == "list": list_eps()
    elif cmd == "caption" and len(a) > 1: insta_caption(a[1])
    elif cmd == "check": check()
    elif cmd == "login":
        from hs import youtube; youtube.login()
    elif cmd == "telegram-id": telegram_id()
    elif cmd == "schedule": schedule()
    elif cmd == "unschedule": unschedule()
    else: print(__doc__)
