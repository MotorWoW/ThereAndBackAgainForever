"""Carrying a Wayfarer install across (upgrade.py, and `tabaf setup`'s use of it): a stand-in game
folder with the old addon and its saved data in two accounts, one of which already has the new
addon's file. Checks the old data is copied under the new name and still reads back, the newer
file is left alone, the old addon goes, and setup refuses while the game is running."""

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "app")
sys.path.insert(0, APP)

from tabaf import luadata, paths, upgrade   # noqa: E402

OLD_SV = """
WayfarerSyncDB = {
\t["version"] = 1,
\t["chars"] = {
\t\t["Motor-Forever"] = {
\t\t\t["level"] = 34,
\t\t\t["note"] = "WayfarerSyncDB = not a variable, just text",
\t\t\t["flights"] = { 2, 4, 12 },
\t\t},
\t},
}
"""


def check(cond, msg):
    if not cond:
        print("FAIL:", msg)
        sys.exit(1)
    print("ok:", msg)


def make_game(root):
    flavor = os.path.join(root, "World of Warcraft", "_forever_")
    old = os.path.join(flavor, "Interface", "AddOns", "WayfarerSync")
    os.makedirs(old)
    for name in ("WayfarerSync.toc", "WayfarerSync.lua", "Targets.lua"):
        open(os.path.join(old, name), "w").write("-- old\n")
    os.makedirs(os.path.join(flavor, "Interface", "AddOns", "OpenMap"))
    for acct in ("ONE", "TWO"):
        sv = os.path.join(flavor, "WTF", "Account", acct, "SavedVariables")
        os.makedirs(sv)
        open(os.path.join(sv, "WayfarerSync.lua"), "w").write(OLD_SV)
    # TWO has already logged in with the new addon: its newer file mustn't be overwritten
    open(os.path.join(flavor, "WTF", "Account", "TWO", "SavedVariables", paths.SV_NAME), "w").write(
        "TabafDB = {\n\t[\"version\"] = 1,\n\t[\"chars\"] = {},\n}\n")
    return flavor


def main():
    tmp = tempfile.mkdtemp(prefix="tabaf-up-")
    try:
        flavor = make_game(tmp)
        check(upgrade.pending(flavor), "an old install is noticed")
        check(len(upgrade.saved_to_copy(flavor)) == 1, "only the account without the new file is copied")

        # setup stops while the game runs (and touches nothing)
        env = dict(os.environ, PYTHONPATH=APP, TABAF_GAME_RUNNING="1",
                   TABAF_DATA=os.path.join(tmp, "data"), TABAF_CONFIG=os.path.join(tmp, "conf", "config.json"))
        r = subprocess.run([sys.executable, "-m", "tabaf", "setup", "--wow", os.path.dirname(flavor), "--flavor", "_forever_"],
                           env=env, capture_output=True, text=True)
        check(r.returncode == 4 and "Close the game" in r.stdout, "setup refuses while the game is running")
        check(os.path.isdir(os.path.join(flavor, "Interface", "AddOns", "WayfarerSync")), "... and leaves the old addon")
        check(not os.path.exists(os.path.join(flavor, "WTF", "Account", "ONE", "SavedVariables", paths.SV_NAME)),
              "... and copies nothing")

        copied, removed = upgrade.carry_over(flavor)
        check((copied, removed) == (1, True), "carry_over copies one account and removes the old addon")
        new = os.path.join(flavor, "WTF", "Account", "ONE", "SavedVariables", paths.SV_NAME)
        g, _ = luadata.parse_file(new)
        db = g.get(paths.SV_GLOBAL)
        check(isinstance(db, dict) and "WayfarerSyncDB" not in g, "the copy reads back under the new name")
        c = db["chars"]["Motor-Forever"]
        check(c["level"] == 34 and list(c["flights"]) == [2, 4, 12], "... with the character's data intact")
        check(c["note"].startswith("WayfarerSyncDB = "), "... and text that only looks like the name untouched")
        check(os.path.exists(os.path.join(flavor, "WTF", "Account", "ONE", "SavedVariables", "WayfarerSync.lua")),
              "the old file stays as a backup")
        two = open(os.path.join(flavor, "WTF", "Account", "TWO", "SavedVariables", paths.SV_NAME)).read()
        check('"chars"] = {},' in two, "an existing new file is left alone")
        check(not upgrade.pending(flavor), "nothing left to carry across")
        check(upgrade.carry_over(flavor) == (0, False), "running it again does nothing")

        check(upgrade.EXE.match("Wow.exe") and upgrade.EXE.match("WowClassic.exe")
              and not upgrade.EXE.match("Battle.net.exe") and not upgrade.EXE.match("Agent.exe"),
              "the game's executables are told from the launcher's")
    finally:
        shutil.rmtree(tmp)
    print("UPGRADE OK")


if __name__ == "__main__":
    main()
