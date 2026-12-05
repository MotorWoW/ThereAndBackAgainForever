"""The Windows host (tabaf/winapp.py + shell/win.qml), run offscreen on Linux with a stand-in for the
`tabaf` command (fake_tabaf.py): the map loads in its window, a second start passes its command to the
first, the Setup tab's jobs and key, live position, a route. Saves screenshots.

    TABAF_DATA=/tmp/wf-data python3 tests/test_winapp.py /tmp/shots"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QSG_RHI_BACKEND", "software")
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HERE), "app")
SRC = os.environ.get("TABAF_DATA", "/tmp/wf-data")
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/shots"

# a data folder of its own: the built map from SRC (linked), its own prefs and keys
DATA = tempfile.mkdtemp(prefix="tabaf-windata-")
for name in os.listdir(SRC):
    if name not in ("prefs.json", "keys.json", "route-request.json"):
        os.symlink(os.path.join(SRC, name), os.path.join(DATA, name))
os.environ["TABAF_DATA"] = DATA
os.environ["TABAF_FAKE_CLI"] = os.path.join(HERE, "fake_tabaf.py")
os.environ["USER"] = "wintest%d" % os.getpid()          # (its own single-instance name)
sys.path.insert(0, APP)

from PySide6.QtCore import QCoreApplication  # noqa: E402
from tabaf import winapp  # noqa: E402


def check(cond, msg):
    if not cond:
        print("FAIL:", msg)
        sys.exit(1)
    print("ok:", msg)


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        QCoreApplication.processEvents()
        time.sleep(0.02)


def until(fn, sec=10):
    end = time.time() + sec
    while time.time() < end:
        QCoreApplication.processEvents()
        if fn():
            return True
        time.sleep(0.02)
    return False


def atlas_of(win):
    """the map in a window (the one that's live: a window shown again makes a new one)"""
    from PySide6.QtQml import QQmlEngine
    live = [o for o in win.findChildren(object, "app") if QQmlEngine.contextForObject(o) is not None]
    return live[-1] if live else None


def js(eng, obj, code):
    from PySide6.QtQml import QQmlExpression
    e = QQmlExpression(eng.contextForObject(obj), obj, code)
    v = e.evaluate()
    if isinstance(v, tuple):
        v = v[0]
    if e.hasError():
        print("JS error:", e.error().toString())
    return v


def snap(w, name):
    from PySide6.QtCore import QMetaObject, Q_ARG
    p = os.path.join(OUT, name + ".png")
    QMetaObject.invokeMethod(w, "snap", Q_ARG("QVariant", p))
    until(lambda: os.path.exists(p), 5)
    pump(0.3)
    print("saved", p, os.path.exists(p))


def second_start(what):
    """`pythonw -m tabaf.winapp <what>` while this one runs: it should pass it on and leave"""
    env = dict(os.environ, PYTHONPATH=APP)
    p = subprocess.Popen([sys.executable, "-m", "tabaf.winapp", what], env=env)
    until(lambda: p.poll() is not None, 15)
    return p.returncode


def main():
    os.makedirs(OUT, exist_ok=True)
    # the keys, without Windows
    check(winapp.parse_key("Ctrl+Alt+M") == (0x3, 0x4D) and winapp.parse_key("ctrl + shift + f5") == (0x6, 0x74),
          "keys read: Ctrl+Alt+M, Ctrl+Shift+F5")
    check(winapp.parse_key("M") is None and winapp.parse_key("Alt+") is None and winapp.parse_key("Hyper+M") is None
          and winapp.parse_key("F9") == (0, 0x78), "a bare letter, a missing key and an unknown modifier are refused; F9 alone is fine")
    check(winapp.key_name("alt+ctrl+m") == "Ctrl+Alt+M", "keys written the same way every time")

    app = winapp.start(["--show"])
    eng, host, server, tray = app._keep
    from PySide6.QtGui import QGuiApplication as G
    wins = {w.objectName(): w for w in G.topLevelWindows()}
    win = wins["mainWindow"]
    check("overlayWindow" not in wins, "no over-the-game window (gone in 1.9)")
    check(until(lambda: win.isVisible()), "the map opens in its window")
    atlas = win.findChild(object, "app")
    check(atlas is not None and atlas.property("world") is not None, "... with the map loaded from the data folder")
    check(until(lambda: host.property("stateText") != ""), "the sync helper ran and the map read what it saved")
    check(not host.property("keysInfo")["setUp"], "no keys until they're set in the Setup tab (they'd be taken from the game too)")

    check(second_start("--toggle") == 0 and until(lambda: not win.isVisible()), "starting it again with --toggle hides the running one")
    check(second_start("--show") == 0 and until(lambda: win.isVisible()), "... and with --show shows it again")
    check(second_start("--overlay") == 0 and until(lambda: not win.isVisible()), "1.8's over-the-game shortcut just shows or hides it now")
    host.command("--show")
    check(until(lambda: win.isVisible()), "--show: the window")

    # the Setup tab: a job, then the keys
    host.runJob("doctor", ["doctor"])
    check(until(lambda: host.property("job") and not host.property("job")["running"]), "Check runs `tabaf doctor`")
    j = host.property("job")
    check(j["code"] == 0 and any("OpenMap: 3.4.1" in l for l in j["lines"]), "... and shows what it said")
    host.runJob("keys", ["keys", "--add", "--toggle", "M"])
    check(host.property("job")["code"] == 1 and "isn't a key" in host.property("job")["lines"][0], "a bare letter is refused")
    host.runJob("keys", ["keys", "--add", "--toggle", "ctrl+alt+k"])
    k = host.property("keysInfo")
    check(host.property("job")["code"] == 0 and k["setUp"] and k["keys"] == {"toggle": "Ctrl+Alt+K"},
          "a new key is taken: " + host.property("job")["lines"][0])
    check(json.load(open(os.path.join(DATA, "keys.json")))["keys"]["toggle"] == "Ctrl+Alt+K", "... and kept for next time")
    host.on_hotkey("toggle")
    check(until(lambda: not win.isVisible()), "the key hides the map")
    host.on_hotkey("toggle")
    check(until(lambda: win.isVisible()), "... and shows it again")
    json.dump({"keys": {"toggle": "Ctrl+Alt+K", "overlay": "Ctrl+Alt+O"}}, open(os.path.join(DATA, "keys.json"), "w"))
    host.load_keys()
    check(host.property("keysInfo")["keys"] == {"toggle": "Ctrl+Alt+K"}, "1.8's keys.json, with an over-the-game key: just the show/hide key")

    pump(0.5)
    atlas = atlas_of(win)
    js(eng, atlas, "panelOpen = true; panel.tab = 3")
    host.runJob("doctor", ["doctor"])
    until(lambda: not host.property("job")["running"])
    pump(1.5)
    snap(win, "win_setup")

    # live position: on in the map's prefs, read by `tabaf live`
    prefs = json.loads(js(eng, atlas, "JSON.stringify(prefs)") or "{}")
    prefs["live"] = True
    host.savePrefs(json.dumps(prefs))
    check(until(lambda: host.property("livePos") is not None, 8), "live position on: the reader runs and the map gets positions")
    check(host.property("livePos")["map"] == 1429 and host.property("liveStatus")["s"] == "reading", "... Elwynn, reading")
    prefs["live"] = False
    host.savePrefs(json.dumps(prefs))
    from PySide6.QtCore import QProcess
    check(until(lambda: host.live.state() == QProcess.NotRunning and host.property("livePos") is None), "and off again: the reader stops")

    # a route, from the map itself (Plan route for a zone): what QML sends arrives as a JavaScript object
    atlas = atlas_of(win)
    js(eng, atlas, "planZone(1429)")
    check(until(lambda: host.property("routeJob") and not host.property("routeJob")["running"], 15),
          "Plan route on the map reaches `tabaf route` (1.9.0 on Windows: nothing happened)")
    req = json.load(open(os.path.join(DATA, "route-request.json")))
    rj = host.property("routeJob")
    check(req.get("stops") and rj["result"]["request"] == req["id"] and rj["error"] == "",
          "... with the zone's %d places, and its answer comes back to the map" % len(req["stops"]))

    # the Setup tab's buttons go the same way
    js(eng, atlas, "runJob('doctor')")
    check(until(lambda: host.property("job") and host.property("job")["kind"] == "doctor" and not host.property("job")["running"]),
          "the Setup tab's Check, pressed in the map, runs")
    js(eng, atlas, "addKeys('Ctrl+Alt+J')")
    check(host.property("keysInfo")["keys"] == {"toggle": "Ctrl+Alt+J"}, "... and so does its key")

    host.copy("/way #1429 41.95 65.73 Goldshire")
    from PySide6.QtGui import QGuiApplication
    check(QGuiApplication.clipboard().text().startswith("/way #1429"), "Copy for the game puts it on the clipboard")
    host.quit()
    pump(0.5)
    winapp.shut_down(app)
    shutil.rmtree(DATA, ignore_errors=True)
    print("WINAPP OK")


if __name__ == "__main__":
    main()
