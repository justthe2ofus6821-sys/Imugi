import os
import sys
import time
import json
import threading
import queue
import random
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, Callable, List

# External libs (install via pip): pynput, pygetwindow or pywin32, psutil
try:
    from pynput import keyboard, mouse
    from pynput.keyboard import Key, Controller as KeyController
    from pynput.mouse import Button, Controller as MouseController
except Exception as e:
    keyboard = None
    mouse = None
    Key = None
    Button = None
    KeyController = None
    MouseController = None

try:
    import pygetwindow as gw
except Exception:
    gw = None

try:
    import ctypes
except Exception:
    ctypes = None

import tkinter as tk
from tkinter import ttk, messagebox


APP_NAME = "TSB Garou Tech-Macro (Accessibility Edition)"
APP_VERSION = "0.1.0"
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")


DEFAULT_CONFIG: Dict[str, Any] = {
    "ping_profile": "MID",  # LOW, MID, HIGH
    "camera_multiplier": 1.0,
    "dry_run": True,
    "auto_shift_lock": True,
    "auto_camera_align": True,
    "log_file": "macro.log",
    "hotkeys": {
        "global_toggle": "r",
        "emergency_stop": "v",
        "twisted": "t",
        "kyoto": "y",
        "skyoto": "u",
        "surf": "i",
        "lethal_extend": "o",
        "dash": "q",
        "flowing_water": "1",
        "lethal_whirlwind": "2",
        "hunters_grasp": "3",
        "shift_lock": "shift"
    },
    "tech_enabled": {
        "twisted": True,
        "kyoto": True,
        "skyoto": True,
        "surf": True,
        "lethal_extend": True
    },
    "calibration_offsets_ms": {
        "kyoto": 170,
        "skyoto": 180,
        "surf": 1080,
        "lethal_extend": 230
    },
    "timing_overrides_ms": {
        # Post-anchor waits and windows (defaults biased to mid/high ping)
        "twisted": {
            "back_tap_s": 50,
            "wait_after_s": [180, 220],
            "wait_after_wq": [260, 300],
            "follow_up": "3"  # default to Hunter's Grasp after dash
        },
        "kyoto": {
            "dash_wait": [250, 300],
            "dash_dir": "back",  # back/left/right configurable
            "rotate_deg": [60, 120]
        },
        "skyoto": {
            "dash_wait": [280, 340],
            "rotate_deg": [60, 120]
        },
        "surf": {
            "ride_ms": [900, 1140],
            "post_ride_dash": True
        },
        "lethal_extend": {
            "post_impact_wait": [200, 260],
            "micro_arc": True
        }
    },
    "profiles": {
        "LOW": 1.0,
        "MID": 1.25,
        "HIGH": 1.6
    }
}


def load_config() -> Dict[str, Any]:
    if not os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CONFIG, f, indent=2)
        return json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        # shallow merge to ensure new keys exist
        def merge(d, default):
            for k, v in default.items():
                if k not in d:
                    d[k] = v
                else:
                    if isinstance(v, dict) and isinstance(d[k], dict):
                        merge(d[k], v)
        merge(cfg, DEFAULT_CONFIG)
        return cfg
    except Exception:
        return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(cfg: Dict[str, Any]) -> None:
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception as e:
        print(f"[ERROR] Failed to save config: {e}")


def is_admin() -> bool:
    try:
        if ctypes is None:
            return False
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def is_roblox_focused() -> bool:
    try:
        if gw is not None:
            title = gw.getActiveWindowTitle()
            if title and "roblox" in title.lower():
                return True
            return False
        # Fallback to win32 if available later
    except Exception:
        pass
    return False


def current_millis() -> int:
    return int(time.time() * 1000)


class Logger:
    def __init__(self, log_file: Optional[str]):
        self.log_file = log_file
        self.lock = threading.Lock()

    def log(self, msg: str) -> None:
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] {msg}"
        with self.lock:
            print(line)
            if self.log_file:
                try:
                    with open(self.log_file, "a", encoding="utf-8") as f:
                        f.write(line + "\n")
                except Exception:
                    pass


class InputController:
    def __init__(self, cfg: Dict[str, Any], logger: Logger):
        self.cfg = cfg
        self.logger = logger
        self.keyboard = KeyController() if KeyController else None
        self.mouse = MouseController() if MouseController else None

    def _maybe_log(self, action: str):
        if self.cfg.get("dry_run", False):
            self.logger.log(f"[DRY] {action}")

    def press(self, key: str, hold_ms: int = 30):
        if not self.keyboard:
            self._maybe_log(f"press({key},{hold_ms}ms)")
            time.sleep(hold_ms / 1000)
            return
        try:
            k = self._to_key(key)
            self._maybe_log(f"press {key} ({hold_ms}ms)")
            if not self.cfg.get("dry_run", False):
                self.keyboard.press(k)
                time.sleep(max(hold_ms, 1) / 1000)
                self.keyboard.release(k)
            else:
                time.sleep(max(hold_ms, 1) / 1000)
        except Exception as e:
            self.logger.log(f"[ERROR] press {key}: {e}")

    def hold(self, key: str, enable: bool):
        if not self.keyboard:
            self._maybe_log(f"hold({key})={enable}")
            return
        try:
            k = self._to_key(key)
            self._maybe_log(f"hold {key} -> {enable}")
            if not self.cfg.get("dry_run", False):
                if enable:
                    self.keyboard.press(k)
                else:
                    self.keyboard.release(k)
        except Exception as e:
            self.logger.log(f"[ERROR] hold {key}: {e}")

    def click(self, button: str = "left", hold_ms: int = 20):
        if not self.mouse:
            self._maybe_log(f"click({button},{hold_ms}ms)")
            time.sleep(hold_ms / 1000)
            return
        try:
            btn = Button.left if button == "left" else Button.right
            self._maybe_log(f"click {button} ({hold_ms}ms)")
            if not self.cfg.get("dry_run", False):
                self.mouse.press(btn)
                time.sleep(max(hold_ms, 1) / 1000)
                self.mouse.release(btn)
            else:
                time.sleep(max(hold_ms, 1) / 1000)
        except Exception as e:
            self.logger.log(f"[ERROR] click: {e}")

    def move(self, dx: int, dy: int, steps: int = 6, jitter_ms: int = 3):
        if not self.mouse:
            self._maybe_log(f"move({dx},{dy},steps={steps})")
            return
        try:
            if steps <= 0:
                steps = 1
            step_x = dx / steps
            step_y = dy / steps
            for _ in range(steps):
                if not self.cfg.get("dry_run", False):
                    self.mouse.move(int(step_x), int(step_y))
                time.sleep((jitter_ms + random.randint(0, 4)) / 1000)
        except Exception as e:
            self.logger.log(f"[ERROR] move: {e}")

    def camera_nudge(self, px: int):
        mult = float(self.cfg.get("camera_multiplier", 1.0))
        dx = int(px * mult)
        self.move(dx, 0, steps=5)

    def rotate_camera(self, degrees: float):
        # Approximate degrees by pixels using multiplier
        mult = float(self.cfg.get("camera_multiplier", 1.0))
        px = int(degrees * 2 * mult)
        direction = 1 if degrees >= 0 else -1
        self.move(px * direction, 0, steps=10)

    def release_all(self):
        if not self.keyboard:
            self._maybe_log("release_all")
            return
        keys_to_try = [
            "w", "a", "s", "d", self.cfg["hotkeys"].get("dash", "q"),
            self.cfg["hotkeys"].get("shift_lock", "shift")
        ]
        for k in keys_to_try:
            try:
                self.keyboard.release(self._to_key(k))
            except Exception:
                pass

    def _to_key(self, key: str):
        # Map common names to pynput Key or literal
        special = {
            "shift": Key.shift if Key else "shift",
            "space": Key.space if Key else "space",
            "ctrl": Key.ctrl if Key else "ctrl",
            "alt": Key.alt if Key else "alt",
            "tab": Key.tab if Key else "tab",
            "enter": Key.enter if Key else "enter",
            "esc": Key.esc if Key else "esc",
        }
        if key.lower() in special:
            return special[key.lower()]
        return key


class MacroState:
    def __init__(self, cfg: Dict[str, Any], logger: Logger, ic: InputController):
        self.cfg = cfg
        self.logger = logger
        self.ic = ic
        self.enabled = False
        self.emergency = False
        self.active_tech: Optional[str] = None
        self.lock = threading.Lock()
        self.listeners_started = False
        self.m1_click_times: List[int] = []  # for Auto-Twisted

    def scale_ms(self, ms: int) -> int:
        mult = float(self.cfg.get("profiles", {}).get(self.cfg.get("ping_profile", "MID"), 1.25))
        return int(ms * mult)

    def range_ms(self, rng: List[int]) -> int:
        low, high = rng
        return self.scale_ms(random.randint(low, high))

    def jitter(self, base: int, jitter_range: int = 12) -> int:
        return self.scale_ms(base + random.randint(-jitter_range, jitter_range))


class TechWorkers:
    def __init__(self, state: MacroState):
        self.state = state
        self.cfg = state.cfg
        self.logger = state.logger
        self.ic = state.ic

    def _preflight(self, tech_name: str) -> bool:
        if not is_roblox_focused():
            self.logger.log(f"[FOCUS] Roblox not focused; skip {tech_name}")
            return False
        if not self.state.lock.acquire(blocking=False):
            self.logger.log(f"[BLOCKED] {tech_name} while running {self.state.active_tech}")
            return False
        self.state.active_tech = tech_name
        self.logger.log(f"[RUN] {tech_name}")
        return True

    def _postflight(self):
        self.state.active_tech = None
        try:
            self.state.lock.release()
        except Exception:
            pass

    def _check_emergency(self) -> bool:
        if self.state.emergency:
            self.logger.log("[EMERGENCY] Aborting tech")
            return True
        return False

    def maybe_shiftlock(self, enable: bool) -> None:
        if not self.cfg.get("auto_shift_lock", True):
            return
        shift_key = self.cfg["hotkeys"].get("shift_lock", "shift")
        self.ic.press(shift_key, 20)

    def tech_twisted(self):
        tech = "Twisted"
        if not self._preflight(tech):
            return
        try:
            tcfg = self.cfg["timing_overrides_ms"]["twisted"]
            # Tap S ~50ms
            self.ic.hold("s", True)
            time.sleep(self.state.scale_ms(tcfg.get("back_tap_s", 50)) / 1000)
            self.ic.hold("s", False)
            if self._check_emergency():
                return
            time.sleep(self.state.range_ms(tcfg.get("wait_after_s", [180, 220])) / 1000)
            # hold W + tap Q (dash)
            self.ic.hold("w", True)
            self.ic.press(self.cfg["hotkeys"].get("dash", "q"), 30)
            if self._check_emergency():
                return
            time.sleep(self.state.range_ms(tcfg.get("wait_after_wq", [260, 300])) / 1000)
            follow_up = tcfg.get("follow_up", "3")
            self.ic.press(follow_up, 30)
        finally:
            self.ic.hold("w", False)
            self._postflight()

    def tech_kyoto(self):
        tech = "Kyoto"
        if not self._preflight(tech):
            return
        try:
            self.maybe_shiftlock(True)
            kcfg = self.cfg["timing_overrides_ms"]["kyoto"]
            rotate_rng = kcfg.get("rotate_deg", [60, 120])
            if self.cfg.get("auto_camera_align", True):
                self.ic.rotate_camera(random.randint(rotate_rng[0], rotate_rng[1]))
            # press 1 (Flowing Water)
            self.ic.press(self.cfg["hotkeys"].get("flowing_water", "1"), 30)
            anchor = int(self.cfg["calibration_offsets_ms"].get("kyoto", 170))
            time.sleep(self.state.scale_ms(anchor) / 1000)
            # side/back dash
            dash_dir = kcfg.get("dash_dir", "back")
            if dash_dir == "back":
                self.ic.hold("s", True)
            elif dash_dir == "left":
                self.ic.hold("a", True)
            else:
                self.ic.hold("d", True)
            self.ic.press(self.cfg["hotkeys"].get("dash", "q"), 30)
            # wait then Lethal
            time.sleep(self.state.range_ms(kcfg.get("dash_wait", [250, 300])) / 1000)
            self.ic.press(self.cfg["hotkeys"].get("lethal_whirlwind", "2"), 30)
        finally:
            self.ic.hold("w", False)
            self.ic.hold("a", False)
            self.ic.hold("s", False)
            self.ic.hold("d", False)
            self._postflight()

    def tech_skyoto(self):
        tech = "Skyoto"
        if not self._preflight(tech):
            return
        try:
            self.maybe_shiftlock(True)
            scfg = self.cfg["timing_overrides_ms"]["skyoto"]
            if self.cfg.get("auto_camera_align", True):
                rotate_rng = scfg.get("rotate_deg", [60, 120])
                self.ic.rotate_camera(random.randint(rotate_rng[0], rotate_rng[1]))
            # jump, optional uptilt, press 1, wait anchor
            self.ic.press("space", 40)
            self.ic.click("left", 20)
            self.ic.press(self.cfg["hotkeys"].get("flowing_water", "1"), 30)
            anchor = int(self.cfg["calibration_offsets_ms"].get("skyoto", 180))
            time.sleep(self.state.scale_ms(anchor) / 1000)
            # side dash
            self.ic.hold("a", True)
            self.ic.press(self.cfg["hotkeys"].get("dash", "q"), 30)
            time.sleep(self.state.range_ms(scfg.get("dash_wait", [280, 340])) / 1000)
            self.ic.press(self.cfg["hotkeys"].get("lethal_whirlwind", "2"), 30)
        finally:
            self.ic.hold("a", False)
            self._postflight()

    def tech_surf(self):
        tech = "Surf"
        if not self._preflight(tech):
            return
        try:
            scfg = self.cfg["timing_overrides_ms"]["surf"]
            # press Grasp (3) then hold W, ride, dash
            self.ic.press(self.cfg["hotkeys"].get("hunters_grasp", "3"), 30)
            self.ic.hold("w", True)
            ride_ms = self.state.range_ms(scfg.get("ride_ms", [900, 1140]))
            time.sleep(ride_ms / 1000)
            if scfg.get("post_ride_dash", True):
                self.ic.press(self.cfg["hotkeys"].get("dash", "q"), 30)
            # optional: follow-up
            self.ic.click("left", 20)
        finally:
            self.ic.hold("w", False)
            self._postflight()

    def tech_lethal_extend(self):
        tech = "Lethal Extend"
        if not self._preflight(tech):
            return
        try:
            lcfg = self.cfg["timing_overrides_ms"]["lethal_extend"]
            # Assume user already pressed Lethal; we are extending after slam impact
            anchor = int(self.cfg["calibration_offsets_ms"].get("lethal_extend", 230))
            time.sleep(self.state.scale_ms(anchor) / 1000)
            # hold W + tap dash, micro-arc
            self.ic.hold("w", True)
            self.ic.press(self.cfg["hotkeys"].get("dash", "q"), 30)
            if lcfg.get("micro_arc", True):
                self.ic.move(-30, 0, steps=4)
                self.ic.move(40, 0, steps=5)
                self.ic.move(-30, 0, steps=4)
            # follow-up: Flowing Water or M1
            self.ic.press(self.cfg["hotkeys"].get("flowing_water", "1"), 30)
        finally:
            self.ic.hold("w", False)
            self._postflight()


class GUI:
    def __init__(self, root: tk.Tk, state: MacroState, workers: TechWorkers):
        self.root = root
        self.state = state
        self.workers = workers
        self.cfg = state.cfg
        self.logger = state.logger

        root.title(f"{APP_NAME} v{APP_VERSION}")
        root.geometry("760x520")
        root.resizable(False, False)

        self.status_var = tk.StringVar(value="DISABLED")
        self.status_label = ttk.Label(root, textvariable=self.status_var, font=("Segoe UI", 16))
        self.status_label.pack(pady=8)

        top_frame = ttk.Frame(root)
        top_frame.pack(fill="x", padx=10)

        ttk.Label(top_frame, text="Ping Profile:").pack(side="left")
        self.profile_var = tk.StringVar(value=self.cfg.get("ping_profile", "MID"))
        self.profile_combo = ttk.Combobox(top_frame, values=["LOW", "MID", "HIGH"], textvariable=self.profile_var, width=8)
        self.profile_combo.pack(side="left", padx=6)

        ttk.Label(top_frame, text="Camera Mult:").pack(side="left", padx=(20, 4))
        self.camera_var = tk.DoubleVar(value=float(self.cfg.get("camera_multiplier", 1.0)))
        self.camera_scale = ttk.Scale(top_frame, from_=0.3, to=2.0, variable=self.camera_var, orient=tk.HORIZONTAL, length=160)
        self.camera_scale.pack(side="left")

        self.dry_var = tk.BooleanVar(value=bool(self.cfg.get("dry_run", True)))
        ttk.Checkbutton(top_frame, text="Dry-Run", variable=self.dry_var).pack(side="left", padx=10)

        self.shiftlock_var = tk.BooleanVar(value=bool(self.cfg.get("auto_shift_lock", True)))
        ttk.Checkbutton(top_frame, text="Auto Shift-Lock", variable=self.shiftlock_var).pack(side="left", padx=10)

        self.align_var = tk.BooleanVar(value=bool(self.cfg.get("auto_camera_align", True)))
        ttk.Checkbutton(top_frame, text="Auto Align", variable=self.align_var).pack(side="left", padx=10)

        # Tech toggles
        tech_frame = ttk.LabelFrame(root, text="Tech Toggles")
        tech_frame.pack(fill="x", padx=10, pady=10)
        self.tech_vars: Dict[str, tk.BooleanVar] = {}
        for tech in ["twisted", "kyoto", "skyoto", "surf", "lethal_extend"]:
            v = tk.BooleanVar(value=bool(self.cfg["tech_enabled"].get(tech, True)))
            self.tech_vars[tech] = v
            ttk.Checkbutton(tech_frame, text=tech.title(), variable=v).pack(side="left", padx=12)

        # Hotkeys
        hk_frame = ttk.LabelFrame(root, text="Hotkeys (single key)")
        hk_frame.pack(fill="x", padx=10, pady=10)
        self.hk_vars: Dict[str, tk.StringVar] = {}
        for k in ["global_toggle", "emergency_stop", "twisted", "kyoto", "skyoto", "surf", "lethal_extend", "dash", "flowing_water", "lethal_whirlwind", "hunters_grasp", "shift_lock"]:
            row = ttk.Frame(hk_frame)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=k.replace("_", " ").title(), width=22).pack(side="left")
            sv = tk.StringVar(value=self.cfg["hotkeys"].get(k, ""))
            self.hk_vars[k] = sv
            ttk.Entry(row, textvariable=sv, width=8).pack(side="left")

        # Calibration & Save
        btn_frame = ttk.Frame(root)
        btn_frame.pack(fill="x", padx=10, pady=8)
        ttk.Button(btn_frame, text="Calibration Mode", command=self.on_calibration).pack(side="left")
        ttk.Button(btn_frame, text="Save Config", command=self.on_save).pack(side="left", padx=10)

        # Troubleshooting
        trouble = ttk.LabelFrame(root, text="Troubleshooting")
        trouble.pack(fill="both", expand=True, padx=10, pady=10)
        self.troubleshoot_text = tk.Text(trouble, height=8)
        self.troubleshoot_text.pack(fill="both", expand=True)
        self.refresh_troubleshooting()

        # About
        about = ttk.Label(root, text="Accessibility Edition. For disabled players with TSB dev permission.")
        about.pack(pady=4)

        self.update_status()

    def update_status(self):
        if self.state.emergency:
            self.status_var.set("EMERGENCY STOP")
        elif not self.state.enabled:
            self.status_var.set("DISABLED")
        elif self.state.active_tech:
            self.status_var.set(f"ENABLED – Running {self.state.active_tech}")
        else:
            self.status_var.set("ENABLED – Idle")
        # subtle focus warning
        if not is_roblox_focused():
            self.troubleshoot_text.insert("end", "Roblox not focused.\n")

        self.root.after(250, self.update_status)

    def on_save(self):
        self.cfg["ping_profile"] = self.profile_var.get()
        self.cfg["camera_multiplier"] = float(self.camera_var.get())
        self.cfg["dry_run"] = bool(self.dry_var.get())
        self.cfg["auto_shift_lock"] = bool(self.shiftlock_var.get())
        self.cfg["auto_camera_align"] = bool(self.align_var.get())
        for k, v in self.tech_vars.items():
            self.cfg["tech_enabled"][k] = bool(v.get())
        for k, v in self.hk_vars.items():
            self.cfg["hotkeys"][k] = v.get().strip()
        save_config(self.cfg)
        self.logger.log("[CFG] Saved config.json")

    def on_calibration(self):
        # Simple modal prompt to set anchor offsets
        techs = ["kyoto", "skyoto", "surf", "lethal_extend"]
        top = tk.Toplevel(self.root)
        top.title("Calibration")
        ttk.Label(top, text="Set anchor offsets (ms), median from your tests").pack(pady=6)
        entries: Dict[str, tk.StringVar] = {}
        for t in techs:
            row = ttk.Frame(top)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=t.title(), width=16).pack(side="left")
            sv = tk.StringVar(value=str(self.cfg["calibration_offsets_ms"].get(t, 0)))
            entries[t] = sv
            ttk.Entry(row, textvariable=sv, width=10).pack(side="left")
        def save_offsets():
            for t, sv in entries.items():
                try:
                    val = max(0, int(float(sv.get())))
                    self.cfg["calibration_offsets_ms"][t] = val
                except Exception:
                    pass
            save_config(self.cfg)
            self.logger.log("[CAL] Saved offsets")
            top.destroy()
        ttk.Button(top, text="Save", command=save_offsets).pack(pady=8)

    def refresh_troubleshooting(self):
        self.troubleshoot_text.delete("1.0", "end")
        admin_txt = "Yes" if is_admin() else "No"
        self.troubleshoot_text.insert("end", f"Administrator: {admin_txt}\n")
        self.troubleshoot_text.insert("end", "If inputs don’t reach game:\n")
        self.troubleshoot_text.insert("end", "- Run as Administrator.\n")
        self.troubleshoot_text.insert("end", "- Ensure Roblox window is focused.\n")
        self.troubleshoot_text.insert("end", "- Verify in-game keybinds match macro config.\n")
        self.troubleshoot_text.insert("end", "- Try Dry-Run to validate timing.\n")


def start_listeners(state: MacroState, gui: GUI, workers: TechWorkers):
    if state.listeners_started:
        return
    state.listeners_started = True

    kb = keyboard
    ms = mouse
    if kb is None or ms is None:
        state.logger.log("[WARN] pynput not available; listeners disabled (Dry-Run OK)")
        return

    def on_press(key):
        try:
            name = None
            if isinstance(key, keyboard.KeyCode):
                name = key.char.lower() if key.char else None
            else:
                # map special keys
                sp = {
                    keyboard.Key.shift: "shift",
                    keyboard.Key.space: "space",
                }
                name = sp.get(key)
            if not name:
                return

            hk = state.cfg.get("hotkeys", {})

            if name == hk.get("global_toggle", "r"):
                if not is_roblox_focused():
                    state.logger.log("[FOCUS] Roblox not focused; toggle ignored")
                    return
                state.enabled = not state.enabled
                state.logger.log(f"[TOGGLE] Enabled={state.enabled}")
                return

            if name == hk.get("emergency_stop", "v"):
                state.emergency = True
                state.ic.release_all()
                state.logger.log("[EMERGENCY] stop activated")
                # reset after short delay
                def clear_em():
                    time.sleep(0.3)
                    state.emergency = False
                threading.Thread(target=clear_em, daemon=True).start()
                return

            if not state.enabled:
                return
            if not is_roblox_focused():
                state.logger.log("[FOCUS] Roblox not focused; input ignored")
                return

            # Auto-Twisted detection: accumulate M1
            if name == "mouse_left" or name == "button_left":
                now = current_millis()
                state.m1_click_times.append(now)
                # keep within 1.2s window
                state.m1_click_times = [t for t in state.m1_click_times if now - t <= 1200]
                if len(state.m1_click_times) >= 4 and state.cfg["tech_enabled"].get("twisted", True):
                    state.logger.log("[AUTO] Twisted trigger (4 M1 in 1200ms)")
                    threading.Thread(target=workers.tech_twisted, daemon=True).start()
                    state.m1_click_times.clear()

            # Tech hotkeys
            if name == hk.get("twisted", "t") and state.cfg["tech_enabled"].get("twisted", True):
                threading.Thread(target=workers.tech_twisted, daemon=True).start()
            elif name == hk.get("kyoto", "y") and state.cfg["tech_enabled"].get("kyoto", True):
                threading.Thread(target=workers.tech_kyoto, daemon=True).start()
            elif name == hk.get("skyoto", "u") and state.cfg["tech_enabled"].get("skyoto", True):
                threading.Thread(target=workers.tech_skyoto, daemon=True).start()
            elif name == hk.get("surf", "i") and state.cfg["tech_enabled"].get("surf", True):
                threading.Thread(target=workers.tech_surf, daemon=True).start()
            elif name == hk.get("lethal_extend", "o") and state.cfg["tech_enabled"].get("lethal_extend", True):
                threading.Thread(target=workers.tech_lethal_extend, daemon=True).start()

        except Exception as e:
            state.logger.log(f"[ERROR] on_press: {e}")

    def on_click(x, y, button, pressed):
        try:
            if pressed and button == mouse.Button.left:
                # feed into Auto-Twisted window when enabled
                now = current_millis()
                state.m1_click_times.append(now)
                state.m1_click_times = [t for t in state.m1_click_times if now - t <= 1200]
                if len(state.m1_click_times) >= 4 and state.cfg["tech_enabled"].get("twisted", True):
                    state.logger.log("[AUTO] Twisted trigger (4 M1 in 1200ms)")
                    threading.Thread(target=workers.tech_twisted, daemon=True).start()
                    state.m1_click_times.clear()
        except Exception as e:
            state.logger.log(f"[ERROR] on_click: {e}")

    threading.Thread(target=lambda: keyboard.Listener(on_press=on_press).run(), daemon=True).start()
    threading.Thread(target=lambda: mouse.Listener(on_click=on_click).run(), daemon=True).start()


def print_acceptance_checklist():
    items = [
        "R toggles system; Status updates",
        "V emergency stop releases inputs",
        "Focus guard prevents input",
        "Admin check warns if not elevated",
        "Tech toggles per-tech",
        "Calibration offsets saved",
        "Mutex blocks concurrent techs",
        "Shift-Lock auto-enable",
        "Camera helpers available",
        "Auto-Twisted trigger",
        "Kyoto/Skyoto/Surf/Lethal default windows",
        "Dry-run prints sequences",
    ]
    print("\nAcceptance Checklist:")
    for it in items:
        print(f" [ ] {it}")
    print()


def main():
    cfg = load_config()
    logger = Logger(cfg.get("log_file"))
    ic = InputController(cfg, logger)
    state = MacroState(cfg, logger, ic)
    workers = TechWorkers(state)

    if not is_admin():
        # GUI modal later; log here
        logger.log("[ADMIN] Not running as Administrator. Some inputs may not register.")

    root = tk.Tk()
    gui = GUI(root, state, workers)
    if not is_admin():
        try:
            messagebox.showwarning(
                title="Administrator rights required",
                message=(
                    "Administrator rights required: Some inputs may not register "
                    "without admin privileges. Close and relaunch as Administrator."
                ),
            )
        except Exception:
            pass

    start_listeners(state, gui, workers)
    print_acceptance_checklist()
    root.mainloop()


if __name__ == "__main__":
    main()

