#!/usr/bin/env python3
"""Second-pass standee measurements: QR outline box, yellow chip, amenity icon
grid (connected components), contact rows. All output as fractions."""
import numpy as np
from PIL import Image
import cv2

RAW = "/Users/anilkandpal/Downloads/TyagI pg standee (2).png"
FINAL = "/Users/anilkandpal/Downloads/TyagI pg standee.png"
raw = np.array(Image.open(RAW).convert("RGB")).astype(int)
fin = np.array(Image.open(FINAL).convert("RGB")).astype(int)
H, W = raw.shape[:2]
fr = lambda x, d: round(x / d, 4)

# --- QR outline box: search only around the known QR diff square (y 3589-4334) ---
r, g, b = raw[:,:,0], raw[:,:,1], raw[:,:,2]
stroke = (b - r > 25) & (b - g > 15) & (r < 160) & (b > 90)
reg = np.zeros_like(stroke); reg[3350:4600, 900:2000] = True
ys, xs = np.where(stroke & reg)
print(f"QR outline: x {xs.min()}-{xs.max()}  y {ys.min()}-{ys.max()}")
print(f"  fractions x0={fr(xs.min(),W)} y0={fr(ys.min(),H)} x1={fr(xs.max(),W)} y1={fr(ys.max(),H)}")

# --- yellow chip box (raw) ---
yellow = (r > 220) & (g > 180) & (b < 170)
ys, xs = np.where(yellow)
print(f"yellow chip: x {xs.min()}-{xs.max()}  y {ys.min()}-{ys.max()}")
print(f"  fractions x0={fr(xs.min(),W)} y0={fr(ys.min(),H)} x1={fr(xs.max(),W)} y1={fr(ys.max(),H)}")

# --- amenity icons: connected components of the diff inside the amenities panel ---
diff = (np.abs(raw - fin).sum(axis=2) > 40).astype(np.uint8)
panel = np.zeros_like(diff); panel[4800:5500, :] = 1
n, labels, stats, cents = cv2.connectedComponentsWithStats(diff * panel, connectivity=8)
comps = [(stats[i, cv2.CC_STAT_LEFT], stats[i, cv2.CC_STAT_TOP], stats[i, cv2.CC_STAT_WIDTH],
          stats[i, cv2.CC_STAT_HEIGHT], stats[i, cv2.CC_STAT_AREA]) for i in range(1, n)
         if stats[i, cv2.CC_STAT_AREA] > 800]
comps.sort(key=lambda c: (round(c[1] / 200), c[0]))
print(f"\namenity-region components ({len(comps)}):")
for x, y, w, h, a in comps:
    print(f"  x {x:>5} y {y:>5}  {w}x{h}  area {a}  cx={fr(x+w/2,W)} cy={fr(y+h/2,H)}")

# --- contact card rows: phone text row + address rows from diff ---
for tag, (y0, y1) in [("phone row", (5900, 6050)), ("address rows", (6100, 6450))]:
    sub = diff[y0:y1]
    ys2, xs2 = np.where(sub)
    if len(ys2):
        print(f"{tag}: x {xs2.min()}-{xs2.max()} y {y0+ys2.min()}-{y0+ys2.max()}  "
              f"(x0={fr(xs2.min(),W)} yC={fr((y0+ys2.min()+y0+ys2.max())/2,H)})")

# --- name/logo lockup zone in final: what colors? (to replicate text style) ---
zone = fin[217:1038, 175:893]
dark = zone[(zone.sum(axis=2) < 400)]
if len(dark):
    print(f"\nlockup dark-pixel mean RGB: {dark.mean(axis=0).round(0)}")
# tagline strip text color in final
strip = fin[5587:5660, 406:2476]
darks = strip[(strip.sum(axis=2) < 450)]
if len(darks):
    print(f"tagline text mean RGB: {darks.mean(axis=0).round(0)}")
# price text color
pz = fin[2743:2856, 1286:2614]
darkp = pz[(pz.sum(axis=2) < 450)]
print(f"price text mean RGB: {darkp.mean(axis=0).round(0) if len(darkp) else 'n/a'}")
# chip text color
cz = fin[2360:2504, 881:2031]
darkc = cz[(cz.sum(axis=2) < 450)]
print(f"chip text mean RGB: {darkc.mean(axis=0).round(0) if len(darkc) else 'n/a'}")
# phone/address text color
az = fin[6131:6396, 136:2744]
darka = az[(az.sum(axis=2) < 450)]
print(f"address text mean RGB: {darka.mean(axis=0).round(0) if len(darka) else 'n/a'}")
