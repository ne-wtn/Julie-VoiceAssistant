"""
modules/smart_home.py — Smart home control
───────────────────────────────────────────
Uses the Home Assistant REST API — compatible with 1000+ device
integrations (Philips Hue, IKEA, TP-Link, Shelly, Sonos, etc.)

Voice commands:
  "turn on the living room light"
  "turn off the tv"
  "set the bedroom light to 50 percent"
  "what devices do I have"
  "dim the lights" / "toggle the fan"
"""

import re
import requests


class SmartHomeModule:

    def __init__(self, speak_fn, config: dict):
        self.speak = speak_fn
        self.ha_url = config.get("home_assistant_url", "").rstrip("/")
        self.ha_token = config.get("home_assistant_token", "")
        self.devices: dict = config.get("devices", {})
        self._headers = {
            "Authorization": f"Bearer {self.ha_token}",
            "Content-Type": "application/json"
        }

    # ──────────────────────────────────────────
    # PUBLIC
    # ──────────────────────────────────────────

    def handle(self, command: str) -> bool:
        cmd = command.lower()

        if any(p in cmd for p in ["what devices", "list devices", "show devices"]):
            self._list_devices(); return True

        if "turn on" in cmd or "switch on" in cmd:
            device = self._extract_device(cmd, ["turn on", "switch on"])
            if device:
                self._turn_on(device); return True

        if "turn off" in cmd or "switch off" in cmd:
            device = self._extract_device(cmd, ["turn off", "switch off"])
            if device:
                self._turn_off(device); return True

        bright_match = re.search(r"set (?:the )?(.+?) (?:to|at) (\d+)\s*percent", cmd)
        if bright_match:
            self._set_brightness(bright_match.group(1).strip(), int(bright_match.group(2)))
            return True

        if "dim" in cmd:
            device = self._extract_device(cmd, ["dim", "dim the", "dim my"])
            if device:
                self._set_brightness(device, 30); return True

        if "toggle" in cmd:
            device = self._extract_device(cmd, ["toggle", "toggle the"])
            if device:
                self._toggle(device); return True

        return False

    def is_smart_home_command(self, command: str) -> bool:
        keywords = [
            "turn on", "turn off", "switch on", "switch off",
            "dim the", "dim my", "set the", "toggle",
            "what devices", "list devices"
        ]
        cmd = command.lower()
        device_mentioned = any(d in cmd for d in self.devices)
        return any(k in cmd for k in keywords) or device_mentioned

    # ──────────────────────────────────────────
    # HOME ASSISTANT CALLS
    # ──────────────────────────────────────────

    def _call_ha(self, domain: str, service: str, entity_id: str, extra: dict = None) -> bool:
        if not self.ha_url or not self.ha_token or "YOUR" in self.ha_token:
            self.speak("Smart home is not configured yet. Add your Home Assistant details to config.json.")
            return False

        url = f"{self.ha_url}/api/services/{domain}/{service}"
        payload = {"entity_id": entity_id}
        if extra:
            payload.update(extra)

        try:
            resp = requests.post(url, headers=self._headers, json=payload, timeout=5)
            resp.raise_for_status()
            return True
        except requests.ConnectionError:
            self.speak("I can't reach your smart home hub. Make sure Home Assistant is running.")
            return False
        except requests.HTTPError as e:
            self.speak(f"Smart home error: {e.response.status_code}.")
            return False
        except Exception as e:
            self.speak("Something went wrong with the smart home request.")
            print(f"[SmartHome Error] {e}")
            return False

    def _turn_on(self, device_name: str):
        entity_id = self._resolve_device(device_name)
        if entity_id and self._call_ha(entity_id.split(".")[0], "turn_on", entity_id):
            self.speak(f"Turning on {device_name}.")

    def _turn_off(self, device_name: str):
        entity_id = self._resolve_device(device_name)
        if entity_id and self._call_ha(entity_id.split(".")[0], "turn_off", entity_id):
            self.speak(f"Turning off {device_name}.")

    def _toggle(self, device_name: str):
        entity_id = self._resolve_device(device_name)
        if entity_id and self._call_ha(entity_id.split(".")[0], "toggle", entity_id):
            self.speak(f"Toggled {device_name}.")

    def _set_brightness(self, device_name: str, percent: int):
        entity_id = self._resolve_device(device_name)
        if not entity_id:
            return
        brightness_255 = int((percent / 100) * 255)
        if self._call_ha("light", "turn_on", entity_id, {"brightness": brightness_255}):
            self.speak(f"Setting {device_name} to {percent} percent brightness.")

    def _list_devices(self):
        if not self.devices:
            self.speak("No devices are configured. Add them to config.json under smart_home.devices.")
            return
        names = list(self.devices.keys())
        self.speak(f"You have {len(names)} devices: {', '.join(names)}.")

    # ──────────────────────────────────────────
    # HELPERS
    # ──────────────────────────────────────────

    def _extract_device(self, command: str, prefixes: list):
        for prefix in sorted(prefixes, key=len, reverse=True):
            if prefix in command:
                remainder = command.split(prefix, 1)[1].strip()
                remainder = re.sub(r"^(the|my|a|an)\s+", "", remainder).strip()
                remainder = re.sub(r"\s+(please|now|quickly)$", "", remainder).strip()
                if remainder:
                    return remainder
        return None

    def _resolve_device(self, name: str):
        name_lower = name.lower().strip()

        if name_lower in self.devices:
            return self.devices[name_lower]

        for device_name, entity_id in self.devices.items():
            if name_lower in device_name or device_name in name_lower:
                return entity_id

        name_words = set(name_lower.split())
        best_match, best_score = None, 0
        for device_name, entity_id in self.devices.items():
            score = len(name_words & set(device_name.lower().split()))
            if score > best_score:
                best_score, best_match = score, entity_id

        if best_match and best_score > 0:
            return best_match

        self.speak(f"I don't know a device called {name}. Check your config.json devices list.")
        return None
