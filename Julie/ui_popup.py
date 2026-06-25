"""
ui_popup.py — Julie's floating popup UI
─────────────────────────────────────────
Modern dark-glass popup with an animated orb visualizer.
  • Appears in the bottom-right corner on wake word
  • Orb color/animation changes per state (idle/listening/thinking/speaking)
  • Shows transcribed text + live timer countdown
  • Draggable, frameless, always-on-top
"""

import math
import queue
import tkinter as tk

import customtkinter as ctk

ctk.set_appearance_mode("dark")


class JuliePopup:
    W, H = 330, 430

    # Palette
    BG       = "#09090f"
    ACCENT   = "#6366f1"
    ACCENT2  = "#818cf8"
    SUCCESS  = "#10b981"
    INFO     = "#0ea5e9"
    TEXT     = "#e2e8f0"
    MUTED    = "#475569"
    BORDER   = "#1e1e30"
    HIGHLIGHT = "#1e1e2e"   # solid stand-in for translucent white highlight

    STATE_COLORS = {
        "idle":      ("#1e1e38", "#3b3b6e"),
        "listening": ("#6366f1", "#818cf8"),
        "thinking":  ("#0ea5e9", "#38bdf8"),
        "speaking":  ("#10b981", "#34d399"),
    }

    def __init__(self, root: ctk.CTk, event_queue: queue.Queue):
        self.root = root
        self.event_queue = event_queue
        self._visible = False
        self._state = "idle"
        self._phase = 0.0
        self._intensity = 0.3

        self._build_window()
        self._animate()
        self._poll_events()

    # ──────────────────────────────────────────
    # BUILD WINDOW
    # ──────────────────────────────────────────

    def _build_window(self):
        self.win = ctk.CTkToplevel(self.root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-alpha", 0.0)
        self.win.configure(fg_color=self.BG)
        self.win.geometry(f"{self.W}x{self.H}")
        self.win.resizable(False, False)
        self._position_window()

        outer = tk.Frame(self.win, bg=self.BORDER, bd=1)
        outer.place(relx=0, rely=0, relwidth=1, relheight=1)
        inner = tk.Frame(outer, bg=self.BG)
        inner.place(x=1, y=1, relwidth=1, relheight=1, width=-2, height=-2)

        # ── Header ───────────────────────────
        header = tk.Frame(inner, bg=self.BG, height=36)
        header.pack(fill="x", padx=14, pady=(10, 0))

        tk.Label(header, text="●", fg=self.ACCENT, bg=self.BG,
                 font=("Segoe UI", 9)).pack(side="left")
        tk.Label(header, text="  JULIE", fg=self.ACCENT2, bg=self.BG,
                 font=("Segoe UI", 10, "bold")).pack(side="left")

        self._badge_var = tk.StringVar(value="IDLE")
        self._badge_lbl = tk.Label(
            header, textvariable=self._badge_var,
            fg=self.MUTED, bg="#1a1a2e",
            font=("Segoe UI", 8, "bold"), padx=6, pady=2
        )
        self._badge_lbl.pack(side="right")

        close_btn = tk.Label(header, text="✕", fg=self.MUTED, bg=self.BG,
                              font=("Segoe UI", 12), cursor="hand2")
        close_btn.pack(side="right", padx=(0, 8))
        close_btn.bind("<Button-1>", lambda e: self.hide())

        # ── Orb canvas ───────────────────────
        self.canvas = tk.Canvas(inner, width=self.W, height=190,
                                 bg=self.BG, highlightthickness=0)
        self.canvas.pack()

        # ── Status text ──────────────────────
        self._status_var = tk.StringVar(value="Say the wake word...")
        tk.Label(inner, textvariable=self._status_var, fg=self.TEXT, bg=self.BG,
                 font=("Segoe UI", 13), wraplength=300, justify="center").pack(pady=(4, 2))

        # ── Transcript text ──────────────────
        self._transcript_var = tk.StringVar(value="")
        tk.Label(inner, textvariable=self._transcript_var, fg=self.MUTED, bg=self.BG,
                 font=("Segoe UI", 10, "italic"), wraplength=300, justify="center").pack(pady=(0, 6))

        tk.Frame(inner, bg=self.BORDER, height=1).pack(fill="x", padx=16, pady=4)

        # ── Timer row ────────────────────────
        timer_row = tk.Frame(inner, bg=self.BG)
        timer_row.pack(fill="x", padx=16, pady=6)
        tk.Label(timer_row, text="⏱", fg=self.MUTED, bg=self.BG,
                 font=("Segoe UI", 13)).pack(side="left", padx=(0, 6))
        self._timer_var = tk.StringVar(value="No active timers")
        self._timer_lbl = tk.Label(timer_row, textvariable=self._timer_var,
                                    fg=self.MUTED, bg=self.BG, font=("Segoe UI", 11))
        self._timer_lbl.pack(side="left")

        tk.Frame(inner, bg=self.BORDER, height=1).pack(fill="x", padx=16, pady=4)

        # ── Footer ───────────────────────────
        foot = tk.Frame(inner, bg=self.BG)
        foot.pack(fill="x", padx=16, pady=(4, 10))
        tk.Label(foot, text="Julie Voice Assistant",
                 fg="#272740", bg=self.BG, font=("Segoe UI", 8)).pack(side="right")

        # ── Drag support ─────────────────────
        for widget in [self.win, inner, header, self.canvas]:
            widget.bind("<ButtonPress-1>", self._drag_start)
            widget.bind("<B1-Motion>", self._drag_motion)

        self._drag_x = self._drag_y = 0

    # ──────────────────────────────────────────
    # ANIMATION
    # ──────────────────────────────────────────

    def _animate(self):
        self._phase += 0.07
        p = self._phase

        if self._state == "idle":
            self._intensity = 0.25 + 0.08 * math.sin(p * 0.4)
        elif self._state == "listening":
            self._intensity = 0.75 + 0.25 * abs(math.sin(p * 1.2))
        elif self._state == "thinking":
            self._intensity = 0.5 + 0.5 * abs(math.sin(p * 1.8))
        elif self._state == "speaking":
            self._intensity = 0.65 + 0.35 * abs(math.sin(p * 2.2))

        if self._visible:
            self._draw_orb()

        self.win.after(32, self._animate)

    def _draw_orb(self):
        c = self.canvas
        c.delete("all")

        cx, cy = self.W // 2, 95
        p, i = self._phase, self._intensity
        core_col, ring_col = self.STATE_COLORS.get(self._state, self.STATE_COLORS["idle"])

        # Outer glow rings
        for n in range(4):
            offset = n * (math.pi * 2 / 4)
            r = 54 + 18 * i * math.sin(p * 1.5 + offset) + n * 14
            width = max(0.5, 2.0 - n * 0.4)
            c.create_oval(cx - r, cy - r, cx + r, cy + r,
                          outline=ring_col, width=width, fill="")

        # Waveform ring (listening/speaking)
        if self._state in ("listening", "speaking"):
            n_pts = 80
            pts = []
            for k in range(n_pts + 1):
                angle = k / n_pts * math.pi * 2
                wave = i * 12 * math.sin(angle * 7 + p * 3.5)
                r = 46 + wave
                pts += [cx + r * math.cos(angle), cy + r * math.sin(angle)]
            c.create_polygon(pts, outline=ring_col, fill="", width=1.5, smooth=True)

        # Thinking orbit dots
        if self._state == "thinking":
            orbit_r = 58
            dot_x = cx + orbit_r * math.cos(p * 2.5)
            dot_y = cy + orbit_r * math.sin(p * 2.5)
            c.create_oval(dot_x - 5, dot_y - 5, dot_x + 5, dot_y + 5, fill=ring_col, outline="")
            dot_x2 = cx + orbit_r * math.cos(p * 2.5 + math.pi)
            dot_y2 = cy + orbit_r * math.sin(p * 2.5 + math.pi)
            c.create_oval(dot_x2 - 3, dot_y2 - 3, dot_x2 + 3, dot_y2 + 3, fill=core_col, outline="")

        # Core orb
        core_r = 38
        c.create_oval(cx - core_r, cy - core_r, cx + core_r, cy + core_r,
                      fill=core_col, outline=ring_col, width=1.5)

        # Subtle inner highlight (solid color — tkinter doesn't support alpha hex)
        c.create_oval(cx - 14, cy - 18, cx + 2, cy - 6, fill=self.HIGHLIGHT, outline="")

        # Center dot
        c.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill="white", outline="")

    # ──────────────────────────────────────────
    # EVENT POLLING (from other threads)
    # ──────────────────────────────────────────

    def _poll_events(self):
        try:
            while True:
                event = self.event_queue.get_nowait()
                self._handle_event(event)
        except queue.Empty:
            pass
        self.win.after(50, self._poll_events)

    def _handle_event(self, event: dict):
        etype = event.get("type")

        if etype == "show":
            self.show()
        elif etype == "hide":
            self.hide()
        elif etype == "state":
            self._state = event.get("state", "idle")
            self._badge_var.set(self._state.upper())
            colors = {
                "idle": self.MUTED, "listening": self.ACCENT2,
                "thinking": self.INFO, "speaking": self.SUCCESS,
            }
            self._badge_lbl.configure(fg=colors.get(self._state, self.MUTED))
            if event.get("status"):
                self._status_var.set(event["status"])
            if event.get("transcript") is not None:
                self._transcript_var.set(event["transcript"])
        elif etype == "timer":
            txt = event.get("text", "No active timers")
            self._timer_var.set(txt)
            self._timer_lbl.configure(fg=self.ACCENT2 if txt != "No active timers" else self.MUTED)

    # ──────────────────────────────────────────
    # SHOW / HIDE
    # ──────────────────────────────────────────

    def show(self):
        self._visible = True
        self._position_window()
        self.win.deiconify()
        self.win.lift()
        self._fade(0.0, 0.95)

    def hide(self):
        self._visible = False
        self._state = "idle"
        self._status_var.set("Say the wake word...")
        self._transcript_var.set("")
        self.win.withdraw()

    def is_visible(self):
        return self._visible

    def _fade(self, alpha: float, target: float):
        if alpha < target:
            self.win.attributes("-alpha", alpha)
            self.win.after(14, lambda: self._fade(alpha + 0.07, target))
        else:
            self.win.attributes("-alpha", target)

    # ──────────────────────────────────────────
    # HELPERS
    # ──────────────────────────────────────────

    def _position_window(self):
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        x = sw - self.W - 20
        y = sh - self.H - 58
        self.win.geometry(f"{self.W}x{self.H}+{x}+{y}")

    def _drag_start(self, event):
        self._drag_x = event.x_root - self.win.winfo_x()
        self._drag_y = event.y_root - self.win.winfo_y()

    def _drag_motion(self, event):
        x = event.x_root - self._drag_x
        y = event.y_root - self._drag_y
        self.win.geometry(f"+{x}+{y}")
