"""A stand-in for the `tabaf` command, for the Windows host's test (test_winapp.py): it answers each
job the way the real one does, quickly."""
import json
import sys
import time

args = sys.argv[1:]
cmd = args[0] if args else ""
if cmd == "sync" and "--watch" in args:
    print("updated %d 1" % int(time.time()), flush=True)
    time.sleep(600)
elif cmd == "sync":
    pass
elif cmd == "doctor":
    for l in ["Config: C:\\Users\\Paul\\AppData\\Roaming\\tabaf\\config.json", "WoW folders found:",
              "  C:\\Program Files (x86)\\World of Warcraft", "OpenMap: 3.4.1  (812/812 baked tiles, 52 zones to explore)",
              "Addon: installed", "Live position: off (Map tab), reads the screen with Windows' own capture"]:
        print(l, flush=True)
elif cmd == "route":
    req = json.load(open(args[1], encoding="utf-8"))
    print("tabaf: reading the ground", file=sys.stderr, flush=True)
    n = len(req.get("stops") or [])
    print(json.dumps({"ok": True, "request": req.get("id"), "order": list(range(n)), "eta": [0] * n, "legs": [],
                      "totals": {"walk": 0, "fly": 0, "sail": 0, "hearth": 0, "total": 0}, "warnings": []}), flush=True)
elif cmd == "live":
    print(json.dumps({"t": "status", "s": "reading", "msg": "Reading your position."}), flush=True)
    for i in range(100):
        print(json.dumps({"t": "pos", "map": 1429, "x": 0.42, "y": 0.66, "facing": 1.0, "seq": i % 16}), flush=True)
        time.sleep(0.25)
elif cmd == "build":
    print("Reading OpenMap 3.4.1", flush=True)
    sys.exit(0)
else:
    print("tabaf: unknown %s" % cmd, file=sys.stderr)
    sys.exit(2)
