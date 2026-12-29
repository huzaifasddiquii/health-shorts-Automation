"""Config, paths, state and small helpers shared by every step."""
import json, os, subprocess, datetime as dt
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
EPISODES = DATA / "episodes"
STATE_FILE = DATA / "state.json"
load_dotenv(ROOT / ".env")

_cfg = None
def cfg():
    global _cfg
    if _cfg is None:
        _cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    return _cfg

def env(key):
    v = os.getenv(key, "").strip()
    return v or None

def prompt(name, **kw):
    text = (ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8")
    for k, v in kw.items():
        text = text.replace("{{" + k + "}}", v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, indent=1))
    return text

def log(msg):
    tok = env("TELEGRAM_BOT_TOKEN")
    msg = str(msg).replace(tok, "***") if tok else str(msg)      # bot token kabhi log mein na jaye
    line = f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "agent.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")

# ---------- state ----------
def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"episodes": {}, "topics_done": [], "telegram_offset": 0}

_RANK = {"awaiting_approval": 1, "approved": 2, "rejected": 2, "scheduled": 3}

def save_state(s):
    """make aur tick dono state.json likhte hain - purani copy naya approve/offset mita na de, isliye merge."""
    import fcntl
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "state.lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            disk = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}
        except Exception:
            disk = {}
        s["telegram_offset"] = max(s.get("telegram_offset", 0), disk.get("telegram_offset", 0))
        for k, d in disk.get("episodes", {}).items():
            m = s["episodes"].get(k)
            if m is None:
                s["episodes"][k] = d
            elif m.get("status") == "awaiting_approval" and _RANK.get(d.get("status"), 0) > 1:
                s["episodes"][k] = d
        tmp = STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(STATE_FILE)

def next_episode_id(s):
    n = max([int(k[1:]) for k in s["episodes"]] or [0]) + 1
    return f"e{n:03d}"

# ---------- media ----------
def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed:\n{p.stderr[-1500:]}")
    return p.stdout

def duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)])
    return float(out.strip())
