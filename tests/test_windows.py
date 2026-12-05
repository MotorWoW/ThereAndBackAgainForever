"""The Windows side, run on Linux: TABAF_PLATFORM=windows makes paths.py act as it does on Windows
(folders in %LOCALAPPDATA% / %APPDATA%, the game found where Battle.net puts it on any drive), with
folders standing in for the drives. Then the parts of live.py and the host that don't need Windows."""

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HERE), "app")


def check(cond, msg):
    if not cond:
        print("FAIL:", msg)
        sys.exit(1)
    print("ok:", msg)


def run_py(code, env):
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr)
    return r.stdout.strip()


def make_flavor(root, name, openmap=False, product=None):
    d = os.path.join(root, name)
    os.makedirs(os.path.join(d, "WTF"))
    if product:
        open(os.path.join(d, ".flavor.info"), "w").write("#Flavor\n%s\n" % product)
    if openmap:
        om = os.path.join(d, "Interface", "AddOns", "OpenMap")
        os.makedirs(om)
        open(os.path.join(om, "OpenMap.toc"), "w").write("## Interface: 16001\n## Version: 3.4.1\n")
    return d


def main():
    tmp = tempfile.mkdtemp(prefix="tabaf-win-")
    c, d, e = (os.path.join(tmp, x) for x in ("C", "D", "E"))
    for x in (c, d, e):
        os.makedirs(x)
    local, roaming = os.path.join(tmp, "Local"), os.path.join(tmp, "Roaming")
    # retail on C:, Forever (with OpenMap) on D:\Games, and Battle.net's own folder on E:
    retail = os.path.join(c, "Program Files (x86)", "World of Warcraft")
    make_flavor(retail, "_retail_", product="wow")
    forever = os.path.join(d, "Games", "World of Warcraft")
    make_flavor(forever, "_forever_", openmap=True, product="wow_forever")
    bnet = os.path.join(e, "Blizzard Games")
    make_flavor(os.path.join(bnet, "World of Warcraft"), "_classic_era_", product="wow_classic_era")
    os.makedirs(os.path.join(roaming, "Battle.net"))
    json.dump({"Client": {"Install": {"DefaultInstallPath": bnet}}}, open(os.path.join(roaming, "Battle.net", "Battle.net.config"), "w"))

    env = {k: v for k, v in os.environ.items() if not k.startswith(("TABAF_", "XDG_"))}
    env.update(TABAF_PLATFORM="windows", LOCALAPPDATA=local, APPDATA=roaming, TABAF_DRIVES=os.pathsep.join([c, d, e]),
               PYTHONPATH=APP)
    out = json.loads(run_py("import json; from tabaf import paths; print(json.dumps({'data': paths.DATA_DIR, 'conf': paths.CONFIG_FILE, "
                            "'inst': paths.INSTALLER, 'wow': paths.find_wow_dirs(), 'pick': paths.find_flavor()}))", env))
    check(out["data"] == os.path.join(local, "tabaf"), "the map's data goes in %LOCALAPPDATA%\\tabaf")
    check(out["conf"] == os.path.join(roaming, "tabaf", "config.json"), "its settings in %APPDATA%\\tabaf")
    check(out["inst"] == "Install.cmd", "messages point at Install.cmd")
    check(set(out["wow"]) == {retail, forever, os.path.join(bnet, "World of Warcraft")},
          "finds every World of Warcraft folder: on each drive, and in Battle.net's own folder (%s)" % out["wow"])
    check(out["pick"] == [forever, os.path.join(forever, "_forever_")], "picks WoW Forever's folder (the one with OpenMap)")

    # the path the registry gives (…\_retail_\ or Wow.exe) back to the install's root
    root = run_py("from tabaf import paths; print(paths._wow_root(%r))" % (os.path.join(forever, "_forever_") + os.sep), env)
    check(root == forever, "a registry path inside the install leads to its root")
    print("WINDOWS PATHS OK")
    live_on_windows()


def live_on_windows():
    """live.py's Windows reader with the screen copy stood in for: two monitors side by side, the
    strip on the second (the game's window there), found, then followed in small patches"""
    sys.path.insert(0, APP)
    import numpy as np
    from tabaf import live

    desk = np.full((1440, 2560 + 1920, 3), 90, np.uint8)            # (a 1440p screen, then a 1080p one)
    cells = live.encode(1429, 0.4195, 0.6573, 1.0, 5)
    strip = live.render(cells, 3)
    gx, gy = 2560 + 200, 150                                         # (the game window's corner)
    desk[gy:gy + strip.shape[0], gx:gx + strip.shape[1]] = strip

    class Fake(live.WinScreens):
        def __init__(self):
            self.grabs = []

        def list(self):
            return [{"name": None, "x": 0, "y": 0, "width": 2560, "height": 1440, "scale": 1},
                    {"name": None, "x": 2560, "y": 0, "width": 1920, "height": 1080, "scale": 1}]

        def grab(self, x, y, w, h):
            self.grabs.append((x, y, w, h))
            return desk[y:y + h, x:x + w].copy()
    sc = Fake()
    mons = sc.list()
    check(live.find(sc.whole(mons[0])) is None, "nothing on the first screen")
    hit = live.find(sc.whole(mons[1]))
    check(hit and hit[0]["map"] == 1429 and abs(hit[0]["x"] - 0.4195) < 1e-4 and hit[1:3] == (200, 150),
          "the strip on the second screen, read (%s)" % (hit[1:] if hit else None,))
    r, x0, y, c = hit
    img, (ox, oy) = sc.patch(mons[1], x0 - live.MARGIN, y - c - live.MARGIN, live.CELLS * c + 2 * live.MARGIN, 2 * c + 2 * live.MARGIN)
    again = live.find(img, limit=40)
    check(again and (ox + again[1], oy + again[2]) == (x0, y) and img.shape[1] < 200,
          "then just a small patch round it, read at the same place (%dx%d)" % (img.shape[1], img.shape[0]))
    check(sc.grabs[-1][0] == 2560 + ox, "the patch is taken from the second screen's place on the desktop")
    img, (ox, oy) = sc.patch(mons[1], -20, -20, 60, 30)
    check((ox, oy) == (0, 0) and img.shape[:2] == (31, 61), "a patch past a screen's edge is cut to the screen")
    print("WINDOWS LIVE OK")


if __name__ == "__main__":
    main()
