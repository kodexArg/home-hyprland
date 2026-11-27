# Hosts, monitors and version compatibility

Identify the host with `hostname` before editing. Profiles live in `~/home-hyprland/hypr/profiles/`.

## Hosts

- `debian-sid`: Sid, main desktop.
  - Debian sid, Hyprland 0.56.x.
  - GPU: NVIDIA RTX 2060 Super + AMD.
  - Profile: `hypr/profiles/debian-sid.lua`.
- `kdxsid`: TUF, Asus notebook.
  - Debian sid, Hyprland 0.56.x.
  - GPU: NVIDIA + Renoir.
  - Profile: `hypr/profiles/kdxsid-tuf.lua` (also `kdxsid-tuf.hypridle.conf`, `README-kdxsid.md`).
- `zensid`: Zen, Zenbook i5-5200U.
  - Debian 13 trixie, Hyprland 0.55.x.
  - GPU: Intel HD 5500.
  - Profile: `hypr/profiles/zensid.lua` (also `zensid.hypridle.conf`, `README-zensid.md`).

## Monitors on Sid (`debian-sid`)

- Two HDMI panels, 1920x1080 @ 100 Hz, landscape (`transform 0`, scale 1).
- Left, at `-1920,0`: `desc:ASUSTek COMPUTER INC VA27EHF`.
- Right, at `0,0`: `desc:AOC G2790G4`.
- Always bind by `desc:` (EDID), never by connector name (`HDMI-A-*`): connectors can rotate between reboots.
- No automatic DPMS on Sid (dual-GPU). Recover with `hypr-monitor-heal` (`Super+Shift+O`).

## Version compatibility (0.55 vs 0.56)

- Zen runs 0.55.x, so shared profiles may use only `hl.*` API that exists in 0.55.
- Do not use in shared profiles: `hl.dsp.release_input_capture`, `hl.workspace.change_id`, `hl.is_key_down`, `hl.get_loaded_plugins`.
- Verify the running version with `hyprctl version`.
- Classic dispatchers (`focusmonitor`, `focuswindow`) fail on 0.56+; use `hl.dsp.*` always.
