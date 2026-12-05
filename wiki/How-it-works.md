# How it works

## The pieces

- **The addon** (`app/addon/ThereAndBackAgainForever`, Lua): records exploration (OpenMap's rules,
  worked out in game), where the zones sit, your position, flight paths, hearthstone and mount speed,
  into its SavedVariables when you `/reload` or log out; follows routes with TomTom; draws the
  live-position strip when that's on.
- **The `tabaf` helper** (`app/tabaf`, Python): finds the game and OpenMap, installs the addon, builds
  the map's data and pictures from OpenMap (`world.json`), reads the game's own files for the minimap
  detail and the ground, watches the SavedVariables and turns them into `state.json`, plans routes,
  reads the live-position strip, and sets up the key.
- **The map** (`app/shell`, QML): the same map on both systems. On Linux, Quickshell shows it
  (`shell.qml`); on Windows, a small Qt for Python program does (`tabaf/winapp.py`, `win.qml`). Either
  way the map runs the helper's jobs and reloads its files when they change.

## The ground

Routes are planned on a grid of 8⅓-yard squares, one for every two of the game's terrain vertices.
Each square knows the ground's height, the water over it (and whether it's lava or slime), and the
floors of any building there: a bridge's deck, a cave's tunnel, a city's streets. A step is walkable
if it's no steeper than about 50°, checked at the game's own 4-yard spacing, so a cliff between two
squares still counts.

## The planner

It finds the quickest way between the stops (each against its nearest few) over that grid. It adds
flights (at 434% of running speed, plus 20 seconds to board and land) and boats (about 2 minutes'
wait and the crossing), and the hearthstone where it's ready and quicker. It orders the stops by
those times, then traces each leg and straightens it where nothing's in the way. Danger avoidance
makes the grid dearer round zones far above you and the other faction's towns, without changing the
times shown.

## The files

| | Linux | Windows |
|---|---|---|
| The app | `~/.local/share/tabaf/app` | `%LOCALAPPDATA%\tabaf\app` |
| The map's data, your prefs and pins | `~/.local/share/tabaf` | `%LOCALAPPDATA%\tabaf` |
| Settings (where the game is) | `~/.config/tabaf/config.json` | `%APPDATA%\tabaf\config.json` |
| The addon's saved data | the game's `WTF/Account/*/SavedVariables/ThereAndBackAgainForever.lua` | the same |

The map's art is Blizzard's, loaded from your OpenMap install and, for the minimap and the ground,
read from your own game files. The game's files are only read, never changed.
