# Troubleshooting

First, the map's **Setup** tab → **Check**: it lists what the map found and what's missing. If that
doesn't settle it, [open an issue](https://github.com/MotorWoW/ThereAndBackAgainForever/issues) with
what *Check* says.

## The map

- **"No map yet"**: press **Set up**. It needs OpenMap in the game's AddOns folder; if it can't find
  the game, it asks for the folder.
- **The world shows, but no shading or progress**: tick *There and Back Again Forever* in the game's
  AddOns list, log in and `/reload`.
- **Places sit slightly off after an OpenMap update**: the map rebuilds by itself within half a minute;
  if not, Setup tab → **Rebuild the map**. Then `/reload` in game.
- **No minimap detail**: the Setup tab says why, and makes it again. It reads the game's `Data` folder
  (beside `_forever_`).
- **The map won't open (Windows)**: `%LOCALAPPDATA%\tabaf\map.log` says why. Running `Install.cmd`
  again repairs the install.
- **The map won't open (Linux)**: run `tabaf open` in a terminal to see what Quickshell says.

## Routes

- **Routes are straight lines**: the Route tab says why. Usually the ground isn't read yet (it starts by
  itself; the Setup tab shows any error and reads it again), or SciPy is missing (run the installer
  again).
- **"Couldn't be traced on the ground"**: something the terrain doesn't join up, most often a lift
  (Thunder Bluff, Undercity) or a door. Those legs are drawn straight.
- **A stop won't tick off in game**: `/there next` skips it. Indoor places (caves, buildings) only count
  once you're inside.
- **Ctrl+V does nothing in game (Linux)**: the clipboard has to cross from Wayland to the game. On niri
  that's xwayland-satellite's job, so keep it up to date.

## The addon

- **Its places to explore look empty after a CurseForge update**: the desktop map fills them back in
  by itself while it's open; `/reload` afterwards.
- **"Live position is off until you accept its disclaimer"** at login: live position was on before
  the disclaimer existed (1.5). Turn it on again in `/there` → Options.

## Live position

See [[Live position|Live-position#when-it-doesnt-work]]: it has to be on in game *and* on the map,
the game has to be on screen, and on Windows WoW has to be in *Windowed (Fullscreen)*.

## The key

- **niri says the config has an error after adding the key**: it can't, because niri checks it before
  it's written; but if you edited `tabaf.kdl` by hand, Setup tab → *Remove it*, then add it again. Your
  config before the change is beside it, as `config.kdl.tabaf-backup-…`.
- **"… is already bound"**: pick another key, or take it out of your own config first.
- **Windows: "already used by another program"**: another program holds that key; pick another.
