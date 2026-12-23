#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'U'
Usage: ./install.sh [--dry-run] [--bar-only]

Copies this desktop into your HOME, adapted to your machine:
  - your HOME and this clone replace the author's paths
  - every monitor uses its preferred mode, placed automatically
  - the author's GPU order is dropped; NVIDIA settings stay only if you have NVIDIA

Whatever it replaces is saved first in ~/.local/state/home-hyprland/.

  --dry-run   say what would be written, change nothing
  --bar-only  only the AGS bar, its helpers and its service
U
}

DRY=0
BAR_ONLY=0
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY=1 ;;
    --bar-only) BAR_ONLY=1 ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
done

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
BACKUP="$HOME/.local/state/home-hyprland/backup-$(date +%Y%m%d-%H%M%S)"
AGS="$(command -v ags || echo /usr/local/bin/ags)"

for value in "$HOME" "$REPO" "$CONFIG" "$AGS"; do
  if [[ "$value" == *[\|\&\\]* || "$value" == *[[:space:]]* ]]; then
    echo "Unsupported character in path: $value" >&2
    exit 1
  fi
done

missing=()
for cmd in Hyprland ags hyprpaper hypridle kitty grim slurp wpctl; do
  command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd")
done
((${#missing[@]} == 0)) || echo "Not installed yet: ${missing[*]}"

put() {
  local src="$1" dst="$2" mode="${3:-644}"
  if ((DRY)); then
    echo "would write $dst"
    return
  fi
  if [[ -e "$dst" || -L "$dst" ]]; then
    mkdir -p "$BACKUP/$(dirname "${dst#"$HOME"/}")"
    cp -a "$dst" "$BACKUP/${dst#"$HOME"/}"
    rm -f "$dst"
  fi
  mkdir -p "$(dirname "$dst")"
  if grep -Iq . "$src"; then
    sed -e "s|/home/kodex/home-hyprland|@REPO@|g" \
        -e "s|/usr/local/bin/ags|@AGS@|g" \
        -e "s|/home/kodex/.config|@CONFIG@|g" \
        -e "s|/home/kodex|$HOME|g" \
        -e "s|@REPO@|$REPO|g" -e "s|@AGS@|$AGS|g" -e "s|@CONFIG@|$CONFIG|g" \
        "$src" > "$dst"
  else
    cp "$src" "$dst"
  fi
  chmod "$mode" "$dst"
}

put_tree() {
  local src="$1" dst="$2" mode="${3:-644}" file
  while IFS= read -r -d '' file; do
    put "$file" "$dst/${file#"$src"/}" "$mode"
  done < <(find "$src" -type f -not -path '*/node_modules/*' -not -path '*/@girs/*' -not -path '*/docs/*' -print0 | sort -z)
}

put_tree "$REPO/ags" "$CONFIG/ags"
put_tree "$REPO/bin" "$HOME/.local/bin" 755
put "$REPO/systemd/user/ags-hyprland.service" "$CONFIG/systemd/user/ags-hyprland.service"

if ((!BAR_ONLY)); then
  put_tree "$REPO/kitty" "$CONFIG/kitty"
  for file in hyprland.lua panels.lua hypridle.conf hyprpaper.conf; do
    put "$REPO/hypr/$file" "$CONFIG/hypr/$file"
  done
  if ((!DRY)); then
    lua="$CONFIG/hypr/hyprland.lua"
    sed -i -e '/^hl\.monitor({ output = aoc,/d' \
      -e 's|^hl\.monitor({ output = asus,.*|hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })|' \
      -e '/^hl\.env("AQ_DRM_DEVICES"/d' \
      -e "s|$REPO/hypr/panels.lua|$CONFIG/hypr/panels.lua|g" "$lua"
    [[ -e /proc/driver/nvidia/version ]] ||
      sed -i -e '/^hl\.env("LIBVA_DRIVER_NAME"/d' -e '/^hl\.env("__GLX_VENDOR_LIBRARY_NAME"/d' -e '/^hl\.env("NVD_BACKEND"/d' "$lua"
    sed -i 's|^local DEFAULT = .*|local DEFAULT = ""|' "$CONFIG/hypr/panels.lua"
  fi
fi

if ((DRY)); then
  echo "Dry run: nothing was changed."
  exit 0
fi

[[ ! -d "$BACKUP" ]] || echo "Previous files: $BACKUP"
if ((!BAR_ONLY)) && command -v Hyprland >/dev/null 2>&1; then
  Hyprland --verify-config -c "$CONFIG/hypr/hyprland.lua" 2>&1 | tail -n 1
fi
echo "Done. Next: systemctl --user daemon-reload, then log in to Hyprland."
((!BAR_ONLY)) || echo "Bar only: start it with systemctl --user start ags-hyprland.service"
