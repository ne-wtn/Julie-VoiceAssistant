"""
assistant_core.py — Core command processor
───────────────────────────────────────────
Handles voice commands: apps, web, volume, brightness, power,
timers, smart home, Spotify, and AI questions (Claude or Gemini).
"""

import os
import re
import subprocess
import webbrowser

import pyttsx3
import speech_recognition as sr


# ──────────────────────────────────────────
# APP & SITE MAPS — edit these to add your own
# ──────────────────────────────────────────

APP_MAP = {
    "notepad":               "notepad.exe",
    "calculator":            "calc.exe",
    "paint":                 "mspaint.exe",
    "file explorer":         "explorer.exe",
    "task manager":          "taskmgr.exe",
    "settings":              "ms-settings:",
    "chrome":                r"%PROGRAMFILES%\Google\Chrome\Application\chrome.exe",
    "firefox":               r"%PROGRAMFILES%\Mozilla Firefox\firefox.exe",
    "edge":                  r"%PROGRAMFILES(X86)%\Microsoft\Edge\Application\msedge.exe",
    "vs code":               r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe",
    "visual studio code":    r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe",
    "spotify":               r"%APPDATA%\Spotify\Spotify.exe",
    "discord":               r"%LOCALAPPDATA%\Discord\Update.exe",
    "word":                  r"%PROGRAMFILES%\Microsoft Office\root\Office16\WINWORD.EXE",
    "excel":                 r"%PROGRAMFILES%\Microsoft Office\root\Office16\EXCEL.EXE",
    "powerpoint":            r"%PROGRAMFILES%\Microsoft Office\root\Office16\POWERPNT.EXE",
    "steam":                 r"%PROGRAMFILES(X86)%\Steam\steam.exe",
    "vlc":                   r"%PROGRAMFILES%\VideoLAN\VLC\vlc.exe",
}

SITE_MAP = {
    "youtube":    "https://www.youtube.com",
    "gmail":      "https://mail.google.com",
    "github":     "https://www.github.com",
    "reddit":     "https://www.reddit.com",
    "twitter":    "https://www.twitter.com",
    "x":          "https://www.x.com",
    "facebook":   "https://www.facebook.com",
    "instagram":  "https://www.instagram.com",
    "netflix":    "https://www.netflix.com",
    "wikipedia":  "https://www.wikipedia.org",
    "amazon":     "https://www.amazon.com",
}


class AssistantCore:

    def __init__(self, config: dict = None, timer_module=None, smart_home_module=None,
                 spotify_module=None, on_state_change=None):
        """
        config            — config.json dict
        timer_module      — TimerModule instance
        smart_home_module — SmartHomeModule instance
        spotify_module     — SpotifyModule instance
        on_state_change    — callback(state, status_text, transcript) to update UI
        """
        self.config = config or {}
        self.timer_module = timer_module
        self.smart_home = smart_home_module
        self.spotify = spotify_module
        self.on_state_change = on_state_change or (lambda *a: None)
        self._setup_voice()
        self._setup_stt()
        self._setup_ai()

    # ──────────────────────────────────────────
    # SETUP
    # ──────────────────────────────────────────

    def _setup_voice(self):
        self.engine = pyttsx3.init()
        voice_cfg = self.config.get("voice", {})
        self.engine.setProperty("rate",   voice_cfg.get("rate",   165))
        self.engine.setProperty("volume", voice_cfg.get("volume", 1.0))
        voices = self.engine.getProperty("voices")
        idx = voice_cfg.get("voice_index", 0)
        if voices and 0 <= idx < len(voices):
            self.engine.setProperty("voice", voices[idx].id)

    def _setup_stt(self):
        self.recognizer = sr.Recognizer()
        # Tuned so longer spoken phrases aren't cut off mid-sentence
        self.recognizer.pause_threshold = 1.5
        self.recognizer.non_speaking_duration = 0.8
        self.recognizer.energy_threshold = 300
        self.recognizer.dynamic_energy_threshold = True

    def _setup_ai(self):
        """Supports either Anthropic (Claude) or Google (Gemini) — pick via config."""
        self.ai_provider = self.config.get("ai", {}).get("provider", "anthropic")

        if self.ai_provider == "gemini":
            from google import genai
            self.ai_client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY", ""))
        else:
            import anthropic
            self.ai_client = anthropic.Anthropic()

    # ──────────────────────────────────────────
    # SPEAK / LISTEN
    # ──────────────────────────────────────────

    def speak(self, text: str):
        print(f"  🤖 Julie: {text}")
        self.on_state_change("speaking", text, "")
        self.engine.say(text)
        self.engine.runAndWait()
        self.on_state_change("idle", "Say the wake word...", "")

    def listen(self) -> str:
        """Listen from the default microphone, return text or empty string."""
        self.on_state_change("listening", "Listening...", "")
        with sr.Microphone() as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=0.3)
            try:
                audio = self.recognizer.listen(source, timeout=6, phrase_time_limit=20)
                self.on_state_change("thinking", "Thinking...", "")
                text = self.recognizer.recognize_google(audio).lower()
                print(f"  👤 You: \"{text}\"")
                self.on_state_change("thinking", "Thinking...", text)
                return text
            except sr.WaitTimeoutError:
                self.on_state_change("idle", "Say the wake word...", "")
                return ""
            except sr.UnknownValueError:
                self.speak("Sorry, I didn't catch that.")
                return ""
            except sr.RequestError:
                self.speak("Speech recognition is unavailable. Check your internet.")
                return ""

    # ──────────────────────────────────────────
    # MAIN ENTRY POINT
    # ──────────────────────────────────────────

    def run_command_cycle(self):
        """Listen once and process whatever the user says."""
        command = self.listen()
        if command:
            self.process(command)

    def process(self, command: str):
        """Route a voice command to the right handler."""
        if not command:
            return

        if command.strip() in ["hello", "hi", "hey", "hello there"]:
            name = self.config.get("assistant_name", "Julie")
            self.speak(f"Hi! I'm {name}. How can I help?")
            return

        if any(w in command for w in ["goodbye", "bye", "exit", "quit", "stop listening", "go to sleep"]):
            self.speak("Going to sleep. Say the wake word to wake me.")
            return

        if any(w in command for w in ["shutdown", "shut down", "restart", "reboot",
                                       "sleep", "hibernate", "lock", "cancel shutdown"]):
            if self._handle_power(command):
                return

        if any(w in command for w in ["volume", "mute", "turn up", "turn down"]):
            if self._handle_volume(command):
                return

        if "brightness" in command:
            if self._handle_brightness(command):
                return

        if self.timer_module and self.timer_module.is_timer_command(command):
            if self.timer_module.handle(command):
                return

        if self.smart_home and self.smart_home.is_smart_home_command(command):
            if self.smart_home.handle(command):
                return

        if self.spotify and self.spotify.is_spotify_command(command):
            if self.spotify.handle(command):
                return

        if any(w in command for w in ["search for", "search", "google"]):
            if self._web_search(command):
                return

        if any(w in command for w in ["open", "launch", "start", "run"]):
            if self._open_site(command):
                return
            if self._launch_app(command):
                return

        self._ask_ai(command)

    # ──────────────────────────────────────────
    # HANDLERS
    # ──────────────────────────────────────────

    def _launch_app(self, command: str) -> bool:
        for name, path in APP_MAP.items():
            if name in command:
                try:
                    subprocess.Popen(os.path.expandvars(path), shell=True)
                    self.speak(f"Opening {name}.")
                except Exception:
                    self.speak(f"I couldn't open {name}.")
                return True
        return False

    def _open_site(self, command: str) -> bool:
        for site, url in SITE_MAP.items():
            if site in command:
                webbrowser.open(url)
                self.speak(f"Opening {site}.")
                return True
        return False

    def _web_search(self, command: str) -> bool:
        query = command.replace("search for", "").replace("google", "").replace("search", "").strip()
        if query:
            webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
            self.speak(f"Searching for {query}.")
            return True
        return False

    # ── Volume ──────────────────────────────
    def _handle_volume(self, command: str) -> bool:
        try:
            from ctypes import POINTER, cast
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            devices = AudioUtilities.GetSpeakers()
            iface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            vol = cast(iface, POINTER(IAudioEndpointVolume))

            def get():  return int(vol.GetMasterVolumeLevelScalar() * 100)
            def set_(v): vol.SetMasterVolumeLevelScalar(max(0, min(100, v)) / 100.0, None)

            if "mute" in command:
                set_(0); self.speak("Muted.")
            elif "max volume" in command:
                set_(100); self.speak("Volume at maximum.")
            elif "volume up" in command or "turn up" in command:
                set_(get() + 15); self.speak("Volume up.")
            elif "volume down" in command or "turn down" in command:
                set_(get() - 15); self.speak("Volume down.")
            else:
                m = re.search(r"volume\s+(?:to\s+)?(\d+)", command)
                if m:
                    set_(int(m.group(1))); self.speak(f"Volume set to {m.group(1)}.")
                else:
                    return False
            return True
        except ImportError:
            self.speak("Volume control requires pycaw. Run: pip install pycaw")
            return True

    # ── Brightness ──────────────────────────
    def _handle_brightness(self, command: str) -> bool:
        try:
            import screen_brightness_control as sbc
            if "brightness up" in command:
                sbc.set_brightness(min(100, sbc.get_brightness(display=0) + 15))
                self.speak("Brightness increased.")
            elif "brightness down" in command:
                sbc.set_brightness(max(0, sbc.get_brightness(display=0) - 15))
                self.speak("Brightness decreased.")
            else:
                m = re.search(r"brightness\s+(?:to\s+)?(\d+)", command)
                if m:
                    sbc.set_brightness(max(0, min(100, int(m.group(1)))))
                    self.speak(f"Brightness set to {m.group(1)}.")
                else:
                    return False
            return True
        except ImportError:
            self.speak("Brightness control requires screen-brightness-control.")
            return True

    # ── Power ────────────────────────────────
    def _handle_power(self, command: str) -> bool:
        if "cancel shutdown" in command:
            os.system("shutdown /a"); self.speak("Shutdown cancelled.")
        elif "shutdown" in command or "shut down" in command:
            self.speak("Shutting down in 10 seconds. Say cancel shutdown to abort.")
            os.system("shutdown /s /t 10")
        elif "restart" in command or "reboot" in command:
            self.speak("Restarting in 10 seconds."); os.system("shutdown /r /t 10")
        elif "sleep" in command or "hibernate" in command:
            self.speak("Going to sleep."); os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
        elif "lock" in command:
            self.speak("Locking."); os.system("rundll32.exe user32.dll,LockWorkStation")
        else:
            return False
        return True

    # ── AI ───────────────────────────────────
    def _ask_ai(self, question: str):
        self.on_state_change("thinking", "Thinking...", question)
        system_prompt = (
            f"You are {self.config.get('assistant_name', 'Julie')}, a friendly voice "
            "assistant on a Windows PC. Give SHORT, natural spoken answers — 1 to 3 "
            "sentences only. No markdown, bullet points, or special characters. "
            "Speak like you're having a casual conversation."
        )
        try:
            if self.ai_provider == "gemini":
                response = self.ai_client.models.generate_content(
                    model="gemini-2.0-flash",
                    contents=f"{system_prompt}\n\nUser: {question}"
                )
                self.speak(response.text)
            else:
                response = self.ai_client.messages.create(
                    model="claude-sonnet-4-20250514",
                    max_tokens=300,
                    system=system_prompt,
                    messages=[{"role": "user", "content": question}],
                )
                self.speak(response.content[0].text)
        except Exception as e:
            self.speak("Something went wrong with the AI request.")
            print(f"[AI Error] {e}")
