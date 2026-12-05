"""Live position: the addon's strip (ThereAndBackAgainForever.lua, run in a stubbed WoW) read back by live.py, on
made-up screens: crisp, scaled up by a fractional display scale, darkened by gamma, in a window off
the corner, next to magenta that isn't the strip; and live.run() with a stand-in for grim.

    python3 tests/test_live.py
"""

import io
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "app")]
from tabaf import live  # noqa: E402

ADDON = os.path.join(HERE, "..", "app", "addon", "ThereAndBackAgainForever")
FAILS = []


def check(cond, what):
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond:
        FAILS.append(what)


def addon():
    import lupa.lua51 as L
    lua = L.LuaRuntime(unpack_returned_tuples=True)
    load = lua.eval("loadstring")
    load(open(os.path.join(HERE, "wowstub.lua")).read(), "@wowstub.lua")()
    ns = lua.table()
    load(open(os.path.join(ADDON, "ThereAndBackAgainForever.lua")).read(), "@ThereAndBackAgainForever.lua")("ThereAndBackAgainForever", ns)
    return lua, ns


def cells_of(lua_cells):
    return [tuple(int(c[j]) for j in (1, 2, 3)) for c in (lua_cells[i] for i in range(1, len(lua_cells) + 1))]


def screen(w, h, seed):
    """a busy made-up game screen"""
    rnd = np.random.default_rng(seed)
    img = (rnd.random((h // 8, w // 8, 3)) * 255).astype(np.uint8)
    return np.array(Image.fromarray(img).resize((w, h), Image.BILINEAR))


def put(img, strip, x, y):
    out = img.copy()
    out[y:y + strip.shape[0], x:x + strip.shape[1]] = strip
    return out


def main():
    t0 = time.time()
    lua, ns = addon()

    print("the addon's code and live.py's agree")
    rnd = random.Random(1)
    same = True
    for _ in range(300):
        m, x, y, f, s = rnd.randrange(65536), rnd.random(), rnd.random(), rnd.random() * 2 * math.pi, rnd.randrange(16)
        a = cells_of(ns.LiveCells(m, x, y, f, s))
        b = live.encode(m, x, y, f, s)
        r = live.decode(a)
        same &= a == b and r is not None and r["map"] == m and abs(r["x"] - x) < 1e-4 and abs(r["y"] - y) < 1e-4 and r["seq"] == s
    check(same, "300 readings: the same squares, decoded back to the same place")
    bad = live.encode(1429, 0.5, 0.5, 1.0, 3)
    bad[10] = tuple(1 - v for v in bad[10])
    check(live.decode(bad) is None, "a flipped square fails the checksum")

    print("finding it on screen")
    cells = live.encode(1429, 0.4212, 0.6531, 1.5, 7)
    base = screen(1920, 1080, 2)
    img = put(base, live.render(cells, 3), 0, 0)
    hit = live.find(img)
    check(hit and hit[0]["map"] == 1429 and abs(hit[0]["x"] - 0.4212) < 1e-4, "crisp, at the corner, 3-pixel squares")
    # a fractional display scale (125%) blurs and stretches it
    big = np.array(Image.fromarray(img).resize((2400, 1350), Image.BILINEAR))
    hit = live.find(big)
    check(hit and hit[0]["map"] == 1429, "scaled by 125%% (squares %.2f px)" % (hit[3] if hit else 0))
    # darker colours (the game's gamma) and some noise
    dark = np.clip(((img / 255.0) ** 1.4) * 220 + np.random.default_rng(3).normal(0, 6, img.shape), 0, 255).astype(np.uint8)
    hit = live.find(dark)
    check(hit and hit[0]["map"] == 1429, "darker and noisy")
    # in a window, away from the corner, with magenta about that isn't it
    win = base.copy()
    win[100:140, 200:260] = (255, 0, 255)
    win[500:503, 900:910] = (255, 0, 255)
    win = put(win, live.render(cells, 4), 613, 377)
    hit = live.find(win)
    check(hit and hit[0]["map"] == 1429 and hit[1] == 613 and hit[2] in range(377, 381), "in a window at 613,377 with other magenta about")
    check(live.find(base) is None, "nothing found where there's no strip")
    noisy = (np.random.default_rng(9).random((1080, 1920, 3)) * 255).astype(np.uint8)
    check(live.find(noisy) is None, "nothing found in noise")
    t1 = time.time()
    live.find(np.array(Image.fromarray(base).resize((3840, 2160))))
    check(time.time() - t1 < 1.5, "a 4K screen searched in %.2f s" % (time.time() - t1))

    print("the addon draws it (stubbed WoW): /there live on")
    W = lua.globals().W
    lua.execute('TabafDB = nil')
    lua.globals().W.player = lua.eval("{ m = 1429, x = 0.25, y = 0.75 }")
    ev = None
    for f in W.frames.values():
        if f["_OnEvent"]:
            ev = f["_OnEvent"]
    ev(None, "ADDON_LOADED", "ThereAndBackAgainForever")
    ev(None, "PLAYER_LOGIN")
    lua.globals().SlashCmdList.TABAF_THERE("live")
    log = [W.log[i] for i in range(1, len(W.log) + 1)]
    check(any("Live position is off" in l for l in log), "off by default")
    lua.globals().SlashCmdList.TABAF_THERE("live on")
    d = ns.R.consent
    check(d is not None and d.shown and "own risk" in d.title.text and not (lua.globals().TabafDB.live and lua.globals().TabafDB.live.on),
          "turning it on asks first: a grey area, at your own risk")
    W.Click(d.check)
    W.Click(d.ok)
    strip = None
    for f in W.frames.values():
        if f["_textures"] and len(f["_textures"]) == live.CELLS:
            strip = f
    check(strip is not None and strip["shown"], "a strip of %d squares, shown" % live.CELLS)
    strip["_OnUpdate"](strip, 0.3)
    tex = [strip["_textures"][i] for i in range(1, live.CELLS + 1)]
    unit = tex[0]["size"][1]
    check(abs(unit * 1440 / 768 - 3) < 1e-9, "each square 3 screen pixels (at 1440 high)")
    drawn = [tuple(int(t["rgb"][j]) for j in (1, 2, 3)) for t in tex]
    r = live.decode(drawn)
    check(r is not None and r["map"] == 1429 and abs(r["x"] - 0.25) < 1e-4, "what it draws reads back: map %s" % (r and r["map"]))
    sv = lua.globals().TabafDB
    check(sv.live.on is True, "remembered for next time")
    lua.globals().SlashCmdList.TABAF_THERE("live off")
    check(not strip["shown"] and sv.live.on is None, "off again")

    print("live.run() with a stand-in for grim")
    d = tempfile.mkdtemp(prefix="wf-live-")
    with open(os.path.join(d, "screens.json"), "w") as f:
        json.dump([{"name": "DP-1", "x": 0, "y": 0, "width": 1920, "height": 1080, "scale": 1}], f)
    scr = os.path.join(d, "screen.npy")
    np.save(scr, put(base, live.render(live.encode(1429, 0.5, 0.25, 0.0, 1), 3), 40, 30))
    env = dict(os.environ, FAKE_SCREEN=scr, TABAF_GRIM=os.path.join(HERE, "fakegrim.py"),
               PYTHONPATH=os.path.join(HERE, "..", "app"))
    p = subprocess.Popen([sys.executable, "-m", "tabaf", "live"], env=dict(env, TABAF_DATA=d),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    got = []

    def read_until(pred, timeout=8):
        end = time.time() + timeout
        while time.time() < end:
            line = p.stdout.readline()
            if not line:
                break
            got.append(json.loads(line))
            if pred(got[-1]):
                return got[-1]
        return None
    first = read_until(lambda o: o["t"] == "pos")
    check(first and first["map"] == 1429 and abs(first["x"] - 0.5) < 1e-4, "found it and read the position")
    np.save(scr + ".tmp.npy", put(base, live.render(live.encode(1429, 0.52, 0.27, 0.0, 2), 3), 40, 30))
    os.replace(scr + ".tmp.npy", scr)
    moved = read_until(lambda o: o["t"] == "pos" and abs(o["x"] - 0.52) < 1e-4)
    check(moved is not None, "follows the move (reading just the patch round it)")
    np.save(scr + ".tmp.npy", base)
    os.replace(scr + ".tmp.npy", scr)
    lost = read_until(lambda o: o["t"] == "status" and o["s"] == "lost")
    check(lost is not None, "says when it's gone, and looks again")
    p.kill()
    statuses = [o["s"] for o in got if o["t"] == "status"]
    check(statuses[:2] == ["searching", "reading"], "searching, then reading (%s)" % statuses)
    out = subprocess.run([sys.executable, "-m", "tabaf", "live"], env=dict(env, TABAF_DATA=d, TABAF_GRIM="", PATH="/nonexistent"),
                         capture_output=True, text=True, timeout=20)
    msg = json.loads(out.stdout.splitlines()[0])
    check(msg["s"] == "error" and "grim" in msg["msg"], "no grim: says to install it")

    print("\n%s in %.1f s" % ("LIVE OK" if not FAILS else "%d FAILED" % len(FAILS), time.time() - t0))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
