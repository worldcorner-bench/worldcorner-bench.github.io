"""Make the white paper of a figure transparent, so it sits on the page's warm background.

usage:
  python scripts/white_to_alpha.py --mode diagram static/images/overall_pipeline.png ...
  python scripts/white_to_alpha.py --mode photo   static/images/examples/e1/good_1.png ...

Only pure white (every channel >= 251) is treated as paper. Light greys such as the 236-248 of the
BEV map renders are content and stay opaque.

  diagram  every white region of at least --min-area pixels turns transparent, including the
           insides of white cards and the paper between panels.
  photo    only white regions that touch the image border turn transparent (margins, header
           strips, the gaps between panels), so a white car or a blown-out sky inside a photo is
           never punched out.

A two-pixel fringe around each region gets GIMP-style colour-to-alpha against white, but only where
it is nearly grey: that keeps the antialiasing of text and lines clean on any background without
eating into light coloured fills. The file is rewritten in place as RGBA; a file with no white paper
(under 0.1% of its pixels) is left untouched.
"""
import argparse

import numpy as np
from PIL import Image
from scipy import ndimage

ap = argparse.ArgumentParser()
ap.add_argument("files", nargs="+")
ap.add_argument("--mode", choices=["diagram", "photo"], required=True)
ap.add_argument("--min-area", type=int, default=48)
ap.add_argument("--fringe", type=int, default=2)
args = ap.parse_args()

for path in args.files:
    im = Image.open(path).convert("RGBA")
    a = np.asarray(im).astype(np.float32)
    rgb, alpha = a[..., :3], a[..., 3] / 255.0

    white = (rgb >= 251).all(-1) & (alpha > 0.98)
    lab, n = ndimage.label(white)
    if args.mode == "diagram":
        sizes = ndimage.sum(white, lab, index=np.arange(1, n + 1))
        keep = np.zeros(n + 1, bool)
        keep[1:] = sizes >= args.min_area
    else:
        edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
        keep = np.zeros(n + 1, bool)
        keep[edge[edge > 0]] = True
    region = keep[lab]
    if region.mean() < 0.001:
        print(f"{path}: no white paper, left as it is")
        continue

    near = ndimage.binary_dilation(region, iterations=args.fringe) & ~region
    chroma = rgb.max(-1) - rgb.min(-1)
    fringe = near & (chroma < 14) & (alpha > 0.98)

    # colour-to-alpha against white: the least opacity that reproduces the pixel over white
    a_c2a = ((255.0 - rgb) / 255.0).max(-1)
    with np.errstate(divide="ignore", invalid="ignore"):
        col = 255.0 - (255.0 - rgb) / a_c2a[..., None]
    col = np.nan_to_num(col, nan=0.0).clip(0, 255)

    out_rgb = rgb.copy()
    out_a = alpha.copy()
    out_a[region] = 0.0
    out_rgb[region] = 0.0
    out_a[fringe] = a_c2a[fringe] * alpha[fringe]
    out_rgb[fringe] = col[fringe]

    out = np.dstack([out_rgb, out_a * 255.0]).round().clip(0, 255).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(path, optimize=True)
    print(f"{path}: {region.mean():.1%} transparent, {fringe.sum()} fringe px")
