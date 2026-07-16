# Design Spec — Material Factory

**Date:** 2026-07-13 · **Status:** awaiting approval
**Grounded in:** code map of `rentok-qr-poster-generator.html` (442 lines; logic ≈18 KB, template ≈320 KB) + reference survey of the three Dhiraj PDFs.

## 1. Core model: the material registry

Everything the factory knows about a material becomes **data** in one registry object.
Adding material N+1 = adding one registry entry + one embedded template constant +
regression checks. No new UI code, no new form code.

```js
const MATERIALS = {
  joiningQr: {
    label: 'Joining QR Poster',
    templateB64: TPL_JOINING_QR,          // its own <script> tag, like today
    base: { W: 1414, H: 2000 },           // material's own coordinate space
    exports: [1, 2],                      // scale factors offered
    fields: ['propertyName', 'joiningLink'],  // which PROPERTY fields it consumes
    overlays: [                           // measured POS entries, fractions only
      { kind: 'text', field: 'propertyName', yCenter: 0.188,
        maxWidthFrac: 0.86, maxFontFrac: 0.062, align: 'center' },
      { kind: 'qr',   field: 'joiningLink', badgeField: 'propertyName',
        x0: 0.2625, y0: 0.3561, x1: 0.7387, y1: 0.6970, inset: 0.90 },
    ],
  },
  // standee: { ... }   ← added when its raw file arrives & is measured
};
```

**Overlay kinds** (grown only as real materials demand them):
`text` (auto-shrink, the current name logic generalized), `qr` (delegates to the
untouched `drawQR`), `image` (property logo upload → drawn into a measured box,
contain-fit), `multitext` (e.g. phone list into badge chips) — `image`/`multitext`
are specced but only built when the first material needing them lands.

## 2. The property schema (single source, all tabs)

One superset schema drives the left panel, the CSV template, and validation:

```js
const PROPERTY_FIELDS = {
  propertyName: { label: 'Property name', type: 'text', required: true },
  joiningLink:  { label: 'Joining link',  type: 'url' },
  phone1:       { label: 'Phone 1',       type: 'tel' },
  phone2:       { label: 'Phone 2',       type: 'tel' },
  address:      { label: 'Address',       type: 'text' },
  logo:         { label: 'Logo (PNG)',    type: 'image' },   // file input; CSV: skipped
  // grows as materials demand fields; never renamed once in the CSV template
};
```

- The form shows **all** fields, but marks which ones the currently selected material
  actually uses (others collapse/grey out). Entered once, reused across every tab.
- Renderer contract: `render(materialId, propertyData, canvas, scale)` — the
  generalization of today's `drawPoster`, which becomes the `joiningQr` case of it.
  `drawQR` is not modified.

## 3. UI: two-level tabs

- **Row 1 — material tabs** (Joining QR · Standee · …), generated from `MATERIALS`.
- **Row 2 — mode tabs** (Single · Bulk CSV), the existing switch, now global.
- Right panel: live preview of the selected material; a small "renders for this
  property" strip beneath it showing thumbnails of *all* materials (click to switch).

## 4. Bulk: CSV in, ZIP out

- **Download CSV template** button emits a header row generated from
  `PROPERTY_FIELDS` (CSV-safe fields only; `image`-type fields are excluded — bulk
  runs use no logo or a shared uploaded logo, chosen in the UI).
- Parsing: hand-rolled RFC-4180-enough parser (quoted fields, commas, CRLF) — a full
  PapaParse dependency is not justified for one fixed template we ourselves emit.
- Validation before generation: per-row report (missing required fields, bad URLs);
  user sees a table of rows with ✓/✗ and can proceed with valid rows only.
- Generation: for each valid row × each material whose required fields are present →
  render offscreen → PNG blob → **JSZip** (cdnjs, the one new dependency) →
  single `rentok-materials-YYYYMMDD.zip`.
- **Naming inside the ZIP:** `PropertyName/material-label-2x.png` — folder per
  property (name slugified), file per material per export size. Collisions get `-2`.
- Long runs: progress bar (`row i of N`), rendering chunked via `setTimeout(0)` so the
  tab stays responsive; a 50-row × 5-material run ≈ 250 canvas renders, fine on any
  laptop.

## 5. Premium color customization (white-label build)

- One source file. A single constant near the top of the logic script:
  `const WHITELABEL = false;`
- When `true`, a "Brand colors" section appears: pickers for **overlay-layer colors
  only** (name text color, QR dot/eye color, badge background). The template image is
  still never recolored — the one rule holds even for premium.
- QR colors enforce a contrast floor (relative luminance check, dots vs white base)
  and any QR color change re-runs the decode gate before the feature is considered
  shipped; the picker warns below the floor.
- Producing the premium artifact: flip the flag, save as
  `rentok-material-factory-whitelabel.html`. Documented in CLAUDE.md; no build system.
  (Honest note: anyone can edit the flag in the free file. This gates honest
  customers, which is the realistic bar for a client-side tool.)

## 6. File layout inside the HTML (target)

```
<style>            unchanged approach
<body>             two-level tabs + schema-driven form + preview
<script> LOGIC     registry, schema, render(), drawQR (untouched), CSV, ZIP, UI
<script> TPL_JOINING_QR   one script tag per material template (today's pattern)
<script> TPL_STANDEE      … added per material
<script src cdnjs> qrcode-generator 1.4.4 (existing) + jszip (new)
```

## 7. Flow

```mermaid
flowchart LR
  A[Property details<br/>entered once] --> B{Mode}
  B -->|Single| C[Material tab] --> D[render] --> E[PNG download]
  B -->|Bulk| F[CSV upload] --> G[validate rows] --> H[rows × materials render]
  H --> I[JSZip] --> J[one ZIP download]
  K[Raw file arrives] --> L[measure: masks→boxes→fractions] --> M[registry entry + TPL_x] --> N[regression suite extended] --> C
```

## 8. Per-material intake checklist (the repeatable loop)

1. Receive raw template (highest-res original).
2. Measure placement zones programmatically → fractions.
3. Downscale/embed as base64 JPEG (~2× base space, q80–82) in its own script tag.
4. Write the registry entry (fields + overlays).
5. Extend regression suite: decode matrix if QR present; numeric placement checks always.
6. Verify in a real browser; ship.

## 9. Explicitly deferred (YAGNI)

- PapaParse, any framework, any router.
- Per-material CSV variants; photo-upload overlay kinds (until a material needs one).
- Real license enforcement (needs a backend that doesn't exist).
- Font customization (color only, and only white-label).

## 10. Build order (after approval)

1. **Refactor, zero behavior change:** registry + schema + `render()` with `joiningQr`
   as the only entry; run the full existing regression suite → must stay 16/16.
2. Two-level tabs + schema-driven form (still one material).
3. CSV template download + upload + validation + JSZip export (works with 1 material).
4. `WHITELABEL` flag + color section + contrast floor + decode re-gate.
5. First new material (standee) end-to-end when its raw file arrives — validates the
   whole registry pattern against a second real case.
