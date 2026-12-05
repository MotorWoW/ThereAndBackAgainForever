#!/usr/bin/env bash
# Removes There and Back Again Forever: the app, its command, its Quickshell config link, launcher entry and icon, and (if
# you say so) the There and Back Again Forever addon from the game. Your SavedVariables are left alone.
set -euo pipefail
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/tabaf"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/tabaf"
QS="${XDG_CONFIG_HOME:-$HOME/.config}/quickshell/tabaf"

addon=""
if [ -f "$CONF/config.json" ]; then
    flavor=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("flavor",""))' "$CONF/config.json" 2>/dev/null || true)
    [ -n "$flavor" ] && [ -d "$flavor/Interface/AddOns/ThereAndBackAgainForever" ] && addon="$flavor/Interface/AddOns/ThereAndBackAgainForever"
fi

command -v qs >/dev/null && qs kill -c tabaf >/dev/null 2>&1 || true
# (the map's key in niri, if the Setup tab added one: its include line and tabaf.kdl)
[ -x "$HOME/.local/bin/tabaf" ] && "$HOME/.local/bin/tabaf" keys --remove >/dev/null 2>&1 || true
[ -L "$QS" ] && rm "$QS"
rm -f "$HOME/.local/bin/tabaf" "${XDG_DATA_HOME:-$HOME/.local/share}/applications/tabaf.desktop" "${XDG_DATA_HOME:-$HOME/.local/share}/applications/tabaf-overlay.desktop"
rm -f "${XDG_DATA_HOME:-$HOME/.local/share}"/icons/hicolor/*/apps/tabaf.png "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps/tabaf.svg"
rm -rf "$DATA" "$CONF"
echo "Removed the app, its map data and settings."

if [ -n "$addon" ]; then
    read -r -p "Also remove the There and Back Again Forever addon from the game ($addon)? [y/N] " yn
    case "$yn" in [Yy]*) rm -rf "$addon"; echo "Addon removed." ;; *) echo "Addon kept." ;; esac
fi
