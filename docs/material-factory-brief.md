# Brief — Material Factory (v3 of the RentOk Marketing Material Generator)

**Date:** 2026-07-13 · **Status:** awaiting approval · **Owner:** Anil (RentOk growth)

## Why

The tool today makes exactly one thing: the Joining QR Poster. The growth team needs
many more physical materials per property — standees, banners, house-rules posters,
food menus, payment notices, admission-open posters, pamphlets, welcome standees,
room number plates, tenant-app how-to boards. Right now each of these is a manual
design request to Dhiraj per property. That doesn't scale past a handful of properties,
and every poster placed in a PG is a zero-CAC brand impression — so the bottleneck is
directly throttling distribution.

The ask: turn the one-poster tool into a **material factory** — one HTML file, one tab
per material, one shared property-detail form, and a bulk mode where a CSV of
properties produces a ZIP of every material for every property.

## What we learned from the references (changes the design)

1. **QR is not the universal dynamic element.** The admission banner and standee use
   phone numbers + address as the CTA; the app how-to board's only variable is the
   property logo. The factory must treat "QR" as just one *field type* among several
   (text, phone, address, logo image, QR).
2. **One content payload, many shapes.** The banner and standee are the same campaign
   data in landscape vs portrait. Property details must be entered once and reused
   across every material — never re-typed per tab.
3. **Materials vary hugely in how dynamic they are.** From "logo only" (app board) to
   "name + QR" (joining poster) to "name + phones + address + session + room types"
   (admission standee). The per-material overlay spec must be data, not code.

## Locked decisions (user-confirmed 2026-07-13)

| Decision | Choice |
|---|---|
| Design scope | Architecture now; build & validate against QR poster + first standee; add materials one at a time as raw files arrive |
| Premium color customization | **Separate white-label build** — a second HTML artifact for premium clients; the free file ships without the feature |
| Bulk CSV shape | **One row = one property**, superset columns; one Generate produces all supported materials for all rows, zipped |

## Hard constraints (inherited, non-negotiable)

- Single self-contained HTML file per artifact; zero build step; zero backend.
- No localStorage/sessionStorage. External scripts from cdnjs only.
- **Raw template images are the background — never redrawn.** Overlay only the
  variable content. Placement coordinates are measured programmatically from the raw
  file (color masks → bounding boxes → fractions), never eyeballed.
- QR engineering constants (error correction H, finder-eye 3.0/1.0/1.5 geometry,
  4-module quiet zone, 30% badge exclusion) are load-bearing; any material that
  includes a QR reuses `drawQR` untouched.
- Every new material extends the regression suite (decode + numeric placement checks)
  before it ships.

## Known risks worth naming up front

- **File weight.** The current file is 95% one embedded JPEG (~320 KB). Ten materials
  at similar weight ≈ 3+ MB single file. Acceptable for a locally-opened tool, but
  template JPEGs should be embedded at the minimum resolution/quality that survives
  print (≈2× base space, q80–82), and we monitor size per material added.
- **The "two builds" tension.** A separate white-label file conflicts with "one file
  for the whole team" and "zero build step." Resolution (see spec): one source file
  with a single `WHITELABEL` flag constant; the premium artifact is produced by
  flipping that flag and saving a copy — a 10-second manual step, not a build system.
- **Sequential downloads today are already janky** (multi-download browser prompts).
  ZIP export (JSZip from cdnjs) fixes bulk; single downloads stay as-is.
