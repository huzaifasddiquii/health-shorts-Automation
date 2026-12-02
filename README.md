# 🩺🎬 Health Shorts Automation

**A fully automatic YouTube Shorts factory for fun, Hinglish health videos, and it is 100% FREE.**

Every day it picks a fresh health topic, writes a funny story in which your body's organs are cartoon characters
(*Brain Babu, Petu Lal, Liver Lalit…*), fact-checks it, records a natural Hinglish voice-over, generates
Pixar-style images, edits everything into a vertical Short with synced subtitles, sends it to your phone for approval,
and uploads and schedules it on YouTube.

> ### 💸 Completely free: no single charge
> Every service used here runs on a **free tier**: no credit card, no subscription, no paid API.
> **Honest note:** the videos may not look like a professional animation studio made them (images get a smooth
> camera motion; the characters themselves don't move). But they cost **₹0 / $0** to make. 🙌

---

## ✨ What it does

```
 Trending health Shorts (YouTube API)          ← research + trending hashtags
        ↓
 New topic (never repeats an old one)          ← Gemini / Groq
        ↓
 Funny organ-character story script            ← Hinglish, simple & clear
        ↓
 Medical fact-check (rewrites up to 2x)        ← blocks myths & unsafe claims
        ↓
 Natural Hinglish voice, line by line          ← Gemini TTS (exact subtitle sync)
        ↓
 Pixar-style AI image per scene                ← Cloudflare Workers AI (FLUX)
        ↓
 1080×1920 video: smooth zoom/pan, crossfades,
 synced captions, disclaimer, your @handle     ← FFmpeg
        ↓
 Telegram: [✅ Approve] [❌ Reject] on your phone
        ↓
 YouTube upload + scheduled for 7 PM           ← YouTube Data API
```

## 🆓 Free services used

| Job | Service | Free limit (approx.) | Key needed |
|---|---|---|---|
| Script + fact-check | [Google Gemini API](https://aistudio.google.com/apikey) | free tier | `GEMINI_API_KEY` |
| Backup AI | [Groq](https://console.groq.com/keys) | free tier | `GROQ_API_KEY` |
| Voice-over | Gemini TTS | free tier (~1 video/day comfortably) | same Gemini key |
| Images | [Cloudflare Workers AI](https://dash.cloudflare.com) (FLUX schnell) | 10,000 neurons/day ≈ 100 images | `CF_ACCOUNT_ID`, `CF_API_TOKEN` |
| Video editing | FFmpeg | unlimited, runs on your Mac | — |
| Approval | Telegram bot | unlimited | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` |
| Upload | YouTube Data API | free daily quota | `client_secret.json` |
| Research (optional) | YouTube Data API | free daily quota | `YT_API_KEY` |
| Backup voice | Microsoft Edge TTS | unlimited | — |

Free tiers can change. Check each provider's page if something stops working.

---

## 🖥️ Requirements

- A Mac (tested on **Apple Silicon M1**). Linux works for everything except the `schedule` command (use cron).
- Python **3.10+**
- **FFmpeg with libass** (for subtitles): `ffmpeg-full` from Homebrew
- A YouTube channel, a Google account and a Telegram account

---

## 🚀 Setup (one time, ~30 minutes)

### 1. Get the code
```bash
git clone https://github.com/<your-username>/health-shorts-Automation.git
cd health-shorts-Automation
```

### 2. Install FFmpeg (with subtitle support)
```bash
brew install ffmpeg-full
brew unlink ffmpeg 2>/dev/null; brew link ffmpeg-full
ffmpeg -hide_banner -filters | grep subtitles     # must print a line
```

### 3. Python environment
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 4. Fill in your free keys
```bash
open -e .env
```
| Key | How to get it |
|---|---|
| `GEMINI_API_KEY` | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) → **Create API key** |
| `CF_ACCOUNT_ID` | Sign up at [dash.cloudflare.com](https://dash.cloudflare.com). The long ID in the dashboard URL (`dash.cloudflare.com/<ACCOUNT_ID>/home`) |
| `CF_API_TOKEN` | Cloudflare → **AI → Workers AI → Use REST API → Create a Workers AI API Token** |
| `GROQ_API_KEY` | [console.groq.com/keys](https://console.groq.com/keys) → **Create API Key** |
| `TELEGRAM_BOT_TOKEN` | Telegram → **@BotFather** → `/newbot` → copy the token |
| `TELEGRAM_CHAT_ID` | Open **your new bot** (not BotFather!) → **Start** → send `hi` → run `python agent.py telegram-id` |
| `YT_API_KEY` *(optional)* | Google Cloud → **Credentials → Create credentials → API key** |

> ⚠️ After editing `.env`, **quit TextEdit (Cmd + Q)**. If an old TextEdit window saves over the file, your keys get wiped.

### 5. YouTube upload access (Google Cloud)
1. [console.cloud.google.com](https://console.cloud.google.com) → create/select a project.
2. Search **YouTube Data API v3** → **Enable**.
3. **OAuth consent screen** → Get started → app name, your email → Audience **External** → Create.
4. **Audience → Test users → Add users** → your channel's Gmail.
5. **Clients → Create client → Desktop app** → **Download JSON**.
6. Save that file in this folder as **`client_secret.json`**.
7. Log in:
   ```bash
   python agent.py login
   ```
   You'll see *"Google hasn't verified this app"*. That's expected for your own app → **Continue** → allow.

### 6. Make it yours: `config.yaml`
```yaml
channel:
  name: "Your Channel"
  handle: "@yourhandle"          # shown at the bottom of every video
voice:
  gemini_voice: "Puck"           # Puck / Fenrir (male), Aoede / Kore (female)
  speed: 1.08
publish:
  post_time: "19:00"             # daily publish time
schedule:
  make_at: "10:15"               # daily creation time
```

### 7. Test
```bash
python agent.py check     # everything should be ✅
python agent.py make      # makes your first Short (3-5 min)
open data/episodes/e001/short.mp4
```

### 8. Go automatic
```bash
python agent.py schedule
```
Done. From now on, all you do is **open your laptop and tap ✅ Approve on Telegram.**

---

## 🧾 All commands

| Command | What it does |
|---|---|
| `python agent.py check` | Shows which keys/tools are set up (✅/❌) |
| `python agent.py make` | Makes a new Short right now |
| `python agent.py daily` | Makes today's Short **only if** none was made today (used by the schedule) |
| `python agent.py resume e003` | Continues a failed/old episode from where it stopped (reuses finished voice lines & images) |
| `python agent.py list` | All episodes with status and YouTube links |
| `python agent.py caption e004` | Ready Instagram caption for that episode (printed + sent on Telegram) |
| `python agent.py approve e003` | Approve without Telegram |
| `python agent.py reject e003` | Reject an episode |
| `python agent.py tick` | Reads Telegram approvals and uploads approved videos |
| `python agent.py login` | YouTube login (one time; again if it expires) |
| `python agent.py telegram-id` | Finds your Telegram chat ID |
| `python agent.py schedule` | Turns on daily automation (macOS launchd) |
| `python agent.py unschedule` | Turns it off |

Logs: `data/agent.log` · Videos: `data/episodes/eXXX/short.mp4`

---

## ⏰ How the daily automation works

- **10:15 AM** (`make_at`): a new Short is made. If your laptop was off, it's made **as soon as you turn it on / log in**.
- **One video per day:** restarting the laptop won't create duplicates.
- **Every 5 minutes** (`tick_every_minutes`): checks Telegram approvals and uploads approved videos.
- Each approved video is scheduled for the **next free day at 7 PM** (`post_time`).
- Keep the lid open for the 3–5 minutes it takes to make a video.

---

## 🛡️ Built-in safety & quality checks

- **Medical fact-check:** a second AI pass checks every claim against mainstream medical consensus (WHO/ICMR/NIH/NHS).
  Myths are only allowed as *myth-busting*. Videos with major issues are never made.
- **No repeated topics:** every new topic is compared with all old ones (including Hinglish synonyms like *chai = tea,
  nashta = breakfast*). Similar topics are rejected automatically.
- **Disclaimer** on every video and in every description: *"Sirf jaankari ke liye • Doctor se salah zaroor lein"*.
- **Human approval** before anything goes public (`require_approval: true`).
- **Smart hashtags:** topic + trending + your fixed tags, kept under YouTube's limits.
- **Resilient AI:** if Gemini is busy it tries other Gemini models, then Groq, then waits and retries.
- **No robot voice:** if the Gemini voice quota runs out, it stops (and tells you on Telegram) instead of using a robotic voice. Run `resume` later.

---

## 📁 Project structure

```
health-shorts-Automation/
├── agent.py              # CLI: make / resume / tick / schedule …
├── config.yaml           # all settings (channel, voice, style, schedule)
├── .env.example          # list of free keys → copy to .env
├── requirements.txt
├── hs/
│   ├── research.py       # trending health Shorts + hashtags (YouTube API)
│   ├── writer.py         # topic → story script → medical fact-check → no-repeat check
│   ├── llm.py            # Gemini + Groq with fallbacks and retries
│   ├── voice.py          # Gemini TTS line-by-line (exact sync), Edge-TTS backup
│   ├── broll.py          # Cloudflare FLUX images (+ Pixabay/Pexels backup)
│   ├── render.py         # FFmpeg: Ken-Burns motion, crossfades, captions, music
│   ├── align.py          # optional Whisper subtitle alignment (off by default)
│   ├── telegram.py       # approval buttons on your phone
│   ├── youtube.py        # upload + schedule + hashtags
│   └── core.py           # config, state, helpers
├── prompts/              # edit these to change the writing style (no coding needed)
│   ├── system.md         # channel voice + health safety rules
│   ├── topic.md          # how topics are chosen
│   ├── script.md         # the organ-character story format
│   └── factcheck.md      # the medical fact-checker
└── assets/
    ├── fonts/            # Poppins ExtraBold (OFL)
    └── music/            # put royalty-free .mp3 files here (optional)
```

---

## 🔧 Troubleshooting

| Problem | Fix |
|---|---|
| `Gemini 503 … high demand` | Normal at busy hours. It automatically tries other models, then Groq. Add `GROQ_API_KEY`. |
| `Gemini TTS … 429` | Daily free voice quota used up (usually from many test runs). Wait until tomorrow → `python agent.py resume eXXX`. |
| `visuals: 0 AI images` | Check `CF_ACCOUNT_ID` / `CF_API_TOKEN` in `.env` (`python agent.py check`). |
| `.env` keys disappeared | An old TextEdit window saved over the file. Re-add the keys, then quit TextEdit. |
| Uploaded video stays **Private** | New Google projects upload as private until Google's free [API audit](https://support.google.com/youtube/contact/yt_api_form). Until then, make it public in YouTube Studio. |
| YouTube login expires every 7 days | Your OAuth app is in *Testing*. Run `python agent.py login` again, or add a homepage + privacy policy URL in Google Cloud → Branding and click **Publish app**. |
| Telegram `telegram-id` finds nothing | You messaged @BotFather. Open **your own bot**, press Start, send `hi`. |
| No subtitles in video | Your FFmpeg lacks libass → install `ffmpeg-full` (step 2). |

---

## ⚠️ Important notes

- **Health content responsibility:** AI fact-checking is a filter, not a guarantee. **Always watch the video before approving.**
  This project does not give medical advice.
- **YouTube policies:** YouTube does not monetize mass-produced, template-only content ("inauthentic content").
  Keep your own creative input: your characters, your topic choices, your approval, replies to comments.
- **Secrets:** `.env`, `client_secret.json` and `token.json` are in `.gitignore`. Never upload them.
- **Music:** only use music you have the rights to (e.g. YouTube Studio → Audio Library).

---

## 🗺️ Ideas for later

- Instagram Reels auto-upload (for now: download the video from Telegram and post it manually - a ready Instagram caption is sent on Telegram with every video)
- Moving characters with an image-to-video model (paid, ~₹70/video)
- Automatic background-music picker

---

## 📜 License

MIT © 2026 [Mohd Huzaifa Siddiqui](https://github.com/huzaifasddiquii). Use it, fork it, build your own channel. A ⭐ would be nice!
