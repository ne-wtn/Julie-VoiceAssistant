"""
main.py — Julie Voice Assistant — Entry Point
───────────────────────────────────────────────
• Loads config.json
• Sets up Windows autostart (Registry)
• Runs a system tray icon (pystray)
• Spawns the wake word detector thread
• Runs the CustomTkinter popup UI in the main thread
• Coordinates all modules via a shared event queue
"""

import json
import sys
import threading
import time
import winreg
from pathlib import Path

import customtkinter as ctk
import pystray
from PIL import Image, ImageDraw

from wake_word import WakeWordDetector
from ui_popup import JuliePopup
from assistant_core import AssistantCore
from modules.timer_module import TimerModule
from modules.smart_home import SmartHomeModule
from modules.spotify_module import SpotifyModule

import queue

APP_NAME    = "Julie Assistant"
CONFIG_FILE = Path(__file__).parent / "config.json"
SCRIPT_PATH = str(Path(__file__).resolve())


# ════════════════════════════════════════════════
# CONFIG
# ════════════════════════════════════════════════

def load_config() -> dict:
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    print("[Config] config.json not found — copy config.example.json to config.json first.")
    return {}


# ════════════════════════════════════════════════
# AUTOSTART
# ════════════════════════════════════════════════

def set_autostart(enable: bool):
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
        if enable:
            cmd = f'"{sys.executable}" "{SCRIPT_PATH}"'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
            print("[Autostart] ✅ Added to Windows startup.")
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
                print("[Autostart] Removed from Windows startup.")
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except Exception as e:
        print(f"[Autostart] Error: {e}")


# ════════════════════════════════════════════════
# SYSTEM TRAY ICON
# ════════════════════════════════════════════════

def make_tray_image() -> Image.Image:
    img  = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([2,  2,  62, 62], fill="#6366f1")
    draw.ellipse([18, 18, 46, 46], fill="#818cf8")
    draw.ellipse([27, 27, 37, 37], fill="white")
    return img


# ════════════════════════════════════════════════
# MAIN APPLICATION
# ════════════════════════════════════════════════

class JulieApp:

    def __init__(self):
        self.config = load_config()
        self.eq: queue.Queue = queue.Queue()
        self.popup: JuliePopup | None = None
        self.assistant: AssistantCore | None = None
        self.wake_detector: WakeWordDetector | None = None
        self.tray: pystray.Icon | None = None

    def run(self):
        if self.config.get("autostart", True):
            set_autostart(True)

        root = ctk.CTk()
        root.withdraw()

        self.popup = JuliePopup(root, self.eq)

        timer = TimerModule(
            speak_fn=self._speak_from_thread,
            update_ui_fn=lambda txt: self.eq.put({"type": "timer", "text": txt})
        )
        smart_home = SmartHomeModule(
            speak_fn=self._speak_from_thread,
            config=self.config.get("smart_home", {})
        )
        spotify = SpotifyModule(
            speak_fn=self._speak_from_thread,
            config=self.config.get("spotify", {})
        )

        self.assistant = AssistantCore(
            config=self.config,
            timer_module=timer,
            smart_home_module=smart_home,
            spotify_module=spotify,
            on_state_change=self._on_state_change
        )

        ww_cfg = self.config.get("wake_word", {})
        self.wake_detector = WakeWordDetector(
            on_wake=self._on_wake_word,
            model_paths=ww_cfg.get("model_paths", []),
            threshold=ww_cfg.get("threshold", 0.5)
        )
        threading.Thread(target=self.wake_detector.start, daemon=True).start()

        menu = pystray.Menu(
            pystray.MenuItem("Show Julie",        lambda: self.eq.put({"type": "show"})),
            pystray.MenuItem("Disable Autostart", lambda: set_autostart(False)),
            pystray.MenuItem("Exit",              lambda: self._quit(root)),
        )
        self.tray = pystray.Icon(APP_NAME, make_tray_image(), APP_NAME, menu)
        threading.Thread(target=self.tray.run, daemon=True).start()

        print("=" * 52)
        print("  🎙️  Julie is running in your system tray.")
        print("  Say the wake word to activate her!")
        print("=" * 52)

        root.mainloop()

    # ──────────────────────────────────────────
    # CALLBACKS (called from background threads)
    # ──────────────────────────────────────────

    def _on_wake_word(self):
        self.eq.put({"type": "show"})
        self.eq.put({"type": "state", "state": "listening",
                     "status": "Listening...", "transcript": ""})
        threading.Thread(target=self._command_thread, daemon=True).start()

    def _command_thread(self):
        self.assistant.run_command_cycle()
        time.sleep(1.5)
        self.eq.put({"type": "state", "state": "idle",
                     "status": "Say the wake word...", "transcript": ""})
        time.sleep(4)
        self.eq.put({"type": "hide"})

    def _on_state_change(self, state: str, status: str, transcript: str):
        self.eq.put({"type": "state", "state": state, "status": status, "transcript": transcript})

    def _speak_from_thread(self, text: str):
        if self.assistant:
            self.assistant.speak(text)

    def _quit(self, root):
        if self.wake_detector:
            self.wake_detector.stop()
        if self.tray:
            self.tray.stop()
        root.after(0, root.destroy)
        sys.exit(0)


if __name__ == "__main__":
    app = JulieApp()
    app.run()
