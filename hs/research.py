"""Step 1: find health Shorts that are doing unusually well right now (YouTube Data API, free quota)."""
import collections, datetime as dt, re, statistics
import requests
from .core import cfg, env, log

API = "https://www.googleapis.com/youtube/v3"

def _secs(iso):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 9999
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s

TRENDING_TAGS = []   # find_outliers() bharta hai: is niche ke trending videos ke hashtags

def _collect_tags(items):
    c = collections.Counter()
    for v in items:
        sn = v["snippet"]
        text = f"{sn.get('title', '')} {sn.get('description', '')}"
        for h in set(t.lower() for t in re.findall(r"#[\w\u0900-\u097F]+", text)):
            c[h] += 1
    skip = {"#shorts", "#short", "#viral", "#trending", "#ytshorts", "#youtubeshorts", "#viralshorts", "#fyp"}
    return [h for h, n in c.most_common(40) if h not in skip and n >= 2][:15]

def find_outliers():
    rc = cfg()["research"]
    key = env("YT_API_KEY")
    if not rc.get("enabled") or not key:
        log("research: skipped (YT_API_KEY nahi hai) - AI khud topic sochega")
        return []
    after = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=rc["days"])).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = []
    for q in rc["searches"]:
        r = requests.get(f"{API}/search", params={
            "key": key, "q": q, "part": "id", "type": "video", "videoDuration": "short",
            "order": "viewCount", "publishedAfter": after, "maxResults": rc["per_search"],
            "relevanceLanguage": "hi", "regionCode": "IN"}, timeout=30)
        if r.status_code != 200:
            log(f"research: search '{q}' failed {r.status_code}")
            continue
        ids += [i["id"]["videoId"] for i in r.json().get("items", [])]
    ids = list(dict.fromkeys(ids))
    vids, items = [], []
    for i in range(0, len(ids), 50):
        r = requests.get(f"{API}/videos", params={"key": key, "id": ",".join(ids[i:i + 50]),
                                                  "part": "snippet,statistics,contentDetails"}, timeout=30)
        for v in r.json().get("items", []):
            items.append(v)
            if _secs(v["contentDetails"]["duration"]) > 180:
                continue
            vids.append({"title": v["snippet"]["title"], "channel": v["snippet"]["channelTitle"],
                         "views": int(v["statistics"].get("viewCount", 0))})
    TRENDING_TAGS[:] = _collect_tags(items)
    if TRENDING_TAGS:
        log(f"research: trending hashtags = {' '.join(TRENDING_TAGS[:10])}")
    if not vids:
        return []
    med = statistics.median(v["views"] for v in vids) or 1
    out = [dict(v, multiple=round(v["views"] / med, 1)) for v in vids if v["views"] >= rc["outlier_multiple"] * med]
    out.sort(key=lambda v: v["views"], reverse=True)
    log(f"research: {len(vids)} shorts dekhe, {len(out)} outliers (median {med:,.0f} views)")
    return out[:25]
