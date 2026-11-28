#!/usr/bin/env python3
"""Compare low-light performance of cameras from stacks of raw DNG files.

Works on the raw sensor data, so gamma, denoise and tuning files play no part.
For each camera it takes a stack of frames of the same static scene and:

  1. subtracts the black level, discards saturated pixels and evens out
     frame-to-frame brightness flicker (reported as a percentage)
  2. sums each 2x2 Bayer cell into one superpixel
  3. fits a photon transfer curve (temporal variance vs mean) to get the
     conversion gain K in DN per electron, and the read noise
  4. optionally crops to the field of view actually used, then sums signal and
     noise over the area of each output pixel (default 640x480)
  5. reports SNR = mean / temporal std per output pixel, and the signal in
     electrons, across the brightness range of the scene

Signal in electrons does not depend on the gain setting, so it can be compared
between sensors directly.

Usage:
  raw_snr.py B0444='frog/loc1_*.dng' B0568='cm5/loc1_*.dng' \
      --crop B0444=240,0,1440,1080 \
      [--dark B0444='frog/dark_*.dng' --dark B0568='cm5/dark_*.dng'] \
      [--out-size 640x480] [--plot loc1.png]

Requires numpy and rawpy (pip install rawpy); matplotlib for --plot.
"""
import argparse
import glob
import sys
from typing import Dict, Optional, Tuple

import numpy as np

PERCENTILES = (5, 10, 25, 50, 75, 90)
LEVELS: Dict[str, Tuple[float, float]] = {}


def load_stack(pattern: str) -> Tuple[np.ndarray, float]:
    """Return (frames, saturation_level): black-subtracted float frames N x H x W."""
    global LEVELS
    import rawpy
    paths = sorted(glob.glob(pattern))
    if len(paths) < 2:
        sys.exit(f"need at least 2 DNG files for {pattern!r}, found {len(paths)}")
    frames = []
    sat = None
    for p in paths:
        with rawpy.imread(p) as r:
            raw = r.raw_image_visible.astype(np.float64)
            black = np.asarray(r.black_level_per_channel, float)[r.raw_colors_visible]
            frames.append(raw - black)
            level = r.white_level - black.max()
            sat = level if sat is None else min(sat, level)
            LEVELS[pattern] = (float(black.min()), float(r.white_level))
    return np.stack(frames), 0.98 * sat


def superpixel(a: np.ndarray) -> np.ndarray:
    """Sum 2x2 cells of the last two axes (crops to even size)."""
    h, w = a.shape[-2] // 2 * 2, a.shape[-1] // 2 * 2
    a = a[..., :h, :w]
    return a[..., 0::2, 0::2] + a[..., 1::2, 0::2] + a[..., 0::2, 1::2] + a[..., 1::2, 1::2]


def area_matrix(n_in: int, n_out: int) -> np.ndarray:
    """n_out x n_in matrix whose rows sum the area of input pixels under each output pixel."""
    out_edges = np.linspace(0, n_in, n_out + 1)
    in_edges = np.arange(n_in + 1)
    overlap = (np.minimum(out_edges[1:, None], in_edges[None, 1:])
               - np.maximum(out_edges[:-1, None], in_edges[None, :-1]))
    return np.clip(overlap, 0, None)


def resample(a: np.ndarray, out_w: int, out_h: int) -> np.ndarray:
    """Area-integrate the last two axes down to out_h x out_w (sums, not averages)."""
    wy = area_matrix(a.shape[-2], out_h)
    wx = area_matrix(a.shape[-1], out_w)
    return wy @ a @ wx.T


def photon_transfer(sp: np.ndarray, ok: np.ndarray) -> Tuple[float, float]:
    """Fit var = K*mean + c on superpixels. Returns (K DN/e-, c DN^2)."""
    mean = sp.mean(axis=0)[ok]
    var = sp.var(axis=0, ddof=1)[ok]
    lo, hi = np.percentile(mean, [1, 99])
    edges = np.linspace(lo, hi, 41)
    idx = np.digitize(mean, edges)
    xs, ys = [], []
    for i in range(1, len(edges)):
        sel = idx == i
        if sel.sum() > 50:
            xs.append(mean[sel].mean())
            ys.append(var[sel].mean())
    if len(xs) < 5:
        sys.exit("scene has too little brightness range for a photon transfer fit")
    k, c = np.polyfit(xs, ys, 1)
    return float(k), float(c)


def analyse(name: str, frames: np.ndarray, sat: float, crop: Optional[Tuple[int, int, int, int]],
            out_size: Tuple[int, int], dark: Optional[np.ndarray]) -> Dict:
    n = len(frames)
    saturated = (frames >= sat).any(axis=0)

    # even out global flicker between frames (LED torches, mains lighting)
    totals = frames.reshape(n, -1).sum(axis=1)
    flicker = totals.std(ddof=1) / totals.mean() * 100
    frames = frames * (totals.mean() / totals)[:, None, None]

    if crop is not None:
        x, y, w, h = crop
        frames = frames[:, y:y + h, x:x + w]
        saturated = saturated[y:y + h, x:x + w]
        if dark is not None:
            dark = dark[:, y:y + h, x:x + w]
    raw_h, raw_w = frames.shape[1:]
    if abs(raw_w / raw_h - out_size[0] / out_size[1]) > 0.02:
        print(f"WARNING {name}: raw area {raw_w}x{raw_h} has a different aspect ratio from the "
              f"output {out_size[0]}x{out_size[1]}; did you mean to --crop it?", file=sys.stderr)

    sp = superpixel(frames)
    sp_ok = superpixel(saturated.astype(float)) == 0
    k, c = photon_transfer(sp, sp_ok)
    if dark is not None:
        read_dn = np.sqrt(superpixel(dark).var(axis=0, ddof=1).mean() / 4)
        read_src = "dark frames"
    else:
        read_dn = np.sqrt(max(c, 0) / 4)
        read_src = "PTC intercept"

    out_w, out_h = out_size
    # Sum signal and variance over each output pixel's area. Summing variances
    # (rather than resampling frames) gives the noise of a true area sum even when
    # the scale factor is not an integer, so both cameras are treated alike.
    ok = resample(sp_ok.astype(float), out_w, out_h) >= resample(np.ones(sp_ok.shape), out_w, out_h) - 1e-6
    mean = resample(sp.mean(axis=0), out_w, out_h)[ok]
    var = resample(sp.var(axis=0, ddof=1), out_w, out_h)[ok]
    snr = mean / np.sqrt(np.maximum(var, 1e-12))
    electrons = mean / k

    order = np.argsort(mean)
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    pct = rank / len(order) * 100

    rows = []
    for p in PERCENTILES:
        sel = np.abs(pct - p) < 2.5
        rows.append((p, float(np.median(electrons[sel])), float(np.median(snr[sel]))))

    return dict(name=name, frames=n, raw=(raw_w, raw_h), out=(out_w, out_h),
                k=k, read_e=read_dn / k, read_src=read_src, flicker=flicker,
                saturated=100 * (1 - ok.mean()), rows=rows,
                electrons=electrons, snr=snr, pct=pct)


def report(results):
    for r in results:
        print(f"\n== {r['name']} ==  {r['frames']} frames, raw {r['raw'][0]}x{r['raw'][1]}"
              f" -> {r['out'][0]}x{r['out'][1]}")
        print(f"  conversion gain K  {r['k']:.4f} DN/e-  ({1 / r['k']:.2f} e-/DN)")
        print(f"  read noise         {r['read_e']:.2f} e- per raw pixel ({r['read_src']})")
        print(f"  frame flicker      {r['flicker']:.2f} %  (removed before analysis)")
        print(f"  saturated output   {r['saturated']:.2f} % of pixels (excluded)")
        print("  brightness pct   signal e-/out px     SNR")
        for p, e, s in r["rows"]:
            print(f"  {p:>13}%   {e:>16.0f}   {s:>7.1f}")
    if len(results) > 1:
        print("\nSNR at the same scene brightness percentile (higher is better):")
        names = [r["name"] for r in results]
        print("  pct  " + "".join(f"{n:>12}" for n in names))
        for i, p in enumerate(PERCENTILES):
            print(f"  {p:>3}% " + "".join(f"{r['rows'][i][2]:>12.1f}" for r in results))


def plot(results, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.5))
    for r in results:
        order = np.argsort(r["pct"])
        step = max(1, len(order) // 4000)
        sel = order[::step]
        a1.scatter(r["electrons"][sel], r["snr"][sel], s=2, alpha=0.3, label=r["name"])
        a2.plot([p for p, _, _ in r["rows"]], [s for _, _, s in r["rows"]], "o-", label=r["name"])
    xs = np.logspace(0, 5, 50)
    a1.plot(xs, np.sqrt(xs), "k--", lw=0.8, label="shot-noise limit")
    a1.set(xscale="log", yscale="log", xlabel="signal per output pixel (e-)", ylabel="SNR",
           title="SNR vs light collected")
    a2.set(xlabel="scene brightness percentile", ylabel="SNR", title="SNR across the scene")
    for a in (a1, a2):
        a.grid(True, which="both", alpha=0.3)
        a.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    print(f"\nplot saved to {path}")


def parse_pairs(items, what):
    out = {}
    for item in items or []:
        if "=" not in item:
            sys.exit(f"{what} must be NAME=VALUE, got {item!r}")
        k, v = item.split("=", 1)
        out[k] = v
    return out


def selftest():
    """Synthetic check: known K and read noise should be recovered."""
    rng = np.random.default_rng(0)
    h, w = 600, 800
    scene = np.tile(np.linspace(5, 3000, w), (h, 1))  # electrons per raw pixel
    k_true, read_true = 0.5, 3.0
    frames = np.stack([(rng.poisson(scene) + rng.normal(0, read_true, scene.shape)) * k_true
                       for _ in range(10)])
    r = analyse("synthetic", frames, 1e9, None, (320, 240), None)
    report([r])
    assert abs(r["k"] / k_true - 1) < 0.05, r["k"]
    assert abs(r["read_e"] / read_true - 1) < 0.25, r["read_e"]
    # each output pixel integrates 1.25 x 1.25 superpixels = 6.25 raw pixels
    e_mid, snr_mid = r["rows"][3][1:]
    assert abs(e_mid / (np.median(scene) * 6.25) - 1) < 0.05, e_mid
    expected = e_mid / np.sqrt(e_mid + 6.25 * read_true ** 2)
    assert abs(snr_mid / expected - 1) < 0.1, (snr_mid, expected)
    print("\nselftest passed")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cams", nargs="*", help="NAME=GLOB of DNG files, one per camera")
    ap.add_argument("--crop", action="append", help="NAME=x,y,w,h raw-pixel crop (field of view used)")
    ap.add_argument("--dark", action="append", help="NAME=GLOB of lens-covered DNGs at the same settings")
    ap.add_argument("--out-size", default="640x480", help="output resolution to compare at")
    ap.add_argument("--plot", help="save comparison plot to this PNG")
    ap.add_argument("--selftest", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.cams:
        ap.error("give at least one NAME=GLOB")
    cams = parse_pairs(args.cams, "camera")
    crops = {k: tuple(int(x) for x in v.split(",")) for k, v in parse_pairs(args.crop, "--crop").items()}
    darks = parse_pairs(args.dark, "--dark")
    out_size = tuple(int(x) for x in args.out_size.lower().split("x"))

    results = []
    for name, pattern in cams.items():
        frames, sat = load_stack(pattern)
        dark = load_stack(darks[name])[0] if name in darks else None
        black, white = LEVELS[pattern]
        print(f"{name}: black level {black:.0f}, white level {white:.0f}", file=sys.stderr)
        results.append(analyse(name, frames, sat, crops.get(name), out_size, dark))
    report(results)
    if args.plot:
        plot(results, args.plot)


if __name__ == "__main__":
    main()
