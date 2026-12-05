"""Pins for the game (pins.py): the addon's Pins.lua holds the map's pins only while "Pins in game" is
on in the Map tab, survives odd notes, reads back in Lua, and is rewritten only when it changes."""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "app"))

from tabaf import paths, pins  # noqa: E402


def check(cond, msg):
    if not cond:
        print("FAIL:", msg)
        sys.exit(1)
    print("ok:", msg)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        data = os.path.join(tmp, "data")
        flavor = os.path.join(tmp, "World of Warcraft", "_forever_")
        os.makedirs(data)
        check(pins.write(flavor, data) is None, "no addon installed: nothing written")
        addon = os.path.join(paths.addons_dir(flavor), paths.ADDON_NAME)
        os.makedirs(addon)
        target = os.path.join(addon, "Pins.lua")

        def prefs(**kw):
            with open(os.path.join(data, "prefs.json"), "w") as f:
                json.dump(kw, f)

        some = [{"map": 1429, "x": 0.42, "y": 0.66, "title": 'Rare "Mother Fang"\nby the mine \\o/'},
                {"map": 1429, "x": 0.3, "y": 0.55, "title": ""},
                {"map": "nope"}, {"map": 1429, "x": 3, "y": 0.5}]
        prefs(pins=some)                                  # (pins on the map, "Pins in game" off)
        check(pins.write(flavor, data) is True, "off: Pins.lua written")
        text = open(target).read()
        check("ns.pins = {\n}" in text, "... with no pins in it")
        check(text == open(os.path.join(HERE, "..", "app", "addon", paths.ADDON_NAME, "Pins.lua")).read(),
              "... the same as the one the addon ships with")
        check(pins.write(flavor, data) is False, "unchanged: not rewritten")

        prefs(pins=some, pinsInGame=True)
        check(pins.write(flavor, data) is True, "on: rewritten")
        text = open(target).read()
        check(text.count("{ m = 1429") == 2, "the two good pins, the two bad ones left out")
        check('t = "Rare \\"Mother Fang\\" by the mine \\\\o/"' in text and 't = ""' in text, "notes escaped for Lua")
        check(pins.summary(data) == (True, 4), "summary for doctor")

        # it reads back in Lua the way the game loads it
        try:
            import lupa
            lua = lupa.LuaRuntime()
            ns = lua.table()
            lua.execute("function run(src, ns) local f = assert((loadstring or load)(src)) f('ThereAndBackAgainForever', ns) end")
            lua.globals().run(text, ns)
            got = [(p.m, p.x, p.y, p.t) for p in ns.pins.values()]
            check(got[0] == (1429, 0.42, 0.66, 'Rare "Mother Fang" by the mine \\o/') and got[1][3] == "", "loads in Lua: %d pins" % len(got))
        except ImportError:
            print("(no lupa: Lua check skipped)")

        prefs(pins=some, pinsInGame=False)
        pins.write(flavor, data)
        check("{ m =" not in open(target).read(), "off again: the pins are taken out")
        with open(os.path.join(data, "prefs.json"), "w") as f:
            f.write("{ not json")
        check(pins.write(flavor, data) is False, "a half-written prefs.json: treated as off, nothing breaks")
    print("PINS OK")


if __name__ == "__main__":
    main()
