"""Route planning over the real ground (terrain.py's grids): riding where the ground isn't too steep to
climb, over bridges and through tunnels, swimming where it's under water, never through lava or slime,
and (as options) jumping down drops short enough to be safe, taking flight paths and boats. It orders
the stops by real travel time, traces each leg's path, adds turn points so TomTom's arrow leads round
what's in the way, and times every leg.

    tabaf route <request.json>    prints the plan as JSON (progress on stderr)

A request: {"id", "start": {u, v, cont} | null, "stops": [{u, v, cont, ...}],
            "options": {"speed", "flights": "off"|"known"|"all", "known": [node IDs], "boats", "drops",
                        "faction": "Alliance"|"Horde", "class": "DRUID"...}}
(u, v: world units on the stitched map; cont: the continent map, 1415 or 1414)
"""

import itertools
import json
import math
import os
import sys
import time

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra

from . import terrain
from .openmap import OpenMap
from .sync import Geometry
from .terrain import CELL, HAZARD_LIQUIDS, SWIM_DEPTH, WALK_TAN, cluster, pairs

RUN = 7.0                       # yards a second, on foot
SWIM = 4.72                     # ... swimming (mounts don't swim)
FLY = RUN * 4.34                # flight paths: 434% of running speed
FLIGHT_OVERHEAD = 20.0          # seconds a flight: the flight master, taking off, landing
BOAT_WAIT = 120.0               # seconds: the average wait for a boat or zeppelin
BOAT_RIDE = 150.0               # ... and the crossing (between continents)
BOAT_RIDE_NEAR = 75.0           # ... (a short one, on the same continent)
SAFE_DROP = 15.0                # yards you can drop without much harm
SAFE_DROP_WATER = 40.0          # ... into deep water
DROP_STEPS = 4                  # the longest drop, in cells
MAX_CELLS = 1_800_000           # a planning window bigger than this is planned on 16 2/3-yard cells
PAD = 120                       # cells round the stops a window takes in, to go round things
NEAR_TRANSIT = 1500.0           # yards outside the stops a flight master or dock still counts
KNN = 8                         # stops each stop is measured against on the ground
BIG = 1e7                       # (seconds: a penalty that keeps the dock for the next continent last)
HEARTH_CAST = 10.0              # seconds: casting the hearthstone
HEARTH_LOAD = 6.0               # ... and arriving, on the same continent
HEARTH_LOAD_FAR = 20.0          # ... on the other one (a loading screen)
HEARTH_SAVE = 60.0              # seconds it has to save over the way without it
AVOID = 4.0                     # keeping away from danger: a step into it counts this many times over
TOWN_RADIUS = 150.0             # yards round an enemy flight master: its town and guards
RED = 5                         # levels: a zone whose easiest monsters are this far above you is red to you
CAPITALS = {"Alliance": (1453, 1455, 1457), "Horde": (1454, 1456, 1458)}
CONT_OF_MAP = {1415: 0, 1414: 1}
MAP_OF_CONT = {0: 1415, 1: 1414}
FACTION = {"Alliance": 1, "Horde": 2}
# boats that land in the other faction's towns (zeppelins are the Horde's)
ALLIANCE_SHIPS = {"Menethil Ships", "Rut'theran - Auberdine", "Feathermoon - Feralas",
                  "Menethil - Southshore - Auberdine", "Stormwind - Auberdine"}
DIRS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def note(msg):
    print(msg, file=sys.stderr, flush=True)


# ---------------------------------------------------------------------------------------------- the ground
def coarsen(h, wl, lt, step):
    H, W = h.shape
    H2, W2 = H // step, W // step

    def blocks(a):
        return a[:H2 * step, :W2 * step].reshape(H2, step, W2, step)
    hb = blocks(h)
    with np.errstate(invalid="ignore"):
        have = np.isfinite(hb).sum(axis=(1, 3))
        hm = np.where(have > 0, np.nansum(hb, axis=(1, 3)) / np.maximum(have, 1), np.nan).astype(np.float32)
        wb = np.where(np.isfinite(blocks(wl)), blocks(wl), -np.inf).max(axis=(1, 3))
    wm = np.where(np.isfinite(wb), wb, np.nan).astype(np.float32)
    # (half a coarse cell or more missing: not ground)
    hm[have < (step * step + 1) // 2] = np.nan
    return hm, wm, blocks(lt).max(axis=(1, 3))


def shifted(a, dr, dc):
    """a[r + dr, c + dc] at (r, c) (False off the edge)"""
    out = np.zeros_like(a)
    x, y = pairs(a.shape, dr, dc)
    out[x] = a[y]
    return out


class Window:
    """part of a continent (at `step` cells a cell) as a graph of travel times: one node per cell of
    ground, and one per extra floor (bridges, caves, upper storeys)"""

    def __init__(self, g, entry, r0, r1, c0, c1, step, speed, drops):
        self.step, self.r0, self.c0 = step, r0, c0
        self.nw = entry["nw"]
        self.cell = CELL * step
        Wf = g["height"].shape[1]
        h = g["height"][r0:r1, c0:c1].copy()
        h[g["hole"][r0:r1, c0:c1]] = np.nan
        wl = g["water"][r0:r1, c0:c1]
        lt = g["liquid"][r0:r1, c0:c1]
        if step > 1:
            h, wl, lt = coarsen(h, wl, lt, step)
        self.shape = H, W = h.shape
        N0 = H * W
        with np.errstate(invalid="ignore"):
            depth = wl - h
            self.swim = np.isfinite(depth) & (depth > SWIM_DEPTH)
            hazard = np.isin(lt, list(HAZARD_LIQUIDS)) & np.isfinite(wl) & (wl > h)
        self.ok = np.isfinite(h) & ~hazard
        z = np.where(self.swim, wl, h)
        self.z = z
        # the extra floors in the window
        lc = g["lvl_cell"]
        lr, lcc = lc // Wf, lc % Wf
        sel = (lr >= r0) & (lr < r0 + H * step) & (lcc >= c0) & (lcc < c0 + W * step)
        er, ec = (lr[sel] - r0) // step, (lcc[sel] - c0) // step
        self.ecell, self.ez = cluster(er * W + ec, g["lvl_z"][sel])
        E = len(self.ecell)
        idx = np.arange(N0, dtype=np.int32).reshape(H, W)
        # where each step can be walked: not too steep between the cells' middles, nor (at full detail) at
        # the game's own 4-yard spacing (the ground's, not under water); diagonals not cutting a corner
        fine = {}
        if step == 1:
            st = g["steep"][r0:r1, c0:c1]
            for bit, (dr, dc) in zip(terrain.STEEP_BITS, terrain.STEEP_DIRS):
                f = (st & bit) != 0
                rev = np.zeros_like(f)
                a, b = pairs(self.shape, dr, dc)
                rev[b] = f[a]
                fine[(dr, dc)], fine[(-dr, -dc)] = f, rev
        can = {}
        for dr, dc in DIRS:
            d = self.cell * (math.sqrt(2) if dr and dc else 1)
            a, b = pairs(self.shape, dr, dc)
            w = np.zeros(self.shape, bool)
            with np.errstate(invalid="ignore"):
                w[a] = self.ok[a] & self.ok[b] & (np.abs((z[b] - z[a]) / d) <= WALK_TAN)
            if fine:
                w[a] &= ~fine[(dr, dc)][a] | self.swim[a] | self.swim[b]
            can[(dr, dc)] = w
        for dr, dc in DIRS:
            if dr and dc:
                can[(dr, dc)] &= (can[(dr, 0)] & shifted(can[(0, dc)], dr, 0)) | (can[(0, dc)] & shifted(can[(dr, 0)], 0, dc))
        src, dst, cost = [], [], []
        for dr, dc in DIRS:
            d = self.cell * (math.sqrt(2) if dr and dc else 1)
            a, b = pairs(self.shape, dr, dc)
            walk = can[(dr, dc)][a]
            wet = self.swim[a] | self.swim[b]
            t = np.where(wet, d / SWIM, d / speed).astype(np.float32)
            src.append(idx[a][walk])
            dst.append(idx[b][walk])
            cost.append(t[walk])
            if drops:
                self._drops(idx, dr, dc, d, speed, src, dst, cost, fine.get((dr, dc)))
            if E:
                self._floors(N0, dr, dc, d, speed, src, dst, cost)
        self.can = can          # (kept for smoothing paths: which steps can be walked)
        self.speed = speed
        del fine
        src = np.concatenate(src).astype(np.int32)
        dst = np.concatenate(dst).astype(np.int32)
        cost = np.concatenate(cost).astype(np.float64)
        self.N = N0 + E
        self.edges = len(src)
        self.graph = csr_matrix((cost, (src, dst)), shape=(self.N, self.N))
        del src, dst, cost
        self.graph.sum_duplicates()
        self.rgraph = None
        self.mult = None        # (keeping away from danger: how many times over a step into each node counts)
        self.danger = None      # (... and which cells are danger)
        self.wet = np.concatenate([self.swim.reshape(-1), np.zeros(E, bool)])
        n_comp, self.label = connected_components(self.graph, directed=True, connection="weak")
        self.size = np.bincount(self.label)
        self._ex = None

    def _drops(self, idx, dr, dc, d, speed, src, dst, cost, fine=None):
        """drops of up to DROP_STEPS cells: every step steeper down than you can walk, the whole drop no
        more than SAFE_DROP (SAFE_DROP_WATER into deep water), landing where the next step isn't another drop"""
        H, W = self.shape
        ok, z = self.ok, self.z

        def at(arr, k, fill):
            out = np.full(arr.shape, fill, dtype=arr.dtype)
            a, b = pairs(arr.shape, k * dr, k * dc)
            out[a] = arr[b]
            return out

        with np.errstate(invalid="ignore"):
            fall = at(z, 1, np.nan) - z
            steep = fall / d < -WALK_TAN
            if fine is not None:
                steep |= fine & (fall < -1.0)
            down = ok & at(ok, 1, False) & steep
        chain = np.ones((H, W), bool)
        for m in range(1, DROP_STEPS + 1):
            chain &= at(down, m - 1, False)
            if not chain.any():
                break
            land = at(ok, m, False) & ~at(down, m, False)
            with np.errstate(invalid="ignore"):
                drop = z - at(z, m, np.nan)
                safe = np.where(at(self.swim, m, False), drop <= SAFE_DROP_WATER, drop <= SAFE_DROP)
            take = chain & land & safe
            if not take.any():
                continue
            a, b = pairs((H, W), m * dr, m * dc)
            sel = take[a]
            src.append(idx[a][sel])
            dst.append(idx[b][sel])
            cost.append(np.full(int(sel.sum()), m * d / speed + 1.0, np.float32))

    def _floors(self, N0, dr, dc, d, speed, src, dst, cost):
        """edges from each extra floor to the ground and the floors of the cell (dr, dc) away (and from
        that ground back), where the step between them is walkable"""
        H, W = self.shape
        ecell, ez = self.ecell, self.ez
        r, c = ecell // W + dr, ecell % W + dc
        inside = (r >= 0) & (r < H) & (c >= 0) & (c < W)
        me = np.nonzero(inside)[0]
        nk = (r * W + c)[inside]
        zf = ez[inside]
        okn = self.ok.reshape(-1)[nk]
        with np.errstate(invalid="ignore"):
            step_ok = okn & (np.abs(self.z.reshape(-1)[nk] - zf) / d <= WALK_TAN)
        t = np.full(int(step_ok.sum()), d / speed, np.float32)
        src += [N0 + me[step_ok], nk[step_ok]]
        dst += [nk[step_ok], N0 + me[step_ok]]
        cost += [t, t]
        lo = np.searchsorted(ecell, nk, "left")
        hi = np.searchsorted(ecell, nk, "right")
        for k in range(int((hi - lo).max()) if len(lo) else 0):
            j = lo + k
            has = j < hi
            jj = np.where(has, j, 0)
            with np.errstate(invalid="ignore"):
                good = has & (np.abs(ez[jj] - zf) / d <= WALK_TAN)
            src.append(N0 + me[good])
            dst.append(N0 + jj[good])
            cost.append(np.full(int(good.sum()), d / speed, np.float32))

    # cells <-> yards
    def rc_of(self, wx, wy):
        r = (int(math.floor((self.nw[0] - wx) / CELL)) - self.r0) // self.step
        c = (int(math.floor((self.nw[1] - wy) / CELL)) - self.c0) // self.step
        return r, c

    def extras_at(self, cell):
        if self._ex is None:
            self._ex = {}
            for k, ce in enumerate(self.ecell.tolist()):
                self._ex.setdefault(ce, []).append(k)
        return self._ex.get(cell, [])

    def node_of(self, wx, wy, big=2000):
        """the graph node for a point: something you can stand on nearby, in the big connected part of the
        map if there's one close (not a roof or a rock you can't climb), nearest first"""
        r, c = self.rc_of(wx, wy)
        H, W = self.shape
        N0 = H * W
        best_any = None
        for rad in (1, 3, 6, 10):
            cands = []
            for rr in range(max(0, r - rad), min(H, r + rad + 1)):
                for cc in range(max(0, c - rad), min(W, c + rad + 1)):
                    dd = (rr - r) ** 2 + (cc - c) ** 2
                    if self.ok[rr, cc]:
                        cands.append((dd, rr * W + cc))
                    for k in self.extras_at(rr * W + cc):
                        cands.append((dd, N0 + k))
            if not cands:
                continue
            cands.sort()
            if best_any is None:
                best_any = cands[0][1]
            for dd, n in cands:
                if self.size[self.label[n]] >= big:
                    return n
        if best_any is not None:
            # (no big part near: the biggest part near, nearest first)
            return best_any
        return None

    def yards_of(self, node):
        H, W = self.shape
        node = int(node)
        cell = node if node < H * W else int(self.ecell[node - H * W])
        r, c = divmod(cell, W)
        return (self.nw[0] - (r * self.step + self.r0 + self.step / 2) * CELL,
                self.nw[1] - (c * self.step + self.c0 + self.step / 2) * CELL)

    def is_swim(self, node):
        H, W = self.shape
        node = int(node)
        if node >= H * W:
            return False
        r, c = divmod(node, W)
        return bool(self.swim[r, c])

    def clear(self, a, b):
        """a straight line from cell a to cell b (both ground cells) can be walked: every step along it is
        one the graph allows, and it's all land or all water"""
        H, W = self.shape
        r0, c0 = divmod(int(a), W)
        r1, c1 = divmod(int(b), W)
        n = int(max(abs(r1 - r0), abs(c1 - c0)) * 2) + 1
        t = np.linspace(0, 1, n + 1)
        rr = np.rint(r0 + t * (r1 - r0)).astype(int)
        cc = np.rint(c0 + t * (c1 - c0)).astype(int)
        keep = np.r_[True, (rr[1:] != rr[:-1]) | (cc[1:] != cc[:-1])]
        rr, cc = rr[keep], cc[keep]
        if not (self.swim[rr, cc] == self.swim[r0, c0]).all():
            return False
        if self.danger is not None and not (self.danger[r0, c0] or self.danger[r1, c1]) and self.danger[rr, cc].any():
            return False        # (a way round danger stays round it)
        for (ra, ca), (rb, cb) in zip(zip(rr[:-1], cc[:-1]), zip(rr[1:], cc[1:])):
            if not self.can[(int(rb - ra), int(cb - ca))][ra, ca]:
                return False
        return True

    def smooth(self, cells, dist):
        """a path of cells pulled straight where nothing's in the way: (yards points, seconds on land,
        seconds swimming); the grid's 8 directions otherwise make it zig-zag and run long"""
        N0 = self.shape[0] * self.shape[1]
        keep = [0]
        i = 0
        n = len(cells)
        while i < n - 1:
            if cells[i] >= N0:
                i += 1
                keep.append(i)
                continue
            # (as far along as a straight line still clears: doubling, then halving back)
            best = i + 1
            step = 2
            while i + step < n and cells[i + step] < N0 and self.clear(cells[i], cells[i + step]):
                best = i + step
                step *= 2
            lo, hi = best, min(n - 1, i + step)
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if cells[mid] < N0 and all(c < N0 for c in cells[lo:mid + 1]) and self.clear(cells[i], cells[mid]):
                    lo = mid
                else:
                    hi = mid
            i = lo
            keep.append(i)
        pts = [self.yards_of(cells[k]) for k in keep]
        land = wet = 0.0
        for k, (a, b) in enumerate(zip(keep, keep[1:])):
            if b == a + 1:
                t = float(dist[cells[b]] - dist[cells[a]])
                if self.mult is not None:
                    t /= float(self.mult[cells[b]])     # (the real time: danger only steers the way)
            else:
                t = math.dist(pts[k], pts[k + 1]) / (SWIM if self.wet[cells[a]] else self.speed)
            if self.wet[cells[a]] or self.wet[cells[b]]:
                wet += t
            else:
                land += t
        return pts, land, wet

    def reverse(self):
        if self.rgraph is None:
            self.rgraph = self.graph.T.tocsr()
        return self.rgraph


# ---------------------------------------------------------------------------------------------- ordering
def tour(T, start_fixed, end=None, budget=3.0):
    """an order through every node of T (n x n seconds) that's quick as we can make it: node 0 first when
    start_fixed, node `end` last if given. Exact for small ones, else nearest neighbour then 2-opt and
    or-opt (on the times both ways, averaged)"""
    n = len(T)
    if n <= 1:
        return list(range(n))
    S = (np.asarray(T, float) + np.asarray(T, float).T) / 2
    S = np.where(np.isfinite(S), S, BIG)
    if end is not None:
        S[end, :] += BIG
        S[:, end] += BIG
        S[end, end] = 0
    off = 0
    if not start_fixed:
        S = np.pad(S, ((1, 0), (1, 0)))     # (a free start: a node 0 no distance from anything)
        off = 1
    N = len(S)
    D = S.tolist()
    if N - 1 <= 8:
        best, order = None, None
        for perm in itertools.permutations(range(1, N)):
            t, prev = 0.0, 0
            for x in perm:
                t += D[prev][x]
                prev = x
            if best is None or t < best:
                best, order = t, [0] + list(perm)
        return [o - off for o in order[off:]]
    order = [0]
    left = set(range(1, N))
    while left:
        last = order[-1]
        nxt = min(left, key=lambda j: D[last][j])
        order.append(nxt)
        left.remove(nxt)
    t0 = time.time()
    improved = True
    while improved and time.time() - t0 < budget:
        improved = False
        for a in range(1, N - 1):
            p = order[a - 1]
            Dp = D[p]
            for b in range(a + 1, N):
                q, r = order[a], order[b]
                nx = order[b + 1] if b + 1 < N else -1
                delta = Dp[r] - Dp[q]
                if nx >= 0:
                    delta += D[q][nx] - D[r][nx]
                if delta < -1e-6:
                    order[a:b + 1] = order[a:b + 1][::-1]
                    improved = True
            if time.time() - t0 > budget:
                break
        for i0 in range(1, N):
            before, first = order[i0 - 1], order[i0]
            after = order[i0 + 1] if i0 + 1 < N else -1
            gain = D[before][first] + (D[first][after] - D[before][after] if after >= 0 else 0)
            best, at = 1e-6, None
            for j0 in range(N):
                if j0 in (i0 - 1, i0):
                    continue
                u = order[j0]
                v = order[j0 + 1] if j0 + 1 < N else -1
                add = D[u][first] + (D[first][v] - D[u][v] if v >= 0 else 0)
                if gain - add > best:
                    best, at = gain - add, j0
            if at is not None:
                node = order.pop(i0)
                order.insert(at + 1 if at < i0 else at, node)
                improved = True
    return [o - off for o in order[off:]]


def floyd(M):
    """all-pairs quickest times over a small graph (M: seconds, inf where no edge) and next-hop table"""
    D = np.array(M, float)
    N = len(D)
    nxt = np.tile(np.arange(N), (N, 1))
    for k in range(N):
        alt = D[:, k:k + 1] + D[k:k + 1, :]
        better = alt < D - 1e-9
        if better.any():
            D = np.where(better, alt, D)
            nxt = np.where(better, nxt[:, k:k + 1], nxt)
    return D, nxt


def expand(nxt, i, j):
    out = [i]
    while i != j and len(out) <= len(nxt):
        i = int(nxt[i, j])
        out.append(i)
    return out


def rdp(pts, tol):
    """Douglas-Peucker: the points that keep the line within `tol` (same units as the points)"""
    if len(pts) < 3:
        return list(pts)
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        (x1, y1), (x2, y2) = pts[i], pts[j]
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy) or 1e-9
        best, bi = -1.0, None
        for k in range(i + 1, j):
            x, y = pts[k]
            d = abs(dy * (x - x1) - dx * (y - y1)) / L
            if d > best:
                best, bi = d, k
        if bi is not None and best > tol:
            keep[bi] = True
            stack += [(i, bi), (bi, j)]
    return [p for p, k in zip(pts, keep) if k]


# ---------------------------------------------------------------------------------------------- the planner
class Planner:
    def __init__(self, data_dir, openmap_root, state, world):
        self.data_dir = data_dir
        self.geo = Geometry.from_state(state)
        self.state = state
        self.world = world or {}
        flights = {}
        if openmap_root:
            try:
                flights = OpenMap(openmap_root).flights() or {}
            except (OSError, FileNotFoundError):
                flights = {}
        self.fnodes = {}
        for nid, n in (flights.get("nodes") or {}).items():
            n = n if isinstance(n, list) else [n.get(i) for i in range(1, 7)]
            if len(n) >= 5 and n[1] in (0, 1):
                self.fnodes[int(nid)] = {"name": n[0], "cont": n[1], "wx": n[2], "wy": n[3],
                                         "faction": n[4], "class": n[5] if len(n) > 5 else None}
        self.fpaths = []
        for p in flights.get("paths") or []:
            p = p if isinstance(p, list) else [p.get(i) for i in range(1, 6)]
            if len(p) >= 3 and p[0] in self.fnodes and p[1] in self.fnodes:
                self.fpaths.append((p[0], p[1], float(p[2]), p[4] if len(p) > 4 and isinstance(p[4], list) else []))
        self._inv = {}

    # world units <-> yards (from_yards is affine on a continent: invert it)
    def to_yards(self, cont, u, v):
        if cont not in self._inv:
            p0 = self.geo.from_yards(cont, 0, 0)
            px = self.geo.from_yards(cont, 1000, 0)
            py = self.geo.from_yards(cont, 0, 1000)
            if not (p0 and px and py):
                self._inv[cont] = None
            else:
                M = np.array([[px[0] - p0[0], py[0] - p0[0]], [px[1] - p0[1], py[1] - p0[1]]]) / 1000.0
                self._inv[cont] = (np.linalg.inv(M), np.array(p0))
        inv = self._inv[cont]
        if inv is None:
            return None
        w = inv[0] @ (np.array([u, v], float) - inv[1])
        return float(w[0]), float(w[1])

    def world_of(self, cont, wx, wy):
        p = self.geo.from_yards(cont, wx, wy)
        return [round(p[0], 3), round(p[1], 3)] if p else None

    def where(self, cont, wx, wy):
        """a point for the game: {map, x, y (0..1 on the zone), u, v}"""
        w = self.world_of(cont, wx, wy)
        if not w:
            return None
        from .minimap import zone_at
        z = zone_at(self.geo, w[0], w[1])
        if z is None:
            return {"map": None, "u": w[0], "v": w[1]}
        r = self.geo.maps[z]["rect"]
        W, H = self.geo.w, self.geo.h
        return {"map": z, "x": round((w[0] - r[0] * W) / ((r[1] - r[0]) * W), 4),
                "y": round((w[1] - r[2] * H) / ((r[3] - r[2]) * H), 4), "u": w[0], "v": w[1]}

    def straight_yards(self, cont, a, b):
        ya, yb = self.to_yards(cont, a["u"], a["v"]) if cont is not None else None, None
        if ya is not None:
            yb = self.to_yards(cont, b["u"], b["v"])
        if ya and yb:
            return math.dist(ya, yb)
        k = (self.state.get("yardsPerUnit") or {}).get(str(MAP_OF_CONT.get(cont))) or [40, 40]
        return math.hypot((a["u"] - b["u"]) * k[0], (a["v"] - b["v"]) * k[1])

    # ------------------------------------------------------------------ flights and boats
    def usable_flights(self, cont, opts):
        mode = opts.get("flights", "off")
        if mode not in ("known", "all"):
            return {}
        fac = FACTION.get(opts.get("faction"))
        known = set(int(k) for k in (opts.get("known") or []))
        out = {}
        for nid, n in self.fnodes.items():
            if n["cont"] != cont:
                continue
            if fac and n["faction"] not in (fac, 3, 0):
                continue
            if n["class"] and n["class"] != opts.get("class"):
                continue
            if mode == "known" and nid not in known:
                continue
            out[nid] = n
        return out

    def boat_ok(self, t, opts):
        fac = opts.get("faction")
        if t.get("faction") and FACTION.get(fac) and t["faction"] != FACTION.get(fac):
            return False
        if fac == "Alliance" and t.get("kind") == "zeppelin":
            return False
        if fac == "Horde" and t.get("route") in ALLIANCE_SHIPS:
            return False
        return t.get("cont") in (0, 1) and t.get("toCont") in (0, 1)

    def sail_path(self, route, a_cont, a, b_cont, b):
        """the way a boat sails between two docks (yards on their continents), in world units"""
        line = []
        for s in self.world.get("sailings") or []:
            if s.get("route") != route:
                continue
            for cont, pts in s.get("pieces") or []:
                for i in range(0, len(pts) - 1, 2):
                    w = self.world_of(cont, pts[i], pts[i + 1])
                    if w:
                        line.append(w)
            break
        wa, wb = self.world_of(a_cont, *a), self.world_of(b_cont, *b)
        if not (wa and wb):
            return []
        if len(line) < 2:
            return [wa, wb]
        ia = min(range(len(line)), key=lambda i: math.dist(line[i], wa))
        ib = min(range(len(line)), key=lambda i: math.dist(line[i], wb))
        part = line[ia:ib + 1] if ia <= ib else line[ib:ia + 1][::-1]
        return [wa] + part + [wb]

    def crossing(self, from_cont, to_cont, before, after, opts):
        """the boat or zeppelin between two continents: the one with the least walking to its dock from
        `before` (points on from_cont) and from its far dock to `after` (points on to_cont)"""
        best = None
        for t in self.world.get("transports") or []:
            if t.get("cont") != from_cont or t.get("toCont") != to_cont or not self.boat_ok(t, opts):
                continue
            a = (t["wx"], t["wy"])
            b = (t["toX"], t["toY"])
            ya = [self.to_yards(from_cont, p["u"], p["v"]) for p in before]
            yb = [self.to_yards(to_cont, p["u"], p["v"]) for p in after]
            da = min((math.dist(a, y) for y in ya if y), default=0)
            db = min((math.dist(b, y) for y in yb if y), default=0)
            if best is None or da + db < best[0]:
                best = (da + db, t, a, b)
        return best[1:] if best else None

    # ------------------------------------------------------------------ the plan
    def plan(self, req):
        t0 = time.time()
        opts = dict(req.get("options") or {})
        speed = float(opts.get("speed") or 14.0)
        stops = req.get("stops") or []
        start = req.get("start")
        warnings = []
        groups = {}
        for i, s in enumerate(stops):
            groups.setdefault(CONT_OF_MAP.get(s.get("cont")), []).append(i)
        start_cont = CONT_OF_MAP.get(start.get("cont")) if start else None
        conts = sorted(groups, key=lambda c: (c != start_cont, -len(groups[c]), str(c)))
        if start and start_cont not in groups and start_cont is not None:
            conts = [start_cont] + conts
            groups[start_cont] = []
        hs = self.hearth_of(opts)
        legs, order = [], []
        here = start
        clock = 0.0             # (seconds into the route: when the hearthstone is ready again)
        for gi, cont in enumerate(conts):
            idxs = groups[cont]
            nxt = conts[gi + 1] if gi + 1 < len(conts) else None
            cross = None
            if nxt is not None and cont is not None and opts.get("boats", True):
                cross = self.crossing(cont, nxt, [stops[i] for i in idxs] or ([here] if here else []),
                                      [stops[i] for i in groups[nxt]], opts)
            end = None
            if cross:
                w = self.world_of(cont, *cross[1])
                end = {"u": w[0], "v": w[1], "cont": MAP_OF_CONT[cont]} if w else None
            have = cont is not None and os.path.exists(os.path.join(self.data_dir, "terrain", "%d.npz" % cont))
            if have:
                o, lg = self.ground(cont, here, [stops[i] for i in idxs], end, opts, speed, warnings, hs, clock)
            else:
                if idxs:
                    warnings.append("No ground data for some stops (run `tabaf terrain`): those legs are straight lines.")
                o, lg = self.straight(cont, here, [stops[i] for i in idxs], end, speed)
            for leg in lg:
                if leg.get("stop") is not None:
                    leg["stop"] = len(order) + leg["stop"]
            order += [idxs[k] for k in o]
            if o:
                last = stops[idxs[o[-1]]]
                here = {"u": last["u"], "v": last["v"], "cont": last.get("cont")}
            # over to the next continent by hearthstone, if it takes you there and beats the boat
            hearth_over = None
            if nxt is not None and hs and hs["cont"] == nxt and here is not None and cont is not None:
                to_dock = lg[-1]["seconds"] if (cross and lg and lg[-1].get("stop") is None) else 0.0
                t_last = clock + sum(leg["seconds"] for leg in lg) - to_dock
                wait = max(0.0, hs["ready"] - t_last)
                hp = {"u": hs["u"], "v": hs["v"]}
                then = [stops[i] for i in groups[nxt]]
                after = min((self.straight_yards(nxt, hp, s) for s in then), default=0.0) * 1.3 / speed
                by_hearth = wait + HEARTH_CAST + HEARTH_LOAD_FAR + after
                by_boat = np.inf
                if cross:
                    w = self.world_of(nxt, *cross[2])
                    far = {"u": w[0], "v": w[1]} if w else hp
                    by_boat = to_dock + BOAT_WAIT + BOAT_RIDE + min((self.straight_yards(nxt, far, s) for s in then), default=0.0) * 1.3 / speed
                if by_hearth + HEARTH_SAVE < by_boat:
                    hearth_over = (wait, t_last)
                    if to_dock:
                        lg = lg[:-1]
            legs += lg
            clock += sum(leg["seconds"] for leg in lg)
            if nxt is not None:
                if hearth_over:
                    wait, t_last = hearth_over
                    legs.append(self.hearth_leg(cont, here, hs, wait, HEARTH_LOAD_FAR))
                    hs["ready"] = t_last + wait + HEARTH_CAST + hs["cd"]
                    clock = t_last + wait + HEARTH_CAST + HEARTH_LOAD_FAR
                    here = {"u": hs["u"], "v": hs["v"], "cont": MAP_OF_CONT[nxt]}
                elif cross:
                    t, a, b = cross
                    path = self.sail_path(t["route"], cont, a, nxt, b)
                    wait_ride = BOAT_WAIT + BOAT_RIDE
                    clock += wait_ride
                    legs.append({"stop": None, "seconds": wait_ride, "walk": 0, "swim": 0, "fly": 0, "boat": wait_ride,
                                 "yards": 0, "ground": True, "segments": [{
                                     "kind": "boat", "vehicle": t["kind"], "route": t["route"], "seconds": wait_ride,
                                     "path": path, "at": self.where(cont, *a), "to": self.where(nxt, *b)}]})
                    w = self.world_of(nxt, *b)
                    here = {"u": w[0], "v": w[1], "cont": MAP_OF_CONT[nxt]} if w else None
                else:
                    legs.append({"stop": None, "seconds": 0, "walk": 0, "swim": 0, "fly": 0, "boat": 0, "yards": 0,
                                 "ground": False, "segments": [{"kind": "gap", "path": []}]})
                    warnings.append("The crossing to the other continent isn't timed (boats are off, or none fits your faction).")
                    here = None
        eta, total = [], 0.0
        sums = {"walk": 0.0, "swim": 0.0, "fly": 0.0, "boat": 0.0, "hearth": 0.0}
        for leg in legs:
            total += leg["seconds"]
            for k in sums:
                sums[k] += leg.get(k, 0)
            if leg.get("stop") is not None:
                eta.append(round(total))
        note("planned in %.1f s" % (time.time() - t0))
        return {"ok": True, "order": order, "legs": legs, "eta": eta, "speed": speed,
                "totals": {"seconds": round(total), "yards": round(sum(l["yards"] for l in legs)),
                           **{k: round(v) for k, v in sums.items()}},
                "warnings": list(dict.fromkeys(warnings))}

    # ------------------------------------------------------------------ keeping away from danger
    def zone_levels(self, map_id):
        """a zone's level range: OpenMap's (Levels.lua), else the game's"""
        lv = (self.world.get("zoneLevels") or {}).get(str(map_id))
        if lv:
            return lv
        return (self.geo.maps.get(int(map_id)) or {}).get("levels")

    def avoid(self, win, cont, opts, keep):
        """marks danger in the window's graph, so routes go round it where they can: zones where every
        monster is RED or more levels above you, the other faction's cities, and its towns (TOWN_RADIUS
        round each of its flight masters). Not where a stop is (keep: the route's points, in yards): you
        chose to go there. Returns how many cells are marked"""
        level = opts.get("level")
        faction = opts.get("faction")
        try:
            level = int(level)
        except (TypeError, ValueError):
            return 0
        H, W = win.shape
        step = win.step
        rows = (np.arange(H) * step + win.r0 + step / 2) * CELL
        cols = (np.arange(W) * step + win.c0 + step / 2) * CELL
        wx = (win.nw[0] - rows).astype(np.float32)[:, None]
        wy = (win.nw[1] - cols).astype(np.float32)[None, :]
        p0, px, py = (self.geo.from_yards(cont, *p) for p in ((0, 0), (1000, 0), (0, 1000)))
        if not (p0 and px and py):
            return 0
        U = p0[0] + (px[0] - p0[0]) / 1000 * wx + (py[0] - p0[0]) / 1000 * wy
        V = p0[1] + (px[1] - p0[1]) / 1000 * wx + (py[1] - p0[1]) / 1000 * wy
        # each cell's zone: the smallest rectangle holding it (a city only its middle), as the map has it
        from .minimap import CITIES, zone_at
        best = np.full((H, W), np.inf, np.float32)
        zone = np.zeros((H, W), np.int32)
        cmap = MAP_OF_CONT.get(cont)
        for mid, m in self.geo.maps.items():
            r = m.get("rect")
            if m.get("type") != 3 or not r or self.geo.continent_of(mid) != cmap:
                continue
            l, rr, t, b = r[0] * self.geo.w, r[1] * self.geo.w, r[2] * self.geo.h, r[3] * self.geo.h
            area = (rr - l) * (b - t)
            if mid in CITIES:
                l, rr, t, b = l + (rr - l) / 4, rr - (rr - l) / 4, t + (b - t) / 4, b - (b - t) / 4
            inside = (U >= l) & (U <= rr) & (V >= t) & (V <= b) & (area < best)
            best[inside] = area
            zone[inside] = mid
        del U, V, best
        red = set()
        for mid in np.unique(zone).tolist():
            lv = self.zone_levels(mid) if mid else None
            if lv and lv[0] - level >= RED:
                red.add(mid)
        other = {"Alliance": "Horde", "Horde": "Alliance"}.get(faction)
        if other:
            red |= set(CAPITALS[other])
        for y in keep:
            w = self.world_of(cont, *y)
            z = zone_at(self.geo, *w) if w else None
            red.discard(z)
        danger = np.isin(zone, list(red)) if red else np.zeros((H, W), bool)
        # the other faction's towns: round each of its flight masters
        enemy = {"Alliance": 2, "Horde": 1}.get(faction)
        if enemy:
            rad = int(math.ceil(TOWN_RADIUS / win.cell))
            for n in self.fnodes.values():
                if n["cont"] != cont or n["faction"] != enemy or n["class"]:
                    continue
                if any(math.dist((n["wx"], n["wy"]), y) < TOWN_RADIUS for y in keep):
                    continue
                r, c = win.rc_of(n["wx"], n["wy"])
                ra, rb, ca, cb = max(0, r - rad), min(H, r + rad + 1), max(0, c - rad), min(W, c + rad + 1)
                if ra >= rb or ca >= cb:
                    continue
                rr, cc = np.ogrid[ra:rb, ca:cb]
                danger[ra:rb, ca:cb] |= (rr - r) ** 2 + (cc - c) ** 2 <= rad * rad
        count = int(danger.sum())
        if not count:
            return 0
        flat = danger.reshape(-1)
        node = np.concatenate([flat, flat[win.ecell] if len(win.ecell) else np.zeros(0, bool)])
        win.danger = danger
        win.mult = np.where(node, AVOID, 1.0).astype(np.float32)
        win.graph.data *= win.mult[win.graph.indices]
        return count

    # ------------------------------------------------------------------ the hearthstone
    def hearth_of(self, opts):
        """where the hearthstone takes you and when it's ready ({cont, yards, u, v, ready: seconds from
        now, cd, name, exact}), or None (off, no hearthstone, or the map doesn't know where it goes)"""
        h = opts.get("hearth")
        if not opts.get("useHearth", True) or not isinstance(h, dict) or h.get("have") is False:
            return None
        cont = CONT_OF_MAP.get(h.get("cont"))
        if cont is None or h.get("u") is None:
            return None
        y = self.to_yards(cont, h["u"], h["v"])
        if not y:
            return None
        now = float(opts.get("now") or time.time())
        return {"cont": cont, "yards": y, "u": h["u"], "v": h["v"], "ready": max(0.0, float(h.get("ready") or 0) - now),
                "cd": float(h.get("cd") or 3600), "name": h.get("name") or "your inn", "exact": bool(h.get("exact"))}

    def hearth_leg(self, cont, here, hs, wait, load):
        """a leg of its own: the hearthstone from `here` (cast there) to where it takes you"""
        sec = round(wait + HEARTH_CAST + load, 1)
        return {"stop": None, "seconds": sec, "walk": 0, "swim": 0, "fly": 0, "boat": 0, "hearth": sec, "yards": 0,
                "ground": True, "segments": [self.hearth_seg(cont, here, hs, wait, load)]}

    def hearth_seg(self, cont, here, hs, wait, load):
        yh = self.to_yards(cont, here["u"], here["v"]) if here else None
        return {"kind": "hearth", "seconds": round(wait + HEARTH_CAST + load, 1), "wait": round(wait), "name": hs["name"],
                "exact": hs["exact"], "path": [[here["u"], here["v"]], [hs["u"], hs["v"]]] if here else [],
                "at": self.where(cont, *yh) if yh else None, "to": self.where(hs["cont"], *hs["yards"])}

    def straight(self, cont, here, stops, end, speed):
        pts = ([here] if here else []) + stops + ([end] if end else [])
        n = len(pts)
        if not stops:
            o = []
        else:
            T = np.array([[self.straight_yards(cont, pts[i], pts[j]) * 1.3 / speed for j in range(n)] for i in range(n)])
            o = tour(T, here is not None, n - 1 if end else None)
            if here is not None:
                o = o[1:]
            o = [x - (1 if here else 0) for x in o if not (end and x == n - 1)]
        legs, prev = [], here
        seq = [(pos, stops[k]) for pos, k in enumerate(o)] + ([(None, end)] if end else [])
        for k, s in seq:
            if prev is None:
                legs.append(self.empty_leg(k, s))
            else:
                yd = self.straight_yards(cont, prev, s)
                sec = yd * 1.3 / speed
                legs.append({"stop": k, "seconds": round(sec, 1), "walk": round(sec, 1), "swim": 0, "fly": 0, "boat": 0,
                             "yards": round(yd), "ground": False,
                             "segments": [{"kind": "walk", "path": [[prev["u"], prev["v"]], [s["u"], s["v"]]], "vias": [],
                                           "seconds": round(sec, 1), "ground": False}]})
            prev = s
        return o, legs

    @staticmethod
    def empty_leg(k, s):
        return {"stop": k, "seconds": 0, "walk": 0, "swim": 0, "fly": 0, "boat": 0, "yards": 0, "ground": True,
                "segments": [{"kind": "walk", "path": [[s["u"], s["v"]]], "vias": [], "seconds": 0, "ground": True}]}

    def ground(self, cont, here, stops, end, opts, speed, warnings, hs=None, clock=0.0):
        """order the stops on one continent and trace every leg: [stop order], [legs]. With the
        hearthstone on this continent (hs), a leg goes by it where that's quicker, waiting for its
        cooldown if that's still quicker (clock: seconds into the route at the start)"""
        g, entry = terrain.load(self.data_dir, cont)
        drops = bool(opts.get("drops"))
        pts = ([here] if here else []) + stops + ([end] if end else [])
        P = len(pts)
        yards = [self.to_yards(cont, p["u"], p["v"]) for p in pts]
        if any(y is None for y in yards):
            raise RuntimeError("the map doesn't know where continent %d sits yet (log in and /reload)" % cont)
        # flight masters and docks near the stops
        xs, ys = [y[0] for y in yards], [y[1] for y in yards]
        box = (min(xs) - NEAR_TRANSIT, max(xs) + NEAR_TRANSIT, min(ys) - NEAR_TRANSIT, max(ys) + NEAR_TRANSIT)

        def near(p):
            return box[0] <= p[0] <= box[1] and box[2] <= p[1] <= box[3]
        fl = self.usable_flights(cont, opts)
        if opts.get("flights") == "known" and not fl:
            warnings.append("No flight paths are recorded for this character yet: talk to a flight master once, then /reload.")
        masters = [nid for nid, n in fl.items() if near((n["wx"], n["wy"]))]
        docks, boats = [], []
        if opts.get("boats", True):
            for t in self.world.get("transports") or []:
                if t.get("cont") != cont or t.get("toCont") != cont or not self.boat_ok(t, opts):
                    continue
                a, b = (t["wx"], t["wy"]), (t["toX"], t["toY"])
                if not (near(a) and near(b)):
                    continue
                ia = next((i for i, d in enumerate(docks) if math.dist(d, a) < 40), None)
                if ia is None:
                    docks.append(a)
                    ia = len(docks) - 1
                ib = next((i for i, d in enumerate(docks) if math.dist(d, b) < 40), None)
                if ib is None:
                    docks.append(b)
                    ib = len(docks) - 1
                boats.append((ia, ib, t))
        gy = yards + [(fl[m]["wx"], fl[m]["wy"]) for m in masters] + docks
        hidx = None
        if hs and hs["cont"] == cont:
            hidx = len(gy)
            gy.append(tuple(hs["yards"]))
        G = len(gy)
        # the window
        nw = entry["nw"]
        rows = [int((nw[0] - y[0]) / CELL) for y in gy]
        cols = [int((nw[1] - y[1]) / CELL) for y in gy]
        Hf, Wf = g["height"].shape
        r0, r1 = max(0, min(rows) - PAD), min(Hf, max(rows) + PAD + 1)
        c0, c1 = max(0, min(cols) - PAD), min(Wf, max(cols) + PAD + 1)
        if r0 >= r1 or c0 >= c1:
            raise RuntimeError("the stops are off the continent's ground data")
        step = 1 if (r1 - r0) * (c1 - c0) <= MAX_CELLS else 2
        if step > 1:
            warnings.append("A wide route: planned on 16-yard steps, so a narrow pass may be missed.")
        tw = time.time()
        win = Window(g, entry, r0, r1, c0, c1, step, speed, drops)
        note("ground: %d x %d cells%s, %d edges (%.1f s)" % (win.shape[1], win.shape[0], " (coarse)" if step > 1 else "",
                                                           win.edges, time.time() - tw))
        if opts.get("avoid"):
            n = self.avoid(win, cont, opts, gy[:P])
            if n:
                note("keeping away from danger: %d cells" % n)
        nodes = [win.node_of(*y) for y in gy]
        # the times between the ground points: each against its nearest few, then joined up
        T = np.full((G, G), np.inf)
        np.fill_diagonal(T, 0)
        xy = np.array(gy, float)
        for i in range(G):
            if nodes[i] is None:
                continue
            d = np.sort(np.hypot(*(xy - xy[i]).T))
            reach = max(d[min(KNN, G - 1)], 400.0)
            dist = dijkstra(win.graph, directed=True, indices=nodes[i], limit=reach * 2.5 / speed + 30)
            for j in range(G):
                if nodes[j] is not None:
                    T[i, j] = dist[nodes[j]]
            if i % 20 == 19:
                note("measuring: %d / %d" % (i + 1, G))
        self.join_up(win, nodes, T)
        # the travel graph: ground points, then each flight master in the air
        air = sorted(fl)
        A = len(air)
        apos = {nid: G + k for k, nid in enumerate(air)}
        M = np.full((G + A, G + A), np.inf)
        M[:G, :G] = T
        np.fill_diagonal(M, 0)
        for k, nid in enumerate(masters):
            gi = P + k
            M[gi, apos[nid]] = FLIGHT_OVERHEAD
            M[apos[nid], gi] = 0
        hops = {}
        for a, b, length, pts_ in self.fpaths:
            if a in apos and b in apos and length / FLY < M[apos[a], apos[b]]:
                M[apos[a], apos[b]] = length / FLY
                hops[(apos[a], apos[b])] = (length / FLY, pts_)
        sails = {}
        for ia, ib, t in boats:
            x, y = P + len(masters) + ia, P + len(masters) + ib
            if BOAT_WAIT + BOAT_RIDE_NEAR < M[x, y]:
                M[x, y] = BOAT_WAIT + BOAT_RIDE_NEAR
                sails[(x, y)] = t
        D, nxt = floyd(M)
        # the order
        B = D[:P, :P].copy()
        bad = ~np.isfinite(B)
        for i, j in zip(*np.nonzero(bad)):
            B[i, j] = self.straight_yards(cont, pts[i], pts[j]) * 1.3 / speed
        o = tour(B, here is not None, P - 1 if end else None)
        legs = []
        seq = o
        pos = 0
        if here is None and len(seq):
            legs.append(self.empty_leg(0, pts[seq[0]]))
            pos = 1
        unreachable = 0
        for a, b in zip(seq, seq[1:]):
            is_end = end is not None and b == P - 1
            stop = None if is_end else pos
            if not is_end:
                pos += 1
            if hidx is not None and np.isfinite(D[hidx, b]) and nodes[hidx] is not None:
                normal = D[a, b] if np.isfinite(D[a, b]) else self.straight_yards(cont, pts[a], pts[b]) * 1.3 / speed
                wait = max(0.0, hs["ready"] - clock)
                if wait + HEARTH_CAST + HEARTH_LOAD + D[hidx, b] + HEARTH_SAVE < normal:
                    leg = self.trace(win, cont, expand(nxt, hidx, b), G, air, masters, P, nodes, gy, pts, T, hops, sails,
                                     speed, stop)
                    seg = self.hearth_seg(cont, pts[a], hs, wait, HEARTH_LOAD)
                    leg["segments"].insert(0, seg)
                    leg["hearth"] = seg["seconds"]
                    leg["seconds"] = round(leg["seconds"] + seg["seconds"], 1)
                    hs["ready"] = clock + wait + HEARTH_CAST + hs["cd"]
                    if not hs["exact"]:
                        warnings.append("Where your hearthstone takes you is a guess from the inn's name (%s): bind or use it "
                                        "once with the addon on for the exact spot." % hs["name"])
                    legs.append(leg)
                    clock += leg["seconds"]
                    continue
            if not np.isfinite(D[a, b]):
                unreachable += 1
                yd = self.straight_yards(cont, pts[a], pts[b])
                sec = round(yd * 1.3 / speed, 1)
                legs.append({"stop": stop, "seconds": sec, "walk": sec, "swim": 0, "fly": 0, "boat": 0, "yards": round(yd),
                             "ground": False, "segments": [{"kind": "walk", "ground": False, "seconds": sec, "vias": [],
                                                            "path": [[pts[a]["u"], pts[a]["v"]], [pts[b]["u"], pts[b]["v"]]]}]})
                clock += sec
                continue
            legs.append(self.trace(win, cont, expand(nxt, a, b), G, air, masters, P, nodes, gy, pts, T, hops, sails,
                                   speed, stop))
            clock += legs[-1]["seconds"]
        if unreachable:
            warnings.append("%d leg%s couldn't be traced on the ground (a lift, or a place the game's terrain doesn't join up): "
                            "straight lines there." % (unreachable, "" if unreachable == 1 else "s"))
        stop_order = [x - (1 if here else 0) for x in seq if not (here and x == 0) and not (end and x == P - 1)]
        return stop_order, legs

    def join_up(self, win, nodes, T):
        """measure further where the nearest-few times left a point (or a group of points) cut off: from one
        point of each cut-off group to everything, both ways, then close the times over the new ones"""
        G = len(nodes)
        tried = set()
        while True:
            n_comp, lab = connected_components(csr_matrix(np.isfinite(T)), directed=True, connection="strong")
            if n_comp <= 1:
                return
            main = int(np.argmax(np.bincount(lab)))
            todo = [i for i in range(G) if lab[i] != main and nodes[i] is not None and i not in tried]
            if not todo:
                return
            i = todo[0]
            tried.add(i)
            fwd = dijkstra(win.graph, directed=True, indices=nodes[i])
            back = dijkstra(win.reverse(), directed=True, indices=nodes[i])
            for j in range(G):
                if nodes[j] is not None:
                    T[i, j] = min(T[i, j], fwd[nodes[j]])
                    T[j, i] = min(T[j, i], back[nodes[j]])
            T[:] = floyd(T)[0]

    def walk(self, win, cont, na, nb, est):
        """the cells from na to nb: (yards points, seconds on land, seconds swimming) or None"""
        if na is None or nb is None:
            return None
        if na == nb:
            return [win.yards_of(na)], 0.0, 0.0
        lim = est * 1.05 + 5 if np.isfinite(est) else np.inf
        dist, pred = dijkstra(win.graph, directed=True, indices=na, return_predecessors=True, limit=lim)
        if not np.isfinite(dist[nb]):
            dist, pred = dijkstra(win.graph, directed=True, indices=na, return_predecessors=True)
            if not np.isfinite(dist[nb]):
                return None
        cells = [nb]
        while cells[-1] != na:
            p = int(pred[cells[-1]])
            if p < 0:
                return None
            cells.append(p)
        return win.smooth(cells[::-1], dist)

    def vias(self, cont, ys):
        """turn points for TomTom's arrow: where the way bends round something, at most 10 a stretch"""
        pts = rdp(ys, 45.0)
        out = []
        for y in pts[1:-1]:
            if math.dist(y, ys[0]) < 60 or math.dist(y, ys[-1]) < 60:
                continue
            w = self.where(cont, *y)
            if w and w.get("map"):
                out.append(w)
        if len(out) > 10:
            out = [out[round(i * (len(out) - 1) / 9)] for i in range(10)]
        return out

    def trace(self, win, cont, path, G, air, masters, P, nodes, gy, pts, T, hops, sails, speed, stop):
        """a leg from the travel graph's path (its node indices): walking, flying and sailing stretches"""
        segs = []
        tot = {"walk": 0.0, "swim": 0.0, "fly": 0.0, "boat": 0.0, "yards": 0.0}
        ground_ok = True

        def pt(i):
            """world units of a ground point of the travel graph"""
            if i < P:
                return [pts[i]["u"], pts[i]["v"]]
            return self.world_of(cont, *gy[i])

        def master(i):
            if i is None:
                return None
            nid = masters[i - P] if P <= i < P + len(masters) else air[i - G] if i >= G else None
            return self.fnodes.get(nid, {}).get("name") if nid is not None else None

        k = 0
        while k < len(path) - 1:
            x, y = path[k], path[k + 1]
            if (x, y) in sails:
                t = sails[(x, y)]
                sec = BOAT_WAIT + BOAT_RIDE_NEAR
                segs.append({"kind": "boat", "vehicle": t["kind"], "route": t["route"], "seconds": sec,
                             "path": self.sail_path(t["route"], cont, gy[x], cont, gy[y]),
                             "at": self.where(cont, *gy[x]), "to": self.where(cont, *gy[y])})
                tot["boat"] += sec
                k += 1
                continue
            if x < G and y < G:
                # a walk: the run of ground-to-ground steps (no boat among them)
                run = [x]
                while k < len(path) - 1 and path[k] < G and path[k + 1] < G and (path[k], path[k + 1]) not in sails:
                    run.append(path[k + 1])
                    k += 1
                ys_all, land, wet, ok = [], 0.0, 0.0, True
                for a, b in zip(run, run[1:]):
                    w = self.walk(win, cont, nodes[a], nodes[b], T[a, b])
                    if w is None:
                        ok = False
                        w = ([gy[a], gy[b]], math.dist(gy[a], gy[b]) * 1.3 / speed, 0.0)
                    ys_all += w[0] if not ys_all else w[0][1:]
                    land += w[1]
                    wet += w[2]
                ground_ok &= ok
                ys_s = rdp(ys_all, 6.0)
                line = [pt(run[0])] + [w for w in (self.world_of(cont, *q) for q in ys_s[1:-1]) if w] + [pt(run[-1])]
                yd = sum(math.dist(ys_s[i], ys_s[i + 1]) for i in range(len(ys_s) - 1))
                segs.append({"kind": "walk", "path": line, "vias": self.vias(cont, ys_all) if ok else [],
                             "seconds": round(land + wet, 1), "swim": round(wet, 1), "ground": ok})
                tot["walk"] += land
                tot["swim"] += wet
                tot["yards"] += yd
                continue
            if x < G <= y:
                # take off: on through the air until it lands
                run = [y]
                k += 1
                while k < len(path) - 1 and path[k + 1] >= G:
                    run.append(path[k + 1])
                    k += 1
                land_at = path[k + 1] if k + 1 < len(path) else None
                line = [pt(x)]
                fly = FLIGHT_OVERHEAD
                for a, b in zip(run, run[1:]):
                    sec, pts_ = hops.get((a, b), (0.0, []))
                    fly += sec
                    for i in range(0, len(pts_) - 1, 2):
                        w = self.world_of(cont, pts_[i], pts_[i + 1])
                        if w:
                            line.append(w)
                if land_at is not None:
                    line.append(pt(land_at))
                segs.append({"kind": "fly", "path": line, "seconds": round(fly, 1), "from": master(x), "to": master(land_at),
                             "at": self.where(cont, *gy[x])})
                tot["fly"] += fly
                k += 1
                continue
            k += 1
        seconds = tot["walk"] + tot["swim"] + tot["fly"] + tot["boat"]
        return {"stop": stop, "seconds": round(seconds, 1), "walk": round(tot["walk"], 1), "swim": round(tot["swim"], 1),
                "fly": round(tot["fly"], 1), "boat": round(tot["boat"], 1), "yards": round(tot["yards"]),
                "ground": ground_ok, "segments": segs}


def run(request_path, data_dir, openmap_root):
    with open(request_path, encoding="utf-8") as f:
        req = json.load(f)
    try:
        with open(os.path.join(data_dir, "state.json"), encoding="utf-8") as f:
            state = json.load(f)
        world = None
        try:
            with open(os.path.join(data_dir, "world.json"), encoding="utf-8") as f:
                world = json.load(f)
        except (OSError, ValueError):
            pass
        out = Planner(data_dir, openmap_root, state, world).plan(req)
    except Exception as e:      # (the map falls back to straight lines and says why)
        import traceback
        traceback.print_exc()
        out = {"ok": False, "error": str(e)}
    out["request"] = req.get("id")
    return out
