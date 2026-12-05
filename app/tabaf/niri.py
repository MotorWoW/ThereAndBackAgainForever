"""The map's key in niri, set up from the map (its Setup tab) instead of by editing config.kdl.

Everything goes in a file of its own, ~/.config/niri/tabaf.kdl: the key that shows / hides the map,
and the window rule that makes the map float. config.kdl gets one line,
`include "tabaf.kdl"`, at the top, so anything of the user's own wins over it (niri's includes
are positional: what comes later overrides). A key that's already bound in the user's config is
refused rather than quietly taken. config.kdl is backed up first, the new config is checked with
`niri validate` before it replaces the old one, and niri reloads it by itself.

Includes need niri 25.11 or newer."""

import os
import re
import shutil
import subprocess
import time

FILE = "tabaf.kdl"
INCLUDE = 'include "%s"' % FILE
DEFAULT_KEYS = {"toggle": "Mod+Alt+M"}
KEY_RE = re.compile(r"^(?:(?:Mod|Super|Ctrl|Control|Alt|Shift|ISO_Level3_Shift|ISO_Level5_Shift|Win)\+)*[A-Za-z0-9_]+$")


def config_path():
    if os.environ.get("NIRI_CONFIG"):
        return os.environ["NIRI_CONFIG"]
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "niri", "config.kdl")


def niri_bin():
    return shutil.which("niri")


def version():
    """niri's version as (year, month), or None"""
    n = niri_bin()
    if not n:
        return None
    try:
        out = subprocess.run([n, "--version"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"(\d+)\.(\d+)", out)
    return (int(m.group(1)), int(m.group(2))) if m else None


def norm(key):
    """a key as niri compares them: modifiers in any order, any case"""
    parts = [p.strip().lower() for p in key.split("+") if p.strip()]
    alias = {"super": "mod", "win": "mod", "control": "ctrl"}
    mods = sorted(alias.get(p, p) for p in parts[:-1])
    return "+".join(mods + parts[-1:])


def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def _files(path, seen=None):
    """config.kdl and every file it includes (in order)"""
    seen = seen if seen is not None else []
    path = os.path.abspath(path)
    if path in seen or not os.path.isfile(path):
        return seen
    seen.append(path)
    try:
        text = _strip_comments(open(path, encoding="utf-8").read())
    except OSError:
        return seen
    for m in re.finditer(r'^\s*include(?:\s+optional=(?:true|false))?\s+"([^"]+)"', text, re.M):
        inc = os.path.expanduser(m.group(1))
        _files(inc if os.path.isabs(inc) else os.path.join(os.path.dirname(path), inc), seen)
    return seen


def bound_keys(text):
    """the keys bound in a config's binds { } sections: {normalised key: as written}"""
    text = _strip_comments(text)
    out = {}
    for m in re.finditer(r"(^|\n)\s*binds\s*\{", text):
        i, depth = m.end(), 1
        start = i
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        body = text[start:i - 1]
        # (a bind is a node at the block's top level: "Mod+T hotkey-overlay-title=... { spawn ...; }")
        d = 0
        line_start = True
        tok = ""
        for ch in body:
            if ch == "{":
                if d == 0 and tok.strip():
                    k = tok.strip().split()[0]
                    out[norm(k)] = k
                d += 1
                tok = ""
            elif ch == "}":
                d -= 1
                tok = ""
            elif ch in "\n;":
                if d == 0:
                    tok = ""
            elif d == 0:
                tok += ch
    return out


def body(keys, cli):
    q = cli.replace("\\", "\\\\").replace('"', '\\"')
    return ("// There and Back Again Forever's keys and window rule, written by its map (Setup tab).\n"
            "// Change the keys there, or here; delete the include line in config.kdl to drop them all.\n"
            "binds {\n"
            '    %s hotkey-overlay-title="Show or hide the map" { spawn "%s" "toggle"; }\n'
            "}\n"
            "window-rule {\n"
            '    match app-id="^tabaf$"\n'
            "    open-floating true\n"
            "}\n") % (keys["toggle"], q)


def read_ours(conf):
    """the key in our tabaf.kdl, if it's there: {"toggle": ...} (1.8 had an "overlay" one too)"""
    p = os.path.join(os.path.dirname(conf), FILE)
    try:
        text = open(p, encoding="utf-8").read()
    except OSError:
        return None
    out = {}
    for m in re.finditer(r'^\s*(\S+)[^{\n]*\{\s*spawn\s+"[^"]*"\s+"(toggle|overlay)"', text, re.M):
        out[m.group(2)] = m.group(1)
    return {"toggle": out.get("toggle") or out.get("overlay")} if out else None


def included(conf):
    try:
        text = _strip_comments(open(conf, encoding="utf-8").read())
    except OSError:
        return False
    return re.search(r'^\s*include(?:\s+optional=(?:true|false))?\s+"(?:\./)?%s"' % re.escape(FILE), text, re.M) is not None


def hand_keys(conf):
    """keys for the map the user bound by hand (the README used to say how): {"toggle": key, ...}"""
    out = {}
    mine = os.path.join(os.path.dirname(os.path.abspath(conf)), FILE)
    for f in _files(conf):
        if f == mine:
            continue
        try:
            text = _strip_comments(open(f, encoding="utf-8").read())
        except OSError:
            continue
        for m in re.finditer(r'^\s*(\S+)[^{\n]*\{\s*spawn\s+"[^"]*tabaf"\s+"(toggle|overlay)"', text, re.M):
            out.setdefault(m.group(2), m.group(1))
    return out


def status():
    """what's there now, for the map: niri at all, its version, our keys (if set up), and the keys in use"""
    conf = config_path()
    v = version()
    out = {"niri": bool(niri_bin()), "version": "%d.%02d" % v if v else None, "config": conf,
           "exists": os.path.isfile(conf), "includes": v is None or v >= (25, 11),
           "setUp": False, "keys": None, "byHand": None, "defaults": DEFAULT_KEYS}
    if out["exists"]:
        out["setUp"] = included(conf) and read_ours(conf) is not None
        out["keys"] = read_ours(conf) if out["setUp"] else None
        out["byHand"] = hand_keys(conf) or None
    return out


def taken(conf, keys):
    """which of these keys are already bound outside our own file: {name: (key, file)}"""
    out = {}
    mine = os.path.join(os.path.dirname(os.path.abspath(conf)), FILE)
    for f in _files(conf):
        if f == mine:
            continue
        try:
            b = bound_keys(open(f, encoding="utf-8").read())
        except OSError:
            continue
        for name, k in keys.items():
            if norm(k) in b and name not in out:
                out[name] = (b[norm(k)], f)
    return out


def validate(path):
    """niri's own check of a config file: (ok, message)"""
    n = niri_bin()
    if not n:
        return True, ""
    try:
        r = subprocess.run([n, "validate", "-c", path], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as e:
        return True, "couldn't run niri validate: %s" % e
    msg = (r.stderr or r.stdout).strip()
    return r.returncode == 0, msg


def add(keys, cli):
    """set the keys up: (ok, message). Writes tabaf.kdl, adds the include to config.kdl (once)."""
    for name in ("toggle",):
        k = (keys.get(name) or "").strip()
        if not KEY_RE.match(k):
            return False, "\"%s\" isn't a key niri understands (for example Mod+Alt+M)." % k
        keys[name] = k
    if not niri_bin() and not os.environ.get("TABAF_NIRI_ANYWAY"):
        return False, "niri isn't running here, so there's no niri config to add keys to."
    v = version()
    if v and v < (25, 11):
        return False, "This needs niri 25.11 or newer (you have %d.%02d): update niri, then try again." % v
    conf = config_path()
    if not os.path.isfile(conf):
        return False, "There's no niri config at %s." % conf
    hand = hand_keys(conf)
    if hand:
        return False, "Your niri config already has a key for the map (%s): nothing to add." % ", ".join(hand[k] for k in sorted(hand))
    clash = taken(conf, keys)
    if clash:
        name, (k, f) = next(iter(clash.items()))
        return False, "%s is already bound in %s: pick another key." % (k, os.path.basename(f))

    folder = os.path.dirname(conf)
    mine = os.path.join(folder, FILE)
    old_mine = open(mine, encoding="utf-8").read() if os.path.isfile(mine) else None
    text = open(conf, encoding="utf-8").read()
    new_text = text if included(conf) else (
        "// There and Back Again Forever's keys (its map's Setup tab wrote this line and %s)\n%s\n\n" % (FILE, INCLUDE) + text)

    # (check the whole thing with niri before anything changes: a scratch config beside the real one)
    scratch_mine = os.path.join(folder, ".tabaf-check-" + FILE)
    scratch = os.path.join(folder, ".tabaf-check-config.kdl")
    try:
        with open(scratch_mine, "w", encoding="utf-8") as f:
            f.write(body(keys, cli))
        with open(scratch, "w", encoding="utf-8") as f:
            f.write(new_text.replace(INCLUDE, 'include "%s"' % os.path.basename(scratch_mine), 1))
        ok, msg = validate(scratch)
    finally:
        for p in (scratch, scratch_mine):
            try:
                os.remove(p)
            except OSError:
                pass
    if not ok:
        return False, "niri didn't accept it, so nothing was changed: " + (msg.splitlines()[-1] if msg else "?")

    backup = None
    if new_text != text:
        backup = conf + ".tabaf-backup-" + time.strftime("%Y%m%d-%H%M%S")
        shutil.copy2(conf, backup)
    tmp = mine + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(body(keys, cli))
    os.replace(tmp, mine)
    if new_text != text:
        tmp = conf + ".tabaf-tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(new_text)
        shutil.copymode(conf, tmp)
        os.replace(tmp, conf)
    msg = "%s shows or hides the map." % keys["toggle"]
    if backup:
        msg += " Your old config is saved as %s." % os.path.basename(backup)
    elif old_mine is not None:
        msg += " (Keys changed.)"
    return True, msg


def remove():
    """take them out again: the include line and tabaf.kdl"""
    conf = config_path()
    if os.path.isfile(conf) and included(conf):
        text = open(conf, encoding="utf-8").read()
        lines = [l for l in text.splitlines(True)
                 if not re.match(r'^\s*include(?:\s+optional=(?:true|false))?\s+"(?:\./)?%s"' % re.escape(FILE), l)
                 and "There and Back Again Forever's keys (its map's Setup tab" not in l]
        shutil.copy2(conf, conf + ".tabaf-backup-" + time.strftime("%Y%m%d-%H%M%S"))
        with open(conf + ".tabaf-tmp", "w", encoding="utf-8") as f:
            f.write("".join(lines).lstrip("\n"))
        shutil.copymode(conf, conf + ".tabaf-tmp")
        os.replace(conf + ".tabaf-tmp", conf)
    mine = os.path.join(os.path.dirname(conf), FILE)
    if os.path.isfile(mine):
        os.remove(mine)
    return True, "The map's keys are gone from niri."
