"""
wake_word.py — Wake word detection using OpenWakeWord
─────────────────────────────────────────────────────────
Fully offline, no API key required. Runs on CPU.

Built-in models (auto-downloaded on first run): "hey_jarvis", "alexa", "hey_mycroft"
Custom wake words (e.g. "Hey Julie"): train your own at
https://github.com/dscripka/openWakeWord — drop the resulting
.onnx file path into config.json under wake_word.model_paths
"""

import threading

import numpy as np
import pyaudio
from openwakeword.model import Model


class WakeWordDetector:

    def __init__(self, on_wake, model_paths: list = None, threshold: float = 0.5):
        """
        on_wake      — callback invoked when the wake word is detected
        model_paths  — list of custom .onnx model file paths.
                       Leave empty to use the built-in models.
        threshold    — detection confidence 0.0–1.0 (lower = more sensitive)
        """
        self.on_wake = on_wake
        self.model_paths = [m for m in (model_paths or []) if m]
        self.threshold = threshold
        self._running = False
        self._thread = None

    def start(self):
        """Start wake word detection in a background thread."""
        self._running = True
        self._thread = threading.Thread(target=self._detection_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False

    def _detection_loop(self):
        pa = None
        stream = None
        try:
            if self.model_paths:
                oww = Model(wakeword_models=self.model_paths, inference_framework="onnx")
                print(f"[WakeWord] Loaded custom model(s): {self.model_paths}")
            else:
                oww = Model(inference_framework="onnx")
                print("[WakeWord] Using built-in models (hey_jarvis, alexa, hey_mycroft).")
                print("[WakeWord] Say 'Hey Jarvis' to wake Julie until a custom model is trained.")

            pa = pyaudio.PyAudio()
            stream = pa.open(
                rate=16000,
                channels=1,
                format=pyaudio.paInt16,
                input=True,
                frames_per_buffer=1280
            )

            print("[WakeWord] 👂 Listening for wake word...")

            while self._running:
                raw = stream.read(1280, exception_on_overflow=False)
                audio = np.frombuffer(raw, dtype=np.int16)
                predictions = oww.predict(audio)

                for name, score in predictions.items():
                    if score >= self.threshold:
                        print(f"[WakeWord] ✨ Detected '{name}' (score={score:.2f})")
                        oww.reset()  # prevent immediate re-trigger
                        self.on_wake()
                        break

        except Exception as e:
            print(f"[WakeWord] Error: {e}")
        finally:
            if stream:
                stream.stop_stream()
                stream.close()
            if pa:
                pa.terminate()
            print("[WakeWord] Stopped.")
