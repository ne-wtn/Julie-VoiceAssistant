"""
modules/timer_module.py — Voice-activated timer management
──────────────────────────────────────────────────────────
Voice commands:
  "set a timer for 5 minutes"
  "set a 30 second timer"
  "set a timer for 1 hour 30 minutes"
  "cancel timer" / "stop timer"
  "how much time is left"
  "cancel all timers"
"""

import re
import time
import threading

try:
    from plyer import notification
    PLYER_AVAILABLE = True
except ImportError:
    PLYER_AVAILABLE = False


class Timer:
    _id_counter = 0

    def __init__(self, duration_seconds: int, label: str, on_done):
        Timer._id_counter += 1
        self.id = Timer._id_counter
        self.duration = duration_seconds
        self.label = label
        self.on_done = on_done
        self.start_time = time.time()
        self.end_time = self.start_time + duration_seconds
        self.finished = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        time.sleep(self.duration)
        self.finished = True
        self.on_done(self)

    @property
    def remaining(self) -> int:
        return max(0, int(self.end_time - time.time()))

    def format_remaining(self) -> str:
        secs = self.remaining
        if secs <= 0:
            return "Done!"
        h, rem = divmod(secs, 3600)
        m, s = divmod(rem, 60)
        if h:
            return f"{h}h {m:02d}m {s:02d}s"
        elif m:
            return f"{m}m {s:02d}s"
        else:
            return f"{s}s"


class TimerModule:

    def __init__(self, speak_fn, update_ui_fn=None):
        """
        speak_fn     — function to speak text aloud
        update_ui_fn — callback to update timer display in popup UI
        """
        self.speak = speak_fn
        self.update_ui = update_ui_fn
        self.timers: list[Timer] = []
        self._ui_thread = threading.Thread(target=self._ui_loop, daemon=True)
        self._ui_thread.start()

    # ──────────────────────────────────────────
    # PUBLIC
    # ──────────────────────────────────────────

    def handle(self, command: str) -> bool:
        cmd = command.lower()

        if any(p in cmd for p in ["set a timer", "set timer", "start a timer", "start timer"]):
            seconds = self._parse_duration(cmd)
            if seconds:
                self._create_timer(seconds)
            else:
                self.speak("How long should the timer be?")
            return True

        if any(p in cmd for p in ["cancel all timers", "stop all timers", "clear all timers"]):
            self._cancel_all(); return True

        if any(p in cmd for p in ["cancel timer", "stop timer", "delete timer"]):
            self._cancel_latest(); return True

        if any(p in cmd for p in ["how much time", "time left", "timer status", "check timer"]):
            self._status(); return True

        return False

    def is_timer_command(self, command: str) -> bool:
        keywords = ["timer", "countdown", "remind me in", "alarm"]
        return any(k in command.lower() for k in keywords)

    def get_display_text(self) -> str:
        active = [t for t in self.timers if not t.finished]
        if not active:
            return "No active timers"
        if len(active) == 1:
            t = active[0]
            return f"{t.label}: {t.format_remaining()}"
        return f"{len(active)} timers — Next: {active[0].format_remaining()}"

    # ──────────────────────────────────────────
    # PRIVATE
    # ──────────────────────────────────────────

    def _parse_duration(self, text: str):
        total = 0
        patterns = [
            (r"(\d+)\s*hour", 3600),
            (r"(\d+)\s*hr",   3600),
            (r"(\d+)\s*min",  60),
            (r"(\d+)\s*sec",  1),
            (r"(\d+)\s*s\b",  1),
        ]
        for pattern, multiplier in patterns:
            m = re.search(pattern, text)
            if m:
                total += int(m.group(1)) * multiplier
        return total if total > 0 else None

    def _create_timer(self, seconds: int):
        label = self._format_duration_label(seconds)
        timer = Timer(seconds, label, self._on_timer_done)
        self.timers.append(timer)
        self.speak(f"Timer set for {label}.")
        print(f"[Timer] ✅ Started: {label} (id={timer.id})")

    def _on_timer_done(self, timer: Timer):
        print(f"[Timer] ⏰ Done: {timer.label}")
        self.speak(f"Your {timer.label} timer is up!")
        if PLYER_AVAILABLE:
            try:
                notification.notify(
                    title="⏰ Julie — Timer Done!",
                    message=f"Your {timer.label} timer has finished.",
                    app_name="Julie Assistant",
                    timeout=8
                )
            except Exception:
                pass

    def _cancel_latest(self):
        active = [t for t in self.timers if not t.finished]
        if not active:
            self.speak("You have no active timers."); return
        active[-1].finished = True
        self.speak(f"Cancelled the {active[-1].label} timer.")

    def _cancel_all(self):
        active = [t for t in self.timers if not t.finished]
        if not active:
            self.speak("You have no active timers."); return
        for t in active:
            t.finished = True
        self.speak(f"Cancelled all {len(active)} timers.")

    def _status(self):
        active = [t for t in self.timers if not t.finished]
        if not active:
            self.speak("You have no active timers."); return
        if len(active) == 1:
            t = active[0]
            self.speak(f"Your {t.label} timer has {t.format_remaining()} remaining.")
        else:
            summaries = ", ".join(f"{t.label}: {t.format_remaining()}" for t in active[:3])
            self.speak(f"You have {len(active)} timers. {summaries}.")

    def _format_duration_label(self, seconds: int) -> str:
        h, rem = divmod(seconds, 3600)
        m, s = divmod(rem, 60)
        parts = []
        if h: parts.append(f"{h} hour{'s' if h > 1 else ''}")
        if m: parts.append(f"{m} minute{'s' if m > 1 else ''}")
        if s and not h: parts.append(f"{s} second{'s' if s > 1 else ''}")
        return " ".join(parts) if parts else f"{seconds} seconds"

    def _ui_loop(self):
        while True:
            if self.update_ui:
                try:
                    self.update_ui(self.get_display_text())
                except Exception:
                    pass
            self.timers = self.timers[-10:]
            time.sleep(0.5)
