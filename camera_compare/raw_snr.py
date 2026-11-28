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


def photon_transfer(sp: np.ndarray, ok: np.ndarray) -> Optional[Tuple[float, float]]:
    """Fit var = K*mean + c on superpixels. Returns (K DN/e-, c DN^2), or None if
    the scene has too little brightness range for a fit."""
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
        return None
    k, c = np.polyfit(xs, ys, 1)
    return (float(k), float(c)) if k > 0 else None


def binned_stats(sp: np.ndarray, sp_ok: np.ndarray, out_w: int, out_h: int):
    """Mean, variance (DN) and validity of each output pixel, summing over its area.
    Summing variances (rather than resampling frames) gives the noise of a true
    area sum even when the scale factor is not an integer."""
    ok = resample(sp_ok.astype(float), out_w, out_h) >= resample(np.ones(sp_ok.shape), out_w, out_h) - 1e-6
    mean = resample(sp.mean(axis=0), out_w, out_h)[ok]
    var = resample(sp.var(axis=0, ddof=1), out_w, out_h)[ok]
    return mean, var, ok


def analyse(name: str, frames: np.ndarray, sat: float, crop: Optional[Tuple[int, int, int, int]],
            out_size: Tuple[int, int], dark: Optional[np.ndarray],
            region: Optional[Tuple[int, int, int, int]] = None) -> Dict:
    n = len(frames)
    saturated = (frames >= sat).any(axis=0)

    # even out global flicker between frames (LED torches, mains lighting)
    totals = frames.reshape(n, -1).sum(axis=1)
    flicker = totals.std(ddof=1) / totals.mean() * 100
    frames = frames * (totals.mean() / totals)[:, None, None]

    full = frames.mean(axis=0)
    if region is not None:  # region is in full raw coordinates; make it relative to the crop
        rx, ry, rw, rh = region
        if crop is not None:
            rx, ry = rx - crop[0], ry - crop[1]
        region_rel = (rx, ry, rw, rh)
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
    fit = photon_transfer(sp, sp_ok)
    if fit is None:
        print(f"WARNING {name}: too little brightness range in the frame for a photon transfer "
              "fit, so no electron figures; SNR is still valid", file=sys.stderr)
        k, c = float("nan"), 0.0
    else:
        k, c = fit
    if dark is not None:
        read_dn = np.sqrt(superpixel(dark).var(axis=0, ddof=1).mean() / 4)
        read_src = "dark frames"
    else:
        read_dn = np.sqrt(max(c, 0) / 4)
        read_src = "PTC intercept"

    out_w, out_h = out_size
    mean, var, ok = binned_stats(sp, sp_ok, out_w, out_h)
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

    reg = None
    if region is not None:
        # bin the region at the same scale as the full output image
        scale_x, scale_y = sp.shape[2] / out_w, sp.shape[1] / out_h
        rx, ry, rw, rh = (v // 2 for v in region_rel)
        if rx < 0 or ry < 0 or rx + rw > sp.shape[2] or ry + rh > sp.shape[1]:
            sys.exit(f"{name}: --region lies outside the (cropped) image")
        rsp, rok = sp[:, ry:ry + rh, rx:rx + rw], sp_ok[ry:ry + rh, rx:rx + rw]
        rout = (max(1, round(rw / scale_x)), max(1, round(rh / scale_y)))
        # re-scale so each output pixel has exactly the full image's output pixel area
        rmean, rvar, _ = binned_stats(rsp, rok, *rout)
        area_fix = (rw * rh / (rout[0] * rout[1])) / (scale_x * scale_y)
        rmean, rvar = rmean / area_fix, rvar / area_fix
        rsnr = rmean / np.sqrt(np.maximum(rvar, 1e-12))
        one = resample(rsp[0], *rout) / area_fix  # a single frame, to show its noise
        reg = dict(box=region, out=rout, pixels=len(rmean), dn=float(np.median(rmean)), frame=one,
                   electrons=float(np.median(rmean) / k), snr=float(np.median(rsnr)))

    return dict(name=name, frames=n, raw=(raw_w, raw_h), out=(out_w, out_h), region=reg, full=full,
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
        g = r["region"]
        if g:
            print(f"  region {g['box']}: {g['pixels']} output pixels")
            print(f"    signal  {g['electrons']:.0f} e- per output pixel  ({g['dn']:.0f} DN)")
            print(f"    SNR     {g['snr']:.1f} per output pixel")
    regs = [r for r in results if r["region"]]
    if len(regs) > 1:
        print("\nSame region in each camera (higher is better):")
        print(f"  {'camera':>10} {'e-/out px':>10} {'SNR':>7}")
        for r in regs:
            print(f"  {r['name']:>10} {r['region']['electrons']:>10.0f} {r['region']['snr']:>7.1f}")
        best = max(regs, key=lambda r: r["region"]["snr"])
        for r in regs:
            if r is not best:
                ratio = best["region"]["snr"] / r["region"]["snr"]
                print(f"  {best['name']} has {ratio:.2f}x the SNR of {r['name']}"
                      f" (equivalent to {ratio ** 2:.1f}x the light, if shot-noise limited)")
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


def show_regions(results, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    has_reg = any(r["region"] for r in results)
    fig, axes = plt.subplots(2 if has_reg else 1, len(results), figsize=(6 * len(results), 9 if has_reg else 4.5),
                             squeeze=False)
    for ax, r in zip(axes[1] if has_reg else [], results):
        # one frame of the region at output scale, scaled to the same mid-grey and the
        # same display gamma for every camera: differences left are noise, not exposure
        if r["region"]:
            f = r["region"]["frame"]
            ax.imshow(np.clip(f / np.median(f) * 0.18, 0, 1) ** (1 / 2.2), cmap="gray", vmin=0, vmax=1,
                      interpolation="nearest")
            ax.set_title(f"{r['name']} region, one frame, equal brightness (SNR {r['region']['snr']:.1f})")
        ax.axis("off")
    for ax, r in zip(axes[0], results):
        img = np.clip(r["full"] / np.percentile(r["full"], 99.5), 0, 1) ** (1 / 2.2)  # display only
        ax.imshow(img, cmap="gray")
        if r["region"]:
            x, y, w, h = r["region"]["box"]
            ax.add_patch(Rectangle((x, y), w, h, fill=False, ec="red", lw=1.5))
        ax.set_title(f"{r['name']} (raw pixel coordinates)")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    print(f"region picture saved to {path}")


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
    # region: same signal/SNR as the full-frame pixels at the same brightness
    flat = np.full((600, 800), 400.0)
    frames = np.stack([(rng.poisson(flat) + rng.normal(0, read_true, flat.shape)) * k_true
                       for _ in range(10)])
    g = analyse("flat", frames, 1e9, None, (320, 240), None, (100, 100, 200, 150))["region"]
    expected_e = 400 * 6.25
    assert abs(g["snr"] / (expected_e / np.sqrt(expected_e + 6.25 * 9)) - 1) < 0.1, g
    print("\nselftest passed")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cams", nargs="*", help="NAME=GLOB of DNG files, one per camera")
    ap.add_argument("--crop", action="append", help="NAME=x,y,w,h raw-pixel crop (field of view used)")
    ap.add_argument("--region", action="append",
                    help="NAME=x,y,w,h raw-pixel box (full-sensor coordinates) of the same object in each camera")
    ap.add_argument("--show-regions", help="save a picture of each camera's raw frame with its region marked to this PNG")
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
    regions = {k: tuple(int(x) for x in v.split(",")) for k, v in parse_pairs(args.region, "--region").items()}
    out_size = tuple(int(x) for x in args.out_size.lower().split("x"))

    results = []
    for name, pattern in cams.items():
        frames, sat = load_stack(pattern)
        dark = load_stack(darks[name])[0] if name in darks else None
        black, white = LEVELS[pattern]
        print(f"{name}: black level {black:.0f}, white level {white:.0f}", file=sys.stderr)
        results.append(analyse(name, frames, sat, crops.get(name), out_size, dark, regions.get(name)))
    report(results)
    if args.show_regions:
        show_regions(results, args.show_regions)
    if args.plot:
        plot(results, args.plot)


if __name__ == "__main__":
    main()
