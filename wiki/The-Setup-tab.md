# The Setup tab

Everything a terminal used to be for is in the map's **Setup** tab (the fourth tab, or `S` on the
folded rail). While a job runs, the tab's button says *Setup (…)*, and the tab shows how it's going
and, if it stops, the last lines it printed.

![The Setup tab](https://raw.githubusercontent.com/MotorWoW/ThereAndBackAgainForever/main/docs/images/setup.jpg)

## The map

- **Set up** (on a map that isn't built yet, also a button on the map itself): finds the game and
  OpenMap, installs the addon, builds the map, and reads the ground and the minimap detail from your
  game files. A few minutes the first time.
- If it **can't find the game**, it asks for the game's `World of Warcraft` folder (the one with
  `_forever_` in it; on Linux, inside your Wine prefix, e.g.
  `~/Faugus/battlenet/drive_c/Program Files (x86)/World of Warcraft`). Paste it and press *Use this folder*.
- **Rebuild the map**: the map again from OpenMap, and the addon's list of places with it. You rarely
  need it: the open map checks every half a minute whether OpenMap has been updated (the CurseForge app
  does that while you're away) and rebuilds by itself. `/reload` in game afterwards.
- **Full setup again**: the whole setup, as the first time.

## The key

One key that shows or hides the map from anywhere, the game too.

- **On niri** (25.11 or newer): pick a key (Mod+Alt+M to start with; Mod is the Super key) and press
  *Add this key to niri*. It goes in a file of its own, `tabaf.kdl` beside niri's `config.kdl`, with
  one `include "tabaf.kdl"` line at the top of `config.kdl`, so anything of your own wins over it.
  Your config is backed up first (`config.kdl.tabaf-backup-…`), niri checks the change before anything
  is written, a key you already use is refused rather than taken, and niri picks it up straight away.
  The same file makes the map's window float. *Remove it* takes both out again. If you bound a key to
  `tabaf toggle` by hand, the tab sees it and leaves it be.
- **On Windows**: pick a key (Ctrl+Alt+M to start with) and press *Use this key*. It's off until you
  do, because while the map runs it takes that key from every other program, WoW included.
- **Other Linux desktops**: add a shortcut in the desktop's keyboard settings that runs
  `~/.local/bin/tabaf toggle`.

## From the game's files

- **Make the minimap detail** (again): the game's own minimap, blended in up close. It starts by
  itself after your first `/reload`; the tab shows why if it couldn't.
- **Read the ground** (again): the terrain, water, bridges and caves the route planner follows. It's
  read during setup. Do it again after a big game patch.

## Check

**Check** shows what the map found: its config, the game folders it sees, OpenMap's version, whether
the addon is installed, your saved data, the ground and the live-position setup, and anything
missing. Paste it into an [issue](https://github.com/MotorWoW/ThereAndBackAgainForever/issues) if
you need help; it holds no passwords.
