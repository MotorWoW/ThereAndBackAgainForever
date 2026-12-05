"""The map's key in niri (tabaf keys / the Setup tab), against a stand-in niri: a config with keys
of its own, a fake `niri` that says its version and checks configs."""

import json
import os
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "app"))

from tabaf import niri  # noqa: E402

CONFIG = """// my niri config
input {
    keyboard { xkb { layout "us"; } }
}

binds {
    Mod+T hotkey-overlay-title="Open a Terminal: alacritty" { spawn "alacritty"; }
    Mod+Alt+M { spawn "mpv"; }          // (already mine)
    // Mod+Alt+O { spawn "commented out"; }
    Mod+Shift+E allow-when-locked=true { quit; }
    XF86AudioMute allow-when-locked=true { spawn "wpctl" "set-mute" "@DEFAULT_AUDIO_SINK@" "toggle"; }
}

window-rule {
    match app-id="firefox"
    open-maximized true
}
"""

FAKE_NIRI = """#!/bin/sh
if [ "$1" = "--version" ]; then echo "niri ${FAKE_NIRI_VERSION:-25.11} (abc123)"; exit 0; fi
if [ "$1" = "validate" ]; then
    # (a config, and what it includes, that says BAD doesn't parse)
    dir=$(dirname "$3")
    if cat "$3" "$dir"/.tabaf-check-*.kdl 2>/dev/null | grep -q BAD; then echo "error: unexpected BAD" >&2; exit 1; fi
    exit 0
fi
exit 0
"""


def check(cond, msg):
    if not cond:
        print("FAIL:", msg)
        sys.exit(1)
    print("ok:", msg)


def main():
    tmp = tempfile.mkdtemp(prefix="tabaf-niri-")
    conf_dir = os.path.join(tmp, "config", "niri")
    os.makedirs(conf_dir)
    conf = os.path.join(conf_dir, "config.kdl")
    open(conf, "w").write(CONFIG)
    bindir = os.path.join(tmp, "bin")
    os.makedirs(bindir)
    fake = os.path.join(bindir, "niri")
    open(fake, "w").write(FAKE_NIRI)
    os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
    os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "config")
    os.environ.pop("NIRI_CONFIG", None)
    os.environ["PATH"] = bindir + os.pathsep + os.environ["PATH"]
    cli = "/home/motor/.local/bin/tabaf"

    b = niri.bound_keys(CONFIG)
    check(set(b) == {"mod+t", "alt+mod+m", "mod+shift+e", "xf86audiomute"}, "reads the keys a config binds (not commented-out ones): %s" % sorted(b))

    st = niri.status()
    check(st["niri"] and st["version"] == "25.11" and st["includes"] and not st["setUp"], "status: niri 25.11, nothing set up yet")

    ok, msg = niri.add(dict(niri.DEFAULT_KEYS), cli)
    check(not ok and "Mod+Alt+M is already bound" in msg and open(conf).read() == CONFIG, "a key that's already bound is refused, nothing changed: " + msg)
    check(not os.path.exists(os.path.join(conf_dir, "tabaf.kdl")), "... and no tabaf.kdl")

    ok, msg = niri.add({"toggle": "Mod+Alt+W"}, cli)
    check(ok, "adds a free key: " + msg)
    text = open(conf).read()
    check(text.splitlines()[1] == 'include "tabaf.kdl"' and text.endswith(CONFIG), "config.kdl: one include line at the top, the rest as it was")
    backups = [f for f in os.listdir(conf_dir) if ".tabaf-backup-" in f]
    check(len(backups) == 1 and open(os.path.join(conf_dir, backups[0])).read() == CONFIG, "the old config is backed up")
    mine = open(os.path.join(conf_dir, "tabaf.kdl")).read()
    check('Mod+Alt+W hotkey-overlay-title="Show or hide the map" { spawn "%s" "toggle"; }' % cli in mine
          and '"overlay"' not in mine and 'match app-id="^tabaf$"' in mine, "tabaf.kdl: the key and the floating rule")
    st = niri.status()
    check(st["setUp"] and st["keys"] == {"toggle": "Mod+Alt+W"}, "status: set up, with that key")
    check(not os.listdir(conf_dir) or not any(f.startswith(".tabaf-check") for f in os.listdir(conf_dir)), "no scratch files left")

    ok, msg = niri.add({"toggle": "Mod+Alt+P"}, cli)
    text2 = open(conf).read()
    check(ok and text2 == text and text2.count('include "tabaf.kdl"') == 1, "changing the key: config.kdl untouched, still one include")
    check(len([f for f in os.listdir(conf_dir) if ".tabaf-backup-" in f]) == 1, "... and no second backup")
    check(niri.status()["keys"]["toggle"] == "Mod+Alt+P", "... the new key is in tabaf.kdl")

    # (1.8's tabaf.kdl had a second key, for the overlay: it still reads, and goes when the key's changed)
    open(os.path.join(conf_dir, "tabaf.kdl"), "w").write(niri.body({"toggle": "Mod+Alt+P"}, cli).replace(
        '"toggle"; }\n', '"toggle"; }\n    Mod+Alt+O hotkey-overlay-title="The map over the game" { spawn "%s" "overlay"; }\n' % cli))
    check(niri.status()["keys"] == {"toggle": "Mod+Alt+P"}, "1.8's tabaf.kdl, with its over-the-game key, still reads")
    ok, msg = niri.add({"toggle": "Mod+Alt+W"}, cli)
    check(ok and '"overlay"' not in open(os.path.join(conf_dir, "tabaf.kdl")).read(), "... and the old key goes when the key's changed")

    ok, msg = niri.add({"toggle": "Mod+Alt+BAD"}, cli)
    check(not ok and "didn't accept" in msg and niri.status()["keys"]["toggle"] == "Mod+Alt+W", "a config niri won't take changes nothing: " + msg)
    ok, msg = niri.add({"toggle": "Mod+Alt+"}, cli)
    check(not ok and "isn't a key" in msg, "a broken key name is refused")

    os.environ["FAKE_NIRI_VERSION"] = "25.08"
    check(not niri.status()["includes"], "niri 25.08: too old for includes")
    ok, msg = niri.add({"toggle": "Mod+Alt+W"}, cli)
    check(not ok and "25.11" in msg, "... and it says so")
    del os.environ["FAKE_NIRI_VERSION"]

    # the command the map runs
    app = os.path.join(os.path.dirname(HERE), "app")
    env = dict(os.environ, PYTHONPATH=app)
    out = subprocess.run([sys.executable, "-m", "tabaf", "keys"], env=env, capture_output=True, text=True).stdout
    check(json.loads(out)["setUp"], "tabaf keys: the status as JSON")
    r = subprocess.run([sys.executable, "-m", "tabaf", "keys", "--remove"], env=env, capture_output=True, text=True)
    check(r.returncode == 0 and 'include "tabaf.kdl"' not in open(conf).read() and open(conf).read() == CONFIG
          and not os.path.exists(os.path.join(conf_dir, "tabaf.kdl")), "tabaf keys --remove: back to the config as it was")
    r = subprocess.run([sys.executable, "-m", "tabaf", "keys", "--add", "--toggle", "Mod+Alt+W", "--cli", cli],
                       env=env, capture_output=True, text=True)
    check(r.returncode == 0 and "Mod+Alt+W shows or hides the map" in r.stdout, "tabaf keys --add: " + r.stdout.strip())
    # keys bound by hand (as the README used to say): the map sees them and leaves them be
    open(conf, "w").write(CONFIG.replace('Mod+Alt+M { spawn "mpv"; }', 'Mod+Alt+M { spawn "%s" "toggle"; }' % cli))
    st = niri.status()
    check(st["byHand"] == {"toggle": "Mod+Alt+M"}, "keys bound by hand are noticed")
    ok, msg = niri.add({"toggle": "Mod+Alt+Q"}, cli)
    check(not ok and "already has a key" in msg, "... and not doubled up: " + msg)
    print("NIRI OK")


if __name__ == "__main__":
    main()
