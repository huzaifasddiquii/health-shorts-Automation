# Telegram approve debug: webhook laga hai? updates kahan ja rahe hain?
import os, json, requests
from dotenv import load_dotenv
load_dotenv(".env", override=True)
T = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
B = f"https://api.telegram.org/bot{T}"
print("webhook:", requests.get(f"{B}/getWebhookInfo", timeout=30).json().get("result"))
r = requests.get(f"{B}/getUpdates", params={"timeout": 0}, timeout=30).json()
print("ok:", r.get("ok"), "| updates:", len(r.get("result", [])), r.get("description", ""))
for u in r.get("result", [])[-5:]:
    cq = u.get("callback_query")
    print(u["update_id"], "callback:" if cq else "message:", (cq or {}).get("data"), (u.get("message") or {}).get("text"))
