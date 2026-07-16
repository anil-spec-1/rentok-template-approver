# Pre-mortem — Material Factory

*"It's six weeks later and the material factory failed / caused damage. What happened?"*

## 1. The refactor silently broke the QR poster (highest likelihood, highest cost)
The registry refactor touched `drawPoster`'s plumbing and a scan-tested constant
drifted (quiet zone, eye geometry, badge exclusion). Posters printed and placed in
PGs look fine but scan flaky → booking funnel silently dies.
**Mitigation:** build step 1 is refactor-with-zero-behavior-change, gated on the
existing 16/16 WeChat decode matrix + numeric placement checks *before* any new
feature lands. `drawQR` is never edited.

## 2. File bloat made the tool unusable on the team's machines
Ten embedded templates at 300–500 KB each → 4 MB+ file; some raw files arrive as
8000-px PNGs and get embedded carelessly at 1 MB+.
**Mitigation:** intake checklist fixes embed budget (~2× base space, JPEG q80–82);
track per-material size at intake; alarm threshold 3 MB total.

## 3. CSV bulk produced 200 wrong posters before anyone looked
A column-order mismatch or an Excel re-encoding (BOM, semicolons, smart quotes) put
addresses in the phone field; the team printed the batch.
**Mitigation:** validation table with per-row ✓/✗ *before* generation; parse by
header name, never column index; strip BOM; the CSV template is downloaded from the
tool itself so headers can't drift.

## 4. White-label colors killed scannability
A premium client picked light-blue QR dots; contrast too low; every QR they printed
fails on cheap phone cameras.
**Mitigation:** hard contrast floor in the picker (block, don't warn-only, below
threshold); decode re-gate is part of shipping the feature, not optional.

## 5. The two-file "build" drifted
Someone fixed a bug in the free file and forgot the white-label copy (or vice versa);
three months later the two files disagree in a dozen places.
**Mitigation:** the white-label artifact is never edited directly — it is only ever
regenerated from the source file by flipping the flag; rule recorded in CLAUDE.md.
Realistic residual risk: this is manual discipline; acceptable at current team size.

## 6. A new material was hand-placed "just this once"
Raw file arrived late, someone eyeballed the overlay box to hit a deadline; name
collides with the logo on long property names — exactly the bug class measurement
eliminated in v1.
**Mitigation:** the intake checklist is the process; CLAUDE.md already forbids
eyeballing. Keep the measurement script from the joining-poster work reusable.

## 7. Browser tab froze during a big bulk run
500 rows × 8 materials × 2 sizes = 8,000 renders in a tight loop; the tab hung and
the user force-killed it mid-ZIP.
**Mitigation:** chunked rendering via setTimeout, progress UI, and ZIP assembled
incrementally; if runs of this size become common, that's the signal this workflow
has outgrown a client-side tool (a scaling conversation, not a bug fix).

## Assumptions this design rests on (revisit if any breaks)
- Raw files will keep arriving as flat single-layer images with visually
  distinguishable placement markers (measurable by color masks).
- The team runs this on laptops/desktops in Chrome-class browsers, not phones.
- Property logos for bulk runs are either absent or one shared file per run
  (per-row logo upload is out of scope for CSV mode).
- "Premium" gating only needs to keep honest customers honest until real
  licensing infra exists server-side.
