# Install on Linux

## What you need

| | |
|---|---|
| System | Made for **CachyOS / Arch with niri**. Any Wayland desktop shows the map; the key that shows it is set up for you on niri, and by hand elsewhere |
| Packages | `quickshell`, `python`, `python-pillow`, `python-numpy`, `python-scipy`. The installer offers to install them with pacman. Optional: `grim`, only for [[Live position]] |
| In game | **OpenMap** (required: the map is drawn from its files), **TomTom** (recommended: the arrow), and **There and Back Again Forever** (the installer puts it in the game) |

The game runs under Wine or Proton (Faugus, Lutris, Bottles, Steam or a plain `~/.wine`); the
installer looks in all of them.

## Install (or update)

Download `tabaf-<version>-linux.tar.gz` from
[Releases](https://github.com/MotorWoW/ThereAndBackAgainForever/releases/latest), then:

```sh
cd ~/Downloads
tar xf tabaf-*-linux.tar.gz
cd tabaf
./install.sh
```

That's the only time you need a terminal. It:

- offers to install the packages above (and grim) with pacman,
- puts the app in `~/.local/share/tabaf`, the `tabaf` command in `~/.local/bin`, the Quickshell
  config at `~/.config/quickshell/tabaf`, and a *There and Back Again Forever* launcher entry with
  its icon,
- finds the game, installs the addon in its `Interface/AddOns`, builds the map from OpenMap (about a
  minute) and reads the ground for routes from your game files (a few minutes, once).

If it can't find the game, open the map anyway: its [[Setup tab|The Setup tab]] asks for the
game's `World of Warcraft` folder. Running `./install.sh` again updates it; your map, settings and
pins stay.

Then open **There and Back Again Forever** from your launcher, and see [[Using the map]].

## A key for the map (niri)

The Setup tab adds one for you: pick a key (Mod+Alt+M to start with) and press *Add this key to
niri*. See [[The Setup tab]]. On another desktop, add a shortcut in its keyboard settings that
runs `~/.local/bin/tabaf toggle`.

To make the map's window float on niri by hand instead:

```kdl
window-rule {
    match app-id="^tabaf$"
    open-floating true
}
```

## Upgrading

- **From 1.5.0 – 1.7.0**: those put the app in `~/.local/share/there` by mistake. Installing moves it
  back, with your settings and pins.
- **From 1.8**: the over-the-game window is gone; its launcher entry is removed, and its key (if you
  set one) now just shows or hides the map.
- **From Wayfarer** (before 1.4): **close the game first**, then run `./install.sh`. It moves your map
  data and settings across, swaps the old Wayfarer Sync addon for the new one and copies its saved
  data (explored areas, known flight paths, your route), and removes the old command, launcher entry
  and Quickshell config. If the game is open it leaves the old addon alone and asks you to close the
  game and press *Set up*. Afterwards the in-game command is `/there`. In your niri config, change
  `wayfarer` to `tabaf`: the installer points out the lines.

## Uninstall

`./uninstall.sh` from the folder you installed from removes the app, its command, launcher entry,
icon, Quickshell config, its key in niri (if the Setup tab added one), its map data and settings. It
asks before taking the addon out of the game. The game's own saved data is left alone.
