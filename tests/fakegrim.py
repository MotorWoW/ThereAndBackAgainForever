#!/usr/bin/env python3
"""A stand-in for grim, for test_live.py: prints the picture in $FAKE_SCREEN (a .npy, H x W x 3) as a
PPM, all of it (-o NAME or nothing) or a part (-g "x,y wxh", at scale 1)."""
import os
import sys

import numpy as np

args = sys.argv[1:]
path = os.environ["FAKE_SCREEN"]
if not os.path.exists(path):
    sys.stderr.write("no screen\n")
    sys.exit(1)
img = np.load(path)
if "-g" in args:
    g = args[args.index("-g") + 1]
    xy, wh = g.split(" ")
    x, y = (int(v) for v in xy.split(","))
    w, h = (int(v) for v in wh.split("x"))
    img = img[max(0, y):y + h, max(0, x):x + w]
h, w = img.shape[:2]
sys.stdout.buffer.write(b"P6\n%d %d\n255\n" % (w, h) + np.ascontiguousarray(img, np.uint8).tobytes())
