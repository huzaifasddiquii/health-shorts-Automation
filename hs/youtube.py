"""Step 9: upload to YouTube and schedule it (YouTube Data API, free)."""
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import re
from .core import ROOT, cfg, log

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]
TOKEN = ROOT / "token.json"
SECRET = ROOT / "client_secret.json"

def login():
    flow = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent")
    TOKEN.write_text(creds.to_json())
    print("YouTube login ho gaya ✅ (token.json saved)")

def _service():
    if not TOKEN.exists():
        raise RuntimeError("YouTube login nahi hai. Chalao: python agent.py login")
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not creds.valid:
        creds.refresh(Request())
        TOKEN.write_text(creds.to_json())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)

def logged_in():
    return TOKEN.exists()

def _hashtags(script):
    """Final hashtags: video ke + channel ke fixed, duplicate hata ke, max 8 (YouTube 15+ pe sab ignore karta hai)."""
    out, seen = [], set()
    for h in script.get("hashtags", []) + cfg()["publish"].get("base_hashtags", []):
        h = "#" + re.sub(r"[^\w\u0900-\u097F]", "", h.lstrip("#"))
        if len(h) > 2 and h.lower() not in seen:
            seen.add(h.lower())
            out.append(h)
    return out[:8]

def _title(script, tags):
    t = script["title"].strip()
    if "#shorts" not in t.lower():
        t += " #shorts"
    if t.count("#") < 2 and tags:                       # title mein 1 topic hashtag bhi
        extra = next((h for h in tags if h.lower() not in t.lower() and h.lower() != "#shorts"), None)
        if extra and len(t) + len(extra) + 1 <= 100:
            t = t.replace(" #shorts", f" {extra} #shorts")
    return t[:100]

def upload(video, script, publish_at_iso):
    p = cfg()["publish"]
    tags = _hashtags(script)
    desc = re.sub(r"(\s#[\w\u0900-\u097F]+)+\s*$", "", script["description"].strip())   # purane hashtags hatao
    desc = f"{desc}\n\n{' '.join(tags)}"
    yt = _service()
    body = {
        "snippet": {"title": _title(script, tags), "description": desc[:4900],
                    "tags": script.get("tags", [])[:20], "categoryId": p["category_id"],
                    "defaultLanguage": "hi", "defaultAudioLanguage": "hi"},
        "status": {"privacyStatus": "private", "publishAt": publish_at_iso,
                   "selfDeclaredMadeForKids": p["made_for_kids"],
                   "containsSyntheticMedia": p["contains_synthetic_media"]},
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(video), mimetype="video/mp4", resumable=True, chunksize=8 << 20))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    log(f"youtube: uploaded https://youtu.be/{vid}  (public at {publish_at_iso})")
    if script.get("pinned_comment"):
        try:
            yt.commentThreads().insert(part="snippet", body={"snippet": {"videoId": vid, "topLevelComment":
                                       {"snippet": {"textOriginal": script["pinned_comment"]}}}}).execute()
        except Exception as e:   # comments may be blocked until the video is public - not fatal
            log(f"youtube: comment skip ({str(e)[:120]})")
    return vid
