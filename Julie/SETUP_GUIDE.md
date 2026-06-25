# 🎙️ Julie Voice Assistant — Setup Guide

> A Siri-like voice assistant for Windows 11. Wake her with a spoken phrase.

---

## ✅ What You Need

| Requirement | Details |
|---|---|
| **OS** | Windows 10 / 11 (64-bit) |
| **Python** | **3.11 exactly** — newer versions (3.13/3.14) break PyAudio and other native packages. [Download 3.11.9](https://www.python.org/downloads/release/python-3119/) |
| **Microphone** | Default input device is used automatically |
| **Internet** | Required for speech recognition + LLM calls |
| **LLM API key** | Anthropic ([console.anthropic.com](https://console.anthropic.com/)) or Google Gemini ([aistudio.google.com](https://aistudio.google.com/)) |

Wake word detection (OpenWakeWord) needs **no account or API key** — it runs fully offline.

---

## 🚀 Installation

### Step 1 — Install Python 3.11
Download: https://www.python.org/downloads/release/python-3119/ → **Windows installer (64-bit)**
> ⚠️ Check **"Add Python to PATH"** during install.

Verify:
```
python --version
```
Should print `Python 3.11.9`. If it says `python was not found`, use the Windows launcher instead for every command below:
```
py -3.11 --version
```

---

### Step 2 — Install PyAudio first (it's finicky on Windows)
```
pip install pyaudio
```
If that fails with a build error (`portaudio.h not found`), you are very likely still on Python 3.13/3.14 — go back to Step 1 and install 3.11.

---

### Step 3 — Install everything else
```
pip install -r requirements.txt
```

---

### Step 4 — Set up your config file
```
copy config.example.json config.json
```
Open `config.json` and fill in your own keys (see sections below). **Never commit `config.json`** — it's already in `.gitignore`.

---

### Step 5 — Set your LLM API key as an environment variable

**Anthropic (default):**
1. Get a key from https://console.anthropic.com/
2. Press **Win + S** → search "environment variables" → Edit environment variables for your account
3. New variable:
   - Name: `ANTHROPIC_API_KEY`
   - Value: paste your key directly — no extra quotes or formatting, just the raw string (e.g. `sk-ant-api03-...`)
4. Restart your terminal

**Using Gemini instead?**
```
pip install google-genai
```
Set `GEMINI_API_KEY` the same way, and in `config.json` set:
```json
"ai": { "provider": "gemini" }
```

---

### Step 6 — Run Julie
```
py -3.11 main.py
```
On first launch you'll see `[Autostart] Added to Windows startup` and Julie will minimize to your system tray.

---

## 🗣️ Wake Word Setup (OpenWakeWord)

No account needed — models download automatically the first time you run the app (~50MB, one-time).

**Default behavior:** say **"Hey Jarvis"** to wake Julie (built-in model).

**Training a custom wake word (e.g. "Hey Julie"):**
1. Follow the guide at https://github.com/dscripka/openWakeWord under "Custom Verification Models" / training notebooks
2. Record a short set of samples of yourself saying the phrase
3. This produces a `.onnx` model file
4. Place it anywhere in your project folder and reference it in `config.json`:
   ```json
   "wake_word": {
     "model_paths": ["hey_julie.onnx"],
     "threshold": 0.5
   }
   ```
5. Lower the `threshold` (e.g. `0.4`) if it's not detecting reliably; raise it (e.g. `0.6`) if it triggers too often.

---

## 🏠 Smart Home Setup (Optional — Home Assistant)

1. In Home Assistant: **Settings → Profile → Long-lived access tokens → Create token**
2. In `config.json`:
   ```json
   "smart_home": {
     "home_assistant_url": "http://YOUR-HA-IP:8123",
     "home_assistant_token": "your-token-here",
     "devices": {
       "living room light": "light.living_room",
       "tv": "media_player.living_room_tv"
     }
   }
   ```
3. Find entity IDs under **Settings → Devices & Services → Entities** in Home Assistant.

No Home Assistant setup? Just leave this section as-is — everything else still works.

---

## 🎵 Spotify Setup (Optional)

1. Create a free app at https://developer.spotify.com/dashboard
2. In the app's **Settings**, set the Redirect URI to **exactly**:
   ```
   http://localhost:8888/callback
   ```
   (no trailing slash, no `https`) — this must match `config.json` exactly or you'll get a `redirect_uri: Not matching configuration` error.
3. Copy your **Client ID** and **Client Secret** into `config.json`:
   ```json
   "spotify": {
     "client_id": "...",
     "client_secret": "...",
     "redirect_uri": "http://localhost:8888/callback"
   }
   ```
4. **Open Spotify on your PC before using voice playback commands** — the API needs an active device to send playback to.
5. First run will open a browser asking you to approve access — this happens once; a `.cache` token file is saved locally afterward (already gitignored).

> Spotify Premium is required for playback control (play/pause/skip). Free tier can still use "what's playing".

---

## 🗣️ Voice Commands Reference

### Apps & Web
| Say... | Does... |
|---|---|
| `open notepad` / `open chrome` / `open spotify` | Launches the app |
| `open youtube` | Opens in browser |
| `search for pepperoni pizza recipe` | Google search |

### System Controls
| Say... | Does... |
|---|---|
| `volume 60` | Set volume to 60% |
| `volume up` / `volume down` | Adjust ±15% |
| `mute` | Mutes audio |
| `brightness 80` | Set screen brightness |
| `lock my pc` | Locks screen |
| `sleep` | Sleep mode |
| `shutdown` / `restart` | Power controls (10s delay) |
| `cancel shutdown` | Cancels pending shutdown |

### Timers
| Say... | Does... |
|---|---|
| `set a timer for 5 minutes` | Creates a timer |
| `set a timer for 1 hour 30 minutes` | Multi-unit duration |
| `how much time is left` | Check status |
| `cancel timer` / `cancel all timers` | Cancel |

### Smart Home
| Say... | Does... |
|---|---|
| `turn on the living room light` | Turns it on |
| `set the bedroom light to 50 percent` | Brightness |
| `dim the lights` | Sets to 30% |
| `what devices do I have` | Lists configured devices |

### Spotify
| Say... | Does... |
|---|---|
| `play Blinding Lights` | Searches & plays |
| `pause` / `resume` | Playback control |
| `next song` / `previous song` | Skip |
| `shuffle on` / `shuffle off` | Toggle shuffle |
| `what's playing` | Current track info |

### General Questions
Anything unmatched is sent to the LLM — e.g. *"what's the capital of Malaysia"*, *"how do I cook pasta"*.

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| `python was not found` | Use `py -3.11 main.py` instead |
| PyAudio fails to build (`portaudio.h` error) | You're on the wrong Python version — must be 3.11 |
| `ModuleNotFoundError: No module named 'modules'` | Missing `modules/__init__.py` — confirm the file exists (it's an empty file, but required) |
| Wake word not detecting | Lower `threshold` in `config.json` (try 0.4) |
| Long voice commands get cut off mid-sentence | Already tuned via `pause_threshold = 1.5` in `assistant_core.py` — increase further if needed |
| Spotify `redirect_uri: Not matching configuration` | The URI in the Spotify dashboard must exactly match `config.json` — delete the local `.cache` file and retry |
| AI not responding | Check your `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` is set and your terminal was restarted after setting it |
| Smart home not responding | Check Home Assistant URL/token and that entity IDs match exactly |
| `invalid color name` Tkinter error | Already fixed in this version — Tkinter doesn't support 8-digit alpha hex colors |

---

## 📁 Project Structure

```
julie/
├── main.py                 ← Run this to start Julie
├── wake_word.py             ← Offline wake word detection
├── ui_popup.py              ← Floating animated popup
├── assistant_core.py        ← Command routing + LLM + TTS/STT
├── config.example.json      ← Template config (commit this)
├── config.json              ← Your real config (gitignored — never commit)
├── requirements.txt
├── .gitignore
├── LICENSE
├── README.md
└── modules/
    ├── __init__.py
    ├── timer_module.py
    ├── smart_home.py
    └── spotify_module.py
```
