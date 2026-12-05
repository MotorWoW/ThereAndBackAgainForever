"""Reads what the game wrote on /reload or logout (the addon's and TomTom's SavedVariables) and
turns it into state.json for the desktop map: where every zone sits on the world, what each of your
characters has explored, where they last stood, and TomTom's waypoints."""

import json
import os
import sys
import time

from . import luadata
from .openmap import near_key
from .paths import DATA_DIR, SV_GLOBAL, SV_NAME, account_sv_dirs, char_sv_files, no_window

FORMAT = 2
WORLD = 947
CONTINENT_MAP = {0: 1415, 1: 1414}       # instance ID -> its continent map (Eastern Kingdoms, Kalimdor)
STORMWIND_FM = (-8840.6, 489.7)          # (OpenMap's axis check: it must land in Elwynn / Stormwind)


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _keys(s):
    if isinstance(s, str):
        return [k for k in s.split(";") if k]
    if isinstance(s, (list, dict)):
        return [k for k in luadata.as_list(s) if isinstance(k, str)] if isinstance(s, list) else [k for k, v in s.items() if v]
    return []


def _levels(v):
    v = luadata.as_list(v)
    if len(v) == 2 and _num(v[0]) and _num(v[1]) and 0 < v[0] <= v[1]:
        return [int(v[0]), int(v[1])]
    return None


class Geometry:
    def __init__(self, geo):
        geo = geo or {}
        world = geo.get("world") or {}
        self.w = _num(world.get("w")) or 1002
        self.h = _num(world.get("h")) or 668
        self.maps = {}
        for map_id, m in (geo.get("maps") or {}).items():
            if not isinstance(m, dict):
                continue
            r = luadata.as_list(m.get("r"))
            a = luadata.as_list(m.get("a"))
            self.maps[int(map_id)] = {
                "name": m.get("n"),
                "type": m.get("t"),
                "parent": m.get("p"),
                "rect": [float(v) for v in r] if len(r) == 4 and all(_num(v) is not None for v in r) else None,
                "art": [a[0], a[1]] if len(a) == 2 else [1002, 668],
                # (the game's own level range for it, C_Map.GetMapLevels, where it gives one)
                "levels": _levels(m.get("lv")),
            }
        self.maps.setdefault(WORLD, {"name": "Azeroth", "type": 1, "parent": None, "rect": [0, 1, 0, 1], "art": [self.w, self.h]})
        self.corners = {}
        for cont, c in (geo.get("continents") or {}).items():
            c = c if isinstance(c, dict) else {}
            xy = luadata.as_list(c.get("c"))
            if len(xy) == 4 and all(_num(v) is not None for v in xy):
                self.corners[int(cont)] = {"map": c.get("map") or CONTINENT_MAP.get(int(cont)), "c": [float(v) for v in xy]}
        self.swap = self._settle_swap()

    @classmethod
    def from_state(cls, st):
        """the geometry again, from a state.json"""
        g = cls.__new__(cls)
        g.w, g.h = st["world"]["w"], st["world"]["h"]
        g.maps = {int(k): v for k, v in st.get("maps", {}).items()}
        g.corners = {int(k): v for k, v in (st.get("continents") or {}).items()}
        g.swap = bool(st.get("swap"))
        return g

    @property
    def ok(self):
        return any(m["rect"] for k, m in self.maps.items() if k != WORLD)

    def rect(self, map_id):
        m = self.maps.get(int(map_id)) if map_id is not None else None
        return m["rect"] if m else None

    def continent_of(self, map_id):
        """the continent map (1414 / 1415 ...) a map is on"""
        seen = 0
        while map_id is not None and seen < 8:
            m = self.maps.get(int(map_id))
            if not m:
                return None
            if m["type"] == 2:
                return int(map_id)
            map_id = m["parent"]
            seen += 1
        return None

    def to_world(self, map_id, x, y):
        """a point on a map (0..1) in world units (Azeroth's art px)"""
        r = self.rect(map_id)
        if not r or x is None or y is None:
            return None
        return (r[0] + x * (r[1] - r[0])) * self.w, (r[2] + y * (r[3] - r[2])) * self.h

    def _project(self, c, wx, wy, swap):
        if swap:
            mx, my = (wx - c[0]) / (c[2] - c[0]), (wy - c[1]) / (c[3] - c[1])
        else:
            mx, my = (wy - c[1]) / (c[3] - c[1]), (wx - c[0]) / (c[2] - c[0])
        return mx, my

    def _settle_swap(self):
        c = self.corners.get(0)
        if not c:
            return False
        for swap in (False, True):
            try:
                mx, my = self._project(c["c"], STORMWIND_FM[0], STORMWIND_FM[1], swap)
            except ZeroDivisionError:
                return False
            p = self.to_world(c["map"], mx, my)
            if not p:
                continue
            for zone in (1429, 1453):
                r = self.rect(zone)
                if r and r[0] * self.w <= p[0] <= r[1] * self.w and r[2] * self.h <= p[1] <= r[3] * self.h:
                    return swap
        return False

    def from_yards(self, cont, wx, wy):
        c = self.corners.get(int(cont)) if cont is not None else None
        if not c or wx is None or wy is None:
            return None
        try:
            mx, my = self._project(c["c"], wx, wy, self.swap)
        except ZeroDivisionError:
            return None
        return self.to_world(c["map"], mx, my)

    def yards_per_unit(self):
        """{continent map: [yards per world unit across, down]} for distances"""
        out = {}
        for cont, c in self.corners.items():
            r = self.rect(c["map"])
            if not r:
                continue
            x0, y0, x1, y1 = c["c"]
            across, down = (abs(x1 - x0), abs(y1 - y0)) if self.swap else (abs(y1 - y0), abs(x1 - x0))
            uw, uh = (r[1] - r[0]) * self.w, (r[3] - r[2]) * self.h
            if uw > 0 and uh > 0:
                out[str(c["map"])] = [across / uw, down / uh]
        return out


def read_sv(path):
    try:
        g, _ = luadata.parse_file(path)
        return g
    except (OSError, luadata.LuaDataError) as e:
        print("tabaf: can't read %s: %s" % (path, e), file=sys.stderr)
        return None


def find_waypoints(node, path=(), out=None):
    """TomTom keeps waypoints as { mapID, x, y, title = ... } somewhere under its saved tables
    (per profile, then per zone); find them wherever they are, with the profile name ("Char - Realm")"""
    if out is None:
        out = []
    if isinstance(node, list):
        items = list(enumerate(node, 1))
        seq = node
    elif isinstance(node, dict):
        items = list(node.items())
        seq = luadata.as_list(node)
    else:
        return out
    if len(seq) >= 3 and isinstance(seq[0], int) and not isinstance(seq[0], bool) and seq[0] > 0 \
            and all(_num(v) is not None and -0.01 <= v <= 1.01 for v in seq[1:3]):
        title = node.get("title") if isinstance(node, dict) else None
        prof = next((p for p in reversed(path) if isinstance(p, str) and " - " in p), None)
        out.append({"map": seq[0], "x": float(seq[1]), "y": float(seq[2]), "title": title, "char": prof})
        return out
    for k, v in items:
        if isinstance(v, (dict, list)):
            find_waypoints(v, path + (k,), out)
    return out


def sources(flavor_dir):
    files = []
    for d in account_sv_dirs(flavor_dir):
        for name in (SV_NAME, "TomTom.lua"):
            p = os.path.join(d, name)
            if os.path.exists(p):
                files.append(p)
    files += char_sv_files(flavor_dir, "TomTom.lua")
    return files


def build_state(flavor_dir, world_json=None, data_dir=DATA_DIR):
    warnings = []
    srcs = sources(flavor_dir) if flavor_dir else []
    geo_raw, geo_time = None, -1
    chars = {}
    tomtom = []
    live_in_game = None       # (live position switched on in game, as the game last saved it)
    for path in srcs:
        g = read_sv(path)
        if not g:
            continue
        if os.path.basename(path) == SV_NAME:
            db = g.get(SV_GLOBAL) or {}
            lv = db.get("live")
            live_in_game = True if (isinstance(lv, dict) and lv.get("on") is True) else (live_in_game or False)
            geo = db.get("geometry")
            if isinstance(geo, dict) and (_num(geo.get("time")) or 0) > geo_time:
                geo_raw, geo_time = geo, _num(geo.get("time")) or 0
            for key, c in (db.get("chars") or {}).items():
                if isinstance(c, dict) and (key not in chars or (_num(c.get("time")) or 0) > (_num(chars[key].get("time")) or 0)):
                    c = dict(c)
                    c["_account"] = os.path.basename(os.path.dirname(os.path.dirname(path)))
                    chars[key] = c
        else:
            for root_name, root in g.items():
                if "TomTom" in root_name and isinstance(root, (dict, list)):
                    tomtom += find_waypoints(root)
    geo = Geometry(geo_raw)
    if not srcs or not any(os.path.basename(p) == SV_NAME for p in srcs):
        warnings.append("no-addon-data")
    elif not geo.ok:
        warnings.append("no-geometry")

    # what's explored: the addon's own verdict (OpenMap's rules, worked out in game) where it gave one,
    # else the game's explored textures matched to the places by where they sit
    zones = (world_json or {}).get("zones") or {}
    fog = (world_json or {}).get("fog") or {}
    out_chars = {}
    for key, c in sorted(chars.items()):
        explored_raw = {str(k): _keys(v) for k, v in (c.get("explored") or {}).items()}
        done_raw = {str(k): _keys(v) for k, v in (c.get("done") or {}).items()} if c.get("done") is not None else None
        done = {}
        for map_id, z in zones.items():
            keys = [p["key"] for p in z.get("pieces", [])]
            if done_raw is not None and map_id in done_raw:
                done[map_id] = [k for k in keys if k in set(done_raw[map_id])]
            else:
                have = explored_raw.get(map_id, [])
                done[map_id] = [k for k in keys if near_key(k, have)]
        fog_explored = {}
        for map_id, lst in fog.items():
            have = explored_raw.get(map_id, [])
            fog_explored[map_id] = [f["key"] for f in lst if near_key(f["key"], have, 3)]
        pos = c.get("pos") if isinstance(c.get("pos"), dict) else None
        p = None
        if pos and _num(pos.get("m")) and _num(pos.get("x")) is not None:
            w = geo.to_world(pos["m"], pos["x"], pos["y"])
            p = {"map": pos["m"], "x": pos["x"], "y": pos["y"], "facing": _num(pos.get("f")),
                 "u": w[0] if w else None, "v": w[1] if w else None, "cont": geo.continent_of(pos["m"])}
        route = c.get("route") if isinstance(c.get("route"), dict) else None
        sp = c.get("speed") if isinstance(c.get("speed"), dict) else {}
        out_chars[key] = {
            "name": c.get("name") or key.split(" - ")[0],
            "realm": c.get("realm") or (key.split(" - ")[1] if " - " in key else ""),
            "class": c.get("class"), "level": c.get("level"), "faction": c.get("faction"),
            "time": c.get("time"), "account": c.get("_account"),
            "pos": p,
            "done": done,
            "fogExplored": fog_explored,
            "source": "addon" if done_raw is not None else "textures",
            "targetsVersion": c.get("targets"),
            "route": {"cur": route.get("cur"), "left": len([s for s in luadata.as_list(route.get("stops")) if isinstance(s, dict) and not s.get("d")])} if route else None,
            # flight masters this character has (seen on a flight master's map)
            "flights": sorted(int(k) for k in _keys(c.get("flights")) if str(k).isdigit()),
            # the mount's ground speed (yards a second, read while riding), and the hearthstone
            "speed": {"mount": _num(sp.get("mount")), "at": _num(sp.get("at"))} if _num(sp.get("mount")) else None,
            "hearth": hearth_state(c.get("hearth"), geo, zones),
        }

    for wp in tomtom:
        w = geo.to_world(wp["map"], wp["x"], wp["y"])
        wp["u"], wp["v"] = (w if w else (None, None))

    places = {"instances": [], "flights": [], "transports": []}
    wj = world_json or {}
    for inst in wj.get("instances", []):
        if "zone" in inst:
            w = geo.to_world(inst["zone"], inst["x"], inst["y"])
        else:
            w = geo.from_yards(inst["cont"], inst["wx"], inst["wy"])
        if w:
            places["instances"].append({"u": w[0], "v": w[1], "dungeons": inst["dungeons"]})
    for n in wj.get("flights", []):
        w = geo.from_yards(n["cont"], n["wx"], n["wy"])
        if w:
            places["flights"].append({"id": n.get("id"), "u": w[0], "v": w[1], "name": n["name"], "faction": n["faction"],
                                      "class": n.get("class")})
    for t in wj.get("transports", []):
        a = geo.from_yards(t["cont"], t["wx"], t["wy"])
        b = geo.from_yards(t["toCont"], t["toX"], t["toY"])
        if a:
            places["transports"].append({"u": a[0], "v": a[1], "kind": t["kind"], "route": t["route"],
                                         "toU": b[0] if b else None, "toV": b[1] if b else None})

    minimap = {"status": "none"}
    try:
        with open(os.path.join(data_dir, "minimap-status.json"), encoding="utf-8") as f:
            minimap = json.load(f)
    except (OSError, ValueError):
        pass

    maps = {}
    for map_id, m in geo.maps.items():
        maps[str(map_id)] = dict(m, cont=geo.continent_of(map_id))
    ground = terrain_state(geo, data_dir)
    return {
        "format": FORMAT,
        "syncedAt": int(time.time()),
        "geometryTime": geo_time if geo_time > 0 else None,
        "sources": [{"path": p, "mtime": int(os.path.getmtime(p))} for p in srcs if os.path.exists(p)],
        "warnings": warnings,
        "world": {"w": geo.w, "h": geo.h},
        "maps": maps,
        "yardsPerUnit": geo.yards_per_unit(),
        "continents": {str(k): v for k, v in geo.corners.items()},
        "swap": geo.swap,
        "chars": out_chars,
        "tomtom": tomtom,
        "places": places,
        "minimap": minimap,
        "terrain": ground,
        "liveInGame": live_in_game,
    }


def hearth_state(h, geo, zones):
    """where the hearthstone takes this character ({name, map, x, y, u, v, cont, exact}), whether they
    have one, and when it's ready (epoch seconds) and its cooldown. The spot is exact once the addon saw
    it (bound or used with it on); before that, the place to explore with the inn's name, if there's one"""
    if not isinstance(h, dict) or not h.get("name"):
        return None
    out = {"name": h["name"], "have": h.get("have") is not False, "ready": _num(h.get("ready")) or 0,
           "cd": _num(h.get("cd")) or 3600, "map": None, "u": None, "v": None, "cont": None, "exact": False}
    pos = h.get("pos") if isinstance(h.get("pos"), dict) else None
    spot = None
    if pos and _num(pos.get("m")) and _num(pos.get("x")) is not None and _num(pos.get("y")) is not None:
        spot, out["exact"] = (int(pos["m"]), float(pos["x"]), float(pos["y"])), True
    else:
        want = str(h["name"]).strip().lower()
        for map_id, z in zones.items():
            for piece in z.get("pieces", []):
                if str(piece.get("name") or "").strip().lower() == want and piece.get("x") is not None:
                    spot = (int(map_id), piece["x"], piece["y"])
                    break
            if spot:
                break
    if spot:
        w = geo.to_world(*spot)
        if w:
            out.update({"map": spot[0], "x": spot[1], "y": spot[2], "u": w[0], "v": w[1], "cont": geo.continent_of(spot[0])})
    return out


def terrain_state(geo, data_dir):
    """the ground data for routes: is it read, and where its overlay picture sits (world units)"""
    out = {"ready": False, "status": {"status": "none"}, "continents": {}}
    try:
        from . import terrain
    except ImportError as e:      # (numpy or Pillow missing)
        out["status"] = {"status": "failed", "message": "needs %s" % e.name}
        return out
    out["status"] = terrain.status(data_dir)
    idx = terrain.ready(data_dir)
    if not idx:
        return out
    out["ready"] = True
    out["builtAt"] = idx.get("builtAt")
    for cont, c in idx["continents"].items():
        a = geo.from_yards(int(cont), *c["nw"])
        b = geo.from_yards(int(cont), *c["se"])
        if a and b and not geo.swap:
            out["continents"][str(c["map"])] = {"u0": a[0], "v0": a[1], "u1": b[0], "v1": b[1], "src": c["overlay"]}
    return out


def load_world(data_dir):
    try:
        with open(os.path.join(data_dir, "world.json"), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_state(state, data_dir):
    os.makedirs(data_dir, exist_ok=True)
    tmp = os.path.join(data_dir, "state.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, separators=(",", ":"))
    os.replace(tmp, os.path.join(data_dir, "state.json"))


def sync_once(flavor_dir, data_dir=DATA_DIR):
    state = build_state(flavor_dir, load_world(data_dir), data_dir)
    write_state(state, data_dir)
    return state


def _signature(flavor_dir, data_dir):
    sig = []
    for p in sources(flavor_dir) + [os.path.join(data_dir, "world.json")]:
        try:
            st = os.stat(p)
            sig.append((p, st.st_mtime_ns, st.st_size))
        except OSError:
            pass
    return tuple(sig)


def _world_sig(data_dir):
    try:
        st = os.stat(os.path.join(data_dir, "world.json"))
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _file_sig(path):
    try:
        st = os.stat(path)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _start_bake(data_dir, what):
    """`tabaf minimap` / `tabaf terrain` in the background (its own process: a bake takes minutes)"""
    import subprocess
    env = dict(os.environ)
    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env["PYTHONPATH"] = app_dir + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    log = open(os.path.join(data_dir, what + ".log"), "w")
    return subprocess.Popen([sys.executable, "-m", "tabaf", what, "--auto"], env=env,
                            stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **no_window())


def _start_rebuild(data_dir):
    """`tabaf build` in the background: the map again from an updated OpenMap (and the addon's list of
    places, which follows OpenMap's)"""
    import subprocess
    env = dict(os.environ)
    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env["PYTHONPATH"] = app_dir + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    log = open(os.path.join(data_dir, "build.log"), "w")
    return subprocess.Popen([sys.executable, "-m", "tabaf", "build"], env=env,
                            stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **no_window())


def openmap_update(flavor_dir, built):
    """OpenMap in the game folder has changed since the map was built from it (built: world.json's
    "openmap" block): its version now, else None"""
    from .paths import openmap_dir
    from .openmap import OpenMap
    if not isinstance(built, dict):
        return None
    om = openmap_dir(flavor_dir)
    if not om:
        return None
    try:
        o = OpenMap(om)
        version, mtime = o.version, o.source_mtime()
    except (OSError, ValueError):
        return None
    if version != built.get("version") or mtime > (built.get("mtime") or 0) + 1:
        return version
    return None


def refill_addon(flavor_dir, data_dir):
    """the addon's two files the map fills in (its places to explore, from OpenMap, and the map's pins)
    back after the addon's been updated some other way (the CurseForge app ships them empty): True if
    it did"""
    from .paths import ADDON_NAME, addons_dir, openmap_dir
    p = os.path.join(addons_dir(flavor_dir), ADDON_NAME, "Targets.lua")
    try:
        with open(p, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return False                # (the addon isn't there: nothing to fill in)
    if "ns.targets = {}" not in text or len(text) > 2000:
        return False
    om = openmap_dir(flavor_dir)
    if not om:
        return False
    from . import build as buildmod
    from . import pins as pinsmod
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(buildmod.targets_lua(om))
    os.replace(tmp, p)
    pinsmod.write(flavor_dir, data_dir)
    return True


def ground_needed(data_dir, flavor_dir):
    """the ground for routes isn't read yet (and an automatic try hasn't already failed for this game)"""
    try:
        from . import terrain
    except ImportError:
        return False
    return terrain.needs_bake(data_dir, os.path.dirname(flavor_dir.rstrip(os.sep)))


def watch(flavor_dir, data_dir=DATA_DIR, interval=1.5):
    """sync now, then again whenever the game writes its SavedVariables (or the map is rebuilt);
    prints "updated <time> <chars>" after each (and " world" when the map itself changed), for the
    map to reload"""
    from . import minimap as minimapmod
    last = None
    world = _world_sig(data_dir)
    mini = _file_sig(os.path.join(data_dir, "minimap.json"))
    baking = None
    st = None
    tried = set()       # (each bake at most once a session: one that dies doesn't get restarted over and over)
    built = (load_world(data_dir) or {}).get("openmap")      # (what OpenMap the map was built from)
    om_check = 0.0
    rebuilding = None
    prefs = None        # (the map's prefs.json: its pins go to the addon's Pins.lua, if "Pins in game" is on)
    while True:
        try:
            pr = _file_sig(os.path.join(data_dir, "prefs.json"))
            if pr != prefs:
                prefs = pr
                from . import pins as pinsmod
                pinsmod.write(flavor_dir, data_dir)
            m = _file_sig(os.path.join(data_dir, "minimap.json"))
            if m != mini:
                mini = m
                sync_once(flavor_dir, data_dir)
                print("updated %d 0 minimap" % int(time.time()), flush=True)
            # OpenMap updated (the CurseForge app does it while you're away): the map again, by itself
            if rebuilding is not None and rebuilding.poll() is not None:
                ok = rebuilding.returncode == 0
                rebuilding = None
                built = (load_world(data_dir) or {}).get("openmap")
                print("rebuilt %s" % ("ok" if ok else "failed"), flush=True)
            if rebuilding is None and time.time() - om_check > 30:
                om_check = time.time()
                if refill_addon(flavor_dir, data_dir):
                    print("refilled addon", flush=True)
                v = openmap_update(flavor_dir, built)
                if v and ("openmap", v) not in tried:
                    tried.add(("openmap", v))
                    print("rebuilding %s" % v, flush=True)
                    rebuilding = _start_rebuild(data_dir)
            if baking is not None and baking.poll() is not None:
                baking = None
                sync_once(flavor_dir, data_dir)          # (its status, into state.json)
                print("updated %d 0 status" % int(time.time()), flush=True)
            sig = _signature(flavor_dir, data_dir)
            if sig != last:
                # (the game writes several files at a /reload: let it finish)
                if last is not None:
                    time.sleep(0.8)
                    sig = _signature(flavor_dir, data_dir)
                st = sync_once(flavor_dir, data_dir)
                w = _world_sig(data_dir)
                print("updated %d %d%s" % (st["syncedAt"], len(st["chars"]), " world" if w != world and last is not None else ""), flush=True)
                world = w
                last = sig
            if baking is None and st is not None:
                key = ("minimap", minimapmod.geometry_key(Geometry.from_state(st))) if st.get("continents") else None
                if key and key not in tried and minimapmod.needs_bake(data_dir, st) and not minimapmod.gave_up(data_dir, st):
                    tried.add(key)
                    baking = _start_bake(data_dir, "minimap")
                elif "terrain" not in tried and ground_needed(data_dir, flavor_dir):
                    tried.add("terrain")
                    baking = _start_bake(data_dir, "terrain")
        except Exception as e:     # keep watching whatever a half-written file does
            print("tabaf: sync failed: %s" % e, file=sys.stderr, flush=True)
            last = None
            time.sleep(interval * 2)
        time.sleep(interval)
