#!/usr/bin/env python3
"""Sub-pixel digitizer for raster AECI charts (dots + error bars).

Anthropic's system cards and risk reports often publish the AECI chart only as
a PNG. This reads it back to well under a pixel:

  * Axes: horizontal gridlines -> value scale and x-axis tick marks -> date
    scale, each to sub-pixel precision by intensity-weighted centring, then a
    least-squares line through them (the residuals are printed: they bound how
    linear the chart really is).
  * Markers: every filled or hollow circle is found by colour (flat fills
    survive a disk erosion that removes text, lines and bars). Its centre is
    then fitted as a circle to sub-pixel edge points found along ~160 rays.
    Rays that run into something else (another marker, the trend line, an
    error bar) are dropped or trimmed as outliers. That makes overlapping
    markers safe: neither one's centroid is pulled toward the other.
  * Error bars: the caps of the thin grey whiskers (the "global 95% range")
    are found as short horizontal runs, centred sub-pixel, and matched to the
    marker whose x they share (to within 1.5 px).

Usage:
    python3 analysis/digitize_figure.py analysis/figures/<config>.json [--debug out.png]
    python3 analysis/digitize_figure.py --selftest      # synthetic charts, known truth

A config names the image, the gridline values (bottom to top), the x tick
dates (left to right), the plot-area box, and the markers' names in left-to-
right order with "filled"/"hollow" (the run fails if the counts or kinds
disagree, rather than guessing). `ring_colors` lists the hollow markers'
colours when there is more than one (else `ring_color`), and `whiskers` gives
{name: {"color": [r,g,b], "cap_half_width": px}} for any marker whose error bar
isn't drawn in the default style. Requires numpy, scipy and Pillow.
"""
import argparse
import datetime as dt
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

WHITE = np.array([255.0, 255.0, 255.0])


# ── colour helpers ──────────────────────────────────────────────────────────
def alpha_map(img, color, tol):
    """Per-pixel opacity of `color` over white: the projection of (pixel - white)
    onto (color - white). NaN where the pixel is off that blend line by more
    than `tol` (i.e. it is some other colour) or the opacity is implausible."""
    d = img - WHITE
    c = np.asarray(color, float) - WHITE
    a = (d @ c) / (c @ c)
    resid = np.linalg.norm(d - a[..., None] * c, axis=-1)
    a = np.where((resid <= tol) & (a > -0.25) & (a < 1.25), a, np.nan)
    return a


def disk(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def color_mask(img, color, tol):
    return np.linalg.norm(img - np.asarray(color, float), axis=-1) <= tol


# ── axis calibration ────────────────────────────────────────────────────────
def find_gridlines(img, box, grid_color, tol=40.0, min_frac=0.25):
    """Sub-pixel rows of horizontal gridlines inside box=(x0,y0,x1,y1)."""
    x0, y0, x1, y1 = box
    a = alpha_map(img[y0:y1, x0:x1], grid_color, tol)
    a = np.where(np.isnan(a), 0.0, np.clip(a, 0, 1))
    frac = (a > 0.15).mean(axis=1)
    rows = np.where(frac >= min_frac)[0]
    out = []
    for grp in np.split(rows, np.where(np.diff(rows) > 1)[0] + 1):
        if not len(grp):
            continue
        lo, hi = grp[0] - 1, grp[-1] + 2
        w = a[max(lo, 0):hi].sum(axis=1)
        ys = np.arange(max(lo, 0), hi)
        out.append(y0 + float((w * ys).sum() / w.sum()))
    return out


def find_xticks(img, box, axis_color, tol=60.0):
    """Sub-pixel columns of tick marks hanging below the x axis."""
    x0, y0, x1, y1 = box
    a = alpha_map(img, axis_color, tol)
    a = np.where(np.isnan(a), 0.0, np.clip(a, 0, 1))
    # the axis is the strongest dark row near the bottom of the box
    band = a[y1 - 15:y1 + 15, x0:x1].mean(axis=1)
    axis_row = y1 - 15 + int(np.argmax(band))
    strip = a[axis_row + 3:axis_row + 8, x0:x1].mean(axis=0)
    cols = np.where(strip > 0.3)[0]
    out = []
    for grp in np.split(cols, np.where(np.diff(cols) > 1)[0] + 1):
        if not len(grp):
            continue
        xs = np.arange(grp[0] - 1, grp[-1] + 2)
        w = strip[np.clip(xs, 0, len(strip) - 1)]
        out.append(x0 + float((w * xs).sum() / w.sum()))
    return axis_row, out


def linfit(px, val):
    px, val = np.asarray(px, float), np.asarray(val, float)
    b, a = np.polyfit(px, val, 1)
    resid = val - (a + b * px)
    return a, b, resid


# ── marker detection ────────────────────────────────────────────────────────
def seeds(img, box, fill_colors, ring_colors, marker_radius, ring_width, tol=8.0,
          min_ring_frac=0.35):
    """Approximate centres + radii of filled and hollow markers."""
    x0, y0, x1, y1 = box
    sub = img[y0:y1, x0:x1]
    found = []
    any_marker = np.zeros(sub.shape[:2], bool)
    masks = {}
    for col in fill_colors:
        m = color_mask(sub, col, tol)
        masks[tuple(col)] = m
        any_marker |= m
    # filled: flat colour that survives a radius-4 erosion (text, lines, bars don't)
    for col, m in masks.items():
        er = ndimage.binary_erosion(m, disk(4))
        lab, n = ndimage.label(er)
        for i in range(1, n + 1):
            ys, xs = np.where(lab == i)
            if len(ys) < 5:
                continue
            r0 = math.sqrt(len(ys) / math.pi) + 4.0
            found.append({"kind": "filled", "color": list(col),
                          "x": x0 + xs.mean(), "y": y0 + ys.mean(), "r0": r0})
    # hollow: Hough-style voting. Every ring-coloured pixel (outside filled
    # markers) votes for the points one ring-radius away; a ring's centre
    # collects votes from all of it, so a ring half-hidden under another
    # marker still peaks (a closed-ring test fails exactly there).
    outside = np.ones(sub.shape[:2], bool)
    for f in found:
        yy, xx = np.ogrid[:sub.shape[0], :sub.shape[1]]
        outside &= (xx - (f["x"] - x0)) ** 2 + (yy - (f["y"] - y0)) ** 2 > (f["r0"] + 1.5) ** 2
    def votes(mask, r_mid):
        ys, xs = np.nonzero(mask)
        acc = np.zeros(mask.shape)
        for t in np.linspace(0, 2 * np.pi, 72, endpoint=False):
            vx = np.rint(xs + r_mid * np.cos(t)).astype(int)
            vy = np.rint(ys + r_mid * np.sin(t)).astype(int)
            ok = (vx >= 0) & (vx < mask.shape[1]) & (vy >= 0) & (vy < mask.shape[0])
            np.add.at(acc, (vy[ok], vx[ok]), 1)
        return ndimage.gaussian_filter(acc, 1.0)
    R, w = marker_radius, ring_width
    r_mid = R - w / 2
    # expected peak for a complete ring, from an ideal one drawn the same way
    yy, xx = np.ogrid[-15:16, -15:16]
    dd = np.hypot(xx, yy)
    ideal = votes((dd <= R) & (dd >= R - w), r_mid)[15, 15]
    for ring_color in ring_colors:
        acc = votes(color_mask(sub, ring_color, tol + 20) & outside, r_mid)
        peaks = (acc == ndimage.maximum_filter(acc, size=9)) & (acc >= min_ring_frac * ideal)
        for py, px in zip(*np.nonzero(peaks)):
            found.append({"kind": "hollow", "color": list(ring_color),
                          "x": x0 + float(px), "y": y0 + float(py), "r0": R})
    return found


def ring_quality(img, f, marker_radius, ring_width, whisker_color, tol=12.0):
    """(coverage, clear) for a hollow candidate: the share of angles that show
    ring colour at the ring's radius, and the share of the interior that is
    blank. Letters and crossing lines can collect votes, but they leave gaps
    around the circle and ink inside it."""
    t = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    r_mid, r_in = marker_radius - ring_width / 2, marker_radius - ring_width - 1.5
    yy, xx = np.mgrid[-15:16, -15:16]
    inner = np.hypot(xx, yy) <= r_in
    best = (0.0, 0.0)
    at = lambda y, x: img[np.clip(np.rint(y).astype(int), 0, img.shape[0] - 1),
                          np.clip(np.rint(x).astype(int), 0, img.shape[1] - 1)]
    for dx in np.arange(-1.5, 1.6, 0.5):
        for dy in np.arange(-1.5, 1.6, 0.5):
            cx, cy = f["x"] + dx, f["y"] + dy
            hit = np.zeros(len(t), bool)
            for dr in (-1, 0, 1):
                px = at(cy + (r_mid + dr) * np.sin(t), cx + (r_mid + dr) * np.cos(t))
                hit |= ((np.linalg.norm(px - np.asarray(f["color"], float), axis=1) <= tol)
                        & (np.linalg.norm(px - np.asarray(whisker_color, float), axis=1) > 3))
            clear = (at(cy + yy[inner], cx + xx[inner]).min(axis=1) > 245).mean()
            best = max(best, (float(hit.mean()), float(clear)))
    return best


def circle_fit(pts, iters=4):
    """Least-squares circle with iterative 3-MAD trimming. Returns cx, cy, r,
    rms, n_used."""
    pts = np.asarray(pts, float)
    keep = np.ones(len(pts), bool)
    for _ in range(iters):
        p = pts[keep]
        A = np.c_[2 * p[:, 0], 2 * p[:, 1], np.ones(len(p))]
        bvec = (p ** 2).sum(axis=1)
        sol, *_ = np.linalg.lstsq(A, bvec, rcond=None)
        cx, cy = sol[0], sol[1]
        r = math.sqrt(sol[2] + cx * cx + cy * cy)
        d = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r
        mad = np.median(np.abs(d[keep] - np.median(d[keep])))
        new = np.abs(d) <= max(3 * 1.4826 * mad, 0.25)
        if new.sum() < 12 or (new == keep).all():
            keep = new if new.sum() >= 12 else keep
            break
        keep = new
    d = np.hypot(pts[keep, 0] - cx, pts[keep, 1] - cy) - r
    return cx, cy, r, float(np.sqrt((d ** 2).mean())), int(keep.sum())


def refine(img, s, others, n_rays=200, skip_vertical_deg=14.0):
    """Fit the marker's circle from sub-pixel edge points along rays."""
    R0 = s["r0"]
    pad = int(R0 + 10)
    cx0, cy0 = s["x"], s["y"]
    X0, Y0 = int(cx0) - pad, int(cy0) - pad
    win = img[max(Y0, 0):int(cy0) + pad, max(X0, 0):int(cx0) + pad]
    a = alpha_map(win, s["color"], 30.0)
    valid = ~np.isnan(a)
    a0 = np.where(valid, a, 0.0)
    oy, ox = max(Y0, 0), max(X0, 0)
    edges_out, edges_in = [], []
    for t in np.linspace(0, 2 * np.pi, n_rays, endpoint=False):
        if min(abs(((t - math.pi / 2) + math.pi) % (2 * math.pi) - math.pi),
               abs(((t + math.pi / 2) + math.pi) % (2 * math.pi) - math.pi)) < math.radians(skip_vertical_deg):
            continue  # error bars run vertically through every marker
        rs = np.arange(0.5, R0 + 6, 0.05)
        xs = cx0 + rs * math.cos(t) - ox
        ys = cy0 + rs * math.sin(t) - oy
        av = ndimage.map_coordinates(a0, [ys, xs], order=1, mode="nearest")
        vv = ndimage.map_coordinates(valid.astype(float), [ys, xs], order=1, mode="nearest") > 0.999
        if s["kind"] == "filled":
            # last high->low crossing whose surroundings are all valid
            idx = np.where((av[:-1] >= 0.5) & (av[1:] < 0.5))[0]
            idx = [i for i in idx if rs[i] > R0 - 4]
            if not idx:
                continue
            i = idx[0]
            lo_i, hi_i = max(i - 30, 0), min(i + 20, len(rs) - 1)
            if not vv[lo_i:hi_i].all():
                continue
            f = (av[i] - 0.5) / (av[i] - av[i + 1])
            r_e = rs[i] + f * 0.05
            edges_out.append((cx0 + r_e * math.cos(t), cy0 + r_e * math.sin(t)))
        else:
            up = np.where((av[:-1] < 0.5) & (av[1:] >= 0.5))[0]
            dn = np.where((av[:-1] >= 0.5) & (av[1:] < 0.5))[0]
            if not len(up) or not len(dn):
                continue
            i, j = up[0], dn[dn > up[0]][0] if (dn > up[0]).any() else None
            if j is None or not vv[max(i - 10, 0):min(j + 20, len(rs) - 1)].all():
                continue
            fi = (0.5 - av[i]) / (av[i + 1] - av[i])
            fj = (av[j] - 0.5) / (av[j] - av[j + 1])
            ri, rj = rs[i] + fi * 0.05, rs[j] + fj * 0.05
            edges_in.append((cx0 + ri * math.cos(t), cy0 + ri * math.sin(t)))
            edges_out.append((cx0 + rj * math.cos(t), cy0 + rj * math.sin(t)))
    pts = edges_out + edges_in
    if len(edges_out) < 12:
        raise RuntimeError(f"too few clean edge rays for marker near ({cx0:.0f},{cy0:.0f})")
    if s["kind"] == "filled":
        cx, cy, r, rms, n = circle_fit(edges_out)
    else:  # fit both ring edges; centre from the average of the two fits
        c1 = circle_fit(edges_out)
        c2 = circle_fit(edges_in) if len(edges_in) >= 12 else c1
        cx, cy = (c1[0] + c2[0]) / 2, (c1[1] + c2[1]) / 2
        r, rms, n = c1[2], max(c1[3], c2[3]), c1[4] + c2[4]
    return {**s, "x": cx, "y": cy, "r": r, "rms": rms, "rays": n}


# ── error-bar caps ──────────────────────────────────────────────────────────
def whisker_maps(img, whisker_color, bar_color, cap_half=6.0):
    """Opacity maps for the thin whisker (gridlines subtracted) and the bar."""
    a = alpha_map(img, whisker_color, 6.0)
    aw = np.where(np.isnan(a), 0.0, np.clip(a, 0, 1))
    # remove long horizontal features (gridlines): subtract a wide running
    # median along each row; caps and vertical lines are narrow and survive
    # (the window must be well over twice the cap's width, or caps go too)
    win = max(41, int(6 * cap_half) | 1)
    aw = (aw - ndimage.median_filter(aw, size=(1, win))).clip(0)
    b = alpha_map(img, bar_color, 8.0)
    ab = np.where(np.isnan(b), 0.0, np.clip(b, 0, 1))
    return aw, ab


def cap_for(m, aw, ab, blank, direction, max_gap=26, max_blank=6, max_len=700, cap_half=6.0):
    """Follow marker m's whisker up (-1) or down (+1) to its end and return
    the sub-pixel row of the cap there, or None. The line may be hidden for up
    to `max_gap` px where it passes behind another marker or label, but not
    across more than `max_blank` px of empty background: that is past its end,
    and whatever lies beyond (often a label) isn't part of it. The cap
    must show BOTH arms (3-6 px either side of the line); a neighbour's cap
    crossing this column shows at most one. `cap_half` is the cap's half-width:
    anything reaching 1.5-3.5 px past it is a different feature."""
    cx = int(round(m["x"]))
    # only the column(s) under the line's sub-pixel centre: a neighbour's
    # whisker or cap one column over must not extend this one
    line_cols = sorted({int(math.floor(m["x"])), int(math.ceil(m["x"]))})
    y = int(round(m["y"] + direction * (m["r"] + 1.5)))
    last = y
    gap = empty = 0
    H = aw.shape[0]
    for _ in range(max_len):
        y += direction
        if not (0 <= y < H):
            break
        present = aw[y, line_cols].max() >= 0.25 or ab[y, line_cols].max() >= 0.3
        if present:
            last, gap, empty = y, 0, 0
        else:
            gap += 1
            empty = empty + 1 if blank[y, line_cols].all() else 0
            if gap > max_gap or empty > max_blank:
                break
    # search for the cap from the end back toward the marker; arms are the
    # columns 2.2-6.5 px either side of the line's sub-pixel centre
    # (out to 6.5 px: a bar drawn over the whisker can hide the inner part)
    lcols = [c for c in range(cx - 8, cx + 1) if 2.2 <= m["x"] - c <= 6.5]
    rcols = [c for c in range(cx, cx + 9) if 2.2 <= c - m["x"] <= 6.5]
    need = 0.9
    reach = int(cap_half + 5)
    lo, hi = sorted((int(round(m["y"] + direction * (m["r"] + 2))), last + 3 * direction))

    def horiz(yy, cols):
        """Horizontal-feature strength at row yy over `cols`: the 3-row max
        minus the same columns 4-8 rows away, so a vertical line running
        through (a neighbour's whisker) cancels and only a cap remains."""
        if not cols:
            return 0.0
        here = aw[yy - 1:yy + 2, cols].max(axis=0)
        away = np.median(np.r_[aw[max(yy - 8, 0):max(yy - 3, 0), cols],
                               aw[yy + 4:yy + 9, cols]], axis=0) if H > yy + 9 else 0
        return float((here - away).clip(0).sum())
    best = None
    for yy in range(lo, hi + 1):
        if not (2 <= yy < H - 2):
            continue
        left, right = horiz(yy, lcols), horiz(yy, rcols)
        # and it must END there: a neighbour's cap overhangs one side
        lout = horiz(yy, [c for c in range(cx - reach, cx) if cap_half + 1.5 <= m["x"] - c <= cap_half + 3.5])
        rout = horiz(yy, [c for c in range(cx, cx + reach) if cap_half + 1.5 <= c - m["x"] <= cap_half + 3.5])
        if min(left, right) >= need and max(lout, rout) <= 0.6:
            best = yy if best is None else (min(best, yy) if direction < 0 else max(best, yy))
    if best is None:
        return None
    ys = np.arange(best - 2, best + 3)
    w = np.array([aw[y, lcols + rcols].sum() for y in ys])
    return float((w * ys).sum() / w.sum())


# ── main pipeline ───────────────────────────────────────────────────────────
def digitize(cfg, base_dir=".", debug=None, quiet=False):
    img = np.asarray(Image.open(os.path.join(base_dir, cfg["image"])).convert("RGB")).astype(float)
    box = cfg["plot_box"]
    log = (lambda *a: None) if quiet else print

    grid = find_gridlines(img, box, cfg["grid_color"])
    vals = cfg["y_gridlines"]
    if len(grid) != len(vals):
        raise RuntimeError(f"found {len(grid)} gridlines {['%.1f' % g for g in grid]}, config lists {len(vals)}")
    ya, yb, yres = linfit(sorted(grid, reverse=True), vals)
    log(f"y scale: {abs(1 / yb):.3f} px per point; gridline residuals max {np.abs(yres).max():.3f} pts")

    axis_row, ticks = find_xticks(img, box, cfg["axis_color"])
    dates = [dt.date.fromisoformat(d) for d in cfg["x_ticks"]]
    if len(ticks) != len(dates):
        raise RuntimeError(f"found {len(ticks)} x ticks {['%.1f' % t for t in ticks]}, config lists {len(dates)}")
    days = [d.toordinal() for d in dates]
    xa, xb, xres = linfit(ticks, days)
    log(f"x scale: {1 / xb:.3f} px per day; tick residuals max {np.abs(xres).max():.2f} days")

    raw = seeds(img, box, cfg["fill_colors"], cfg.get("ring_colors") or [cfg["ring_color"]],
                cfg["marker_radius"], cfg["ring_width"])
    def is_ring(f):
        cover, clear = ring_quality(img, f, cfg["marker_radius"], cfg["ring_width"], cfg["whisker_color"])
        return cover >= 0.5 and clear >= 0.65
    raw = [f for f in raw if f["kind"] == "filled" or is_ring(f)]
    raw.sort(key=lambda s: s["x"])
    markers = []
    for s in raw:
        markers.append(refine(img, s, raw))
    markers.sort(key=lambda m: m["x"])
    for m1, m2 in zip(markers, markers[1:]):
        if m2["x"] - m1["x"] < 3:
            log(f"WARNING: markers at x={m1['x']:.1f} and {m2['x']:.1f} are <3 px apart; "
                "left-to-right naming may be ambiguous")
    names = cfg["markers"]
    kinds = [m["kind"] for m in markers]
    if len(markers) != len(names) or kinds != [n[1] for n in names]:
        raise RuntimeError("marker mismatch:\n  found  " + " ".join(k[0] for k in kinds) +
                           "\n  config " + " ".join(n[1][0] for n in names) +
                           "\n  at x " + " ".join(f"{m['x']:.0f}" for m in markers))

    aw, ab = whisker_maps(img, cfg["whisker_color"], cfg["bar_color"])
    blank = img.min(axis=-1) > 245
    caps = []
    rows = []
    for m, (name, kind) in zip(markers, names):
        style = cfg.get("whiskers", {}).get(name)
        half = style["cap_half_width"] if style else 6.0
        maps = whisker_maps(img, style["color"], cfg["bar_color"], half) if style else (aw, ab)
        top, bot = (cap_for(m, *maps, blank, sgn, cap_half=half) for sgn in (-1, +1))
        caps += [(m["x"], c) for c in (top, bot) if c is not None]
        hi = ya + yb * top if top is not None else None
        lo = ya + yb * bot if bot is not None else None
        d = dt.date.fromordinal(int(round(xa + xb * m["x"])))
        rows.append({"model": name, "kind": kind, "date": d.isoformat(),
                     "date_exact": xa + xb * m["x"],
                     "aeci": ya + yb * m["y"], "ci_low": lo, "ci_high": hi,
                     "px": (m["x"], m["y"]), "r": m["r"], "rms": m["rms"], "rays": m["rays"],
                     })
    if debug:
        dbg = Image.open(os.path.join(base_dir, cfg["image"])).convert("RGB")
        dr = ImageDraw.Draw(dbg)
        for r in rows:
            x, y = r["px"]
            dr.ellipse([x - r["r"], y - r["r"], x + r["r"], y + r["r"]], outline=(255, 0, 0))
            dr.line([x - 3, y, x + 3, y], fill=(255, 0, 0)); dr.line([x, y - 3, x, y + 3], fill=(255, 0, 0))
        for cx, cy in caps:
            dr.line([cx - 7, cy, cx + 7, cy], fill=(0, 200, 0))
        dbg.save(debug)
    return rows, {"y_resid_max": float(np.abs(yres).max()), "x_resid_max_days": float(np.abs(xres).max()),
                  "px_per_point": abs(1 / yb), "px_per_day": 1 / xb}


# ── self-test on synthetic charts with known truth ──────────────────────────
def synth(seed, path, S=8):
    """Draw a chart in the same style at 8x and downsample (true anti-aliasing).
    Returns the config and the ground truth."""
    rng = np.random.default_rng(seed)
    W, H = 1400, 900
    big = Image.new("RGB", (W * S, H * S), "white")
    d = ImageDraw.Draw(big)
    box = [120, 120, 1350, 820]
    vmin, vmax = 110.0, 200.0
    t0, t1 = dt.date(2024, 1, 1).toordinal(), dt.date(2027, 1, 1).toordinal()
    X = lambda t: (box[0] + 40 + (t - t0) / (t1 - t0) * (box[2] - box[0] - 80)) * S
    Y = lambda v: (box[3] - (v - vmin) / (vmax - vmin) * (box[3] - box[1])) * S
    grid_vals = list(range(120, 201, 10))
    for v in grid_vals:
        d.line([box[0] * S, Y(v), box[2] * S, Y(v)], fill=(227, 226, 221), width=int(1.3 * S))
    ax_y = (box[3] + 8) * S
    d.line([box[0] * S, ax_y, box[2] * S, ax_y], fill=(102, 102, 100), width=int(1.8 * S))
    tick_dates = [dt.date(y, m, 1) for y in (2024, 2025, 2026) for m in (1, 4, 7, 10)] + [dt.date(2027, 1, 1)]
    tick_dates = [t for t in tick_dates if t0 <= t.toordinal() <= t1]
    for t in tick_dates:
        x = X(t.toordinal())
        d.line([x, ax_y, x, ax_y + 8 * S], fill=(102, 102, 100), width=int(1.6 * S))
    cols = [(115, 114, 108), (240, 140, 176), (194, 24, 91), (237, 161, 0), (235, 104, 52),
            (11, 78, 162), (86, 180, 233), (0, 158, 115)]
    n = 18
    ts = np.sort(rng.uniform(t0 + 30, t1 - 30, n))
    # force some overlapping neighbours, like the real chart's cluster
    for k in (5, 11, 15):  # 12-20 days = 13-22 px apart, like the real chart's cluster
        ts[k + 1] = ts[k] + rng.uniform(12, 20)
    vs = np.clip(120 + (ts - t0) / (t1 - t0) * 65 + rng.normal(0, 2.5, n), 115, 195)
    for k in (5, 11, 15):
        vs[k + 1] = vs[k] + rng.uniform(-1.6, 1.6)
    # keep every pair >= 13 px apart (the real chart's tightest pair is ~15 px);
    # closer than that a marker can be hidden outright, which no method recovers
    pxy = lambda i: (ts[i] / (t1 - t0) * (box[2] - box[0] - 80),
                     vs[i] / (vmax - vmin) * (box[3] - box[1]))
    for _ in range(200):
        bad = [(i, j) for i in range(n) for j in range(i + 1, n)
               if math.dist(pxy(i), pxy(j)) < 13 or abs(pxy(i)[0] - pxy(j)[0]) < 4]
        if not bad:
            break
        for i, j in bad:
            vs[j] += rng.choice([-1, 1]) * 1.0
            if abs(pxy(i)[0] - pxy(j)[0]) < 4:
                ts[j] += 5
    kinds = ["hollow" if rng.uniform() < 0.25 else "filled" for _ in range(n)]
    truth = []
    R = 9.6
    # trend line under everything
    d.line([X(t0), Y(118), X(t1), Y(190)], fill=(224, 90, 135), width=int(4.2 * S))
    for t, v, k in zip(ts, vs, kinds):
        lo, hi = v - rng.uniform(3, 9), v + rng.uniform(3, 9)
        x = X(t)
        d.line([x, Y(lo), x, Y(hi)], fill=(185, 183, 174), width=int(1.3 * S))
        for e in (lo, hi):
            d.line([x - 5.5 * S, Y(e), x + 5.5 * S, Y(e)], fill=(185, 183, 174), width=int(1.3 * S))
        bl, bh = v - rng.uniform(1, 4), v + rng.uniform(1, 4)
        d.line([x, Y(bl), x, Y(bh)], fill=(189, 184, 236), width=int(5 * S))
        truth.append({"t": t, "v": v, "kind": k, "lo": lo, "hi": hi})
    for i, (t, v, k) in enumerate(zip(ts, vs, kinds)):
        x, y = X(t), Y(v)
        col = cols[i % len(cols)] if k == "filled" else (255, 255, 255)
        d.ellipse([x - (R + 1.2) * S, y - (R + 1.2) * S, x + (R + 1.2) * S, y + (R + 1.2) * S], fill="white")
        if k == "filled":
            d.ellipse([x - R * S, y - R * S, x + R * S, y + R * S], fill=col)
        else:
            d.ellipse([x - R * S, y - R * S, x + R * S, y + R * S], fill=(115, 114, 108))
            d.ellipse([x - (R - 2.6) * S, y - (R - 2.6) * S, x + (R - 2.6) * S, y + (R - 2.6) * S], fill="white")
    small = big.resize((W, H), Image.BOX)
    small.save(path)
    cfg = {"image": os.path.basename(path), "plot_box": box,
           "y_gridlines": grid_vals, "x_ticks": [t.isoformat() for t in tick_dates],
           "grid_color": [227, 226, 221], "axis_color": [102, 102, 100],
           "whisker_color": [185, 183, 174], "ring_color": [115, 114, 108],
           "bar_color": [189, 184, 236],
           "fill_colors": [list(c) for c in cols], "marker_radius": 9.6, "ring_width": 2.6,
           "markers": [[f"m{i}", k] for i, k in enumerate(kinds)]}
    return cfg, truth


def selftest(n=6):
    import tempfile
    worst_v = worst_t = worst_ci = 0.0
    with tempfile.TemporaryDirectory() as tmp:
        for seed in range(n):
            p = os.path.join(tmp, f"synth{seed}.png")
            cfg, truth = synth(seed, p)
            try:
                rows, cal = digitize(cfg, tmp, quiet=True)
            except RuntimeError as e:
                print(f"seed {seed}: FAILED - {str(e).splitlines()[0]}")
                worst_v = float("inf")
                continue
            ev = [abs(r["aeci"] - t["v"]) for r, t in zip(rows, truth)]
            et = [abs(r["date_exact"] - t["t"]) for r, t in zip(rows, truth)]
            ec = [abs(r[k] - t[k2]) for r, t in zip(rows, truth)
                  for k, k2 in (("ci_low", "lo"), ("ci_high", "hi")) if r[k] is not None]
            miss = sum(r[k] is None for r in rows for k in ("ci_low", "ci_high"))
            print(f"seed {seed}: {len(rows)} markers; max |value err| {max(ev):.3f} pts, "
                  f"max |date err| {max(et):.2f} d, max |CI err| {max(ec):.3f} pts, CI ends missing {miss}")
            worst_v, worst_t, worst_ci = max(worst_v, max(ev)), max(worst_t, max(et)), max(worst_ci, max(ec))
    print(f"WORST over {n} charts: value {worst_v:.3f} pts, date {worst_t:.2f} days, CI end {worst_ci:.3f} pts")
    return worst_v < 0.1 and worst_t < 1.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config", nargs="?")
    ap.add_argument("--debug", help="write an overlay PNG of the fitted circles and caps")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--csv", action="store_true", help="print model,aeci,ci_low,ci_high,date rows")
    args = ap.parse_args()
    if args.selftest:
        sys.exit(0 if selftest() else 1)
    cfg = json.load(open(args.config))
    rows, cal = digitize(cfg, os.path.dirname(os.path.abspath(args.config)), args.debug)
    f = lambda v: "" if v is None else f"{v:.2f}"
    if args.csv:
        print("model,aeci,ci_low,ci_high,date")
        for r in rows:
            print(f"{r['model']},{r['aeci']:.2f},{f(r['ci_low'])},{f(r['ci_high'])},{r['date']}")
        return
    print(f"{'model':28} {'kind':6} {'date':10} {'AECI':>7} {'CI low':>7} {'CI high':>7}  {'r px':>5} {'rms':>5} rays")
    for r in rows:
        print(f"{r['model']:28} {r['kind']:6} {r['date']:10} {r['aeci']:7.2f} {f(r['ci_low']):>7} {f(r['ci_high']):>7}"
              f"  {r['r']:5.2f} {r['rms']:5.2f} {r['rays']}")


if __name__ == "__main__":
    main()
