"""Made-up ground under Elwynn Forest for previews (the preview state's geometry, see
make_preview_state.py): rolling hills, a ridge across the zone with one pass, a lake and a lava pit,
baked as `tabaf terrain` writes it (terrain.json, terrain/0.npz, terrain/0.png)."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "app"))
from tabaf import terrain  # noqa: E402
from tabaf.sync import Geometry  # noqa: E402

DATA = os.environ.get("TABAF_DATA", "/tmp/wf-data")


def to_yards(geo, cont, u, v):
    p0 = np.array(geo.from_yards(cont, 0, 0))
    px = np.array(geo.from_yards(cont, 1000, 0))
    py = np.array(geo.from_yards(cont, 0, 1000))
    M = np.column_stack([px - p0, py - p0]) / 1000.0
    return np.linalg.solve(M, np.array([u, v]) - p0)


def main():
    st = json.load(open(os.path.join(DATA, "state.json")))
    geo = Geometry.from_state(st)
    a = to_yards(geo, 0, 680, 385)      # north-west corner of the patch (world units)
    b = to_yards(geo, 0, 800, 470)      # south-east
    nw = [float(max(a[0], b[0])), float(max(a[1], b[1]))]
    rows = int(abs(a[0] - b[0]) / terrain.CELL)
    cols = int(abs(a[1] - b[1]) / terrain.CELL)
    rng = np.random.default_rng(7)
    from scipy.ndimage import gaussian_filter
    h = gaussian_filter(rng.normal(size=(rows, cols)), 25) * 900 + gaussian_filter(rng.normal(size=(rows, cols)), 4) * 25
    R, C = np.mgrid[0:rows, 0:cols]
    # a ridge across the middle (east-west) with a pass a third of the way along
    ridge = (np.abs(R - rows * 0.48) < 6) & ~((C > cols * 0.30) & (C < cols * 0.34))
    h[ridge] += 120
    # a lake in the west, a lava pit in the east
    lake = (R - rows * 0.68) ** 2 / 50 ** 2 + (C - cols * 0.25) ** 2 / 70 ** 2 < 1
    pit = (R - rows * 0.30) ** 2 + (C - cols * 0.72) ** 2 < 30 ** 2
    water = np.full(h.shape, np.nan, np.float32)
    liquid = np.zeros(h.shape, np.uint8)
    h[lake] -= 12
    water[lake] = float(np.nanmedian(h[lake])) + 8
    liquid[lake] = 1
    h[pit] -= 2
    water[pit] = h[pit].max() + 1
    liquid[pit] = 3
    h = h.astype(np.float32)
    g = {"height": h, "water": water, "liquid": liquid, "hole": np.zeros(h.shape, bool),
         "built": np.zeros(h.shape, bool), "lvl_cell": np.zeros(0, np.int64), "lvl_z": np.zeros(0, np.float32)}
    g["steep"] = terrain.steepness(h, np.stack([h, h, h, h]))
    out = os.path.join(DATA, "terrain")
    os.makedirs(out, exist_ok=True)
    np.savez_compressed(os.path.join(out, "0.npz"), **g)
    terrain.overlay(terrain.classify(g)).save(os.path.join(out, "0.png"))
    idx = {"format": terrain.FORMAT, "cell": terrain.CELL, "tile": terrain.TILE, "builtAt": 1764630000, "continents": {"0": {
        "map": 1415, "tx0": 0, "ty0": 0, "rows": rows, "cols": cols, "nw": nw,
        "se": [nw[0] - rows * terrain.CELL, nw[1] - cols * terrain.CELL], "overlay": "terrain/0.png",
        "cells": int(h.size), "failed": 0, "buildings": 0, "buildingsFailed": 0, "levels": 0}}}
    json.dump(idx, open(os.path.join(DATA, "terrain.json"), "w"))
    terrain.set_status(DATA, "done", "preview")
    print("preview ground: %d x %d cells under Elwynn" % (cols, rows))


if __name__ == "__main__":
    main()
