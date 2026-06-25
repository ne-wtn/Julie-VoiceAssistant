"""
modules/spotify_module.py — Spotify voice control
───────────────────────────────────────────────────
Requires a free Spotify Developer app (Client ID/Secret) and
an actively open Spotify app/device to send playback commands to.
Note: play/pause/skip controls require Spotify Premium.

Voice commands:
  "play Blinding Lights"
  "play Bohemian Rhapsody by Queen"
  "pause" / "resume" / "next song" / "previous song"
  "shuffle on" / "shuffle off"
  "what song is this" / "what's playing"
"""

import spotipy
from spotipy.oauth2 import SpotifyOAuth


class SpotifyModule:

    SCOPE = (
        "user-modify-playback-state "
        "user-read-playback-state "
        "user-read-currently-playing "
        "streaming"
    )

    def __init__(self, speak_fn, config: dict):
        self.speak = speak_fn
        self._sp = None
        self._setup(config)

    def _setup(self, config: dict):
        client_id = config.get("client_id", "")
        if not client_id or "your-client" in client_id.lower():
            print("[Spotify] Not configured — skipping. Add credentials to config.json to enable.")
            return
        try:
            auth = SpotifyOAuth(
                client_id=client_id,
                client_secret=config.get("client_secret", ""),
                redirect_uri=config.get("redirect_uri", "http://localhost:8888/callback"),
                scope=self.SCOPE,
                open_browser=True
            )
            self._sp = spotipy.Spotify(auth_manager=auth)
            print("[Spotify] ✅ Connected.")
        except Exception as e:
            print(f"[Spotify] Setup error: {e}")

    # ──────────────────────────────────────────
    # PUBLIC — called by assistant_core
    # ──────────────────────────────────────────

    def handle(self, command: str) -> bool:
        if not self._sp:
            self.speak("Spotify is not configured yet. Check the setup guide.")
            return True

        cmd = command.lower().strip()

        if cmd.startswith("play "):
            self._play(cmd.replace("play ", "", 1).strip())
            return True

        if any(w in cmd for w in ["pause", "stop the music", "stop music"]):
            self._pause(); return True

        if any(w in cmd for w in ["resume", "continue playing", "unpause"]):
            self._resume(); return True

        if any(w in cmd for w in ["next song", "skip", "next track"]):
            self._next(); return True

        if any(w in cmd for w in ["previous song", "go back", "last song", "prev song"]):
            self._previous(); return True

        if "shuffle on" in cmd:
            self._shuffle(True); return True

        if "shuffle off" in cmd:
            self._shuffle(False); return True

        if any(w in cmd for w in ["what song", "what's playing", "whats playing",
                                    "current song", "now playing"]):
            self._now_playing(); return True

        return False

    def is_spotify_command(self, command: str) -> bool:
        cmd = command.lower()
        triggers = [
            "play ", "pause", "resume", "next song", "skip",
            "previous song", "go back", "shuffle", "what song",
            "what's playing", "whats playing", "now playing",
            "stop the music", "stop music"
        ]
        return any(t in cmd for t in triggers)

    # ──────────────────────────────────────────
    # SPOTIFY ACTIONS
    # ──────────────────────────────────────────

    def _play(self, query: str):
        if not query:
            self.speak("What would you like me to play?")
            return
        try:
            results = self._sp.search(q=query, type="track", limit=1)
            tracks = results["tracks"]["items"]
            if not tracks:
                self.speak(f"I couldn't find {query} on Spotify.")
                return
            track = tracks[0]
            name, artist, uri = track["name"], track["artists"][0]["name"], track["uri"]

            devices = self._sp.devices().get("devices", [])
            if not devices:
                self.speak("No active Spotify device found. Open Spotify on your PC first.")
                return

            self._sp.start_playback(device_id=devices[0]["id"], uris=[uri])
            self.speak(f"Playing {name} by {artist}.")
        except spotipy.SpotifyException as e:
            self._handle_error(e)

    def _pause(self):
        try:
            self._sp.pause_playback(); self.speak("Paused.")
        except spotipy.SpotifyException as e:
            self._handle_error(e)

    def _resume(self):
        try:
            self._sp.start_playback(); self.speak("Resuming.")
        except spotipy.SpotifyException as e:
            self._handle_error(e)

    def _next(self):
        try:
            self._sp.next_track(); self.speak("Next song.")
        except spotipy.SpotifyException as e:
            self._handle_error(e)

    def _previous(self):
        try:
            self._sp.previous_track(); self.speak("Going back.")
        except spotipy.SpotifyException as e:
            self._handle_error(e)

    def _shuffle(self, state: bool):
        try:
            self._sp.shuffle(state); self.speak(f"Shuffle {'on' if state else 'off'}.")
        except spotipy.SpotifyException as e:
            self._handle_error(e)

    def _now_playing(self):
        try:
            current = self._sp.current_playback()
            if not current or not current.get("item"):
                self.speak("Nothing is playing right now.")
                return
            name = current["item"]["name"]
            artist = current["item"]["artists"][0]["name"]
            self.speak(f"This is {name} by {artist}.")
        except spotipy.SpotifyException as e:
            self._handle_error(e)

    def _handle_error(self, e: spotipy.SpotifyException):
        if e.http_status == 403:
            self.speak("Spotify Premium is required for playback control.")
        elif e.http_status == 404:
            self.speak("No active Spotify device found. Open the Spotify app first.")
        else:
            self.speak("Something went wrong with Spotify.")
            print(f"[Spotify Error] {e}")
