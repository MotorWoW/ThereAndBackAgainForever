"""There and Back Again Forever's map on Windows: what the Start menu shortcuts run (pythonw, so no
console window). Anything that goes wrong is written to %LOCALAPPDATA%\\tabaf\\map.log."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["PYTHONPATH"] = HERE + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")

from tabaf import paths  # noqa: E402

try:
    os.makedirs(paths.DATA_DIR, exist_ok=True)
    lp = os.path.join(paths.DATA_DIR, "map.log")
    big = os.path.exists(lp) and os.path.getsize(lp) > 1 << 20
    log = open(lp, "w" if big else "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = log
except OSError:
    pass

from tabaf import winapp  # noqa: E402

sys.exit(winapp.main())
