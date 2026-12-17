#!/usr/bin/env python3
"""Build seamlessly tileable 1200x600 ruled stationery paper texture for the ending letter."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

PAPER_SRC = Path("/Users/yangyusong/Documents/after-the-rooftop/game/images/editorial/ed_a_paper_white.png")
OUT_PNG = Path("/Users/yangyusong/Documents/after-the-rooftop/game/images/ui/ending_letter_paper.png")
PREVIEW_PNG = Path(
    "/Users/yangyusong/.gemini/antigravity/brain/aa11ee48-2dd1-4343-bfa5-fb49ed6ebbb0/"
    "scratch/mm_debug/preview_letter_paper.png"
)

W, H = 1200, 600
LINE_STEP = 60  # Matches ~31px font + line spacing cleanly across 10 ruled rows per tile


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(e1 - e0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def main():
    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    PREVIEW_PNG.parent.mkdir(parents=True, exist_ok=True)

    src = Image.open(PAPER_SRC).convert("RGB")
    sw, sh = src.size  # 1920 x 1080
    x0 = (sw - W) // 2
    crop = np.array(src.crop((x0, 100, x0 + W, 100 + H + 72)), dtype=np.float32)

    # Make 600px vertical loop seamless using 72px overlap crossfade
    overlap = 72
    tile = crop[:H].copy()
    w_blend = smoothstep(0.0, float(overlap - 1), np.arange(overlap, dtype=np.float32))[:, None, None]
    tile[:overlap] = crop[H:H + overlap] * (1.0 - w_blend) + tile[:overlap] * w_blend

    # Warm cream letter-paper tint (#F9F4EA ~ 249, 244, 234) while keeping fine paper grain
    mean_v = tile.mean(axis=(0, 1), keepdims=True)
    delta = tile - mean_v
    tile = np.array([[[249.0, 244.0, 234.0]]], dtype=np.float32) + delta * 1.15

    # Subtle vertical paper edge shading (left/right 28px soft bevel)
    xx = np.arange(W, dtype=np.float32)[None, :, None]
    edge_l = smoothstep(0.0, 28.0, xx)
    edge_r = smoothstep(0.0, 28.0, (W - 1) - xx)
    edge_shade = 0.93 + 0.07 * np.minimum(edge_l, edge_r)
    tile = tile * edge_shade

    # Ruled stationery lines every 60px (at y=59, 119, ..., 599) + faint left/right margin silence
    yy = np.arange(H, dtype=np.float32)[:, None]
    line_color = np.array([184.0, 196.0, 210.0], dtype=np.float32)[None, None, :]
    horiz_margin = smoothstep(46.0, 78.0, xx[:, :, 0]) * smoothstep(46.0, 78.0, (W - 1) - xx[:, :, 0])

    for k in range(1, H // LINE_STEP + 1):
        ly = k * LINE_STEP - 1.0
        dist = np.abs(yy - ly)
        # Soft 1.6px anti-aliased ink rule
        rule_a = np.clip(1.0 - dist / 1.15, 0.0, 1.0) * 0.56 * horiz_margin
        tile = tile * (1.0 - rule_a[:, :, None]) + line_color * rule_a[:, :, None]

    # Left subtle vertical notebook margin accent (thin pale coral-grey rule at x=92)
    dist_vx = np.abs(xx[:, :, 0] - 92.0)
    v_rule_a = np.clip(1.0 - dist_vx / 1.0, 0.0, 1.0) * 0.22
    v_col = np.array([208.0, 178.0, 174.0], dtype=np.float32)[None, None, :]
    tile = tile * (1.0 - v_rule_a[:, :, None]) + v_col * v_rule_a[:, :, None]

    out_img = Image.fromarray(np.clip(tile, 0, 255).astype(np.uint8), mode="RGB")
    out_img.save(OUT_PNG, optimize=True)
    out_img.save(PREVIEW_PNG)
    print(f"Saved {OUT_PNG} ({out_img.size})")


if __name__ == "__main__":
    main()
