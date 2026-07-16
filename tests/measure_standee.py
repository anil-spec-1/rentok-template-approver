#!/usr/bin/env python3
"""Measure standee overlay zones by diffing the raw template against the
populated final (same dimensions), plus color masks for the QR outline box.
Outputs fractions of W/H for the registry entry."""
import numpy as np
from PIL import Image
import sys

RAW = "/Users/anilkandpal/Downloads/TyagI pg standee (2).png"
FINAL = "/Users/anilkandpal/Downloads/TyagI pg standee.png"

raw = np.array(Image.open(RAW).convert("RGB")).astype(int)
fin = np.array(Image.open(FINAL).convert("RGB")).astype(int)
H, W = raw.shape[:2]
print(f"dims: {W}x{H}  (raw vs final match: {raw.shape == fin.shape})")

diff = np.abs(raw - fin).sum(axis=2) > 40

def boxes_from_rows(mask, min_gap=40, min_rows=10):
    """split diff mask into horizontal bands separated by clean gaps"""
    rows = np.where(mask.any(axis=1))[0]
    if not len(rows):
        return []
    bands, start, prev = [], rows[0], rows[0]
    for r in rows[1:]:
        if r - prev > min_gap:
            bands.append((start, prev)); start = r
        prev = r
    bands.append((start, prev))
    out = []
    for (r0, r1) in bands:
        if r1 - r0 < min_rows: continue
        sub = mask[r0:r1+1]
        cols = np.where(sub.any(axis=0))[0]
        out.append(dict(y0=r0, y1=r1, x0=int(cols.min()), x1=int(cols.max()),
                        frac=dict(x0=round(cols.min()/W,4), y0=round(r0/H,4),
                                  x1=round(cols.max()/W,4), y1=round(r1/H,4))))
    return out

print("\n== diff bands (dynamic content zones, top to bottom) ==")
for b in boxes_from_rows(diff):
    h_px = b['y1']-b['y0']; w_px = b['x1']-b['x0']
    print(f"y {b['y0']:>5}-{b['y1']:>5}  x {b['x0']:>5}-{b['x1']:>5}  ({w_px}x{h_px})  fr {b['frac']}")

# QR outline box in the RAW: thin dark-blue rounded-rect on near-white area.
# search the vertical band around "Scan To Book Your Bed"
print("\n== QR outline box (raw color mask) ==")
r, g, b_ = raw[:,:,0], raw[:,:,1], raw[:,:,2]
# outline color: mid-blue/navy stroke on white bg
stroke = (b_ > 90) & (b_ < 220) & (b_ - r > 30) & (b_ - g > 20) & (r < 150)
# restrict to middle half of the poster vertically to avoid header/footer graphics
zone = np.zeros_like(stroke); zone[int(0.30*H):int(0.75*H), int(0.15*W):int(0.85*W)] = True
sm = stroke & zone
ys, xs = np.where(sm)
if len(ys):
    print(f"stroke pixels: {len(ys)}  y {ys.min()}-{ys.max()}  x {xs.min()}-{xs.max()}")
    print(f"fractions: x0={xs.min()/W:.4f} y0={ys.min()/H:.4f} x1={xs.max()/W:.4f} y1={ys.max()/H:.4f}")
else:
    print("no stroke found — inspect colors")
