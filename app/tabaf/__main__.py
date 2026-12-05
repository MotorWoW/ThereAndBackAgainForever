"""tabaf: the desktop map's helper.

  tabaf setup    find WoW Forever and OpenMap, install the addon, build the map
  tabaf build    rebuild the map from OpenMap (after OpenMap updates; setup does this too)
  tabaf sync     read what the game saved (explored areas, positions, TomTom) into the map
  tabaf minimap  (re)make the close-up detail from the game's own minimap (after the first /reload)
  tabaf terrain  (re)read the ground from the game's files, for routes that go round mountains
  tabaf route    plan a route over the ground (the map does this: `tabaf route request.json`)
  tabaf live     read your live position off the screen (off unless turned on in the map and in game)
  tabaf doctor   show what it found and what's missing
  tabaf open     start the map (Quickshell)
  tabaf toggle   show / hide the map (starts it if it isn't running): bind it to a key
  tabaf keys     the map's key in niri (the map's Setup tab does this: --add / --remove)

Nobody has to type these: after install.sh (Install.cmd on Windows), the map does all of it (its Setup tab), and these are
what it runs.
"""

import argparse
import os
import shutil
import subprocess
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = "tabaf"

from tabaf import build as buildmod          # noqa: E402
from tabaf import minimap as minimapmod      # noqa: E402
from tabaf import paths, sync, upgrade       # noqa: E402
from tabaf import pins as pinsmod            # noqa: E402

GOLD, DIM, RED, OFF = "\033[33m", "\033[2m", "\033[31m", "\033[0m"
if not sys.stdout.isatty():
    GOLD = DIM = RED = OFF = ""


def say(msg=""):
    print(msg, flush=True)


def need_install(args):
    cfg = paths.load_config()
    wow, flavor = args.wow if getattr(args, "wow", None) else cfg.get("wow"), getattr(args, "flavor", None) or cfg.get("flavor")
    if getattr(args, "wow", None) or getattr(args, "flavor", None) or not (flavor and os.path.isdir(flavor)):
        wow, flavor = paths.find_flavor(getattr(args, "wow", None), getattr(args, "flavor", None))
    if not flavor:
        say(RED + "Couldn't find WoW Forever." + OFF)
        say("Looked in Faugus, Lutris, Bottles, Steam and ~/.wine prefixes. In the map's Setup tab, paste the")
        say("game's \"World of Warcraft\" folder (the one inside your Wine prefix) and press Use this folder.")
        sys.exit(2)
    return wow, flavor


def install_addon(flavor, om_root):
    dest = os.path.join(paths.addons_dir(flavor), paths.ADDON_NAME)
    os.makedirs(dest, exist_ok=True)
    for name in os.listdir(paths.ADDON_SRC):
        src = os.path.join(paths.ADDON_SRC, name)
        if os.path.isfile(src) and name not in ("Targets.lua", "Pins.lua"):
            shutil.copyfile(src, os.path.join(dest, name))
    # the toc's Interface line follows OpenMap's (whatever the game's patch is, OpenMap keeps up)
    iface = paths.toc_interface(os.path.join(om_root, "OpenMap.toc")) if om_root else None
    toc = os.path.join(dest, paths.ADDON_NAME + ".toc")
    if iface:
        with open(toc, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
        lines = ["## Interface: " + iface if l.startswith("## Interface:") else l for l in lines]
        with open(toc, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    with open(os.path.join(dest, "Targets.lua"), "w", encoding="utf-8") as f:
        f.write(buildmod.targets_lua(om_root) if om_root else "local _, ns = ...\nns.targets = {}\n")
    # (the map's pins: none unless "Pins in game" is on in the Map tab)
    pinsmod.write(flavor, paths.DATA_DIR)
    return dest


def cmd_setup(args):
    wow, flavor = need_install(args)
    om = paths.openmap_dir(flavor)
    say(GOLD + "WoW Forever:" + OFF + " " + flavor)
    if not om:
        say(RED + "OpenMap isn't installed in this game folder." + OFF)
        say("There and Back Again Forever draws its map from OpenMap's art: install OpenMap (CurseForge) into")
        say("  " + paths.addons_dir(flavor))
        say("then press Set up again (the map's Setup tab).")
        sys.exit(3)
    say(GOLD + "OpenMap:" + OFF + " " + om)
    upgrading = not args.no_addon and upgrade.pending(flavor)
    if upgrading and upgrade.game_running():
        say(RED + "The game is running." + OFF + " Setup swaps the old Wayfarer Sync addon for the new one and copies")
        say("its saved data (explored areas, flight paths, your route), but the game rewrites that data when")
        say("you log out. Close the game, then press " + GOLD + "Set up" + OFF + " again (the map's Setup tab).")
        sys.exit(4)
    cfg = paths.load_config()
    cfg.update({"wow": wow, "flavor": flavor, "openmap": om, "data": paths.DATA_DIR})
    paths.save_config(cfg)
    if not args.no_addon:
        if upgrading:
            copied, removed = upgrade.carry_over(flavor)
            if copied:
                say(GOLD + "Upgrade:" + OFF + " copied Wayfarer Sync's saved data to the new addon (%d account%s; the old file stays as a backup)"
                    % (copied, "" if copied == 1 else "s"))
            if removed:
                say(GOLD + "Upgrade:" + OFF + " removed the old Wayfarer Sync addon")
        dest = install_addon(flavor, om)
        say(GOLD + "Addon:" + OFF + " installed There and Back Again Forever in " + dest)
    buildmod.build(om, paths.DATA_DIR, paths.APP_DIR, flavor)
    st = sync.sync_once(flavor, paths.DATA_DIR)
    say()
    make_terrain(wow, flavor, om, quiet=False)
    if st.get("continents"):
        say()
        make_minimap(wow, flavor, om, st, quiet=False)
    st = sync.sync_once(flavor, paths.DATA_DIR)
    say()
    report(st)
    if upgrading:
        say(GOLD + "Coming from Wayfarer:" + OFF + " start the game fresh (a new addon isn't picked up by /reload).")
        say("      The in-game command is " + GOLD + "/there" + OFF + " now.")
    return 0


def make_terrain(wow, flavor, om, quiet):
    try:
        from tabaf import terrain
    except ImportError as e:
        say(RED + "Routes over the ground need %s: run %s again (it installs it)" % (e.name, paths.INSTALLER) + OFF)
        return False
    key = terrain.game_key(wow)
    terrain.set_status(paths.DATA_DIR, "working", "reading the ground from the game's files", key)
    if not quiet:
        say(GOLD + "Ground:" + OFF + " reading the terrain, bridges and caves from the game's files (a few minutes, once) ...")
    try:
        reader = minimapmod.open_casc(wow, flavor)
        idx = terrain.bake(reader, om, paths.DATA_DIR, quiet=quiet)
    except Exception as e:      # (routes fall back to straight lines)
        terrain.set_status(paths.DATA_DIR, "failed", str(e), key)
        say(RED + "Couldn't read the ground: %s" % e + OFF)
        say("Routes still plan, as straight lines. Try again from the map (its Setup tab).")
        return False
    n = sum(c["cells"] for c in idx["continents"].values())
    terrain.set_status(paths.DATA_DIR, "done", "%d cells" % n, key)
    return True


def make_minimap(wow, flavor, om, st, quiet):
    from tabaf.sync import Geometry
    key = minimapmod.geometry_key(Geometry.from_state(st))
    minimapmod.set_status(paths.DATA_DIR, "working", "reading the game's minimap", key)
    try:
        idx = minimapmod.bake(wow, flavor, om, paths.DATA_DIR, st, quiet=quiet)
    except Exception as e:      # (a game folder it can't read: the map works without the detail)
        minimapmod.set_status(paths.DATA_DIR, "failed", str(e), key)
        say(RED + "Couldn't make the close-up minimap detail: %s" % e + OFF)
        say("The map works without it. Try again from the map (its Setup tab).")
        return False
    n = sum(len(c["tiles"]) for c in idx["continents"].values())
    minimapmod.set_status(paths.DATA_DIR, "done", "%d tiles" % n, key)
    return True


def cmd_minimap(args):
    wow, flavor = need_install(args)
    om = paths.openmap_dir(flavor)
    if not om:
        say(RED + "OpenMap isn't installed in " + paths.addons_dir(flavor) + OFF)
        return 3
    st = sync.sync_once(flavor, paths.DATA_DIR)
    if not st.get("continents"):
        say("The map doesn't know where the continents sit yet: log in with the addon on and /reload, then try again.")
        return 2
    ok = make_minimap(wow, flavor, om, st, quiet=args.auto)
    sync.sync_once(flavor, paths.DATA_DIR)
    return 0 if ok else 1


def cmd_terrain(args):
    wow, flavor = need_install(args)
    ok = make_terrain(wow, flavor, paths.openmap_dir(flavor), quiet=args.auto)
    sync.sync_once(flavor, paths.DATA_DIR)
    return 0 if ok else 1


def cmd_route(args):
    import json
    try:
        from tabaf import router
    except ImportError as e:
        out = {"ok": False, "error": "routes over the ground need %s (run %s again: it installs it)" % (e.name, paths.INSTALLER)}
    else:
        cfg = paths.load_config()
        om = cfg.get("openmap")
        if not (om and os.path.isdir(om)):
            om = paths.openmap_dir(cfg.get("flavor")) if cfg.get("flavor") else None
        out = router.run(args.request, paths.DATA_DIR, om)
    text = json.dumps(out, separators=(",", ":"))
    if args.out:
        tmp = args.out + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, args.out)
    else:
        sys.stdout.write(text + "\n")
    return 0 if out.get("ok") else 1


def cmd_live(args):
    from tabaf import live
    return live.run(paths.DATA_DIR)


def cmd_build(args):
    _, flavor = need_install(args)
    om = paths.openmap_dir(flavor)
    if not om:
        say(RED + "OpenMap isn't installed in " + paths.addons_dir(flavor) + OFF)
        return 3
    if not args.no_addon and os.path.isdir(os.path.join(paths.addons_dir(flavor), paths.ADDON_NAME)):
        install_addon(flavor, om)
    buildmod.build(om, paths.DATA_DIR, paths.APP_DIR, flavor)
    sync.sync_once(flavor, paths.DATA_DIR)
    return 0


def cmd_sync(args):
    _, flavor = need_install(args)
    if args.watch:
        try:
            sync.watch(flavor, paths.DATA_DIR)
        except KeyboardInterrupt:
            return 0
    st = sync.sync_once(flavor, paths.DATA_DIR)
    if not args.quiet:
        report(st)
    return 0


def report(st):
    chars = st.get("chars") or {}
    if "no-addon-data" in st["warnings"]:
        say(GOLD + "Next:" + OFF + " start the game, make sure " + GOLD + "There and Back Again Forever" + OFF +
            " is ticked in the AddOns list, log in and type " + GOLD + "/reload" + OFF + ".")
        say("      The map fills in your explored areas from then on (each /reload or logout updates it).")
    elif "no-geometry" in st["warnings"]:
        say(GOLD + "Next:" + OFF + " log in with the addon on and /reload once, so it can record where the zones sit.")
    for key, c in sorted(chars.items()):
        done = sum(len(v) for v in c["done"].values())
        say("  %s (%s %s): %d places explored  [%s]" % (key, c.get("level") or "?", c.get("class") or "", done, c["source"]))
    if st.get("tomtom"):
        say("  TomTom: %d waypoints" % len(st["tomtom"]))


def cmd_doctor(args):
    cfg = paths.load_config()
    say(GOLD + "Config:" + OFF + " " + paths.CONFIG_FILE + ("" if cfg else "  (none yet: press Set up)"))
    found = paths.find_wow_dirs()
    say(GOLD + "WoW folders found:" + OFF)
    for w in found:
        say("  " + w)
        for d in paths.flavor_dirs(w):
            say("    %-20s score %3d  product %s" % (os.path.basename(d), paths.score_flavor(d), paths.flavor_product(d) or "?"))
    if not found:
        say("  none")
    res = paths.resolved(cfg)
    flavor = res["flavor"]
    say(GOLD + "Using:" + OFF + " " + str(flavor))
    if res["openmap"]:
        info = buildmod.unit_check(res["openmap"])
        say(GOLD + "OpenMap:" + OFF + " %s  (%d/%d baked tiles, %d zones to explore)" % (info["version"], info["tilesPresent"], info["tiles"], info["zones"]))
    else:
        say(RED + "OpenMap: not installed" + OFF)
    if flavor:
        addon = os.path.join(paths.addons_dir(flavor), paths.ADDON_NAME)
        say(GOLD + "Addon:" + OFF + " " + ("installed" if os.path.isdir(addon) else RED + "not installed" + OFF))
        if upgrade.pending(flavor):
            say(RED + "  The old Wayfarer Sync addon or its saved data is still there:" + OFF + " close the game and press Set up")
        on, n = pinsmod.summary(paths.DATA_DIR)
        say(GOLD + "Pins in game:" + OFF + " " + ("on: %d pin%s go to the addon (and show once \"Desktop pins\" is on in /there)" % (n, "" if n == 1 else "s")
                                                if on else "off (%d pin%s on the map)" % (n, "" if n == 1 else "s")))
        for p in sync.sources(flavor):
            say("  saved: " + p)
    world = os.path.join(paths.DATA_DIR, "world.json")
    say(GOLD + "Map data:" + OFF + " " + (world if os.path.exists(world) else RED + "not built" + OFF))
    try:
        from tabaf import terrain
        idx = terrain.ready(paths.DATA_DIR)
        st = terrain.status(paths.DATA_DIR)
        if idx:
            say(GOLD + "Ground:" + OFF + " " + ", ".join("%s: %d cells, %d buildings" % ({"0": "Eastern Kingdoms", "1": "Kalimdor"}.get(k, k), c["cells"], c.get("buildings", 0))
                                                     for k, c in sorted(idx["continents"].items())))
        else:
            say(GOLD + "Ground:" + OFF + " " + (RED + "not read" + OFF) + ("  (%s: %s)" % (st.get("status"), st.get("message")) if st.get("status") != "none" else "  (Read the ground, below)"))
        __import__("scipy")         # (the router needs it)
    except ImportError as e:
        say(RED + "Ground: needs %s (run %s again: it installs it)" % (e.name, paths.INSTALLER) + OFF)
    try:
        import json as _json
        with open(os.path.join(paths.DATA_DIR, "prefs.json"), encoding="utf-8") as f:
            live_on = bool(_json.load(f).get("live"))
    except (OSError, ValueError):
        live_on = False
    if paths.WINDOWS:
        say(GOLD + "Live position:" + OFF + " " + ("on" if live_on else "off (Map tab)") + ", reads the screen with Windows' own capture")
        try:
            import PySide6
            say(GOLD + "Qt (PySide6):" + OFF + " " + PySide6.__version__)
        except ImportError:
            say(RED + "Qt (PySide6): missing (run Install.cmd again)" + OFF)
    else:
        grim = shutil.which("grim")
        say(GOLD + "Live position:" + OFF + " " + ("on" if live_on else "off (Map tab)") + ", grim " +
            (grim if grim else (RED + "missing" + OFF + " (only needed for live position: run install.sh again, it offers it)")))
        for tool in ("qs", "quickshell"):
            p = shutil.which(tool)
            if p:
                say(GOLD + "Quickshell:" + OFF + " " + p)
                break
        else:
            say(RED + "Quickshell: not found (sudo pacman -S quickshell)" + OFF)
    if flavor:
        report(sync.build_state(flavor, sync.load_world(paths.DATA_DIR)))
    return 0


def _qs():
    qs = shutil.which("qs") or shutil.which("quickshell")
    if not qs:
        say(RED + "Quickshell isn't installed: sudo pacman -S quickshell" + OFF)
    return qs


def _start(qs):
    env = dict(os.environ)
    env.pop("TABAF_MODE", None)
    subprocess.Popen([qs, "-c", "tabaf", "-n"], env=env, start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _ipc(qs, fn):
    r = subprocess.run([qs, "ipc", "-c", "tabaf", "call", "tabaf", fn], capture_output=True, text=True)
    return r.returncode == 0


def _win_host(arg):
    """Windows: the map's own program (pythonw -m tabaf.winapp): it starts the map, or tells the one
    that's already running to show it, hide it, or go over the game"""
    exe = sys.executable
    w = os.path.join(os.path.dirname(exe), "pythonw.exe")
    env = dict(os.environ)
    env["PYTHONPATH"] = paths.APP_DIR + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    subprocess.Popen([w if os.path.exists(w) else exe, "-m", "tabaf.winapp", arg], env=env, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **paths.no_window())
    return 0


def cmd_open(args):
    if paths.WINDOWS:
        return _win_host("--show")
    qs = _qs()
    if not qs:
        return 1
    if args.daemon:
        if not _ipc(qs, "window"):
            _start(qs)
        return 0
    return subprocess.call([qs, "-c", "tabaf", "-n"])


def cmd_toggle(args):
    if paths.WINDOWS:
        return _win_host("--toggle")
    qs = _qs()
    if not qs:
        return 1
    if not _ipc(qs, "toggle"):
        _start(qs)
    return 0


def cmd_overlay(args):
    """1.8's over-the-game key (still bound in some niri configs): the map's own window now"""
    return cmd_toggle(args)


def cmd_keys(args):
    import json
    from tabaf import niri
    cli = args.cli or os.path.join(os.path.expanduser("~"), ".local", "bin", "tabaf")
    if args.remove:
        ok, msg = niri.remove()
    elif args.add:
        keys = dict(niri.DEFAULT_KEYS)
        if args.toggle:
            keys["toggle"] = args.toggle
        ok, msg = niri.add(keys, cli)
    else:
        print(json.dumps(niri.status()), flush=True)
        return 0
    say(msg)
    return 0 if ok else 1


def main(argv=None):
    # (what's printed goes to the map through a pipe: UTF-8 everywhere, never a crash over a character)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="tabaf", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")

    def common(p):
        p.add_argument("--wow", help="the 'World of Warcraft' folder (inside your Wine prefix)")
        p.add_argument("--flavor", help="the game folder in it, e.g. _forever_")

    p = sub.add_parser("setup", help="find the game, install the addon, build the map")
    common(p)
    p.add_argument("--no-addon", action="store_true", help="don't install / update the game's addon")
    p.set_defaults(fn=cmd_setup)
    p = sub.add_parser("build", help="rebuild the map from OpenMap")
    common(p)
    p.add_argument("--no-addon", action="store_true")
    p.set_defaults(fn=cmd_build)
    p = sub.add_parser("sync", help="read what the game saved")
    common(p)
    p.add_argument("--watch", action="store_true", help="keep watching for /reloads")
    p.add_argument("--quiet", "-q", action="store_true")
    p.set_defaults(fn=cmd_sync)
    p = sub.add_parser("minimap", help="make the close-up detail from the game's minimap")
    common(p)
    p.add_argument("--auto", action="store_true", help=argparse.SUPPRESS)
    p.set_defaults(fn=cmd_minimap)
    p = sub.add_parser("terrain", help="read the ground from the game's files (for routes)")
    common(p)
    p.add_argument("--auto", action="store_true", help=argparse.SUPPRESS)
    p.set_defaults(fn=cmd_terrain)
    p = sub.add_parser("route", help="plan a route (the map runs this)")
    p.add_argument("request", help="a request file (JSON)")
    p.add_argument("--out", help="write the plan here instead of printing it")
    p.set_defaults(fn=cmd_route)
    p = sub.add_parser("live", help="read the live-position strip off the screen (the map runs this)")
    p.set_defaults(fn=cmd_live)
    p = sub.add_parser("doctor", help="show what was found")
    p.set_defaults(fn=cmd_doctor)
    p = sub.add_parser("open", help="start the map")
    p.add_argument("--daemon", "-d", action="store_true", help="in the background")
    p.set_defaults(fn=cmd_open)
    p = sub.add_parser("toggle", help="show / hide the map window (bind to a key)")
    p.set_defaults(fn=cmd_toggle)
    p = sub.add_parser("overlay", help=argparse.SUPPRESS)        # (1.8's key: the same as toggle now)
    p.set_defaults(fn=cmd_overlay)
    p = sub.add_parser("keys", help="the map's key in niri: what's set (JSON), or --add / --remove it")
    p.add_argument("--add", action="store_true", help="add (or change) it")
    p.add_argument("--remove", action="store_true", help="take it out again")
    p.add_argument("--toggle", help="the key that shows / hides the map (Mod+Alt+M)")
    p.add_argument("--cli", help="the tabaf command the keys run")
    p.set_defaults(fn=cmd_keys)
    args = ap.parse_args(argv)
    if not getattr(args, "fn", None):
        ap.print_help()
        return 0
    return args.fn(args) or 0


if __name__ == "__main__":
    sys.exit(main())
