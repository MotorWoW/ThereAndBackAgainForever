"""Live position, only if you turn it on: reads the strip of coloured squares the addon draws at
the game's top-left corner (/there live on in game) off the screen, a few times a second, so the
map's arrow follows you. Reading the screen from outside the game is a grey area with Blizzard: it's
off by default on both sides, and on at the player's own risk.

The screen is read with `grim` on Linux (the Wayland screenshot tool: wlr-screencopy, which niri,
Sway and Hyprland have), and with Windows' own screen copy (GDI) on Windows. It looks over each
screen for the strip's marker every couple of seconds, then reads just the small patch round it
until it goes away.

    tabaf live     one JSON line a reading:
                      {"t": "pos", "map", "x", "y", "facing", "seq"}
                      {"t": "status", "s": "searching" | "reading" | "lost" | "error", "msg"}

The strip (see ThereAndBackAgainForever.lua): 4 marker squares (magenta, magenta, cyan, yellow), then 24 squares
of 3 bits (red, green, blue), most significant first: format (2 bits, 1), counter (4), map ID (16),
x and y (16 each, 0..65535), facing (8), CRC-8 of those 62 bits (polynomial 7), 2 bits of padding.
"""

import json
import math
import os
import shutil
import subprocess
import sys
import time

import numpy as np

MARK = [(1, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 0)]
DATA = 24
CELLS = len(MARK) + DATA
SEARCH_EVERY = 2.0          # seconds between looks over the whole screen
SEARCH_SLOW = 5.0           # ... after SLOW_AFTER seconds without finding it (the game's closed?)
SLOW_AFTER = 30.0
READ_EVERY = 0.25           # ... between readings once it's found
LOSE_AFTER = 8              # readings in a row that fail before looking again
MARGIN = 12                 # screen pixels round the strip in each reading


# ------------------------------------------------------------------------------------------- the code
def crc8(bits):
    crc = 0
    for b in bits:
        top = (crc >> 7) & 1
        crc = (crc << 1) & 0xFF
        if top != b:
            crc ^= 7
    return crc


def _push(out, v, n):
    out += [(v >> i) & 1 for i in range(n - 1, -1, -1)]


def encode(map_id, x, y, facing, seq):
    """the strip's squares, (r, g, b) 0 or 1 each, as the addon draws them (for tests)"""
    bits = []
    _push(bits, 1, 2)
    _push(bits, seq % 16, 4)
    _push(bits, map_id % 65536, 16)
    _push(bits, int(math.floor(max(0.0, min(1.0, x)) * 65535 + 0.5)), 16)
    _push(bits, int(math.floor(max(0.0, min(1.0, y)) * 65535 + 0.5)), 16)
    _push(bits, int(math.floor(facing / (2 * math.pi) * 256 + 0.5)) % 256, 8)
    _push(bits, crc8(bits), 8)
    bits += [0] * (72 - len(bits))
    return list(MARK) + [tuple(bits[i:i + 3]) for i in range(0, 72, 3)]


def decode(cells):
    """the squares' bits back to a reading, or None (wrong marker, format or checksum)"""
    if len(cells) != CELLS or [tuple(c) for c in cells[:4]] != MARK:
        return None
    bits = [b for c in cells[4:] for b in c]

    def take(i, n):
        v = 0
        for b in bits[i:i + n]:
            v = (v << 1) | b
        return v
    if take(0, 2) != 1 or crc8(bits[:62]) != take(62, 8):
        return None
    return {"map": take(6, 16), "x": take(22, 16) / 65535, "y": take(38, 16) / 65535,
            "facing": take(54, 8) / 256 * 2 * math.pi, "seq": take(2, 4)}


def render(cells, k, rgb=((0, 0, 0), (255, 255, 255))):
    """a picture of the strip with k-pixel squares (for tests)"""
    lo, hi = np.array(rgb[0]), np.array(rgb[1])
    img = np.zeros((k, CELLS * k, 3), np.uint8)
    for i, c in enumerate(cells):
        img[:, i * k:(i + 1) * k] = np.where(np.array(c, bool), hi, lo)
    return img


# ------------------------------------------------------------------------------------------- finding it
def _bits(px):
    """(N x 3) samples to bits, and how clean they are (0: mid-grey, 1: pure 0 or 255)"""
    px = px.astype(np.int16)
    return (px >= 128).astype(np.uint8), np.abs(px - 128).min(axis=1) / 128.0


def read_at(img, x0, y, c):
    """the strip read along row y, its first square starting at x0, c pixels a square: (reading,
    cleanness) or (None, 0)"""
    H, W = img.shape[:2]
    xs = np.floor(x0 + (np.arange(CELLS) + 0.5) * c).astype(int)
    if xs[-1] >= W or xs[0] < 0 or not 0 <= y < H:
        return None, 0.0
    bits, clean = _bits(img[y, xs])
    r = decode([tuple(int(v) for v in b) for b in bits])
    return (r, float(clean.mean())) if r else (None, 0.0)


def find(img, limit=200):
    """where the strip is in a picture: (reading, x0, y, c) or None. Looks along rows with magenta
    runs (the marker's first two squares), works out the square size from the four marker squares,
    then tries sizes round it for the one that reads with a good checksum and the cleanest colours"""
    px = img.astype(np.int16)
    mag = (px[..., 0] > 170) & (px[..., 1] < 90) & (px[..., 2] > 170)
    rows = np.nonzero(mag.any(axis=1))[0]
    best = None
    tried = 0
    seen = set()
    for y in rows:
        row = np.r_[False, mag[y], False]
        d = np.diff(row.astype(np.int8))
        starts, ends = np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]
        cyan = (px[y, :, 0] < 90) & (px[y, :, 1] > 170) & (px[y, :, 2] > 170)
        for a, b in zip(starts, ends):
            L = b - a
            # (only a magenta run with cyan straight after it is worth a look)
            if L < 3 or (a, L) in seen or not cyan[b:b + 2].any():
                continue
            seen.add((a, L))
            tried += 1
            if tried > limit:
                return best[:4] if best else None
            # (the square size: magenta, magenta, cyan end where yellow starts, so 3 squares to there)
            k = b
            while k < px.shape[1] and not cyan[k] and k < b + 2:
                k += 1
            while k < px.shape[1] and cyan[k]:
                k += 1
            c0 = (k - a) / 3 if k > b + 1 else L / 2
            for c in np.arange(max(1.5, c0 - 0.6), c0 + 0.6, 0.04):
                r, clean = read_at(img, a, y, c)
                if r and (best is None or clean > best[4]):
                    best = (r, int(a), int(y), float(c), clean)
            if best and best[4] > 0.85:
                return best[:4]
    return best[:4] if best else None


# ------------------------------------------------------------------------------------------- the screen
def parse_ppm(data):
    """a binary PPM (P6) as an H x W x 3 array"""
    if not data.startswith(b"P6"):
        raise ValueError("not a PPM picture")
    fields, i = [], 2
    while len(fields) < 3:
        while data[i:i + 1].isspace():
            i += 1
        if data[i:i + 1] == b"#":
            i = data.index(b"\n", i) + 1
            continue
        j = i
        while not data[j:j + 1].isspace():
            j += 1
        fields.append(int(data[i:j]))
        i = j
    w, h, mx = fields
    i += 1
    arr = np.frombuffer(data, np.uint8 if mx < 256 else ">u2", count=w * h * 3, offset=i).reshape(h, w, 3)
    return arr if mx < 256 else (arr >> 8).astype(np.uint8)


class Screens:
    """the screens to look over: from the map's list (screens.json, written by shell.qml from
    Quickshell's screens), else niri's, else one screen at 0,0 at scale 1"""

    def __init__(self, data_dir, grim):
        self.data_dir = data_dir
        self.grim = grim

    def list(self):
        try:
            with open(os.path.join(self.data_dir, "screens.json"), encoding="utf-8") as f:
                out = json.load(f)
            if out:
                return out
        except (OSError, ValueError):
            pass
        niri = shutil.which("niri")
        if niri and os.environ.get("NIRI_SOCKET"):
            try:
                raw = json.loads(subprocess.run([niri, "msg", "--json", "outputs"], capture_output=True, timeout=3).stdout)
                out = []
                for name, o in raw.items():
                    lg = o.get("logical")
                    if lg:
                        out.append({"name": name, "x": lg["x"], "y": lg["y"], "width": lg["width"],
                                    "height": lg["height"], "scale": lg.get("scale", 1)})
                if out:
                    return out
            except (OSError, ValueError, subprocess.SubprocessError, KeyError):
                pass
        return [{"name": None, "x": 0, "y": 0, "width": 0, "height": 0, "scale": 1}]

    def _run(self, args):
        r = subprocess.run([self.grim] + args, capture_output=True, timeout=5)
        if r.returncode != 0:
            raise RuntimeError((r.stderr.decode(errors="replace").strip() or "grim failed").splitlines()[-1])
        return parse_ppm(r.stdout)

    def whole(self, s):
        """a screen, at its own pixels"""
        return self._run((["-o", s["name"]] if s.get("name") else []) + ["-t", "ppm", "-"])

    def patch(self, s, px, py, pw, ph):
        """part of a screen (its own pixels, from its top-left): the picture and where its corner is"""
        sc = float(s.get("scale") or 1)
        lx, ly = int(math.floor(s["x"] + max(0, px) / sc)), int(math.floor(s["y"] + max(0, py) / sc))
        lw, lh = int(math.ceil(pw / sc)) + 1, int(math.ceil(ph / sc)) + 1
        img = self._run(["-g", "%d,%d %dx%d" % (lx, ly, lw, lh), "-s", "%g" % sc, "-t", "ppm", "-"])
        return img, ((lx - s["x"]) * sc, (ly - s["y"]) * sc)


class WinScreens:
    """Windows: each monitor, read with GDI (BitBlt from the screen into a bitmap), in real pixels (the
    process is made DPI-aware first, so a 150% display is read at its full size). It sees what Windows
    shows, so the game has to be in a window or "Windowed (Fullscreen)" (not true fullscreen)."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        u, g = ctypes.windll.user32, ctypes.windll.gdi32
        self.u, self.g = u, g
        try:            # (per-monitor v2: real pixels on every screen)
            u.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
            u.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
            if not u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
                raise OSError
        except (AttributeError, OSError):
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except (AttributeError, OSError):
                u.SetProcessDPIAware()
        H = ctypes.c_void_p
        for fn, res, args in (
                (u.GetDC, H, [H]), (u.ReleaseDC, ctypes.c_int, [H, H]),
                (g.CreateCompatibleDC, H, [H]), (g.CreateCompatibleBitmap, H, [H, ctypes.c_int, ctypes.c_int]),
                (g.SelectObject, H, [H, H]), (g.DeleteObject, wintypes.BOOL, [H]), (g.DeleteDC, wintypes.BOOL, [H]),
                (g.BitBlt, wintypes.BOOL, [H, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, H, ctypes.c_int, ctypes.c_int, wintypes.DWORD]),
                (g.GetDIBits, ctypes.c_int, [H, H, wintypes.UINT, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT])):
            fn.restype, fn.argtypes = res, args

    def list(self):
        ct, wt = self.ct, self.wt
        out = []

        class MONITORINFO(ct.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]
        PROC = ct.WINFUNCTYPE(wt.BOOL, ct.c_void_p, ct.c_void_p, ct.POINTER(wt.RECT), ct.c_void_p)

        def cb(hmon, hdc, rect, data):
            mi = MONITORINFO()
            mi.cbSize = ct.sizeof(MONITORINFO)
            if self.u.GetMonitorInfoW(ct.c_void_p(hmon), ct.byref(mi)):
                r = mi.rcMonitor
                out.append({"name": None, "x": r.left, "y": r.top, "width": r.right - r.left, "height": r.bottom - r.top, "scale": 1})
            return True
        self.u.EnumDisplayMonitors(None, None, PROC(cb), None)
        return out or [{"name": None, "x": 0, "y": 0, "width": self.u.GetSystemMetrics(0), "height": self.u.GetSystemMetrics(1), "scale": 1}]

    def grab(self, x, y, w, h):
        """the screen's pixels in a rectangle of the whole desktop (real pixels) as H x W x 3 RGB"""
        ct, u, g = self.ct, self.u, self.g
        w, h = max(1, int(w)), max(1, int(h))
        screen = u.GetDC(None)
        if not screen:
            raise RuntimeError("couldn't open the screen")
        mem = g.CreateCompatibleDC(screen)
        bmp = g.CreateCompatibleBitmap(screen, w, h)
        try:
            g.SelectObject(mem, bmp)
            if not g.BitBlt(mem, 0, 0, w, h, screen, int(x), int(y), 0x00CC0020):        # (SRCCOPY)
                raise RuntimeError("the screen couldn't be copied")
            info = (ct.c_uint32 * 11)(40, w, ct.c_uint32(-h).value, 1 | (32 << 16))      # (BITMAPINFO: top-down, 32-bit)
            buf = ct.create_string_buffer(w * h * 4)
            if g.GetDIBits(mem, bmp, 0, h, buf, info, 0) != h:
                raise RuntimeError("the screen couldn't be read")
        finally:
            g.DeleteObject(bmp)
            g.DeleteDC(mem)
            u.ReleaseDC(None, screen)
        return np.frombuffer(buf.raw, np.uint8).reshape(h, w, 4)[:, :, 2::-1].copy()      # (BGRA to RGB)

    def whole(self, s):
        return self.grab(s["x"], s["y"], s["width"], s["height"])

    def patch(self, s, px, py, pw, ph):
        px, py = max(0, int(math.floor(px))), max(0, int(math.floor(py)))
        pw = min(int(math.ceil(pw)) + 1, s["width"] - px)
        ph = min(int(math.ceil(ph)) + 1, s["height"] - py)
        return self.grab(s["x"] + px, s["y"] + py, pw, ph), (px, py)


def say(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def screens_for(data_dir):
    """how the screen is read here: Windows' own copy, or grim (None: grim isn't installed)"""
    if os.name == "nt":
        return WinScreens()
    grim = os.environ.get("TABAF_GRIM") or shutil.which("grim")
    return Screens(data_dir, grim) if grim else None


def run(data_dir, once=False):
    screens = screens_for(data_dir)
    if screens is None:
        say({"t": "status", "s": "error", "msg": "Live position needs grim: run install.sh again, it offers to install it."})
        return 2
    lock = None             # (screen, x0, y, c) in that screen's pixels
    misses = 0
    last = None
    status = None
    since = time.time()     # (looking since)

    def tell(s, msg=""):
        nonlocal status
        if (s, msg) != status:
            status = (s, msg)
            say({"t": "status", "s": s, "msg": msg})
    while True:
        t0 = time.time()
        try:
            if lock is None:
                tell("searching", "Looking for the strip (in game: /there live on).")
                for s in screens.list():
                    img = screens.whole(s)
                    hit = find(img)
                    if hit:
                        r, x0, y, c = hit
                        lock = (s, x0, y, c)
                        misses = 0
                        since = None
                        tell("reading", "Reading your position.")
                        say(dict(t="pos", **r))
                        last = r
                        break
                if since is None:
                    since = time.time()
                wait = READ_EVERY if lock else (SEARCH_SLOW if time.time() - since > SLOW_AFTER else SEARCH_EVERY)
            else:
                s, x0, y, c = lock
                w = CELLS * c
                img, (ox, oy) = screens.patch(s, x0 - MARGIN, y - c - MARGIN, w + 2 * MARGIN, 2 * c + 2 * MARGIN)
                hit = find(img, limit=40)
                if hit:
                    r, hx, hy, hc = hit
                    lock = (s, ox + hx, oy + hy, hc)
                    misses = 0
                    if r != last:
                        say(dict(t="pos", **r))
                        last = r
                else:
                    misses += 1
                    if misses >= LOSE_AFTER:
                        lock = None
                        last = None
                        tell("lost", "Lost the strip: looking again.")
                wait = READ_EVERY
        except FileNotFoundError:
            tell("error", "Live position needs grim: run install.sh again, it offers to install it.")
            wait = 10
        except (RuntimeError, ValueError, subprocess.SubprocessError, OSError) as e:
            tell("error", "Couldn't read the screen: %s" % e)
            lock = None
            wait = 5
        if once:
            return 0
        time.sleep(max(0.0, wait - (time.time() - t0)))
