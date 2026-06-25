# 🎙️ Julie — Desktop Voice Assistant

A Siri-style voice assistant for Windows 11, built in Python. Say a wake word, and Julie pops up a floating animated UI, listens, and acts — launching apps, controlling system settings, managing timers, controlling smart home devices, playing Spotify, and answering general questions through an LLM.

> Built as a personal project to explore voice interaction design, multithreaded desktop apps, and integrating multiple third-party APIs into one cohesive assistant.

---

## ✨ Features

- **Hands-free wake word** — "Hey Jarvis" out of the box, or train your own custom phrase (e.g. "Hey Julie") — fully offline, no API key required ([OpenWakeWord](https://github.com/dscripka/openWakeWord))
- **Animated floating UI** — a frameless, draggable popup with a reactive orb visualizer that changes color and motion based on assistant state (idle / listening / thinking / speaking)
- **System control** — open apps and websites, web search, volume, screen brightness, lock/sleep/shutdown/restart
- **Voice-activated timers** — natural language durations ("set a timer for 1 hour 30 minutes"), with live countdown in the UI and desktop notifications
- **Smart home control** — turn devices on/off, set brightness, toggle — via the Home Assistant REST API (compatible with Hue, IKEA, TP-Link, Shelly, and 1000+ other integrations)
- **Spotify voice control** — search and play any song, pause/resume, skip, shuffle, "what's playing"
- **General Q&A** — anything that isn't a recognized command is routed to an LLM (Claude or Gemini, configurable)
- **Runs quietly in the system tray** and launches automatically on Windows startup

---

## 🏗️ Architecture

```
main.py              Entry point — tray icon, autostart, thread orchestration
wake_word.py          Offline wake word detection (OpenWakeWord)
ui_popup.py           Animated CustomTkinter popup (orb visualizer)
assistant_core.py     Command router: STT/TTS, system controls, LLM fallback
modules/
  ├─ timer_module.py     Voice-activated timers
  ├─ smart_home.py       Home Assistant integration
  └─ spotify_module.py   Spotify Web API integration
```

The app runs three concurrent threads coordinated through a shared `queue.Queue`:
1. **Wake word thread** — continuously listens to the mic for the trigger phrase
2. **Command thread** — spun up per-interaction to handle STT → routing → TTS (blocking I/O off the UI thread)
3. **UI thread** — the Tkinter main loop, polling the event queue to animate the popup without blocking on audio

---

## 🛠️ Tech Stack

| Layer | Tool |
|---|---|
| Wake word detection | [OpenWakeWord](https://github.com/dscripka/openWakeWord) (ONNX) |
| Speech-to-text | `SpeechRecognition` (Google Web Speech API) |
| Text-to-speech | `pyttsx3` |
| Desktop UI | `customtkinter` + raw `tkinter.Canvas` for the animated orb |
| LLM | Anthropic Claude / Google Gemini (configurable) |
| Smart home | Home Assistant REST API |
| Music | Spotify Web API via `spotipy` |
| System tray | `pystray` |
| Windows controls | `pycaw` (volume), `screen-brightness-control`, `winreg` (autostart) |

---

## 🚀 Setup

See **[SETUP_GUIDE.md](SETUP_GUIDE.md)** for full step-by-step installation, including:
- Python 3.11 environment setup
- Training a custom wake word
- Connecting Home Assistant
- Connecting Spotify
- Setting your LLM API key

Quick start:
```bash
git clone https://github.com/your-username/julie-voice-assistant.git
cd julie-voice-assistant
pip install -r requirements.txt
cp config.example.json config.json   # then fill in your own keys
python main.py
```

---

## 🗣️ Example Commands

```
"open chrome"                          → launches Chrome
"search for pepperoni pizza recipe"    → opens a Google search
"set a timer for 25 minutes"           → starts a countdown
"turn on the living room light"        → smart home control
"play Blinding Lights"                 → Spotify playback
"what's the capital of Malaysia"       → routed to the LLM
```

---

## 📌 Notes & Limitations

- Windows 11 (64-bit) only — relies on `winreg`, `pycaw`, and Windows-specific shutdown/lock commands
- Spotify playback control requires Spotify Premium and an already-open Spotify client
- Smart home features require a running Home Assistant instance
- Config containing API keys/tokens is intentionally excluded from version control — see `config.example.json`

---

## 📄 License

MIT — see [LICENSE](LICENSE).
