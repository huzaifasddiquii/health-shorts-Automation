# Free image ke doosre raaste test karo: Gemini image models (tumhari GEMINI_API_KEY se)
import os, base64, requests
from dotenv import load_dotenv
load_dotenv(".env", override=True)
k = os.getenv("GEMINI_API_KEY", "").strip()
B = "https://generativelanguage.googleapis.com/v1beta"
ms = requests.get(f"{B}/models", params={"key": k, "pageSize": 200}, timeout=30).json().get("models", [])
cands = [m["name"] for m in ms if "image" in m["name"] and "generateContent" in m.get("supportedGenerationMethods", [])]
imagen = [m["name"] for m in ms if "imagen" in m["name"]]
print("gemini image models:", cands)
print("imagen models:", imagen)
for name in cands:
    r = requests.post(f"{B}/{name}:generateContent", params={"key": k}, timeout=120, json={
        "contents": [{"parts": [{"text": "Cute Pixar style 3D cartoon yellow lemon doctor with round glasses, vertical 9:16"}]}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}})
    j = r.json()
    img = None
    for c in j.get("candidates", []):
        for p in c.get("content", {}).get("parts", []):
            if "inlineData" in p:
                img = p["inlineData"]["data"]
    if img:
        open("test_gemini.png", "wb").write(base64.b64decode(img))
        print(name, "=> OK image mili (test_gemini.png)")
    else:
        print(name, "=>", r.status_code, str(j.get("error", j))[:200])
