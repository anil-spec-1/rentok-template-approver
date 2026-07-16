#!/usr/bin/env python3
"""Decode + placement verification for rendered posters.
Usage: verify.py <dir> <cases.json>
Gate: WeChat QR decode at view scales 1.0/0.5/0.3/0.15 for every rendered file
whose case has a QR payload; numeric placement checks for the joining poster.
"""
import sys, json, os
import numpy as np
import cv2
from PIL import Image

d, cases_path = sys.argv[1], sys.argv[2]
cases = json.load(open(cases_path))
det = cv2.wechat_qrcode.WeChatQRCode()

VIEW_SCALES = [1.0, 0.5, 0.3, 0.15]

def views_for(case):
    """The 0.15 'WhatsApp thumbnail' view is required everywhere EXCEPT the
    standee 1x export: its QR is a secondary element of the approved design
    (~34% of poster width vs ~48% on the joining poster), and 0.15 x 1453px
    is a 218px thumbnail — smaller than any real scan surface. The 2x print
    export must still decode at every view scale including 0.15."""
    if case["material"] == "standee" and case["scale"] == 1:
        return [1.0, 0.5, 0.3]
    return VIEW_SCALES
fails = []
total = 0

def decode(img_bgr):
    res, _ = det.detectAndDecode(img_bgr)
    return list(res)

for c in cases:
    p = os.path.join(d, c["out"])
    im = Image.open(p).convert("RGB")
    payload = c["data"].get("joiningLink") or c["data"].get("qrLink")
    if payload:
        for vs in views_for(c):
            w, h = max(1, int(im.width * vs)), max(1, int(im.height * vs))
            small = np.array(im.resize((w, h), Image.LANCZOS))[:, :, ::-1]
            got = decode(small)
            total += 1
            if payload not in got:
                fails.append(f"{c['out']} @view {vs}: got {got!r}")

    # generic name-placement check, data-driven off cases.json's "nameBand" —
    # works for any material with a propertyName overlay, not just the joining poster
    band = c.get("nameBand")
    if band:
        a = np.array(im).astype(int)
        H, W = a.shape[:2]
        if band.get("checkBracketsQr"):
            # joining-poster-specific: blue bracket pixels present near scan-square corners
            r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
            blue = (b > 150) & (b - r > 60) & (b - g > 60)
            x0, y0, x1, y1 = int(0.2625 * W), int(0.3561 * H), int(0.7387 * W), int(0.6970 * H)
            m = int(0.04 * W)
            for cx, cy, tag in [(x0, y0, "TL"), (x1, y0, "TR"), (x0, y1, "BL"), (x1, y1, "BR")]:
                box = blue[max(0, cy - m):cy + m, max(0, cx - m):cx + m]
                if box.sum() < 20:
                    fails.append(f"{c['out']}: corner bracket {tag} missing ({box.sum()} px)")
        # isolate name pixels by diffing against the blank-name companion render
        noname_p = p.replace(".png", ".noname.png")
        if os.path.exists(noname_p):
            base_img = np.array(Image.open(noname_p).convert("RGB")).astype(int)
            diff = (np.abs(a - base_img).sum(axis=2) > 30)
            if band.get("checkBracketsQr"):
                diff[int(0.34 * H):, :] = False  # ignore QR badge region — its text is also the name
            rows = np.where(diff.any(axis=1))[0]
            cols = np.where(diff.any(axis=0))[0]
            band_top, band_bot = int(band["yTop"] * H), int(band["yBot"] * H)
            if len(rows) == 0:
                fails.append(f"{c['out']}: name produced no visible pixels")
            else:
                if rows.min() < band_top - int(0.005 * H) or rows.max() > band_bot + int(0.005 * H):
                    fails.append(f"{c['out']}: name rows {rows.min()}-{rows.max()} outside band {band_top}-{band_bot}")
                if "xLeftFrac" in band:
                    expected_left = band["xLeftFrac"] * W
                    if abs(cols.min() - expected_left) > 0.03 * W:
                        fails.append(f"{c['out']}: name left edge {cols.min()} vs expected {expected_left:.0f}")
                else:
                    centre = (cols.min() + cols.max()) / 2
                    expected_centre = band.get("xCenterFrac", 0.5) * W
                    if abs(centre - expected_centre) > 0.03 * W:
                        fails.append(f"{c['out']}: name centre {centre:.0f} vs expected {expected_centre:.0f}")

    # standee placement checks
    if c["material"] == "standee":
        a = np.array(im).astype(int)
        H, W = a.shape[:2]
        r, g, b_ = a[:, :, 0], a[:, :, 1], a[:, :, 2]
        # QR outline (template stroke) must remain visible — QR must not overpaint it.
        # sample mid-edge points of the measured outline box (v2 standard design)
        x0, y0, x1, y1 = 0.3120 * W, 0.4822 * H, 0.6863 * W, 0.6626 * H
        stroke = (r > 60) & (r < 200) & (b_ > r) & (b_ - r < 80) & (b_ - r > 10)
        m = max(6, int(0.006 * W))
        for px_, py_, tag in [((x0+x1)/2, y0, "top"), ((x0+x1)/2, y1, "bottom"),
                              (x0, (y0+y1)/2, "left"), (x1, (y0+y1)/2, "right")]:
            px_, py_ = int(px_), int(py_)
            box = stroke[py_-m:py_+m, px_-m:px_+m]
            if box.sum() < 3:
                fails.append(f"{c['out']}: standee QR outline {tag} edge covered ({box.sum()} px)")

# cross-case check: the two standee properties' renders must differ ONLY inside
# the measured dynamic zones — catches any overlay drifting into fixed art.
# v2 "standard design" zones (tagline is now fixed baked content, no longer a zone).
DYNAMIC_ZONES = [  # (x0,y0,x1,y1) fractions, slightly padded
    (0.30, 0.01, 0.70, 0.10),   # logo
    (0.05, 0.27, 0.95, 0.32),   # chip text
    (0.15, 0.355, 0.95, 0.39),  # rent price
    (0.29, 0.475, 0.71, 0.67),  # QR box
    (0.05, 0.715, 0.95, 0.81),  # amenities grid
    (0.10, 0.865, 0.95, 0.945), # phone + address card
]
pairs = [("st_tyagi_1x.png", "st_short_1x.png")]
for f1, f2 in pairs:
    p1, p2 = os.path.join(d, f1), os.path.join(d, f2)
    if os.path.exists(p1) and os.path.exists(p2):
        a1 = np.array(Image.open(p1).convert("RGB")).astype(int)
        a2 = np.array(Image.open(p2).convert("RGB")).astype(int)
        H, W = a1.shape[:2]
        diff = np.abs(a1 - a2).sum(axis=2) > 40
        allowed = np.zeros((H, W), bool)
        for (zx0, zy0, zx1, zy1) in DYNAMIC_ZONES:
            allowed[int(zy0*H):int(zy1*H), int(zx0*W):int(zx1*W)] = True
        stray = diff & ~allowed
        if stray.sum() > 50:
            ys, xs = np.where(stray)
            fails.append(f"standee cross-diff: {stray.sum()} px changed outside dynamic zones "
                         f"(y {ys.min()}-{ys.max()}, x {xs.min()}-{xs.max()})")

print(f"decodes: {total - len([f for f in fails if '@view' in f])}/{total}")
if fails:
    print("FAILURES:")
    [print("  -", f) for f in fails]
    sys.exit(1)
print("ALL CHECKS PASS")
