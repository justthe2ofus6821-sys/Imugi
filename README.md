# TSB Garou Tech-Macro (Accessibility Edition)

Version: v0.1.0

This tool is intended to assist disabled players in The Strongest Battlegrounds (Roblox) by enabling reliable, timing-sensitive technique execution for Hero Hunter / Garou under high latency. We have explicit permission from the game developers to provide this tool for accessibility.

If you are not disabled and choose to use this tool, you may be engaging in unethical behavior and bypassing intended mechanics. Please respect the community and the game's rules.

## Features

- Global enable/disable toggle and emergency stop
- Focus guard: only acts when the Roblox window is active
- Admin privilege check and warnings
- Per-tech hotkeys and toggles (Twisted, Kyoto, Skyoto, Surf, Lethal Extend)
- Calibration of anchor offsets per user/ping
- Ping profiles (LOW/MID/HIGH) scaling timing windows
- Optional auto shift-lock and gentle camera alignment helpers
- Dry-run mode for safe validation (no inputs sent)
- Mutex-guarded execution; techs are atomic and not queued
- Tkinter GUI with status, toggles, hotkeys, calibration, troubleshooting

## Ethics & Permission

- Accessibility purpose only. Built for disabled gamers to ensure equitable play.
- Permission granted by The Strongest Battlegrounds developers for accessibility usage.
- Non-disabled usage may be considered unethical or a bypass.

## Requirements

- Windows 10/11
- Python 3.10+
- pip packages: `pynput`, `pygetwindow` (or `pywin32` alternative), `psutil` (optional), `tkinter` (ships with Python on Windows)

Install dependencies:

```bash
pip install pynput pygetwindow psutil
```

## Quick Start

1. Run Command Prompt or PowerShell as Administrator.
2. Start the app:

```bash
python app.py
```

3. In the GUI, configure hotkeys and toggles. Save config.
4. Ensure Roblox is focused. Use Dry-Run first to validate timing without sending inputs.
5. Press the global toggle hotkey (default `R`) to enable. Use `V` for emergency stop.

## Default Hotkeys (Configurable)

- Global ON/OFF: `R`
- Emergency Stop: `V`
- Auto-Twisted: `T`
- Kyoto: `Y`
- Skyoto: `U`
- Surf: `I`
- Lethal Extend: `O`
- Dash: `Q`
- Abilities: `1` Flowing Water, `2` Lethal Whirlwind Stream, `3` Hunter’s Grasp

All bindings are editable in the GUI and persisted to `config.json`.

## Focus Guard

The app checks the active window title for the substring `Roblox`. If Roblox is not focused, inputs are not sent and a warning is logged. The GUI reflects focus status subtly in the Troubleshooting pane.

## Administrator Privileges

Some games ignore synthetic input unless the sender is elevated. The app checks admin status at startup. If not elevated, a modal warns you to relaunch as Administrator.

## Calibration

Timing-sensitive techniques require per-user calibration, especially on high ping. Use the Calibration Mode button to update anchor offsets (ms) for Kyoto, Skyoto, Surf, and Lethal Extend. The app scales times using your selected ping profile.

Recommendations:
- Prefer slightly later windows on high ping; tighten after testing.
- Use Dry-Run to ensure sequence logic is as expected without sending input.

## Techniques (overview)

- Twisted Dash: Dash immediately after the 4th M1 to reduce knockback window.
- Kyoto: Flowing Water → side/back dash → Lethal Whirlwind Stream.
- Skyoto: Jump/uptilt variant of Kyoto.
- Surf: Hunter’s Grasp ride forward, then dash to extend.
- Lethal Extend: Dash after Lethal slam to re-catch.

All techniques are atomic and mutex-guarded.

## Troubleshooting

If inputs do not reach the game:
- Run as Administrator.
- Ensure Roblox window is focused.
- Verify in-game keybinds match your macro config.
- Try Dry-Run mode to validate timing without inputs.

## Logging

Console logging with timestamps; optional file logging to `macro.log`. Logs include decisions, timing choices, blocked triggers, focus/admin warnings.

## Config Persistence

`config.json` is created on first run and stores: ping profile, camera multiplier, dry-run toggle, auto-shift-lock, auto-camera-align, hotkeys, per-tech timing overrides, and calibrated offsets.

## Roadmap / Notes

- Optional overlay and log viewer.
- Per-direction presets for techniques.

## Legal & Attribution

This tool interacts with the Roblox client via keyboard and mouse input. All trademarks and game content are property of their respective owners. This project provides accessibility assistance and does not modify the game client.

GitHub: <placeholder>