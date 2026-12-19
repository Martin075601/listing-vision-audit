#!/usr/bin/env python3
"""
listing-vision-audit — Step 1: 100% Deterministic Optical & Pixel Compliance Audit.

Zero LLM guessing. Uses corner-seeded flood-fill background segmentation (handles
Amazon CDN auto-cropped `_AC_SL1500_` images accurately!) to inspect every hero image for:
  1. Pure-white background compliance (corner flood-fill RGB >= 245)
  2. Foreground area & bounding-box fill ratio
  3. Hover-zoom resolution readiness (max(W, H) >= 1000px)
  4. Square aspect ratio & tight-crop margin check

Usage:
  uvx --from pillow --with numpy python optical_audit.py data/public_tumbler_50_listings.csv --out outputs/optical_audit.json
"""
import argparse
import csv
import json
from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image


def audit_image_pixels(img_path: Path) -> dict:
    with Image.open(img_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        # Downsample copy for fast exact corner-seeded flood-fill
        scale = min(1.0, 320.0 / max(w, h))
        sw, sh = max(32, int(round(w * scale))), max(32, int(round(h * scale)))
        small = np.asarray(rgb.resize((sw, sh), Image.Resampling.BILINEAR), dtype=np.uint8)

    # 1. Inspect the 4 corner patches (6% x 6% each) for pure-white studio background
    cw, ch = max(4, int(sw * 0.06)), max(4, int(sh * 0.06))
    corners = [
        small[:ch, :cw],
        small[:ch, sw - cw :],
        small[sh - ch :, :cw],
        small[sh - ch :, sw - cw :],
    ]
    corner_white_ratios = [
        float(((c[:, :, 0] >= 244) & (c[:, :, 1] >= 244) & (c[:, :, 2] >= 244)).mean())
        for c in corners
    ]
    white_corners_count = sum(1 for r in corner_white_ratios if r >= 0.85)
    # Amazon pure-white studio hero images have at least 2 clean pure-white corners (usually 3-4)
    white_bg_pass = white_corners_count >= 2

    # 2. Corner-seeded BFS flood-fill of near-white background pixels
    is_white = (small[:, :, 0] >= 242) & (small[:, :, 1] >= 242) & (small[:, :, 2] >= 242)
    bg_mask = np.zeros((sh, sw), dtype=bool)
    q = deque()
    for (sy, sx) in [(0, 0), (0, sw - 1), (sh - 1, 0), (sh - 1, sw - 1)]:
        if is_white[sy, sx] and not bg_mask[sy, sx]:
            bg_mask[sy, sx] = True
            q.append((sy, sx))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < sh and 0 <= nx < sw and not bg_mask[ny, nx] and is_white[ny, nx]:
                bg_mask[ny, nx] = True
                q.append((ny, nx))

    fg = ~bg_mask
    fg_area_ratio = float(fg.mean())
    ys, xs = np.where(fg)
    if len(xs) > 20:
        x1, x2 = int(xs.min()), int(xs.max())
        y1, y2 = int(ys.min()), int(ys.max())
        bbox_w_ratio = (x2 - x1 + 1) / sw
        bbox_h_ratio = (y2 - y1 + 1) / sh
        longest_fill = max(bbox_w_ratio, bbox_h_ratio)
        bbox_norm = [round(x1 / sw, 4), round(y1 / sh, 4), round(x2 / sw, 4), round(y2 / sh, 4)]
    else:
        bbox_w_ratio = bbox_h_ratio = longest_fill = 0.0
        bbox_norm = [0.0, 0.0, 1.0, 1.0]

    zoom_ready = max(w, h) >= 1000
    square_ratio = round(min(w, h) / max(w, h), 3)
    # Amazon recommends 1:1 square or near-square (ratio >= 0.85) and >= 85% longest side
    fill_pass_85 = (longest_fill >= 0.85) if white_bg_pass else False
    underfilled = white_bg_pass and (fg_area_ratio < 0.30 or longest_fill < 0.85)

    return {
        "width": w,
        "height": h,
        "zoom_ready": zoom_ready,
        "square_ratio": square_ratio,
        "white_corners_count": white_corners_count,
        "white_bg_pass": white_bg_pass,
        "fg_area_ratio": round(fg_area_ratio, 4),
        "longest_fill_ratio": round(longest_fill, 4),
        "fill_pass_85": fill_pass_85,
        "underfilled": underfilled,
        "bbox_norm": bbox_norm,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path")
    ap.add_argument("--out", default="outputs/optical_audit.json")
    args = ap.parse_args()

    csv_path = Path(args.csv_path).resolve()
    base_dir = csv_path.parent.parent
    results = []
    with csv_path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            img_p = base_dir / row["local_image"]
            metrics = audit_image_pixels(img_p)
            results.append({
                "item_id": row["item_id"],
                "parent_asin": row["parent_asin"],
                "local_image": row["local_image"],
                **metrics,
            })

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    n = len(results)
    wb_fail = sum(1 for r in results if not r["white_bg_pass"])
    zoom_fail = sum(1 for r in results if not r["zoom_ready"])
    under_fail = sum(1 for r in results if r["underfilled"])
    non_sq = sum(1 for r in results if r["square_ratio"] < 0.85)
    print(f"[optical-v2] Audited {n}/{n} hero images -> {out_path}")
    print(f"  non_white_bg={wb_fail}/{n} ({wb_fail/n*100:.1f}%) | low_res<1000px={zoom_fail}/{n} ({zoom_fail/n*100:.1f}%) | underfilled={under_fail}/{n} ({under_fail/n*100:.1f}%) | non_square(<0.85)={non_sq}/{n} ({non_sq/n*100:.1f}%)")


if __name__ == "__main__":
    main()
