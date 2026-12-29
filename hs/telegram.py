"""Step 8: send the finished Short to your phone with Approve / Reject buttons (Telegram bot, free)."""
import json
import requests
from .core import env, log

def _api(method, **kw):
    token = env("TELEGRAM_BOT_TOKEN")
    r = requests.post(f"https://api.telegram.org/bot{token}/{method}", timeout=300, **kw)
    r.raise_for_status()
    return r.json()["result"]

def _chat():
    """.env mein chat id ke saath kuch aur likha ho (jaise naam) toh sirf number lo."""
    import re
    return re.sub(r"[^0-9-]", "", env("TELEGRAM_CHAT_ID") or "")

def enabled():
    return bool(env("TELEGRAM_BOT_TOKEN") and _chat())

def send_for_approval(ep, video, script):
    fc = script.get("factcheck", {})
    minors = [i for i in fc.get("issues", []) if i.get("severity") == "minor"]
    caption = (f"🎬 {ep}: {script['title']}\n\n"
               f"✅ Fact-check: {fc.get('verdict', '?')} (confidence {fc.get('confidence', '?')})"
               + (f"\n⚠️ Minor notes: " + "; ".join(i.get('problem', '') for i in minors[:3]) if minors else "")
               + "\n\nSources: " + ", ".join(s.get("name", "") for s in script.get("sources", []))[:400])
    caption += "\n\n👉 Button na chale toh bas \"ok\" likh ke bhejo"
    kb = {"inline_keyboard": [[{"text": "✅ Approve", "callback_data": f"ok:{ep}"},
                               {"text": "❌ Reject", "callback_data": f"no:{ep}"}]]}
    with open(video, "rb") as f:
        from .core import cfg, duration
        v = cfg()["video"]
        _api("sendVideo", data={"chat_id": _chat(), "caption": caption[:1000],
                                "width": v["width"], "height": v["height"], "duration": int(duration(video)),
                                "supports_streaming": "true", "reply_markup": json.dumps(kb)},
             files={"video": f})
    log(f"telegram: {ep} bheja approval ke liye")
    try:
        ig = insta_caption(script)
        _api("sendMessage", data={"chat_id": _chat(), "parse_mode": "HTML",
                                  "text": f"📸 Instagram caption ({ep}) - tap karke copy karo:\n\n<pre>{_esc(ig)}</pre>"[:4000]})
    except Exception as e:
        log(f"telegram: insta caption skip - {e}")

def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def insta_caption(script):
    """Trendy Instagram caption: AI wala ig_caption (ya title+description se banao) + handle + 5 hashtags."""
    import re
    from .core import cfg
    c = cfg()
    body = (script.get("ig_caption") or "").strip()
    if not body:                                    # purani scripts ke liye fallback
        hook = re.sub(r"\s*#\w+", "", script.get("title", "")).strip()
        desc = script.get("description", "").split("\n\n")[0].strip()
        q = script.get("pinned_comment", "").strip()
        body = "\n\n".join(x for x in [hook, desc, "Save karo 📌 aur us dost ko bhejo jise yeh sunna chahiye 👇", q] if x)
    body = re.sub(r"(\s*#[\w\u0900-\u097F]+)+\s*$", "", body)
    tags, seen = [], set()
    for h in script.get("hashtags", []) + c.get("instagram", {}).get("base_hashtags", ["#healthtips", "#healthtipsinhindi", "#reels"]):
        h = "#" + re.sub(r"[^\w\u0900-\u097F]", "", h.lstrip("#"))
        if len(h) > 2 and h.lower() not in seen and h.lower() not in ("#shorts", "#hindi"):
            seen.add(h.lower()); tags.append(h)
    host = c.get("host", {}).get("name", "")
    follow = f"Roz ek health fact {host} ke saath 🍋 Follow karo!" if host else "Roz ek health fact 🍋 Follow karo!"
    note = "⚠️ Sirf jaankari ke liye, medical advice nahi."
    return f"{body}\n\n{follow}\n{note}\n\n{' '.join(tags[:5])}"

_YES = r"(ok|okk|okay|approve|approved|haan|ha|han|yes|done|\u2705|\U0001F44D)"
_NO = r"(no|nahi|nhi|reject|rejected|\u274C)"

def poll(offset, pending=None):
    """Returns (decisions {ep: 'ok'|'no'}, new_offset). pending = episodes jo abhi approval ke liye ruke hain.
    Button ke saath text reply bhi chalta hai: 'ok' / 'ok e028' / 'no e028'."""
    import re
    from .core import log
    out = {}
    pend = sorted(pending or [])
    ups = _api("getUpdates", data={"offset": offset, "timeout": 20,
                                   "allowed_updates": '["callback_query","message"]'})
    for u in ups:
        offset = u["update_id"] + 1
        cq, msg = u.get("callback_query"), u.get("message")
        if cq:
            chat = str(cq.get("message", {}).get("chat", {}).get("id"))
            if chat != str(_chat()):
                log(f"telegram: button doosre chat ({chat}) se aaya - ignore")
                continue
            action, ep = cq["data"].split(":", 1)
            if pending is not None and ep not in pending:
                log(f"telegram: {ep} ka button dabaya, par {ep} approval ke liye pending nahi hai - ignore")
                _safe("answerCallbackQuery", data={"callback_query_id": cq["id"], "show_alert": "true",
                                                   "text": f"⚠️ {ep} purani video hai (pending nahi). Sabse naye message ka button dabao."})
                continue
            _safe("answerCallbackQuery", data={"callback_query_id": cq["id"],
                                              "text": f"✅ {ep} approved! 5 min mein upload 🚀" if action == "ok" else f"❌ {ep} rejected"})
            src = "button"
        elif msg and msg.get("text"):
            if str(msg["chat"]["id"]) != str(_chat()):
                continue
            t = msg["text"].strip().lower()
            m = re.fullmatch(rf"/?(?:{_YES}|{_NO})\s*(e\d{{3}})?[.!]*", t)
            if not m:
                continue
            action = "ok" if m.group(1) else "no"
            ep = m.group(3) or (pend[-1] if pend else None)
            if not ep or (pending is not None and ep not in pending):
                _safe("sendMessage", data={"chat_id": _chat(), "text": "⚠️ Abhi koi video approval ke liye pending nahi hai."
                                           if not pend else f"⚠️ {ep} pending nahi hai. Pending: {', '.join(pend)}"})
                continue
            src = "text"
        else:
            continue
        out[ep] = action
        log(f"telegram: {ep} -> {'APPROVE' if action == 'ok' else 'REJECT'} {src} mila")
        try:
            notify(f"✅ {ep} approve ho gaya - 5 min mein YouTube pe schedule hoga" if action == "ok" else f"❌ {ep} reject kar diya")
        except Exception:
            pass
    return out, offset

def _safe(method, **kw):
    """Button ka jawab (popup) - fail ho (purana button) toh koi baat nahi, approval phir bhi gine."""
    try:
        return _api(method, **kw)
    except Exception as e:
        from .core import log
        log(f"telegram: {method} skip ({str(e)[:60]})")

def notify(text):
    if enabled():
        _api("sendMessage", data={"chat_id": _chat(), "text": text[:4000]})

def find_chat_id():
    ups = _api("getUpdates")
    for u in reversed(ups):
        m = u.get("message")
        if m:
            return m["chat"]["id"], m["chat"].get("first_name", "")
    return None, None
