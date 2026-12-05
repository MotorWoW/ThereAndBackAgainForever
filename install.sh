#!/usr/bin/env bash
# There and Back Again Forever installer for Arch / CachyOS (any distro with the packages below will do).
#
#   ./install.sh                         find WoW Forever by itself (Faugus, Lutris, Bottles, Steam, ~/.wine)
#   ./install.sh --wow "<path to World of Warcraft>" [--flavor _forever_]
#   ./install.sh --no-deps               don't offer to install packages
#
# Installs the app into ~/.local/share/tabaf, the `tabaf` command into ~/.local/bin, the
# Quickshell config into ~/.config/quickshell/tabaf, and the There and Back Again Forever addon into the game,
# then builds the map from your OpenMap. Nothing outside your home folder is touched, except the
# packages, and only if you say yes. An earlier install under the old name (Wayfarer) is carried
# across: its map data and settings move over, and the old command, launcher entry and addon go.
#
# This is the only time a terminal is needed: after it, everything is in the map (its Setup tab).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/tabaf"
APP="$DATA/app"
BIN="$HOME/.local/bin"
QS_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/quickshell"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/tabaf"
# the old name's places (before 1.4)
OLD_DATA="${XDG_DATA_HOME:-$HOME/.local/share}/wayfarer"
OLD_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/wayfarer"
# where 1.5.0 to 1.7.0 put the app by mistake (the map window then looked for the map there)
WRONG_DATA="${XDG_DATA_HOME:-$HOME/.local/share}/there"
WRONG_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/there"

gold() { printf '\033[33m%s\033[0m\n' "$*"; }
dim() { printf '\033[2m%s\033[0m\n' "$*"; }
die() { printf '\033[31m%s\033[0m\n' "$*" >&2; exit 1; }

DEPS=1
SETUP_ARGS=()
while [ $# -gt 0 ]; do
    case "$1" in
        --no-deps) DEPS=0 ;;
        --wow|--flavor) SETUP_ARGS+=("$1" "$2"); shift ;;
        -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
        *) die "Unknown option: $1 (try --help)" ;;
    esac
    shift
done

gold "There and Back Again Forever: an explorer's chart for WoW Forever"
echo

# ---------------------------------------------------------------- packages
need=()
command -v python3 >/dev/null || need+=(python)
python3 -c 'import PIL' 2>/dev/null || need+=(python-pillow)
python3 -c 'import numpy' 2>/dev/null || need+=(python-numpy)
python3 -c 'import scipy' 2>/dev/null || need+=(python-scipy)        # (routes over the ground)
command -v qs >/dev/null || command -v quickshell >/dev/null || need+=(quickshell)
command -v grim >/dev/null || optional_grim=1                       # (only for live position, which is off by default)
if [ ${#need[@]} -gt 0 ]; then
    if [ "$DEPS" = 1 ] && command -v pacman >/dev/null; then
        gold "Needs: ${need[*]}"
        read -r -p "Install them with 'sudo pacman -S --needed ${need[*]}'? [Y/n] " yn
        case "${yn:-y}" in
            [Yy]*) sudo pacman -S --needed "${need[@]}" ;;
            *) die "Install ${need[*]} and run this again." ;;
        esac
    else
        echo "Missing: ${need[*]}"
        dim "(on Arch / CachyOS: sudo pacman -S --needed ${need[*]})"
        [[ " ${need[*]} " == *" quickshell "* ]] && [ ${#need[@]} -eq 1 ] || die "Install them and run this again."
        dim "Carrying on without Quickshell: install it before opening the map."
    fi
fi

if [ "${optional_grim:-0}" = 1 ]; then
    # (offered now, so the map never has to send anyone to a terminal for it)
    if [ "$DEPS" = 1 ] && command -v pacman >/dev/null; then
        gold "Optional: grim (a screenshot tool). Only live position needs it, and that's off unless you turn it on."
        read -r -p "Install it with 'sudo pacman -S --needed grim'? [Y/n] " yn
        case "${yn:-y}" in
            [Yy]*) sudo pacman -S --needed grim || dim "grim didn't install: live position won't work until it's there." ;;
            *) dim "Skipped: live position won't work without grim (run this installer again to add it)." ;;
        esac
    else
        dim "Optional: grim isn't installed. Only live position (off by default) needs it."
    fi
fi

# ---------------------------------------------------------------- an install under the old name
if [ -d "$OLD_DATA" ] || [ -d "$OLD_CONF" ] || [ -e "$BIN/wayfarer" ] || [ -L "$QS_DIR/wayfarer" ]; then
    gold "Carrying Wayfarer across to the new name"
    command -v qs >/dev/null && qs kill -c wayfarer >/dev/null 2>&1 || true
    pkill -f 'python3? -m wayfarer( |$)' 2>/dev/null || true       # its sync, bakes and live reader
    if [ -d "$OLD_DATA" ]; then
        if [ -e "$DATA" ]; then
            dim "  Both $OLD_DATA and $DATA exist: keeping the new one. Delete the old one when you like."
        else
            mv "$OLD_DATA" "$DATA"
            echo "  map data: $OLD_DATA -> $DATA"
        fi
    fi
    if [ -d "$OLD_CONF" ] && [ ! -e "$CONF" ]; then
        mv "$OLD_CONF" "$CONF"
        echo "  settings: $OLD_CONF -> $CONF"
    fi
    [ -L "$QS_DIR/wayfarer" ] && rm "$QS_DIR/wayfarer"
    if [ -f "$BIN/wayfarer" ] && grep -q "installed by install.sh" "$BIN/wayfarer"; then rm "$BIN/wayfarer"; fi
    rm -f "$APPS/wayfarer.desktop"
    echo "  removed the old wayfarer command, launcher entry and Quickshell config"
    dim "  (the old Wayfarer Sync addon is swapped for the new one by the setup below)"
    echo
fi

# ---------------------------------------------------------------- 1.5.0 to 1.7.0's wrong folder
# (the app went to ~/.local/share/there while the map was built in ~/.local/share/tabaf: the map
# window's settings, pins and learned pace went with the app, so they come across first)
if [ -f "$WRONG_DATA/app/tabaf/__init__.py" ]; then
    gold "Moving the app back from $WRONG_DATA"
    command -v qs >/dev/null && qs kill -c tabaf >/dev/null 2>&1 || true
    mkdir -p "$DATA"
    for f in prefs.json screens.json; do
        [ -f "$WRONG_DATA/$f" ] && mv -f "$WRONG_DATA/$f" "$DATA/$f" && echo "  $f: $WRONG_DATA -> $DATA"
    done
    rm -rf "$WRONG_DATA"
    echo
fi
if [ -f "$WRONG_CONF/config.json" ]; then
    if [ ! -e "$CONF/config.json" ]; then mkdir -p "$CONF"; mv "$WRONG_CONF/config.json" "$CONF/config.json"; fi
    rm -rf "$WRONG_CONF"
fi

# ---------------------------------------------------------------- the app
gold "Installing to $APP"
# (a map window that's open runs the old app: it's closed, and opens on the new one)
command -v qs >/dev/null && qs kill -c tabaf >/dev/null 2>&1 || true
pkill -f 'python3? -m tabaf (sync|live)' 2>/dev/null || true
mkdir -p "$DATA" "$BIN" "$QS_DIR" "$APPS"
rm -rf "$APP.new"
cp -r "$HERE/app" "$APP.new"
find "$APP.new" -name '__pycache__' -prune -exec rm -rf {} +
rm -rf "$APP"
mv "$APP.new" "$APP"

cat > "$BIN/tabaf" <<EOF
#!/bin/sh
# There and Back Again Forever's command (installed by install.sh)
PYTHONPATH="$APP\${PYTHONPATH:+:\$PYTHONPATH}" exec python3 -m tabaf "\$@"
EOF
chmod +x "$BIN/tabaf"

# the Quickshell config: a link to the app's shell folder, and where things are
if [ -e "$QS_DIR/tabaf" ] && [ ! -L "$QS_DIR/tabaf" ]; then
    mv "$QS_DIR/tabaf" "$QS_DIR/tabaf.backup.$(date +%s)"
fi
ln -sfn "$APP/shell" "$QS_DIR/tabaf"
cat > "$APP/shell/install.json" <<EOF
{ "cli": "$BIN/tabaf", "data": "$DATA" }
EOF

# the launcher icon, in every size launchers look for, and as SVG
for png in "$APP"/icons/tabaf-*.png; do
    n="${png##*/tabaf-}"; n="${n%.png}"
    mkdir -p "$ICONS/${n}x${n}/apps"
    cp "$png" "$ICONS/${n}x${n}/apps/tabaf.png"
done
mkdir -p "$ICONS/scalable/apps"
cp "$APP/icons/tabaf.svg" "$ICONS/scalable/apps/tabaf.svg"
touch "$ICONS" 2>/dev/null || true                                  # (tells icon caches to look again)
if command -v gtk-update-icon-cache >/dev/null && [ -f "$ICONS/index.theme" ]; then
    gtk-update-icon-cache -q -t "$ICONS" 2>/dev/null || true
fi

cat > "$APPS/tabaf.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=There and Back Again Forever
GenericName=WoW Forever map
Comment=OpenMap's world map with your explored areas and route planning
Exec=$BIN/tabaf toggle
Icon=tabaf
Categories=Game;Utility;
Terminal=false
StartupWMClass=tabaf
EOF
# (1.8 had a second entry, the map over the game: gone since 1.9)
rm -f "$APPS/tabaf-overlay.desktop"

# ---------------------------------------------------------------- the game side and the map
echo
SETUP_OK=1
"$BIN/tabaf" setup "${SETUP_ARGS[@]}" || SETUP_OK=0

echo
if [ "$SETUP_OK" = 1 ]; then
    gold "Done."
else
    gold "Installed, but setup didn't finish (see above)."
    echo "Open the map: its Setup tab finishes it (and asks for the game's folder if it couldn't find it)."
fi
# key binds and window rules that still use the old name
NIRI="${XDG_CONFIG_HOME:-$HOME/.config}/niri"
if [ -d "$NIRI" ] && grep -rnI --include='*.kdl' 'wayfarer' "$NIRI" >/dev/null 2>&1; then
    echo
    gold "Your niri config still says wayfarer: change it to tabaf on these lines"
    grep -rnI --include='*.kdl' 'wayfarer' "$NIRI" | sed 's/^/  /'
fi
case ":$PATH:" in
    *":$BIN:"*) ;;
    *) dim "Note: $BIN isn't on your PATH; use the full path, or add it (fish: fish_add_path ~/.local/bin)." ;;
esac
cat <<EOF

  Open the map: "There and Back Again Forever" in your app launcher.
  Everything else is in the map, no terminal needed: its Setup tab rebuilds the map, checks the
  setup, and adds a key for it to niri.

  In game: make sure "There and Back Again Forever" is ticked in the AddOns list, log in, type /reload.
  Plan a route on the map, press "Copy for the game", then in game: /there and Ctrl+V.

EOF
