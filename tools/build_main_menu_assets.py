#!/usr/bin/env python3
"""Generate 2880x1620 Retina layered main menu artwork, native PSD layer-driven
hair/collar/tie/skirt motion mask, neutral scrim, micro dust sprite, tactile editorial
key sweeps, and 35mm film strip for《二手时间 - After the Rooftop》.
"""
import struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage


SRC_PSD = Path("/Users/yangyusong/Downloads/爱灯插画 (1).psd")
GAME_DIR = Path("/Users/yangyusong/Documents/after-the-rooftop/game")
OUT_DIR = GAME_DIR / "images" / "main_menu"
DEBUG_DIR = Path(
    "/Users/yangyusong/.gemini/antigravity/brain/aa11ee48-2dd1-4343-bfa5-fb49ed6ebbb0/"
    "scratch/mm_debug"
)

W, H = 2880, 1620

BG_LAYER_IDS = (0, 3, 4, 5, 6, 12)
PROTECT_IDS = {15, 23, 25, 27, 38, 40, 44, 47, 48, 52, 54, 55, 56, 59}
ANON_HAIR_IDS = {42, 51}
TOMORI_HAIR_IDS = {30, 61}
ANON_TIE_IDS = {35}
ANON_COLLAR_SKIRT_IDS = {36}
TOMORI_CLOTH_IDS = {17, 19, 21, 60}


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / max(edge1 - edge0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def decode_packbits(data: bytes, expected_len: int) -> bytes:
    out = bytearray()
    i = 0
    n = len(data)
    while i < n and len(out) < expected_len:
        hdr = data[i]
        i += 1
        if hdr < 128:
            cnt = hdr + 1
            out.extend(data[i:i + cnt])
            i += cnt
        elif hdr > 128:
            cnt = 257 - hdr
            out.extend(bytes([data[i]]) * cnt)
            i += 1
    return bytes(out[:expected_len])


def read_psd_channel(f, w: int, h: int, clen: int):
    start = f.tell()
    if w <= 0 or h <= 0 or clen < 2:
        f.seek(start + clen)
        return None
    comp = struct.unpack(">H", f.read(2))[0]
    if comp == 0:
        raw = f.read(w * h)
        arr = np.frombuffer(raw, dtype=np.uint8).reshape((h, w))
    elif comp == 1:
        row_lens = struct.unpack(f">{h}H", f.read(2 * h))
        rows = [decode_packbits(f.read(rl), w) for rl in row_lens]
        arr = np.frombuffer(b"".join(rows), dtype=np.uint8).reshape((h, w))
    else:
        arr = None
    f.seek(start + clen)
    return arr


def load_psd_data():
    """Load merged 7K composite downsampled to 2880x1620 plus selected 7K PSD layers."""
    comp_rgb = np.array(
        Image.open(SRC_PSD).convert("RGB").resize((W, H), Image.Resampling.LANCZOS),
        dtype=np.float32,
    )

    needed_ids = (
        set(BG_LAYER_IDS)
        | PROTECT_IDS
        | ANON_HAIR_IDS
        | TOMORI_HAIR_IDS
        | ANON_TIE_IDS
        | ANON_COLLAR_SKIRT_IDS
        | TOMORI_CLOTH_IDS
    )

    with open(SRC_PSD, "rb") as f:
        sig, ver, res, ch, H_src, W_src, depth, cm = struct.unpack(">4sH6sHIIHH", f.read(26))
        f.seek(struct.unpack(">I", f.read(4))[0], 1)
        f.seek(struct.unpack(">I", f.read(4))[0], 1)
        lm_len = struct.unpack(">I", f.read(4))[0]
        layer_info_len = struct.unpack(">I", f.read(4))[0]
        layer_count = abs(struct.unpack(">h", f.read(2))[0])

        records = []
        for idx in range(layer_count):
            top, left, bottom, right, num_ch = struct.unpack(">iiiiH", f.read(18))
            ch_info = [struct.unpack(">hI", f.read(6)) for _ in range(num_ch)]
            bsig, bkey, op, clip, flags, filler, extra_len = struct.unpack(">4s4sBBBBI", f.read(16))
            extra_start = f.tell()
            f.seek(struct.unpack(">I", f.read(4))[0], 1)
            f.seek(struct.unpack(">I", f.read(4))[0], 1)
            nlen = struct.unpack(">B", f.read(1))[0]
            f.seek(nlen + (4 - ((nlen + 1) % 4)) % 4, 1)
            f.seek(extra_start + extra_len)
            records.append({
                "idx": idx,
                "top": top,
                "left": left,
                "bottom": bottom,
                "right": right,
                "ch_info": ch_info,
                "blend": bkey.decode("ascii", "replace"),
                "op": op / 255.0,
                "clip": clip,
                "vis": not (flags & 2),
            })

        bg_canvas = np.full((H, W, 3), 255.0, dtype=np.float32)
        char_alpha = np.zeros((H, W), dtype=np.float32)
        masks = {
            "protect": np.zeros((H, W), dtype=np.float32),
            "anon_hair": np.zeros((H, W), dtype=np.float32),
            "tomori_hair": np.zeros((H, W), dtype=np.float32),
            "anon_tie": np.zeros((H, W), dtype=np.float32),
            "anon_cloth": np.zeros((H, W), dtype=np.float32),
            "tomori_cloth": np.zeros((H, W), dtype=np.float32),
        }

        sx = W / float(W_src)
        sy = H / float(H_src)

        for rec in records:
            idx = rec["idx"]
            lw = rec["right"] - rec["left"]
            lh = rec["bottom"] - rec["top"]
            is_bg = idx in BG_LAYER_IDS and rec["vis"]
            is_char = (15 <= idx <= 62) and rec["vis"] and (rec["clip"] == 0)
            is_mask = (idx in needed_ids) and rec["vis"]
            need_rgb = is_bg

            if not (is_bg or is_char or is_mask) or lw <= 0 or lh <= 0:
                for _, clen in rec["ch_info"]:
                    f.seek(clen, 1)
                continue

            ch_data = {}
            for cid, clen in rec["ch_info"]:
                if cid == -1 or (need_rgb and cid in (0, 1, 2)):
                    ch_data[cid] = read_psd_channel(f, lw, lh, clen)
                else:
                    f.seek(clen, 1)

            x0 = max(0, rec["left"])
            y0 = max(0, rec["top"])
            x1 = min(W_src, rec["right"])
            y1 = min(H_src, rec["bottom"])
            if x1 <= x0 or y1 <= y0:
                continue

            dx0 = max(0, int(round(x0 * sx)))
            dy0 = max(0, int(round(y0 * sy)))
            dx1 = min(W, int(round(x1 * sx)))
            dy1 = min(H, int(round(y1 * sy)))
            dw, dh = dx1 - dx0, dy1 - dy0
            if dw <= 0 or dh <= 0:
                continue

            cx0, cy0 = x0 - rec["left"], y0 - rec["top"]
            cx1, cy1 = x1 - rec["left"], y1 - rec["top"]

            if -1 in ch_data and ch_data[-1] is not None:
                a_pil = Image.fromarray(ch_data[-1][cy0:cy1, cx0:cx1], mode="L").resize(
                    (dw, dh), Image.Resampling.BILINEAR
                )
                a_patch = np.array(a_pil, dtype=np.float32) / 255.0
            else:
                a_patch = np.ones((dh, dw), dtype=np.float32)

            if is_bg and all(c in ch_data and ch_data[c] is not None for c in (0, 1, 2)):
                rgb_src = np.stack([
                    ch_data[0][cy0:cy1, cx0:cx1],
                    ch_data[1][cy0:cy1, cx0:cx1],
                    ch_data[2][cy0:cy1, cx0:cx1],
                ], axis=-1)
                rgb_pil = Image.fromarray(rgb_src, mode="RGB").resize(
                    (dw, dh), Image.Resampling.BILINEAR
                )
                rgb_patch = np.array(rgb_pil, dtype=np.float32)
                ea = (a_patch * rec["op"])[:, :, None]
                if rec["blend"] == "lite":
                    bg_canvas[dy0:dy1, dx0:dx1] = (
                        bg_canvas[dy0:dy1, dx0:dx1] * (1.0 - ea)
                        + np.maximum(bg_canvas[dy0:dy1, dx0:dx1], rgb_patch) * ea
                    )
                else:
                    bg_canvas[dy0:dy1, dx0:dx1] = (
                        bg_canvas[dy0:dy1, dx0:dx1] * (1.0 - ea) + rgb_patch * ea
                    )

            eff_a = a_patch * rec["op"]
            if is_char:
                char_alpha[dy0:dy1, dx0:dx1] = np.maximum(char_alpha[dy0:dy1, dx0:dx1], eff_a)

            if idx in PROTECT_IDS and rec["vis"]:
                masks["protect"][dy0:dy1, dx0:dx1] = np.maximum(masks["protect"][dy0:dy1, dx0:dx1], eff_a)
            if idx in ANON_HAIR_IDS and rec["vis"]:
                masks["anon_hair"][dy0:dy1, dx0:dx1] = np.maximum(masks["anon_hair"][dy0:dy1, dx0:dx1], eff_a)
            if idx in TOMORI_HAIR_IDS and rec["vis"]:
                masks["tomori_hair"][dy0:dy1, dx0:dx1] = np.maximum(masks["tomori_hair"][dy0:dy1, dx0:dx1], eff_a)
            if idx in ANON_TIE_IDS and rec["vis"]:
                masks["anon_tie"][dy0:dy1, dx0:dx1] = np.maximum(masks["anon_tie"][dy0:dy1, dx0:dx1], eff_a)
            if idx in ANON_COLLAR_SKIRT_IDS and rec["vis"]:
                masks["anon_cloth"][dy0:dy1, dx0:dx1] = np.maximum(masks["anon_cloth"][dy0:dy1, dx0:dx1], eff_a)
            if idx in TOMORI_CLOTH_IDS and rec["vis"]:
                masks["tomori_cloth"][dy0:dy1, dx0:dx1] = np.maximum(masks["tomori_cloth"][dy0:dy1, dx0:dx1], eff_a)

    return comp_rgb, bg_canvas, char_alpha, masks


def clean_watermark_region(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Inpaint small bottom-right watermark corner cleanly using surrounding warm sunlit tones."""
    dist, idx = ndimage.distance_transform_edt(mask, return_indices=True)
    filled = rgb[idx[0], idx[1]].copy()
    blurred = np.stack([ndimage.gaussian_filter(filled[:, :, c], sigma=6.0) for c in range(3)], axis=-1)
    blend = smoothstep(0.0, 14.0, dist)[:, :, None]
    out = filled * (1.0 - 0.65 * blend) + blurred * (0.65 * blend)
    return np.where(mask[:, :, None], np.clip(out, 0, 255), rgb)


def build_calibrated_sea(comp_rgb: np.ndarray, raw_bg: np.ndarray, char_alpha: np.ndarray) -> Image.Image:
    """Calibrate native PSD sea layers (0,3,4,5,6,12) to final Photoshop grade via spatially-aware
    quadratic RGB+XY fit, blend cleanly outside character ink outlines, and remove watermark.
    """
    yy, xx = np.mgrid[0:H, 0:W]
    wm_mask = (xx >= int(0.888 * W)) & (yy >= int(0.935 * H))

    raw_clean = clean_watermark_region(raw_bg, wm_mask)

    nx_full = (xx / float(W)) * 2.0 - 1.0
    ny_full = (yy / float(H)) * 2.0 - 1.0

    # Sample strictly unoccluded pixels outside 12px dilation of characters & outside watermark
    char_dil_sample = ndimage.binary_dilation(char_alpha > 0.02, iterations=12)
    sample_ok = (~char_dil_sample) & (~wm_mask)
    sub_mask = sample_ok[::4, ::4]
    src_s = raw_clean[::4, ::4][sub_mask] / 255.0
    dst_s = comp_rgb[::4, ::4][sub_mask] / 255.0
    xs_s = nx_full[::4, ::4][sub_mask]
    ys_s = ny_full[::4, ::4][sub_mask]

    r, g, b = src_s[:, 0], src_s[:, 1], src_s[:, 2]
    X = np.column_stack([
        np.ones_like(r), r, g, b, r * r, g * g, b * b, r * g, g * b, b * r,
        xs_s, ys_s, xs_s * xs_s, ys_s * ys_s, xs_s * ys_s,
    ])
    coef, _, _, _ = np.linalg.lstsq(X, dst_s, rcond=None)

    rf = raw_clean[:, :, 0].ravel() / 255.0
    gf = raw_clean[:, :, 1].ravel() / 255.0
    bf = raw_clean[:, :, 2].ravel() / 255.0
    xf = nx_full.ravel()
    yf = ny_full.ravel()
    Xf = np.column_stack([
        np.ones_like(rf), rf, gf, bf, rf * rf, gf * gf, bf * bf, rf * gf, gf * bf, bf * rf,
        xf, yf, xf * xf, yf * yf, xf * yf,
    ])
    calib_bg = np.clip((Xf @ coef).reshape(H, W, 3) * 255.0, 0.0, 255.0)

    # Dilate 22px BEFORE sigma=8.0 feather so occluded == 1.000 over all dark ink outlines
    char_dil = ndimage.binary_dilation(char_alpha > 0.01, iterations=22).astype(np.float32)
    occluded = np.clip(ndimage.gaussian_filter(char_dil, sigma=8.0), 0.0, 1.0)
    sea = comp_rgb * (1.0 - occluded[:, :, None]) + calib_bg * occluded[:, :, None]

    # Clean watermark corner seamlessly with smooth radial fade
    calib_wm_clean = clean_watermark_region(sea, wm_mask)
    wm_soft = ndimage.gaussian_filter(wm_mask.astype(np.float32), sigma=8.0)[:, :, None]
    sea = sea * (1.0 - wm_soft) + calib_wm_clean * wm_soft

    return Image.fromarray(np.clip(sea, 0, 255).astype(np.uint8), mode="RGB")


def build_characters_rgba(comp_rgb: np.ndarray, char_alpha: np.ndarray) -> Image.Image:
    """Build pixel-sharp 2880x1620 RGBA characters using native 7K alpha union & pinhole cleanup."""
    alpha = np.clip(char_alpha, 0.0, 1.0).copy()

    # Fill tiny (< 80px^2) interior line-art pinholes while preserving hair/arm/finger gaps
    binary = alpha > 0.35
    inv = ~binary
    labeled, n_comp = ndimage.label(inv)
    if n_comp > 1:
        border_labels = set(labeled[0, :]) | set(labeled[-1, :]) | set(labeled[:, 0]) | set(labeled[:, -1])
        sizes = ndimage.sum(inv, labeled, range(1, n_comp + 1))
        fill_mask = np.zeros_like(binary)
        for lbl_id, sz in enumerate(sizes, 1):
            if lbl_id not in border_labels and sz < 80:
                fill_mask |= (labeled == lbl_id)
        alpha = np.where(fill_mask, 1.0, alpha)

    rgb = comp_rgb.copy()
    opaque = alpha > 0.88
    if opaque.any():
        _, nearest_idx = ndimage.distance_transform_edt(~opaque, return_indices=True)
        nearest_rgb = rgb[nearest_idx[0], nearest_idx[1]]
        fringe = (alpha > 0.01) & (alpha <= 0.88)
        blend = smoothstep(0.05, 0.88, alpha)[fringe, None]
        rgb[fringe] = rgb[fringe] * blend + nearest_rgb[fringe] * (1.0 - blend)

    out = np.zeros((H, W, 4), dtype=np.uint8)
    out[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")


def build_motion_mask(chars_rgba: Image.Image, masks: dict) -> Image.Image:
    """Build native PSD layer-driven 2880x1620 RGB wind weight/phase mask:
    R: Hair sway weight (Anon long flowing hair + Tomori short tips)
    G: Cloth weight (Anon chest tie + both collars/lapels + billowing skirts)
    B: Independent traveling phase per anatomical region (0..1)
    Protected zero core locks faces, eyes, mouths, necks, and joined hands to 0.0.
    """
    fg_alpha = np.array(chars_rgba)[:, :, 3] / 255.0
    fg = smoothstep(0.05, 0.35, fg_alpha)

    ny, nx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx /= float(W)
    ny /= float(H)

    def box_mask(x0, x1, y0, y1, pad=0.025):
        mx = smoothstep(x0 - pad, x0 + pad, nx) * (1.0 - smoothstep(x1 - pad, x1 + pad, nx))
        my = smoothstep(y0 - pad, y0 + pad, ny) * (1.0 - smoothstep(y1 - pad, y1 + pad, ny))
        return mx * my

    # 1. Strict protect mask from native face/eye/skin/hand layers + explicit eye/face/hands safety cores
    raw_protect = masks["protect"] > 0.15
    protect_dil = ndimage.binary_dilation(raw_protect, iterations=8).astype(np.float32)
    protect_soft = ndimage.gaussian_filter(protect_dil, sigma=14.0)

    # Extra hard locks over Tomori face, Anon face, and joined hands
    face_hands_core = np.maximum.reduce([
        box_mask(0.32, 0.42, 0.25, 0.43, pad=0.018),
        box_mask(0.50, 0.64, 0.25, 0.46, pad=0.018),
        box_mask(0.41, 0.55, 0.62, 0.87, pad=0.020),
    ])
    strict_protect = np.clip(np.maximum(protect_soft, face_hands_core), 0.0, 1.0)
    allow = 1.0 - strict_protect

    # 2. R channel: Hair sway from native layers
    anon_h_fg = smoothstep(0.10, 0.55, masks["anon_hair"])
    d_anon_root = np.hypot((nx - 0.555) * 1.35, ny - 0.25)
    anon_right_flow = box_mask(0.62, 1.00, 0.20, 0.80, pad=0.03) * smoothstep(0.14, 0.42, d_anon_root)
    anon_chest_tips = box_mask(0.44, 0.58, 0.46, 0.65, pad=0.02) * smoothstep(0.47, 0.62, ny) * 0.65
    anon_cheek_tips = box_mask(0.46, 0.52, 0.36, 0.52, pad=0.015) * 0.32
    anon_hair_w = anon_h_fg * np.maximum.reduce([anon_right_flow, anon_chest_tips, anon_cheek_tips]) * allow

    # Tomori short hair (layers 30, 61): protect eyes/forehead, animate outer cheek & nape strand tips (0.22..0.60)
    tomori_h_fg = smoothstep(0.10, 0.55, masks["tomori_hair"])
    d_tom_center = np.hypot((nx - 0.360) * 1.45, ny - 0.225)
    tomori_outer_tips = smoothstep(0.085, 0.165, d_tom_center) * smoothstep(0.15, 0.28, ny) * 0.62
    tomori_eye_lock = box_mask(0.32, 0.42, 0.24, 0.38, pad=0.015)
    tomori_hair_w = tomori_h_fg * tomori_outer_tips * (1.0 - tomori_eye_lock) * (1.0 - face_hands_core)

    hair_w = ndimage.gaussian_filter(np.maximum(anon_hair_w, tomori_hair_w), sigma=9.0) * (1.0 - face_hands_core) * fg

    # 3. G channel: Anon tie + Collars/Lapels + Billowing Skirts
    # 3a. Anon chest tie/ribbon (native layer 35): root y=0.54 -> 0.0, tip y=0.68 -> 0.90
    tie_fg = smoothstep(0.10, 0.55, masks["anon_tie"])
    tie_w = tie_fg * smoothstep(0.53, 0.68, ny) * 0.90

    # 3b. Anon collar/shoulder frills & right skirt (native layer 36)
    anon_c_fg = smoothstep(0.10, 0.55, masks["anon_cloth"])
    anon_collar_w = anon_c_fg * box_mask(0.51, 0.72, 0.43, 0.68, pad=0.02) * allow * 0.50
    anon_skirt_w = anon_c_fg * box_mask(0.66, 1.00, 0.60, 0.98, pad=0.03) * smoothstep(0.65, 0.94, nx) * 0.85

    # 3c. Tomori hood/collar/lapels & billowing white skirt (native layers 17, 19, 21, 60)
    tom_c_fg = smoothstep(0.10, 0.55, masks["tomori_cloth"])
    tom_collar_w = tom_c_fg * box_mask(0.20, 0.46, 0.38, 0.68, pad=0.025) * allow * 0.52
    tom_skirt_w = tom_c_fg * box_mask(0.03, 0.33, 0.44, 0.98, pad=0.03) * (1.0 - smoothstep(0.07, 0.33, nx)) * 0.86

    cloth_raw = np.maximum.reduce([tie_w, anon_collar_w, anon_skirt_w, tom_collar_w, tom_skirt_w])
    # Allow tie & collars near torso edge without smearing into strict face/hands core
    cloth_w = ndimage.gaussian_filter(cloth_raw, sigma=10.0) * (1.0 - face_hands_core) * fg
    hair_w *= (1.0 - face_hands_core)

    # 4. B channel: Distinct traveling wave phase per anatomical group so parts don't wobble identically
    p_anon_hair = np.clip((nx - 0.54) / 0.44, 0.0, 1.0)
    p_tomori_hair = 0.25 + np.clip(d_tom_center * 3.2, 0.0, 0.45)
    p_tie = 0.15 + np.clip((ny - 0.55) / 0.25, 0.0, 0.55)
    p_tom_collar = 0.42 + np.clip((0.46 - nx) / 0.26, 0.0, 0.35)
    p_anon_collar = 0.62 + np.clip((nx - 0.50) / 0.24, 0.0, 0.35)
    p_skirt_l = 0.08 + np.clip((0.32 - nx) / 0.28, 0.0, 0.80)
    p_skirt_r = 0.50 + np.clip((nx - 0.65) / 0.34, 0.0, 0.48)

    phase = (
        p_anon_hair * (anon_hair_w > 0.02) * 0.9
        + p_tomori_hair * (tomori_hair_w > 0.02) * 0.9
        + p_tie * (tie_w > 0.02) * 0.8
        + p_tom_collar * (tom_collar_w > 0.02) * 0.7
        + p_anon_collar * (anon_collar_w > 0.02) * 0.7
        + p_skirt_l * (tom_skirt_w > 0.02) * 0.8
        + p_skirt_r * (anon_skirt_w > 0.02) * 0.8
    )
    weight_sum = (
        (anon_hair_w > 0.02) * 0.9
        + (tomori_hair_w > 0.02) * 0.9
        + (tie_w > 0.02) * 0.8
        + (tom_collar_w > 0.02) * 0.7
        + (anon_collar_w > 0.02) * 0.7
        + (tom_skirt_w > 0.02) * 0.8
        + (anon_skirt_w > 0.02) * 0.8
    )
    phase = np.where(weight_sum > 0.01, phase / np.maximum(weight_sum, 1e-4), 0.35)
    phase = ndimage.gaussian_filter(np.clip(phase, 0.0, 1.0), sigma=8.0)

    out = np.zeros((H, W, 3), dtype=np.uint8)
    out[:, :, 0] = np.clip(hair_w * 255.0, 0, 255).astype(np.uint8)
    out[:, :, 1] = np.clip(cloth_w * 255.0, 0, 255).astype(np.uint8)
    out[:, :, 2] = np.clip(phase * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGB")


def build_scrim() -> Image.Image:
    """1920x1080 soft neutral warm-black corner scrim (#161212) behind typography zones."""
    sw, sh = 1920, 1080
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)

    dx_r = (xx - 1610.0) / 680.0
    dy_r = (yy - 880.0) / 390.0
    d_r = np.sqrt(dx_r * dx_r + dy_r * dy_r)
    a_r = (1.0 - smoothstep(0.10, 1.25, d_r)) * 0.38

    dx_l = (xx - 210.0) / 460.0
    dy_l = (yy - 810.0) / 370.0
    d_l = np.sqrt(dx_l * dx_l + dy_l * dy_l)
    a_l = (1.0 - smoothstep(0.12, 1.22, d_l)) * 0.36

    alpha = np.clip(np.maximum(a_r, a_l), 0.0, 1.0)
    arr = np.zeros((sh, sw, 4), dtype=np.uint8)
    arr[:, :, 0] = 0x16
    arr[:, :, 1] = 0x12
    arr[:, :, 2] = 0x12
    arr[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def build_dust_dot() -> Image.Image:
    sz = 64
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    r = np.sqrt(((xx - 31.5) / 30.0) ** 2 + ((yy - 31.5) / 30.0) ** 2)
    core = np.exp(-5.5 * r * r) * (1.0 - smoothstep(0.55, 1.0, r))
    halo = (1.0 - smoothstep(0.0, 1.0, r)) ** 2 * 0.45
    a = np.clip(core + halo, 0.0, 1.0)
    arr = np.zeros((sz, sz, 4), dtype=np.uint8)
    arr[:, :, 0] = 255
    arr[:, :, 1] = 244
    arr[:, :, 2] = 216
    arr[:, :, 3] = np.clip(a * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def build_button_texture(state: str) -> Image.Image:
    bw, bh = 480, 100
    if state == "idle":
        return Image.new("RGBA", (240, 50), (0, 0, 0, 0))

    rng = np.random.default_rng(100 + {"hover": 2, "selected": 3}[state])
    grain = rng.normal(0.0, 1.0, (bh, bw)).astype(np.float32)
    paper = 0.65 * ndimage.gaussian_filter(grain, sigma=(0.8, 3.0)) + 0.35 * grain
    paper = np.clip(paper * 4.0, -9.0, 9.0)

    arr = np.zeros((bh, bw, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)

    if state == "hover":
        feather = 1.0 - smoothstep(350.0, float(bw), xx)
        arr[:, :, 0] = 252.0 + paper * 0.35
        arr[:, :, 1] = 245.0 + paper * 0.40
        arr[:, :, 2] = 234.0 + paper * 0.45
        arr[:, :, 3] = 0.86 * 255.0 * feather
        v_soft = smoothstep(0.0, 3.0, yy) * (1.0 - smoothstep(float(bh - 3), float(bh), yy))
        arr[:, :, 3] *= v_soft
        arr[:, 0:6, 0] = 228.0
        arr[:, 0:6, 1] = 101.0
        arr[:, 0:6, 2] = 42.0
        arr[:, 0:6, 3] = 245.0

    elif state == "selected":
        feather = 1.0 - smoothstep(370.0, float(bw), xx)
        arr[:, :, 0] = 254.0 + paper * 0.30
        arr[:, :, 1] = 246.0 + paper * 0.35
        arr[:, :, 2] = 235.0 + paper * 0.40
        arr[:, :, 3] = 0.93 * 255.0 * feather
        v_soft = smoothstep(0.0, 2.0, yy) * (1.0 - smoothstep(float(bh - 2), float(bh), yy))
        arr[:, :, 3] *= v_soft
        arr[:, 0:8, 0] = 216.0
        arr[:, 0:8, 1] = 82.0
        arr[:, 0:8, 2] = 26.0
        arr[:, 0:8, 3] = 255.0

    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")
    return img.resize((240, 50), Image.Resampling.LANCZOS)


def build_film_strip(sea_img: Image.Image, chars_img: Image.Image) -> Image.Image:
    """Build seamless 1920x2160 RGB 35mm film strip from watermark-free 2880x1620 PSD layers."""
    fw, fh = 1920, 2160
    rail_w = 156
    bar_half = 38
    win_x0, win_x1 = rail_w, fw - rail_w
    win_w = win_x1 - win_x0
    win_h = 1080 - 2 * bar_half

    canvas = Image.new("RGB", (fw, fh), (11, 8, 8))

    comp_clean = sea_img.convert("RGBA")
    comp_clean.alpha_composite(chars_img)
    src_gate = comp_clean.convert("RGB").resize((win_w, win_h), Image.Resampling.LANCZOS)
    f1_arr = np.array(src_gate, dtype=np.float32)

    gy, gx = np.mgrid[0:win_h, 0:win_w].astype(np.float32)
    nx = (gx / float(win_w)) * 2.0 - 1.0
    ny = (gy / float(win_h)) * 2.0 - 1.0
    vig = 1.0 - 0.22 * (nx * nx + ny * ny)
    f1_arr[:, :, 0] = np.clip(f1_arr[:, :, 0] * 1.18 + 38.0, 0, 255) * vig
    f1_arr[:, :, 1] = np.clip(f1_arr[:, :, 1] * 0.96 + 14.0, 0, 255) * vig
    f1_arr[:, :, 2] = np.clip(f1_arr[:, :, 2] * 0.72 + 4.0, 0, 255) * vig
    f1_img = Image.fromarray(np.clip(f1_arr, 0, 255).astype(np.uint8), mode="RGB")

    f2_arr = np.zeros((win_h, win_w, 3), dtype=np.float32)
    t_lead = np.clip(gy / float(win_h), 0.0, 1.0)
    flare_wave = np.exp(-3.2 * t_lead * t_lead)
    f2_arr[:, :, 0] = 16.0 + 220.0 * flare_wave + 20.0 * (1.0 - abs(nx)) * flare_wave
    f2_arr[:, :, 1] = 11.0 + 102.0 * flare_wave
    f2_arr[:, :, 2] = 9.0 + 24.0 * flare_wave
    f2_img = Image.fromarray(np.clip(f2_arr, 0, 255).astype(np.uint8), mode="RGB")

    gate_mask = Image.new("L", (win_w, win_h), 0)
    ImageDraw.Draw(gate_mask).rounded_rectangle([0, 0, win_w - 1, win_h - 1], radius=16, fill=255)

    canvas.paste(f1_img, (win_x0, bar_half), gate_mask)
    canvas.paste(f2_img, (win_x0, 1080 + bar_half), gate_mask)

    rng = np.random.default_rng(773)
    arr = np.array(canvas, dtype=np.float32)
    arr += rng.normal(0.0, 3.0, (fh, fw, 1)).astype(np.float32)
    canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")

    draw = ImageDraw.Draw(canvas, "RGBA")
    hole_w, hole_h, hole_r = 38, 52, 8
    left_cx = rail_w // 2
    right_cx = fw - rail_w // 2
    for i in range(16):
        cy = int(round((i + 0.5) * (fh / 16.0)))
        for cx in (left_cx, right_cx):
            x0, y0 = cx - hole_w // 2, cy - hole_h // 2
            x1, y1 = cx + hole_w // 2, cy + hole_h // 2
            draw.rounded_rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], radius=hole_r + 1, outline=(196, 98, 44, 92), width=2)
            draw.rounded_rectangle([x0, y0, x1, y1], radius=hole_r, fill=(3, 2, 2, 255))

    f_edge = ImageFont.truetype(str(GAME_DIR / "fonts" / "HarmonyOS_Sans_SC_Thin.ttf"), 17)
    edge_marks = [
        (260, "24A"),
        (540, "KODAK 400"),
        (820, "25"),
        (1340, "25A"),
        (1620, "SAFETY FILM"),
        (1900, "26"),
    ]
    for ey, txt in edge_marks:
        draw.text((fw - rail_w + 18, ey), txt, font=f_edge, fill=(235, 132, 62, 108))

    return canvas


def build_debug_previews(chars_img, sea_img, mask_img, scrim_img, btn_hover, film_img):
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    cw, ch = 1280, 720

    # 1. Cutout preview on slate checkerboard
    checker = np.zeros((ch, cw, 3), dtype=np.uint8)
    yy, xx = np.mgrid[0:ch, 0:cw]
    tile = ((xx // 24 + yy // 24) % 2) == 0
    checker[tile] = [44, 52, 62]
    checker[~tile] = [30, 36, 44]
    bg_chk = Image.fromarray(checker, mode="RGB").convert("RGBA")
    fg_small = chars_img.resize((cw, ch), Image.Resampling.LANCZOS)
    bg_chk.alpha_composite(fg_small)
    bg_chk.convert("RGB").save(DEBUG_DIR / "preview_chars.png")

    # 2. Native PSD sea preview
    sea_img.resize((cw, ch), Image.Resampling.LANCZOS).save(DEBUG_DIR / "preview_sea.png")

    # 3. Motion mask overlay preview (red = hair, green = tie/collars/skirts)
    fg_arr = np.array(fg_small, dtype=np.float32)
    m_small = np.array(mask_img.resize((cw, ch), Image.Resampling.LANCZOS), dtype=np.float32)
    overlay = fg_arr[:, :, :3].copy()
    r_w = (m_small[:, :, 0] / 255.0)[:, :, None]
    g_w = (m_small[:, :, 1] / 255.0)[:, :, None]
    overlay = overlay * (1.0 - 0.70 * r_w) + np.array([255.0, 50.0, 50.0]) * (0.70 * r_w)
    overlay = overlay * (1.0 - 0.70 * g_w) + np.array([40.0, 235.0, 120.0]) * (0.70 * g_w)
    a = (fg_arr[:, :, 3] / 255.0)[:, :, None]
    vis = overlay * a + np.array([24.0, 24.0, 28.0]) * (1.0 - a)
    Image.fromarray(np.clip(vis, 0, 255).astype(np.uint8)).save(DEBUG_DIR / "preview_motion_overlay.png")

    # 4. Composite preview at 1920x1080 matching live viewport framing
    comp = sea_img.resize((1920, 1080), Image.Resampling.LANCZOS).convert("RGBA")
    comp.alpha_composite(chars_img.resize((1920, 1080), Image.Resampling.LANCZOS))
    comp.alpha_composite(scrim_img)

    draw = ImageDraw.Draw(comp)
    f_reg_26 = ImageFont.truetype(str(GAME_DIR / "fonts" / "ChillHuoSong_F_Regular.otf"), 26)
    f_reg_76 = ImageFont.truetype(str(GAME_DIR / "fonts" / "ChillHuoSong_F_Regular.otf"), 76)
    f_sg_24 = ImageFont.truetype(str(GAME_DIR / "fonts" / "ShangguSerif-Light.ttf"), 24)

    draw.line([(108, 654), (108, 942)], fill=(255, 246, 232, 89), width=1)
    for idx, (label, is_hov) in enumerate([("开始游戏", False), ("继续游戏", True), ("系统设置", False), ("关于作品", False), ("退出游戏", False)]):
        by = 645 + idx * (50 + 14)
        bx = 120 + (10 if is_hov else 0)
        if is_hov:
            comp.alpha_composite(btn_hover, (bx, by))
            draw.text((bx + 18, by + 11), label, font=f_reg_26, fill=(26, 19, 16, 255))
        else:
            draw.text((bx + 18, by + 13), label, font=f_reg_26, fill=(26, 18, 13, 196))
            draw.text((bx + 18, by + 11), label, font=f_reg_26, fill=(255, 251, 244, 255))

    rx = 1800
    sub = "Secondhand Time"
    sw = draw.textlength(sub, font=f_sg_24)
    draw.text((rx - sw, 932), sub, font=f_sg_24, fill=(28, 18, 12, 138))
    draw.text((rx - sw, 930), sub, font=f_sg_24, fill=(251, 235, 215, 255))
    title = "二手时间"
    tw = draw.textlength(title, font=f_reg_76)
    draw.text((rx - tw, 842), title, font=f_reg_76, fill=(28, 18, 12, 138))
    draw.text((rx - tw, 840), title, font=f_reg_76, fill=(255, 253, 248, 255))
    comp.convert("RGB").save(DEBUG_DIR / "preview_composite.png")

    film_img.resize((960, 1080), Image.Resampling.LANCZOS).save(DEBUG_DIR / "preview_film_strip.png")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    comp_rgb, raw_bg, char_alpha, masks = load_psd_data()

    sea_img = build_calibrated_sea(comp_rgb, raw_bg, char_alpha)
    sea_img.save(OUT_DIR / "main_menu_bg_sea.png")

    chars_img = build_characters_rgba(comp_rgb, char_alpha)
    chars_img.save(OUT_DIR / "main_menu_chars.png")

    mask_img = build_motion_mask(chars_img, masks)
    mask_img.save(OUT_DIR / "main_menu_motion_mask.png")

    scrim_img = build_scrim()
    scrim_img.save(OUT_DIR / "main_menu_scrim.png")

    dust_img = build_dust_dot()
    dust_img.save(OUT_DIR / "main_menu_dust_dot.png")

    btn_idle = build_button_texture("idle")
    btn_hover = build_button_texture("hover")
    btn_sel = build_button_texture("selected")
    btn_idle.save(OUT_DIR / "main_menu_key_idle.png")
    btn_hover.save(OUT_DIR / "main_menu_key_hover.png")
    btn_sel.save(OUT_DIR / "main_menu_key_selected.png")

    film_img = build_film_strip(sea_img, chars_img)
    film_img.save(OUT_DIR / "main_menu_film_strip.png")

    build_debug_previews(chars_img, sea_img, mask_img, scrim_img, btn_hover, film_img)
    print(f"Done generating {W}x{H} PSD-sourced main_menu assets in {OUT_DIR}")


if __name__ == "__main__":
    main()
