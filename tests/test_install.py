"""install.sh into a stand-in home: the map window (install.json, and shell.qml's fallback) reads the
very folder the `tabaf` command builds the map in. 1.5.0 to 1.7.0 got this wrong (the app went to
~/.local/share/there), so this also checks such an install is moved back with its settings.

Needs OpenMap (OPENMAP=/path/to/OpenMap); takes a minute (it builds the map)."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def check(cond, msg):
    if not cond:
        print("FAIL:", msg)
        sys.exit(1)
    print("ok:", msg)


def main():
    om = os.environ.get("OPENMAP")
    if not om or not os.path.isdir(om):
        print("set OPENMAP to an OpenMap folder")
        sys.exit(2)
    shell = open(os.path.join(ROOT, "app", "shell", "shell.qml")).read()
    check(re.search(r'\(home \+ "/\.local/share"\)\) \+ "/tabaf"\)', shell), "shell.qml's fallback folder is ~/.local/share/tabaf")

    home = tempfile.mkdtemp(prefix="tabaf-home-")
    try:
        game = os.path.join(home, "Faugus", "battlenet", "drive_c", "Program Files (x86)", "World of Warcraft", "_forever_")
        os.makedirs(os.path.join(game, "Interface", "AddOns"))
        shutil.copytree(om, os.path.join(game, "Interface", "AddOns", "OpenMap"))
        # an install from 1.5.0-1.7.0, in the wrong folder, with the map window's settings in it
        wrong = os.path.join(home, ".local", "share", "there")
        os.makedirs(os.path.join(wrong, "app", "tabaf"))
        open(os.path.join(wrong, "app", "tabaf", "__init__.py"), "w").write('__version__ = "1.7.0"\n')
        json.dump({"pins": [{"map": 1429, "x": 0.4, "y": 0.6, "title": "Kept"}], "zoneOrder": "close"},
                  open(os.path.join(wrong, "prefs.json"), "w"))
        os.makedirs(os.path.join(home, ".config", "there"))
        json.dump({"wow": "x"}, open(os.path.join(home, ".config", "there", "config.json"), "w"))

        env = {k: v for k, v in os.environ.items() if k not in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "TABAF_DATA", "TABAF_CONFIG")}
        env.update(HOME=home, TABAF_GAME_RUNNING="0", PATH=os.path.join(home, ".local", "bin") + ":" + env.get("PATH", ""))
        r = subprocess.run(["./install.sh", "--no-deps"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=1200)
        check(r.returncode == 0, "install.sh ran (%d)" % r.returncode)

        data = os.path.join(home, ".local", "share", "tabaf")
        inst = json.load(open(os.path.join(data, "app", "shell", "install.json")))
        check(inst["data"] == data, "the map window reads %s" % inst["data"])
        check(os.path.isfile(os.path.join(data, "world.json")), "... where `tabaf setup` built the map")
        link = os.path.realpath(os.path.join(home, ".config", "quickshell", "tabaf"))
        check(link == os.path.join(data, "app", "shell"), "Quickshell's config is the app installed there")
        cmd = open(os.path.join(home, ".local", "bin", "tabaf")).read()
        check(os.path.join(data, "app") in cmd, "the tabaf command runs the same app")
        out = subprocess.run([os.path.join(home, ".local", "bin", "tabaf"), "doctor"], env=env, capture_output=True, text=True).stdout
        check(data in out, "tabaf doctor names the same folder")

        apps = os.path.join(home, ".local", "share", "applications")
        check(os.path.isfile(os.path.join(apps, "tabaf.desktop")) and not os.path.exists(os.path.join(apps, "tabaf-overlay.desktop")),
              "one launcher entry (1.8's over-the-game one is gone)")

        # OpenMap updates (the CurseForge app, while the map's open): the map is made again by itself
        toc = os.path.join(game, "Interface", "AddOns", "OpenMap", "OpenMap.toc")
        lines = open(toc).read().splitlines()
        open(toc, "w").write("\n".join(l if not l.startswith("## Version") else "## Version: 9.9.9-test" for l in lines) + "\n")
        # (and the addon as the CurseForge app would leave it after an update: its places to explore empty)
        targets = os.path.join(game, "Interface", "AddOns", "ThereAndBackAgainForever", "Targets.lua")
        open(targets, "w").write("local _, ns = ...\nns.targets = {}\n")
        w = subprocess.Popen([os.path.join(home, ".local", "bin", "tabaf"), "sync", "--watch"], env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        said = []
        import select
        import time
        end = time.time() + 600
        try:
            while time.time() < end and not any(l.startswith("rebuilt") for l in said):
                r, _, _ = select.select([w.stdout], [], [], 5)
                if r:
                    said.append(w.stdout.readline().strip())
        finally:
            w.kill()
        check("rebuilding 9.9.9-test" in said and "rebuilt ok" in said, "OpenMap updated: the watcher rebuilt the map by itself (%s)" % [l for l in said if l.startswith("rebuil")])
        check(json.load(open(os.path.join(data, "world.json")))["openmap"]["version"] == "9.9.9-test", "... from the new OpenMap")
        check("refilled addon" in said and os.path.getsize(targets) > 10000, "the addon's places to explore, refilled after an outside update")

        check(not os.path.exists(wrong), "the wrong folder from 1.5.0-1.7.0 is gone")
        prefs = json.load(open(os.path.join(data, "prefs.json")))
        check(prefs.get("pins", [{}])[0].get("title") == "Kept" and prefs.get("zoneOrder") == "close", "... with the map's settings and pins moved back")
        check(not os.path.exists(os.path.join(home, ".config", "there")) and os.path.isfile(os.path.join(home, ".config", "tabaf", "config.json")),
              "the config folder too")
    finally:
        shutil.rmtree(home)
    print("INSTALL OK")


if __name__ == "__main__":
    main()
