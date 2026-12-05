# Tests

Run from the repository root. They need a checkout of OpenMap (`OPENMAP=/path/to/openmap/OpenMap`)
and a built map (`TABAF_DATA`, made by the first command).

```sh
pip install lupa PySide6 scipy                # Lua 5.1 for the addon, Qt for the UI, the router
TABAF_DATA=/tmp/wf-data python3 -c "import sys; sys.path.insert(0,'app'); from tabaf import build, paths; build.build('$OPENMAP', '/tmp/wf-data', 'app')"
TABAF_DATA=/tmp/wf-data python3 tests/test_addon.py         # the addon in a stubbed WoW, and sync
node tests/test_route.js                                        # the straight-line planner (no ground)
python3 tests/test_router.py                                    # the ground: a made-up world in the game's formats
python3 tests/test_live.py                                      # the live-position strip, drawn by the addon, read back
python3 tests/test_upgrade.py                                   # carrying a Wayfarer install's addon and saved data across
python3 tests/test_pins.py                                      # the map's pins into the addon's Pins.lua (only when on)
OPENMAP=/path/to/OpenMap python3 tests/test_install.py         # install.sh into a stand-in home: the map window reads the folder the map is built in
python3 tests/test_niri.py                                      # the map's keys in niri (a stand-in niri and config)
python3 tests/test_windows.py                                   # Windows paths and screen reading, emulated on Linux
TABAF_DATA=/tmp/wf-data python3 tests/test_winapp.py /tmp/shots # the Windows host (Qt), offscreen, with a stand-in tabaf
pwsh -c '[System.Management.Automation.Language.Parser]::ParseFile(...)'   # windows/*.ps1 parse (PowerShell 7 on Linux)
python3 tools/package.py                                        # the release's packages, in dist/
python3 tools/curseforge.py dist/ThereAndBackAgainForever-*.zip --dry-run   # what would go to CurseForge
TABAF_DATA=/tmp/wf-data python3 tests/test_minimap.py        # the minimap bake
TABAF_DATA=/tmp/wf-data python3 tests/make_preview_state.py  # a stand-in save for the UI
TABAF_DATA=/tmp/wf-data python3 tests/harness.py /tmp/shots world,elwynn,route,routetab,durotar
TABAF_DATA=/tmp/wf-data python3 tests/harness.py /tmp/shots groundroute,pace,hearthroute,collect,danger,progress,rail,live,search,pins,menu
TABAF_DATA=/tmp/wf-data python3 tests/harness.py /tmp/shots setup,nomap,livehint
```

`test_router.py` builds a small world in the game's own file formats (`synthworld.py`: WDT, terrain
and object ADTs with water, a building's WMO root and group): a ridge with a pass, a gorge with a
bridge, a plateau with a ramp, a lava lake. It checks that the planner goes round, over, down
(only when drops are allowed) and never through, and that it takes flights and boats when they're
quicker. `make_preview_terrain.py` lays made-up ground under the preview's Elwynn for `groundroute`.

`harness.py` renders the app offscreen (everything but Quickshell's own window types) and saves
screenshots. `make_preview_state.py` places the continents, Durotar and Elwynn by hand: in the game
the addon records every zone's real rectangle.

`test_live.py` checks the addon's code for the strip and `live.py`'s agree (300 random readings),
then finds and reads the strip on made-up screens: at the corner, scaled 125%, darkened and noisy,
in a window with other magenta about, and not at all where there's none. It also runs
`tabaf live` against `fakegrim.py` (a stand-in for grim that serves a saved picture).
