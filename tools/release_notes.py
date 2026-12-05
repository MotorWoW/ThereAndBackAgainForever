"""A version's notes from CHANGELOG.md, for the GitHub release and the CurseForge file.

    python3 tools/release_notes.py 1.9.0 [--format markdown|text]"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def notes(version):
    text = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    m = re.search(r"^## %s\b[^\n]*\n(.*?)(?=^## |\Z)" % re.escape(version), text, re.M | re.S)
    if not m:
        raise SystemExit("CHANGELOG.md has no section for %s" % version)
    return m.group(1).strip() + "\n"


if __name__ == "__main__":
    print(notes(sys.argv[1].lstrip("v")), end="")
