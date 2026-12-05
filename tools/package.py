"""Builds a release into dist/: the addon on its own (for CurseForge and manual installs), the desktop
map for Linux and for Windows, and their checksums.

    python3 tools/package.py            dist/ThereAndBackAgainForever-1.9.0.zip
                                        dist/tabaf-1.9.0-linux.tar.gz
                                        dist/tabaf-1.9.0-windows.zip
                                        dist/SHA256SUMS.txt

The version is the app's (app/tabaf/__init__.py), and has to match the addon's .toc."""

import hashlib
import io
import os
import re
import shutil
import sys
import tarfile
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = "ThereAndBackAgainForever"
ADDON_DIR = os.path.join(ROOT, "app", "addon", ADDON)
SKIP_DIRS = {"__pycache__"}
SKIP_FILES = (".pyc", ".tmp")
# (the addon's two generated files go out empty: the desktop map fills them in on your computer)
EMPTY = {
    "Targets.lua": "-- Places to explore. The desktop map writes this from your installed OpenMap's Explore.lua;\n"
                   "-- until then it's empty and the desktop map works out what's explored from the game's textures.\n\n"
                   "local _, ns = ...\nns.targets = {}\n",
    "Pins.lua": None,       # (the one in the repo is the empty one)
}


def version():
    v = re.search(r'__version__ = "([^"]+)"', open(os.path.join(ROOT, "app", "tabaf", "__init__.py")).read()).group(1)
    toc = open(os.path.join(ADDON_DIR, ADDON + ".toc"), encoding="utf-8").read()
    tv = re.search(r"^## Version:\s*(\S+)", toc, re.M).group(1)
    if tv != v:
        sys.exit("The app says %s and the addon's .toc says %s: make them the same." % (v, tv))
    return v


def files(base, rel):
    """(path on disk, path in the package) for everything under base/rel"""
    top = os.path.join(base, rel)
    if os.path.isfile(top):
        yield top, rel
        return
    for dp, dns, fns in os.walk(top):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS)
        for f in sorted(fns):
            if f.endswith(SKIP_FILES):
                continue
            full = os.path.join(dp, f)
            yield full, os.path.relpath(full, base).replace(os.sep, "/")


def content(full, name):
    """a file's bytes as it goes out (the addon's generated files empty; .cmd with Windows line ends)"""
    base = os.path.basename(name)
    if "/addon/" in "/" + name or name.startswith(ADDON + "/"):
        if base in EMPTY and EMPTY[base] is not None:
            return EMPTY[base].encode()
    data = open(full, "rb").read()
    if name.endswith(".cmd"):
        data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    return data


def zip_add(z, name, data, executable=False):
    info = zipfile.ZipInfo(name, date_time=time.localtime(SOURCE_TIME)[:6])
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = ((0o755 if executable else 0o644) | 0o100000) << 16
    z.writestr(info, data)


def tar_add(t, name, data, executable=False):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mtime = SOURCE_TIME
    info.mode = 0o755 if executable else 0o644
    t.addfile(info, io.BytesIO(data))


def desktop_parts(platform):
    parts = ["app", "README.md", "LICENSE", "THIRD-PARTY-NOTICES.md", "CHANGELOG.md"]
    if platform == "linux":
        parts += ["install.sh", "uninstall.sh"]
    else:
        parts += ["Install.cmd", "windows"]
    return parts


SOURCE_TIME = int(os.environ.get("SOURCE_DATE_EPOCH") or time.time())


def main():
    v = version()
    dist = os.path.join(ROOT, "dist")
    if os.path.isdir(dist):
        shutil.rmtree(dist)
    os.makedirs(dist)
    out = []

    # the addon on its own: ThereAndBackAgainForever/ at the top, as CurseForge and the AddOns folder want it
    p = os.path.join(dist, "%s-%s.zip" % (ADDON, v))
    with zipfile.ZipFile(p, "w") as z:
        for full, rel in files(os.path.join(ROOT, "app", "addon"), ADDON):
            zip_add(z, rel, content(full, rel))
        zip_add(z, ADDON + "/LICENSE.txt", open(os.path.join(ROOT, "LICENSE"), "rb").read())
    out.append(p)

    # the desktop map for Linux: tabaf/ with install.sh
    p = os.path.join(dist, "tabaf-%s-linux.tar.gz" % v)
    with tarfile.open(p, "w:gz") as t:
        for part in desktop_parts("linux"):
            for full, rel in files(ROOT, part):
                tar_add(t, "tabaf/" + rel, content(full, rel), executable=rel.endswith(".sh"))
    out.append(p)

    # ... and for Windows: tabaf\ with Install.cmd
    p = os.path.join(dist, "tabaf-%s-windows.zip" % v)
    with zipfile.ZipFile(p, "w") as z:
        for part in desktop_parts("windows"):
            for full, rel in files(ROOT, part):
                zip_add(z, "tabaf/" + rel, content(full, rel))
    out.append(p)

    with open(os.path.join(dist, "SHA256SUMS.txt"), "w") as f:
        for p in out:
            f.write("%s  %s\n" % (hashlib.sha256(open(p, "rb").read()).hexdigest(), os.path.basename(p)))
    for p in out:
        print("%-44s %7.0f KB" % (os.path.relpath(p, ROOT), os.path.getsize(p) / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
