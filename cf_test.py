# Cloudflare test: chhoti si 1 image (bahut kam quota) - batata hai asli error kya hai
import os, json, requests
from dotenv import load_dotenv
load_dotenv(".env", override=True)
acc, tok = os.getenv("CF_ACCOUNT_ID", "").strip(), os.getenv("CF_API_TOKEN", "").strip()
print("account:", acc, "| token:", tok[:6] + "..." + tok[-4:] if tok else "MISSING")
h = {"Authorization": f"Bearer {tok}"}
r = requests.get(f"https://api.cloudflare.com/client/v4/user/tokens/verify", headers=h, timeout=30)
print("token verify:", r.status_code, r.json().get("result", r.json().get("errors")))
r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                  headers=h, json={"prompt": "a yellow lemon", "steps": 2}, timeout=120)
j = r.json()
print("schnell:", r.status_code, "OK image mili" if (j.get("result") or {}).get("image") else json.dumps(j)[:400])
