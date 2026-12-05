"""The map on Windows: Qt (PySide6) shows the same map (AtlasApp.qml) that Quickshell shows on Linux,
and this does what shell.qml does there: keeps the map's files loaded, runs the helper jobs (sync,
routes, live position, setup and the rest) and shows the map's window. On top of that: a tray icon,
one copy running at a time (starting it again shows the one that's running), and a key that works
anywhere, the game too (RegisterHotKey), set in the map's Setup tab.

    pythonw -m tabaf.winapp [--show | --toggle | --hidden]

It runs on Linux too (that's how it's tested), without the Windows-only parts: the keys and the tray
where there's none."""

import json
import os
import re
import sys

from PySide6.QtCore import (QAbstractNativeEventFilter, QObject, QProcess, QProcessEnvironment, QTimer, QUrl,
                            Property, Signal, Slot)
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtQml import QJSValue, QQmlApplicationEngine

from . import paths

APP_DIR = paths.APP_DIR
SHELL_DIR = os.path.join(APP_DIR, "shell")
SERVER = "tabaf-" + re.sub(r"\W", "", os.environ.get("USERNAME") or os.environ.get("USER") or "me")
DEFAULT_KEYS = {"toggle": "Ctrl+Alt+M"}


# ------------------------------------------------------------------------------------------- keys
MODS = {"ctrl": 0x2, "control": 0x2, "alt": 0x1, "shift": 0x4, "win": 0x8, "super": 0x8, "mod": 0x8}
NAMED = {"space": 0x20, "tab": 0x09, "home": 0x24, "end": 0x23, "insert": 0x2D, "delete": 0x2E, "pageup": 0x21,
         "pagedown": 0x22, "pause": 0x13, "scrolllock": 0x91, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
         "`": 0xC0, "-": 0xBD, "=": 0xBB, "[": 0xDB, "]": 0xDD, ";": 0xBA, "'": 0xDE, ",": 0xBC, ".": 0xBE,
         "/": 0xBF, "\\": 0xDC}
for _i in range(10):
    NAMED["num%d" % _i] = 0x60 + _i


def parse_key(text):
    """"Ctrl+Alt+M" to (modifiers, virtual key), or None. A letter, number or sign needs a modifier
    (a bare M would be taken from everything); F1-F24 and the like can stand alone."""
    parts = [p.strip() for p in (text or "").replace(" ", "").split("+")]
    if not parts or not parts[-1]:
        return None
    mods = 0
    for p in parts[:-1]:
        m = MODS.get(p.lower())
        if not m:
            return None
        mods |= m
    key = parts[-1]
    if len(key) == 1 and key.isalnum():
        vk, plain = ord(key.upper()), True
    elif re.fullmatch(r"[Ff]([1-9]|1\d|2[0-4])", key):
        vk, plain = 0x70 + int(key[1:]) - 1, False
    elif key.lower() in NAMED:
        vk, plain = NAMED[key.lower()], len(key) == 1
    else:
        return None
    if plain and not mods:
        return None
    return mods, vk


def key_name(text):
    """a key written the way the map shows it: Ctrl+Alt+M"""
    parts = [p.strip() for p in text.replace(" ", "").split("+")]
    names = {"ctrl": "Ctrl", "control": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win", "super": "Win", "mod": "Win"}
    mods = [names[p.lower()] for p in parts[:-1]]
    order = ["Ctrl", "Alt", "Shift", "Win"]
    key = parts[-1]
    key = key.upper() if len(key) == 1 else (key[0].upper() + key[1:])
    return "+".join(sorted(set(mods), key=order.index) + [key])


class Hotkeys(QAbstractNativeEventFilter):
    """keys that work anywhere (Windows' RegisterHotKey): their WM_HOTKEY comes to this thread"""
    IDS = {"toggle": 0x7AB1}

    def __init__(self, on_key):
        super().__init__()
        self.on_key = on_key
        self.on = {}
        self.windows = os.name == "nt"
        if self.windows:
            import ctypes
            from ctypes import wintypes
            self.ct, self.wt = ctypes, wintypes
            self.u = ctypes.windll.user32
            self.u.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
            self.u.RegisterHotKey.restype = wintypes.BOOL
            self.u.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]

    def clear(self):
        if self.windows:
            for name in list(self.on):
                self.u.UnregisterHotKey(None, self.IDS[name])
        self.on = {}

    def set(self, keys):
        """use this key ({"toggle": "Ctrl+Alt+M"}): (ok, message)"""
        parsed = {}
        for name in ("toggle",):
            k = parse_key(keys.get(name, ""))
            if not k:
                return False, "\"%s\" isn't a key this can use: a letter or number with Ctrl, Alt, Shift or Win (Ctrl+Alt+M), or F1-F24." % keys.get(name, "")
            parsed[name] = k
        self.clear()
        if self.windows:
            for name, (mods, vk) in parsed.items():
                if not self.u.RegisterHotKey(None, self.IDS[name], mods | 0x4000, vk):      # (MOD_NOREPEAT)
                    self.clear()
                    return False, "%s is already used by another program: pick another key." % key_name(keys[name])
        self.on = {name: key_name(keys[name]) for name in parsed}
        return True, "%s shows or hides the map. It works in the game too." % self.on["toggle"]

    def nativeEventFilter(self, event_type, message):
        if self.windows and event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = self.wt.MSG.from_address(int(message))
            if msg.message == 0x0312:                   # (WM_HOTKEY)
                for name, i in self.IDS.items():
                    if msg.wParam == i and name in self.on:
                        QTimer.singleShot(0, lambda n=name: self.on_key(n))
                        return True, 0
        return False, 0


# ------------------------------------------------------------------------------------------- the host
def python_exe():
    """the Python that runs the jobs: python.exe beside pythonw.exe (jobs print, so they need it)"""
    exe = sys.executable
    if os.name == "nt" and os.path.basename(exe).lower() == "pythonw.exe":
        c = os.path.join(os.path.dirname(exe), "python.exe")
        if os.path.exists(c):
            return c
    return exe


def plain(v):
    """what the map (QML) passes: a JavaScript object or array arrives as a QJSValue; as dicts and lists"""
    if isinstance(v, QJSValue):
        v = v.toVariant()
    return v


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def write_atomic(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


class Job(QProcess):
    """`tabaf <args>` as the map runs it: lines as they come, then how it ended"""
    line = Signal(str, bool)            # (the line, from stderr)
    done = Signal(int)

    def __init__(self, parent, args):
        super().__init__(parent)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONPATH", APP_DIR + (os.pathsep + env.value("PYTHONPATH") if env.value("PYTHONPATH") else ""))
        env.insert("PYTHONUNBUFFERED", "1")
        env.insert("PYTHONIOENCODING", "utf-8")
        self.setProcessEnvironment(env)
        self.setProgram(python_exe())
        fake = os.environ.get("TABAF_FAKE_CLI")         # (tests: a stand-in for the tabaf command)
        self.setArguments(([fake] if fake else ["-m", "tabaf"]) + list(args))
        self._out, self._err = b"", b""
        self.text = ""
        self.readyReadStandardOutput.connect(lambda: self._read(False))
        self.readyReadStandardError.connect(lambda: self._read(True))
        self.finished.connect(lambda code, status: (self._flush(), self.done.emit(code if status == QProcess.NormalExit else -1)))
        self.errorOccurred.connect(lambda e: self.done.emit(-2) if e == QProcess.FailedToStart else None)

    def _read(self, err):
        data = bytes(self.readAllStandardError() if err else self.readAllStandardOutput())
        buf = (self._err if err else self._out) + data
        *lines, rest = buf.split(b"\n")
        if err:
            self._err = rest
        else:
            self._out = rest
        for l in lines:
            t = l.decode("utf-8", "replace").rstrip("\r")
            if not err:
                self.text += t + "\n"
            self.line.emit(t, err)

    def _flush(self):
        self._read(False)
        self._read(True)
        for buf, err in ((self._out, False), (self._err, True)):
            if buf:
                t = buf.decode("utf-8", "replace").rstrip("\r")
                if not err:
                    self.text += t
                self.line.emit(t, err)
        self._out = self._err = b""

    def stop(self):
        if self.state() != QProcess.NotRunning:
            self.kill()


class Host(QObject):
    """what win.qml binds to: the map's files, the jobs, the window state"""
    changed = Signal()
    worldChanged = Signal()
    stateChanged = Signal()
    minimapChanged = Signal()
    routeJobChanged = Signal()
    liveChanged = Signal()
    jobChanged = Signal()
    keysChanged = Signal()
    shownChanged = Signal()

    def __init__(self, data_dir=None):
        super().__init__()
        self.data_dir = data_dir or paths.DATA_DIR
        os.makedirs(self.data_dir, exist_ok=True)
        self._world = read(self.p("world.json"))
        self._state = read(self.p("state.json"))
        self._minimap = read(self.p("minimap.json"))
        self._prefs = read(self.p("prefs.json"))
        self._live_on = self._prefs_live(self._prefs)
        self._sync_error, self._rebuilding = "", ""
        self._route_job, self._queued = None, None
        self._live_pos, self._live_status = None, None
        self._job, self._keys = None, None
        self._shown = True
        self.watcher = self.router = self.live = self.job_proc = None
        self.hotkeys = Hotkeys(self.on_hotkey)
        QGuiApplication.instance().installNativeEventFilter(self.hotkeys)
        self.load_keys()
        self.start_watcher()
        self.live_timer = QTimer(self, singleShot=True, interval=10000, timeout=self.update_live)
        self.update_live()

    def p(self, name):
        return os.path.join(self.data_dir, name)

    # ---- files
    worldText = Property(str, lambda self: self._world, notify=worldChanged)
    stateText = Property(str, lambda self: self._state, notify=stateChanged)
    minimapText = Property(str, lambda self: self._minimap, notify=minimapChanged)
    prefsText = Property(str, lambda self: self._prefs, constant=True)
    dataUrl = Property(str, lambda self: QUrl.fromLocalFile(self.data_dir).toString() + "/", constant=True)
    cliPath = Property(str, lambda self: "There and Back Again Forever", constant=True)

    def reload(self, world=False, state=True, minimap=False):
        if world:
            t = read(self.p("world.json"))
            if t and t != self._world:
                self._world = t
                self.worldChanged.emit()
        if state:
            t = read(self.p("state.json"))
            if t and t != self._state:
                self._state = t
                self.stateChanged.emit()
        if minimap:
            t = read(self.p("minimap.json"))
            if t and t != self._minimap:
                self._minimap = t
                self.minimapChanged.emit()

    @staticmethod
    def _prefs_live(text):
        try:
            return json.loads(text).get("live") is True
        except (ValueError, AttributeError):
            return False

    @Slot(str)
    def savePrefs(self, text):
        write_atomic(self.p("prefs.json"), text)
        live = self._prefs_live(text)
        if live != self._live_on:
            self._live_on = live
            self.update_live()

    @Slot(str)
    def copy(self, text):
        QGuiApplication.clipboard().setText(text)

    # ---- the sync watcher (keeps state.json in step with the game's saved files)
    syncError = Property(str, lambda self: self._sync_error, notify=changed)
    rebuilding = Property(str, lambda self: self._rebuilding, notify=changed)

    def start_watcher(self):
        self.watcher = Job(self, ["sync", "--watch"])
        self.watcher.line.connect(self.on_watch_line)
        self.watcher.done.connect(self.on_watch_done)
        self.watcher.start()

    def on_watch_line(self, line, err):
        if err:
            self._sync_error = re.sub(r"^tabaf:\s*", "", line)
            self.changed.emit()
            return
        if line.startswith("rebuilding "):
            self._rebuilding = line[11:]
            self.changed.emit()
        elif line.startswith("rebuilt"):
            self._rebuilding = ""
            self.changed.emit()
            self.reload(world=True)
        if line.startswith("updated"):
            self._sync_error = ""
            self.changed.emit()
            self.reload(world=" world" in line, minimap=" minimap" in line)

    def on_watch_done(self, code):
        if code != 0 and not self._sync_error:
            self._sync_error = "the sync helper stopped (exit %d)" % code
            self.changed.emit()
        QTimer.singleShot(5000, self.start_watcher)

    @Slot()
    def syncNow(self):
        j = Job(self, ["sync", "--quiet"])
        j.done.connect(lambda code: self.reload())
        j.start()

    # ---- routes
    routeJob = Property("QVariant", lambda self: self._route_job, notify=routeJobChanged)

    @Slot("QVariant")
    def planRoute(self, req):
        req = plain(req)
        if self.router is not None and self.router.state() != QProcess.NotRunning:
            self._queued = req
            self._route_job = {"req": req, "running": True, "progress": "", "result": None, "error": ""}
            self.routeJobChanged.emit()
            self.router.stop()
            return
        self.start_route(req)

    def start_route(self, req):
        path = self.p("route-request.json")
        write_atomic(path, json.dumps(req))
        self._route_job = {"req": req, "running": True, "progress": "", "result": None, "error": ""}
        self.routeJobChanged.emit()
        self.router = r = Job(self, ["route", path])
        r.line.connect(lambda line, err: self.on_route_progress(line) if err else None)
        r.done.connect(lambda code, r=r: self.on_route_done(r, code))
        r.start()

    def on_route_progress(self, line):
        if self._route_job and self._route_job.get("running"):
            self._route_job = dict(self._route_job, progress=re.sub(r"^tabaf:\s*", "", line))
            self.routeJobChanged.emit()

    def on_route_done(self, proc, code):
        if self._queued is not None:
            req, self._queued = self._queued, None
            self.start_route(req)
            return
        job = self._route_job
        if not job or not job.get("running"):
            return
        try:
            res = json.loads(proc.text.strip().splitlines()[-1]) if proc.text.strip() else None
        except ValueError:
            res = None
        if res and res.get("request") == (job.get("req") or {}).get("id"):
            self._route_job = dict(job, running=False, result=res, error="" if res.get("ok") else (res.get("error") or ""))
        else:
            self._route_job = dict(job, running=False, error="the route planner stopped (exit %d)" % code)
        self.routeJobChanged.emit()

    # ---- live position (only when it's on, and the map is up)
    livePos = Property("QVariant", lambda self: self._live_pos, notify=liveChanged)
    liveStatus = Property("QVariant", lambda self: self._live_status, notify=liveChanged)

    def update_live(self):
        want = self._live_on and self._shown
        running = self.live is not None and self.live.state() != QProcess.NotRunning
        if want and not running:
            self.live = Job(self, ["live"])
            self.live.line.connect(self.on_live_line)
            self.live.done.connect(lambda code: self.live_timer.start())
            self.live.start()
        elif not want and running:
            self.live.stop()
        if not self._live_on:
            self._live_pos = self._live_status = None
            self.liveChanged.emit()

    def on_live_line(self, line, err):
        if err or not self._live_on:
            return
        try:
            o = json.loads(line)
        except ValueError:
            return
        if o.get("t") == "pos":
            import time
            self._live_pos = dict(o, at=time.time() * 1000)
        elif o.get("t") == "status":
            self._live_status = o
        self.liveChanged.emit()

    # ---- the jobs the Setup tab starts (one at a time), and the keys
    job = Property("QVariant", lambda self: self._job, notify=jobChanged)
    keysInfo = Property("QVariant", lambda self: self._keys, notify=keysChanged)

    @Slot(str, "QVariant")
    def runJob(self, kind, args):
        if self._job and self._job.get("running"):
            return
        args = [str(a) for a in (plain(args) or [])]
        if kind == "keys":
            self.keys_job(args)
            return
        self._job = {"kind": kind, "running": True, "lines": [], "code": None}
        self.jobChanged.emit()
        self.job_proc = j = Job(self, args)
        j.line.connect(self.on_job_line)
        j.done.connect(lambda code: self.on_job_done(kind, code))
        j.start()

    def on_job_line(self, line, err):
        if not self._job:
            return
        lines = (self._job["lines"] + [re.sub(r"^tabaf:\s*", "", line)])[-400:]
        self._job = dict(self._job, lines=lines)
        self.jobChanged.emit()

    def on_job_done(self, kind, code):
        if not self._job:
            return
        self._job = dict(self._job, running=False, code=code)
        self.jobChanged.emit()
        self.reload(world=True, minimap=True)
        self.syncNow()

    def keys_job(self, args):
        if "--remove" in args:
            self.hotkeys.clear()
            ok, msg = True, "The key is off."
            self.save_keys(None)
        else:
            keys = dict(DEFAULT_KEYS)
            if "--toggle" in args:
                keys["toggle"] = args[args.index("--toggle") + 1]
            ok, msg = self.hotkeys.set(keys)
            if ok:
                self.save_keys(self.hotkeys.on)
            else:
                self.load_keys()            # (the old keys back)
        self._job = {"kind": "keys", "running": False, "lines": [msg], "code": 0 if ok else 1}
        self.jobChanged.emit()
        self.update_keys_info()

    def save_keys(self, keys):
        write_atomic(self.p("keys.json"), json.dumps({"keys": keys}))

    def load_keys(self):
        # (off until they're set in the Setup tab: a key that works everywhere takes it from the game too)
        try:
            keys = json.loads(read(self.p("keys.json")) or "{}").get("keys")
        except ValueError:
            keys = None
        keys = {"toggle": keys["toggle"]} if isinstance(keys, dict) and keys.get("toggle") else None
        if keys:
            ok, msg = self.hotkeys.set(dict(keys))
            self._keys_error = "" if ok else msg
        else:
            self.hotkeys.clear()
            self._keys_error = ""
        self.update_keys_info()

    def update_keys_info(self):
        self._keys = {"platform": "windows", "setUp": bool(self.hotkeys.on), "keys": self.hotkeys.on or None,
                      "defaults": DEFAULT_KEYS, "error": getattr(self, "_keys_error", "")}
        self.keysChanged.emit()

    @Slot()
    def checkKeys(self):
        self.update_keys_info()

    # ---- the window
    shown = Property(bool, lambda self: self._shown, notify=shownChanged)

    @Slot(bool)
    def setShown(self, on):
        if on != self._shown:
            self._shown = on
            self.shownChanged.emit()
            self.update_live()

    def command(self, what):
        """what a second start, the tray or the key asks for (1.8's --overlay shortcut: the window now)"""
        if what in ("--toggle", "--overlay"):
            self.setShown(not self._shown)
        elif what == "--hidden":
            self.setShown(False)
        else:
            self.setShown(True)

    def on_hotkey(self, name):
        self.command("--toggle")

    @Slot()
    def quit(self):
        self.hotkeys.clear()
        for p in (self.watcher, self.router, self.live, self.job_proc):
            if p is not None:
                try:
                    p.done.disconnect()
                except (RuntimeError, TypeError):
                    pass
                p.stop()
        QGuiApplication.instance().quit()


# ------------------------------------------------------------------------------------------- start
def tell_running(what):
    """a copy's already running: pass it the command (True), else False"""
    s = QLocalSocket()
    s.connectToServer(SERVER)
    if not s.waitForConnected(500):
        return False
    s.write(what.encode() + b"\n")
    s.flush()
    s.waitForBytesWritten(500)
    s.disconnectFromServer()
    return True


def tray(app, host):
    from PySide6.QtWidgets import QMenu, QSystemTrayIcon
    if not QSystemTrayIcon.isSystemTrayAvailable():
        return None
    t = QSystemTrayIcon(app.windowIcon(), app)
    t.setToolTip("There and Back Again Forever")
    m = QMenu()
    m.addAction("Show the map", lambda: host.command("--show"))
    m.addSeparator()
    m.addAction("Quit", host.quit)
    t.setContextMenu(m)
    t.activated.connect(lambda reason: host.command("--toggle") if reason == QSystemTrayIcon.Trigger else None)
    t.show()
    t._menu = m
    return t


def start(argv=None):
    """the app, up and showing (or None: a copy was already running and has been told)"""
    argv = list(sys.argv[1:] if argv is None else argv)
    what = next((a for a in argv if a in ("--show", "--toggle", "--overlay", "--hidden")), "--show")
    if os.name == "nt":
        try:        # (its own icon in the taskbar, not Python's)
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ThereAndBackAgainForever.Map")
        except (AttributeError, OSError):
            pass
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    app.setApplicationName("There and Back Again Forever")
    app.setQuitOnLastWindowClosed(False)
    icon = os.path.join(APP_DIR, "icons", "tabaf-256.png")
    if os.path.exists(icon):
        app.setWindowIcon(QIcon(icon))
    if tell_running(what):
        return None
    QLocalServer.removeServer(SERVER)
    server = QLocalServer(app)
    server.listen(SERVER)

    host = Host()

    def on_conn():
        c = server.nextPendingConnection()
        c.readyRead.connect(lambda c=c: [host.command(l.strip()) for l in bytes(c.readAll()).decode().splitlines() if l.strip()])
    server.newConnection.connect(on_conn)

    eng = QQmlApplicationEngine()
    eng.rootContext().setContextProperty("host", host)
    eng.rootContext().setContextProperty("hasTray", False)
    t = tray(app, host)
    eng.rootContext().setContextProperty("hasTray", t is not None)
    eng.load(QUrl.fromLocalFile(os.path.join(SHELL_DIR, "win.qml")))
    if not eng.rootObjects():
        raise RuntimeError("the map's window didn't load")
    host.command(what)
    app._keep = (eng, host, server, t)
    return app


def shut_down(app):
    """the window first, then what it showed (or its bindings complain on the way out)"""
    import shiboken6
    eng, host, server, t = app._keep
    del app._keep
    shiboken6.delete(eng)
    return host


def main(argv=None):
    app = start(argv)
    if app is None:
        return 0
    code = app.exec()
    shut_down(app)
    return code


if __name__ == "__main__":
    sys.exit(main())
