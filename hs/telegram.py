"""Step 8: send the finished Short to your phone with Approve / Reject buttons (Telegram bot, free)."""
import json
import requests
from .core import env, log

def _api(method, **kw):
    token = env("TELEGRAM_BOT_TOKEN")
    r = requests.post(f"https://api.telegram.org/bot{token}/{method}", timeout=300, **kw)
    r.raise_for_status()
    return r.json()["result"]

def enabled():
    return bool(env("TELEGRAM_BOT_TOKEN") and env("TELEGRAM_CHAT_ID"))

def send_for_approval(ep, video, script):
    fc = script.get("factcheck", {})
    minors = [i for i in fc.get("issues", []) if i.get("severity") == "minor"]
    caption = (f"🎬 {ep}: {script['title']}\n\n"
               f"✅ Fact-check: {fc.get('verdict', '?')} (confidence {fc.get('confidence', '?')})"
               + (f"\n⚠️ Minor notes: " + "; ".join(i.get('problem', '') for i in minors[:3]) if minors else "")
               + "\n\nSources: " + ", ".join(s.get("name", "") for s in script.get("sources", []))[:400])
    kb = {"inline_keyboard": [[{"text": "✅ Approve", "callback_data": f"ok:{ep}"},
                               {"text": "❌ Reject", "callback_data": f"no:{ep}"}]]}
    with open(video, "rb") as f:
        from .core import cfg, duration
        v = cfg()["video"]
        _api("sendVideo", data={"chat_id": env("TELEGRAM_CHAT_ID"), "caption": caption[:1000],
                                "width": v["width"], "height": v["height"], "duration": int(duration(video)),
                                "supports_streaming": "true", "reply_markup": json.dumps(kb)},
             files={"video": f})
    log(f"telegram: {ep} bheja approval ke liye")

def poll(offset, pending=None):
    """Returns (decisions {ep: 'ok'|'no'}, new_offset). pending = episodes jo abhi approval ke liye ruke hain."""
    from .core import log
    out = {}
    for u in _api("getUpdates", data={"offset": offset, "timeout": 0, "allowed_updates": '["callback_query"]'}):
        offset = u["update_id"] + 1
        cq = u.get("callback_query")
        if not cq or str(cq["message"]["chat"]["id"]) != str(env("TELEGRAM_CHAT_ID")):
            continue
        action, ep = cq["data"].split(":", 1)
        if pending is not None and ep not in pending:
            log(f"telegram: {ep} ka button dabaya, par {ep} approval ke liye pending nahi hai - ignore")
            _api("answerCallbackQuery", data={"callback_query_id": cq["id"], "show_alert": "true",
                                              "text": f"⚠️ {ep} purani video hai (pending nahi). Sabse naye message ka button dabao."})
            continue
        out[ep] = action
        log(f"telegram: {ep} -> {'APPROVE' if action == 'ok' else 'REJECT'} button mila")
        _api("answerCallbackQuery", data={"callback_query_id": cq["id"],
                                          "text": f"✅ {ep} approved! 5 min mein upload 🚀" if action == "ok" else f"❌ {ep} rejected"})
        notify(f"✅ {ep} approve ho gaya - upload ho raha hai" if action == "ok" else f"❌ {ep} reject kar diya")
    return out, offset

def notify(text):
    if enabled():
        _api("sendMessage", data={"chat_id": env("TELEGRAM_CHAT_ID"), "text": text[:4000]})

def find_chat_id():
    ups = _api("getUpdates")
    for u in reversed(ups):
        m = u.get("message")
        if m:
            return m["chat"]["id"], m["chat"].get("first_name", "")
    return None, None
