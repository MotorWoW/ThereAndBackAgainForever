"""Uploads the addon's zip to its CurseForge project, with this version's notes from CHANGELOG.md.
GitHub's release workflow runs it; it works by hand just as well.

    CF_API_TOKEN=... CF_PROJECT_ID=123456 python3 tools/curseforge.py dist/ThereAndBackAgainForever-1.9.0.zip
        [--release-type release|beta|alpha] [--dry-run]

The game version it's tagged with is WoW Forever's, looked up from CurseForge (the version whose name
matches the .toc's Interface, 16001 -> 1.60.1, else the newest WoW Forever version). CF_GAME_VERSIONS
(ids, comma-separated) sets it instead. API tokens: https://legacy.curseforge.com/account/api-tokens
(CurseForge's upload API: https://support.curseforge.com/support/solutions/articles/9000197321)."""

import argparse
import json
import os
import re
import sys
import urllib.request
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://wow.curseforge.com/api"
sys.path.insert(0, os.path.join(ROOT, "tools"))
from release_notes import notes  # noqa: E402


def interface():
    toc = open(os.path.join(ROOT, "app", "addon", "ThereAndBackAgainForever", "ThereAndBackAgainForever.toc"), encoding="utf-8").read()
    return re.search(r"^## Interface:\s*(\d+)", toc, re.M).group(1)


def dotted(iface):
    """a .toc Interface number as the game version it stands for: 16001 -> 1.60.1, 110207 -> 11.2.7"""
    s = iface.rjust(5, "0")
    major, rest = s[:-4], s[-4:]
    return "%d.%d.%d" % (int(major), int(rest[:2]), int(rest[2:]))


def get(path, token):
    req = urllib.request.Request(API + path, headers={"X-Api-Token": token, "User-Agent": "tabaf-release"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def pick_versions(types, versions, iface):
    """WoW Forever's game version ids out of CurseForge's lists: the one named like the Interface, else the newest"""
    forever = [t["id"] for t in types if "forever" in (t.get("name", "") + " " + t.get("slug", "")).lower()]
    if not forever:
        raise SystemExit("CurseForge has no WoW Forever game version type: set CF_GAME_VERSIONS by hand.")
    mine = [v for v in versions if v.get("gameVersionTypeID") in forever]
    if not mine:
        raise SystemExit("CurseForge lists no WoW Forever versions: set CF_GAME_VERSIONS by hand.")
    named = [v for v in mine if v.get("name") == dotted(iface)]
    chosen = named or [max(mine, key=lambda v: v["id"])]
    return [v["id"] for v in chosen], [v.get("name") for v in chosen]


def multipart(fields, file_field, file_path):
    boundary = uuid.uuid4().hex
    out = []
    for k, v in fields.items():
        out.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (boundary, k, v)).encode())
    out.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"; filename=\"%s\"\r\nContent-Type: application/zip\r\n\r\n"
                % (boundary, file_field, os.path.basename(file_path))).encode())
    out.append(open(file_path, "rb").read())
    out.append(("\r\n--%s--\r\n" % boundary).encode())
    return b"".join(out), "multipart/form-data; boundary=" + boundary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zip")
    ap.add_argument("--release-type", default=None, help="release, beta or alpha (a -beta / -alpha version picks it)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    m = re.search(r"-(\d+\.\d+\.\d+(?:-[\w.]+)?)\.zip$", a.zip)
    if not m:
        raise SystemExit("The zip's name should end in -<version>.zip (tools/package.py makes it so).")
    version = m.group(1)
    kind = a.release_type or ("alpha" if "alpha" in version else "beta" if "beta" in version else "release")
    token = os.environ.get("CF_API_TOKEN", "")
    project = os.environ.get("CF_PROJECT_ID", "")
    if not (token and project) and not a.dry_run:
        raise SystemExit("Set CF_API_TOKEN and CF_PROJECT_ID (the id in the project's About box on CurseForge).")

    if os.environ.get("CF_GAME_VERSIONS"):
        ids, names = [int(x) for x in os.environ["CF_GAME_VERSIONS"].split(",") if x.strip()], ["(set by hand)"]
    elif token:
        ids, names = pick_versions(get("/game/version-types", token), get("/game/versions", token), interface())
    else:
        ids, names = [], ["(looked up when uploading)"]
    meta = {"changelog": notes(version.split("-")[0]),
            "changelogType": "markdown", "displayName": "There and Back Again Forever %s" % version,
            "gameVersions": ids, "releaseType": kind}
    print("CurseForge project %s: %s, %s, WoW Forever %s (%s)" % (project or "?", os.path.basename(a.zip), kind,
                                                                ", ".join(map(str, names)), ids))
    if a.dry_run:
        print(json.dumps(meta, indent=1)[:600])
        return 0
    body, ctype = multipart({"metadata": json.dumps(meta)}, "file", a.zip)
    req = urllib.request.Request("%s/projects/%s/upload-file" % (API, project), data=body, method="POST",
                                 headers={"X-Api-Token": token, "Content-Type": ctype, "User-Agent": "tabaf-release"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            print("Uploaded: file id %s" % json.load(r).get("id"))
    except urllib.error.HTTPError as e:
        raise SystemExit("CurseForge said %d: %s" % (e.code, e.read().decode(errors="replace")[:500]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
