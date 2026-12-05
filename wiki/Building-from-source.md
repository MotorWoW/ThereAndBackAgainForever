# Building from source

## The repository

| | |
|---|---|
| `app/addon/ThereAndBackAgainForever` | the addon (Lua) |
| `app/tabaf` | the `tabaf` helper (Python 3.10+): setup, build, sync, routes, live position, keys; `winapp.py` is the Windows map program |
| `app/shell` | the map (QML): `AtlasApp.qml` and the rest are shared; `shell.qml` is Quickshell's, `win.qml` Windows' |
| `install.sh`, `uninstall.sh` | Linux |
| `Install.cmd`, `windows/` | Windows |
| `tests/` | the tests (see `tests/README.md`) |
| `tools/` | packaging a release, its notes, the CurseForge upload |
| `wiki/` | this wiki's pages |

## Running from a checkout

```sh
pip install numpy scipy pillow            # (and PySide6 for the Windows program, lupa for the tests)
PYTHONPATH=app python3 -m tabaf setup     # finds the game and OpenMap, builds the map
PYTHONPATH=app python3 -m tabaf doctor
```

Linux: point Quickshell at the map with `qs -p app/shell/shell.qml`. Any OS:
`PYTHONPATH=app python3 -m tabaf.winapp` runs the Qt program (without the tray and key on Linux).

## Tests

They need a checkout of [OpenMap](https://github.com/openmap-world/openmap) and a map built from it;
`tests/README.md` has every command. GitHub runs them all on every push (`.github/workflows/tests.yml`),
including the Windows parts, emulated on Linux, and the installers.

## Making a release

See `RELEASING.md` in the repository: bump the version in `app/tabaf/__init__.py` and the addon's
`.toc`, add the version to `CHANGELOG.md`, and push a tag `v<version>`. GitHub then runs the tests,
builds the addon's zip and the Linux and Windows packages (`tools/package.py`), makes the release with
the changelog's notes, and uploads the addon to CurseForge.
