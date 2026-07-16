#!/usr/bin/env python3
"""Extract amenity icon glyphs (alpha-masked, tinted brand blue) from the
populated standee final, and produce the standee template JPEG embed.
Outputs a JS snippet with base64 constants."""
import numpy as np
from PIL import Image
import base64, io, os

FINAL = "/Users/anilkandpal/Downloads/TyagI pg standee.png"
RAW = "/Users/anilkandpal/Downloads/TyagI pg standee (2).png"
OUT = os.path.join(os.path.dirname(__file__), "assets")
os.makedirs(OUT, exist_ok=True)

fin = Image.open(FINAL).convert("RGB")
a = np.array(fin).astype(float)

# icon boxes measured from connected components (x0, y0, x1, y1) with margin
ICONS = {
    "wifi":         (545, 4880, 730, 5030),
    "ac":           (1370, 4880, 1535, 5030),
    "meals":        (2165, 4880, 2370, 5030),
    "housekeeping": (535, 5170, 720, 5325),
    "washroom":     (1360, 5170, 1545, 5325),
    "power":        (2190, 5185, 2370, 5320),
}
BLUE = np.array([31, 73, 224])  # #1F49E0 brand blue tint

js = []
for name, (x0, y0, x1, y1) in ICONS.items():
    crop = a[y0:y1, x0:x1]
    # alpha from how far the pixel is from the light panel background;
    # glyphs are saturated blue, bg is near-white (g channel ~240 vs glyph ~73)
    gch = crop[:, :, 1]
    bg = np.percentile(gch, 95)
    alpha = np.clip((bg - gch) / (bg - 60), 0, 1)
    rgba = np.zeros((*gch.shape, 4), np.uint8)
    rgba[:, :, 0], rgba[:, :, 1], rgba[:, :, 2] = BLUE
    rgba[:, :, 3] = (alpha * 255).astype(np.uint8)
    # trim to alpha bounding box
    ys, xs = np.where(alpha > 0.05)
    im = Image.fromarray(rgba[ys.min():ys.max()+1, xs.min():xs.max()+1])
    buf = io.BytesIO(); im.save(buf, "PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode()
    im.save(os.path.join(OUT, f"icon_{name}.png"))
    print(f"{name}: {im.size[0]}x{im.size[1]}  {len(b64)//1024}KB b64")
    js.append(f'  {name}: "data:image/png;base64,{b64}",')

with open(os.path.join(OUT, "icons.js"), "w") as f:
    f.write("const ICONS_STANDEE = {\n" + "\n".join(js) + "\n};\n")
print("icons.js written,", os.path.getsize(os.path.join(OUT, 'icons.js'))//1024, "KB")

# ---- standee template embed: full-res JPEG q80 ----
raw = Image.open(RAW).convert("RGB")
for q in (80, 75):
    buf = io.BytesIO(); raw.save(buf, "JPEG", quality=q)
    print(f"standee JPEG q{q} at {raw.size}: {buf.tell()//1024}KB "
          f"(b64 ~{buf.tell()*4//3//1024}KB)")
buf = io.BytesIO(); raw.save(buf, "JPEG", quality=80)
b64 = base64.b64encode(buf.getvalue()).decode()
with open(os.path.join(OUT, "tpl_standee.js"), "w") as f:
    f.write(f'const TPL_STANDEE = "data:image/jpeg;base64,{b64}";\n')
print("tpl_standee.js written,", os.path.getsize(os.path.join(OUT, 'tpl_standee.js'))//1024, "KB")
