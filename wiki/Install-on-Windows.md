# Install on Windows

> **Beta.** The Windows map is new in 1.9. Everything but the Windows-only parts is tested the same
> as on Linux; if something's off, please [open an issue](https://github.com/MotorWoW/ThereAndBackAgainForever/issues)
> with `%LOCALAPPDATA%\tabaf\map.log` attached.

## What you need

- Windows 10 or 11 (64-bit).
- WoW Forever from Battle.net, with **OpenMap** in its AddOns (the map is drawn from its files) and,
  for the arrow, **TomTom**.
- About 400 MB of disk space for the map's own Python and its packages.
- No administrator rights.

## Install (or update)

1. Download `tabaf-<version>-windows.zip` from
   [Releases](https://github.com/MotorWoW/ThereAndBackAgainForever/releases/latest).
2. Right-click it, **Extract All**, and open the `tabaf` folder inside.
3. Double-click **`Install.cmd`**. If Windows says it protected your PC (the file came from the
   internet), choose **More info**, then **Run anyway**.
4. Answer its questions. The first time it downloads a few hundred MB.

It:

- installs **Python 3.12** for you if there isn't a Python 3.10 or newer (it asks first; with
  winget, or python.org's installer, for you only),
- gives the map a Python of its own in `%LOCALAPPDATA%\tabaf\python`, with Qt (PySide6), NumPy, SciPy
  and Pillow,
- puts the app in `%LOCALAPPDATA%\tabaf\app`, and *There and Back Again Forever* in the Start menu,
- adds an entry in **Settings → Apps** to uninstall it,
- asks whether to start the map in the tray when Windows starts (so its key always works),
- finds the game (the registry, Battle.net's install folder, and `World of Warcraft` on every drive),
  installs the addon, builds the map from OpenMap and reads the ground for routes, then opens the map.

If it can't find the game, the map's [[Setup tab|The Setup tab]] asks for the `World of Warcraft`
folder. Running `Install.cmd` again updates it; your map, settings and pins stay in
`%LOCALAPPDATA%\tabaf` (settings in `%APPDATA%\tabaf`).

## How it differs from Linux

- **The window and the tray.** Closing the window leaves the map in the tray (its icon by the
  clock), where its key still works. Click the icon to show it again; *Quit* is in its menu.
  Starting it from the Start menu again shows the one that's running.
- **The key.** The Setup tab sets one key that shows or hides the map from anywhere, the game too
  (Ctrl+Alt+M to start with). It's off until you set it, because while the map runs it takes that
  key from every other program, WoW included: pick one you don't use in game.
- **[[Live position]]** reads the screen with Windows' own screen copy (no grim). Set WoW's
  **Display Mode** to **Windowed (Fullscreen)** for it: in true fullscreen the screen copy can't see
  the game.
- **Copy for the game** goes straight to the Windows clipboard: `/there` and Ctrl+V in game.

## Uninstall

**Settings → Apps → There and Back Again Forever → Uninstall**, or the Start menu's *Uninstall There
and Back Again Forever*. It closes the map, removes its Start menu entries and its Python, asks
before taking the addon out of the game, and asks before deleting your map's data (keep it, and
installing again picks it up).
