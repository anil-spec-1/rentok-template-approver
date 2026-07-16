# CLAUDE.md — RentOk Marketing Material Generator (Material Factory)

## What this project is

A self-serve, browser-based tool for the RentOk growth team: enter property details
once, generate print-ready branded marketing materials. Started as a single-purpose
**Joining QR Poster** generator; now a **material factory** — one HTML file, one tab
per material type, one shared property-detail form. Materials ship incrementally as
the designer delivers raw template files, one at a time.

Current deliverable: `rentok-qr-poster-generator.html` (single file, ~1.3 MB,
self-contained). Live materials: **Joining QR Poster**, **Premium Living Standee**.

Design docs (brief / design spec / pre-mortem) live in `docs/`. Read the design spec
(`docs/2026-07-13-material-factory-design.md`) before structural changes.

---

## The one rule that overrides everything else

**The official raw template image IS the background. It is never redrawn, restyled,
or "improved." We only overlay the variable content into measured zones.**

Why: v1 recreated the poster design in canvas code. It looked close; the client
rejected it — brand assets must be pixel-identical to the approved design files.
v2+ embeds the actual raw file as base64 and composites only dynamic elements.

Two practical corollaries:

1. If asked to "improve the design," the answer is a new raw file from the designer,
   not drawing. Only overlay-layer changes are in-code territory.
2. The reverse also holds: **we never erase baked-in content from a raw file.**
   If a "raw" template still contains a property logo or example text, it goes back
   to the designer for a clean re-export. Blank spaces in raws are good — they are
   the placement zones. Leftover content is the problem.

---

## Architecture (v3 — the material factory)

**Single HTML file, zero build step, zero backend.** Users are marketing/ops people;
"open file in browser" is the entire install. Environment constraints (do not
violate): external scripts only from `cdnjs.cloudflare.com` (currently
`qrcode-generator/1.4.4`); no `localStorage`/`sessionStorage` (unsupported in target
environment — all state in JS memory); no `<form>` submit patterns, plain onclick.

### Core model: materials are data, not code

- **`MATERIALS` registry** — one entry per material: label, embedded template
  constant, base coordinate space, export scales, which property fields it consumes,
  and an `overlays` array of measured placement specs (fractions of W/H only, never
  absolute pixels). Adding a material = one registry entry + one template script tag
  + regression checks. No new UI or form code.
- **`PROPERTY_FIELDS` schema** — the superset of property fields (name, link, chip
  text, rent line, amenities checklist, tagline, phone, address…). Drives the
  left-panel form (rebuilt per material), validation, and (planned) the CSV template.
  **Never rename a field id once shipped** — CSV compatibility.
  Property data is entered once (`propData`) and reused across every material tab.
- **`render(materialId, data, canvas, scale)`** — generic compositor: draw template,
  then run each overlay through `OVERLAY_KINDS`. Kinds so far: `text` (auto-shrink,
  optional wrap/solid color/weight — the joining poster's name logic generalized),
  `qr` (delegates to `drawQR`, untouched), `amenities` (icon + label grid). An
  `image` kind (logo upload) is specced but not built — first needed by the welcome
  standee.
- **Script-tag-per-blob**: each embedded template (`TEMPLATE_B64`, `TPL_STANDEE`) and
  the icon set (`ICONS_STANDEE`) lives in its own `<script>` tag at the end of the
  file, keeping the ~20 KB logic script readable. Registry entries reference them via
  a `tpl: () => CONST` thunk (evaluated at load, so declaration order doesn't matter).
- **Test seams**: `__setTemplateImages(map)` / `__setIconImages(map)` let the
  headless harness inject node-canvas images. Keep these when refactoring.

### Locked product decisions (user-confirmed 2026-07-13, with the why)

| Decision | Why |
|---|---|
| Premium color customization ships as a **separate white-label HTML artifact**, produced by flipping a single `WHITELABEL` flag in the one source file (not yet implemented) | No backend + no storage = no real license enforcement is possible client-side. A separate file genuinely locks the free version. The flag (never a fork) prevents drift; the white-label copy is only ever regenerated, never edited directly. |
| Bulk = **CSV, one row per property, superset columns → one ZIP** of all materials for all rows (not yet implemented; JSZip from cdnjs, hand-rolled RFC-4180 parser, `PropertyName/material-2x.png` naming) | Matches the team's real workflow ("generate all of them in one go"). Parse by header name never column index; validate rows with a ✓/✗ table *before* rendering; the CSV template is downloaded from the tool itself so headers can't drift. |
| Architecture generalized now, materials built **one at a time** as raw files arrive | 7 of 9 planned materials had no raw file at design time. Designing their schemas upfront would be fiction. |

### Why the schema is a superset (not per-material forms)

The reference designs proved one content payload feeds many shapes (the admission
banner and standee are the same data in landscape vs portrait), and that **QR is not
the universal element** — several approved materials use phone + address as the CTA,
and the app how-to board's only variable is a logo. So: enter once, consume
per-material.

---

## Measured placement coordinates (do not guess these)

All overlay positions are **measured programmatically** from raw files, never
eyeballed — measurement eliminated an entire class of alignment bugs in v1/v2.

**Joining QR Poster** (raw 5657×8000, base 1414×2000): scan square
`x0:0.2625, y0:0.3561, x1:0.7387, y1:0.6970` (QR inset 0.90 so it never touches the
blue brackets); name centered at `yCenter:0.188`, auto-shrink from `0.062·H` within
`0.86·W`; RentOk logo zone (never covered) x 0.388–0.613, y 0.021–0.103.

**Premium Living Standee** (raw 2906×6683, base 1453×3342, exports 1×/2×): measured
by **pixel-diffing the raw against the populated final** (same dims — the diff
isolates exactly the dynamic zones) plus color masks for boxes. Zones: name lockup
(left-aligned x 0.0602, yCenter 0.075, ≤2 lines), chip text (yCenter 0.364), rent
line (left x 0.4425 after the baked "Rent Starts At" label, yCenter 0.4189), QR
outline box `x 0.3304–0.6693, y 0.5191–0.6665` (inset 0.76 to match the approved
padding), amenity grid (3 cols at cx 0.2143/0.4944/0.7822; icon rows cy
0.7410/0.7855; label rows cy 0.7640/0.8070), tagline (0.8414), phone (0.8926),
address (0.9372, 2-line wrap). Amenity icons were alpha-extracted from the approved
final and render at their exact original pixel size (`img.width/srcW·W`).

**The raw-vs-final diff trick**: when the designer supplies both a populated final
and a blank raw at identical dimensions, `|raw−final| > threshold` gives every
dynamic zone's bounding box in one step. Prefer this over color-mask hunting.
Caveat: the designer may nudge *fixed* elements between exports too — sanity-check
each diff band against what you can see before treating it as a dynamic zone.

---

## QR engineering (the part that must not regress)

`drawQR` is scan-verified and shared by every material that includes a QR. **Do not
edit it.** Load-bearing constants, each of which failed when set otherwise:

1. **Error correction level H** (`qrcode(0,'H')`) — the centre badge deletes ~9% of
   modules; H tolerates ~30%.
2. **Centre badge exclusion = 30% of module grid**, modules *skipped, not painted
   over*. Names >16 chars (spaces removed) fall back to initials in the badge.
3. **Circular finder eyes must keep the ISO 1:1:3:1:1 scanline ratio**: outer ring
   r=3.0 cells @ 1.0-cell stroke, inner dot r=1.5 cells. Prettier circles (r=2.7,
   stroke 1.15) made the QR completely unscannable.
4. **Quiet zone = 4 modules** (2 failed against the template's frame graphics).
5. Data modules: circles r=0.40·cell on a white rounded-rect base.

Per-material QR sizing lives in the registry (`inset`), not in drawQR.

---

## Verification protocol (run after ANY change to rendering or placement)

Harness in `tests/` (render.js, verify.py, cases.json + the measurement scripts).
Setup (once per machine):

```
cd tests && npm init -y && npm i canvas qrcode-generator
python3 -m venv venv && ./venv/bin/pip install numpy pillow opencv-contrib-python-headless
```

Run: `node render.js ../rentok-qr-poster-generator.html out && ./venv/bin/python verify.py out cases.json`

- Rendering is headless node-canvas: the harness extracts the inline scripts, runs
  them in a VM (top-level `let`/`const` live in the context's *lexical* scope, so it
  bridges via an `eval`-based hook — don't "simplify" that away), injects template
  images through the test seams, and renders every case in cases.json.
- **Gate decoder: OpenCV WeChat QR** (CNN, closest proxy to phone scanners).
  pyzbar is a known-flaky secondary (false negatives at specific pixel-per-module
  sizes); it needs the system zbar lib which isn't installed — WeChat is the gate.
- Placement checks are numeric, not visual: bracket/outline pixels intact (QR didn't
  cover template art), name pixels inside their band (isolated by diffing against a
  blank-name companion render — the QR badge also contains the name, so the check
  masks the badge region), and a **cross-property diff**: two different properties'
  standee renders must differ *only* inside the measured dynamic zones.
- **Current gate: 30/30 decodes.** Joining poster: 2 names × 2 scales × 4 view
  scales (1.0/0.5/0.3/0.15). Standee: same except the 1× export skips the 0.15 view —
  **documented exception**: the standee's QR is a secondary design element (~34% of
  width vs ~48%), and 0.15 × 1453 px is a 218-px thumbnail, below any real scan
  surface. The 2× print export must decode at all four views. Practical rule for the
  team: **prefer short joining links on standees** (long URLs → denser QR).
- **Node-canvas understates all overlay text sizes** (font-shorthand parsing bug with
  the system-ui stack) — text looks ~7 px in headless renders. This is cosmetic to
  the harness only; verified 2026-07-13 that real browsers render correctly. Don't
  chase it, and don't rely on headless renders to judge typography — eyeball in a
  browser (`.claude/launch.json` serves the file on :8931).

---

## File size accounting

~1.3 MB total: joining template ~320 KB, standee template ~917 KB (full print res,
JPEG q80), icons ~31 KB, logic ~20 KB. Embed budget per new material: raw downscaled
to ~2× base space, JPEG q80–82. Alarm threshold 3 MB total — the standee is the
largest physical format, so most future materials should be far smaller.

---

## Raw-file intake status & checklist

Status (as of 2026-07-14):

| Material | Status |
|---|---|
| Joining QR poster | ✅ live |
| Premium Living standee | ✅ live (`TyagI pg standee (2).png` was the clean raw) |
| House rules poster | raw looks clean in screenshot; **need full-res file** |
| Board (amenities/Book Your Bed) | same — need full-res file |
| Welcome standee | ⚠️ designer must remove baked-in Tyagi logo, then full-res export |
| Admission banner + standee (BH Residency) | ❌ folder-43 PDFs still fully populated — need true raws |
| Food menu, payment notices, room plates | not yet delivered |

Checklist per new material:

1. Receive raw at highest resolution (and the populated final if one exists — enables
   the diff trick).
2. Measure zones programmatically → fractions (`tests/measure_standee*.py` are the
   pattern).
3. Embed as base64 JPEG in its own `<script>` tag (~2× base space, q80–82).
4. Write the registry entry (fields + overlays). Reuse existing overlay kinds;
   add a new kind only when a material genuinely needs it.
5. Extend `tests/cases.json` + verify.py checks (decode matrix if QR present;
   numeric placement always). Gate must pass before shipping.
6. Eyeball in a real browser (headless text sizes lie — see above).

---

## Roadmap (in order)

1. **CSV → ZIP bulk mode** (design locked, see docs/ spec §4).
2. **`WHITELABEL` flag + color customization** — overlay colors only, hard contrast
   floor on QR colors (block, don't warn), decode re-gate before shipping.
3. Remaining materials as clean raws arrive.

Business context: every material carries RentOk branding into physical PG spaces
(zero-CAC impressions), and a QR that looks right but scans flaky silently kills the
booking funnel — which is why scan verification is a shipping gate, not a
nice-to-have.
