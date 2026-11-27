---
name: k--hyprland
description: >-
  Context skill: operates Hyprland + AGS bar on kodex's hosts (Sid, TUF, Zen): hyprctl hl.dsp, Lua config, monitors, keybinds, helpers. Use with /k--hyprland or "hyprland", "barra AGS", "monitores".
metadata:
  tipo: ctx
---

# k--hyprland

Single operator for Hyprland + AGS (Aylur's GTK Shell) on kodex's Linux hosts. GNOME always stays as the fallback session in GDM: never remove it and never force `XDG_CURRENT_DESKTOP` globally.

## Rules

1. Lua first: edit `~/.config/hypr/hyprland.lua` and keep the repo `~/home-hyprland/` in sync. `.conf` (hyprlang) is deprecated since 0.55; translate any hyprlang example to `hl.*`.
2. Live state wins: read `~/.config/hypr/hyprland.lua` and `~/.config/ags/` before touching anything.
3. Dispatch in Lua syntax: `hyprctl dispatch 'hl.dsp.focus({ workspace = 1 })'` or `hl.dsp.focus({ monitor = "..." })`. Classic `focusmonitor` / `focuswindow` fail on 0.56+.
4. Bind monitors by `desc:` (EDID), never by connector name (`HDMI-A-*`), which rotates between reboots.
5. Shared profiles must use only `hl.*` API valid in 0.55 (Zen runs 0.55). Banned list and per-host detail: `references/hosts.md`.
6. Inspect with the hyprmcp MCP server when available (`list_monitors`, `list_workspaces`, `list_clients`, `list_layers`, `get_active_window`, `dispatch_command`, `reload_config`); otherwise `hyprctl *-j` or the wrappers in `~/Services/HyprControl/scripts/` (`hc-query.sh`, `hc-focus-monitor.sh`, `hc-focus-workspace.sh`, `hc-smoke.sh`).
7. AGS bar lives in `~/.config/ags/` (`app.ts`, `widget/`, `icons/`, `style.scss`) with no hot-reload: apply changes with `ags quit` and relaunch, or restart `ags-hyprland.service`.
8. Permission or critical env changes need a full Hyprland restart. No automatic DPMS on Sid (dual-GPU); recover monitors with `hypr-monitor-heal` (`Super+Shift+O`).

## Steps

1. Check host and session: `hostname`, `echo $XDG_CURRENT_DESKTOP`. Read `references/hosts.md` for that host's profile.
2. Inspect live state (hyprmcp, or `hyprctl monitors -j`, `workspaces -j`, `clients -j`).
3. Read the affected live config (`hyprland.lua` and/or `~/.config/ags/`).
4. Apply the minimal change.
5. Reload (`reload_config` / `hyprctl reload`, or restart AGS) and verify (`list_monitors` / `list_layers` / `hyprctl monitors -j`).
6. If it is a permanent system decision, record it in `~/Documents/System/ADRs/`.

## References

- Hosts, monitors, version compatibility: `references/hosts.md` (read first on every invocation).
- Live config: `~/.config/hypr/hyprland.lua`, `~/.config/hypr/hyprpaper.conf`, `~/.config/ags/`.
- Host helpers in `~/.local/bin/`: `hypr-monitor-heal`, `hypr-zoom-toggle`, `hypr-screenshot`, `hypr-record`, `hypr-reveal-all`, `kdx-share`.
- Repo SSOT: `~/home-hyprland/` (`hypr/`, `ags/`, `bin/`, `systemd/`).
- Detailed docs, read per task:
- Detail docs in `references/`, read by task: `hardware.md`, `hyprland.md`, `hyprland-docs.md` (Lua 0.55 API), `debian.md`, `adrs.md`, `keybinds.md`, `host-commands.md`, `record.md`, `ags.md`, `this-machine.md`.
  - Action facade and `hc-*.sh` wrappers: `~/Services/HyprControl/` (`scripts/`, `catalog/`).
