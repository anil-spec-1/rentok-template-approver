# WhatsApp Template Approver — design (v1, superseded)

**Status:** SUPERSEDED 2026-07-16 — the team switched from Interakt (BSP) to Meta's
Graph API directly, and added an OpenAI-based category-compliance layer. See
[2026-07-16-whatsapp-template-approver-v2-meta-direct.md](2026-07-16-whatsapp-template-approver-v2-meta-direct.md)
for the current design and the live API contract actually implemented in
`rentok-template-approver.html`. This doc is kept for history — the Meta rejection-cause
research and copy rules below are still accurate and still apply.

---

## Why (brief)

The growth team drafts WhatsApp message templates in bulk (a "deck" of campaign
templates), but getting them approved happens one at a time in the Interakt
dashboard. This tool takes a sheet of drafted templates + a folder of creative
images, submits them all through Interakt's public API to Meta for approval, and
tracks approval status / rejection reasons in one place. The second half of the
loop the material factory started: the factory makes the physical materials,
this makes the WhatsApp distribution templates.

## Locked decisions (2026-07-14)

| Decision | Choice | Why |
|---|---|---|
| Platform | **Single-file HTML tool** (same conventions as the material factory) | Zero install for growth team; CORS verified open on Interakt's API so browser-direct calls work |
| v1 template types | Text-only, text-header, **image-header**, CTA + quick-reply buttons | Covers the marketing deck; carousel deferred to v2 |
| Languages | **English (incl. Hinglish in Latin script) + Hindi (Devanagari), paired** | One row per language; paired via shared base name `_en` / `_hi` |

## Verified API contract (Interakt "WhatsApp Biz API", Postman collection 34061444/2sA3Bq3Anr, fetched 2026-07-14)

- **Auth:** `Authorization: Basic <API_KEY>` — key from Interakt dashboard → Settings → Developer Settings.
- **Base:** `https://api.whatsappbiz.com/v1/public/`
- **CORS:** verified 2026-07-14 — `access-control-allow-origin: *`, `authorization` +
  `content-type` in allowed headers, all methods allowed. Browser-direct is viable.

### 1. Upload media (for image headers) — two-step, required before create
`POST /track/files/upload_to_fb/?fileCategory=message_template_media`
multipart form, field `uploadFile` → returns `data.file_handle`, `data.file_url`, `data.file_name`.

### 2. Create template
`POST /track/templates/` — JSON. Superset of fields:

```json
{
  "display_name": "rent_reminder_en",
  "language": "English",              // or "Hindi" — API echoes back ISO code ("en")
  "category": "Marketing",            // or "Utility"
  "header_format": null,              // null | "TEXT" | "IMAGE"
  "header": "Header text with {{1}}", // when TEXT
  "header_text": ["sample"],          // sample for header variable
  "header_handle": ["<file_handle>"],           // when IMAGE (from upload API)
  "header_handle_file_url": "<file_url>",
  "header_handle_file_name": "<file_name>",
  "body": "Hi {{1}}, ...",            // *bold* _italic_ allowed, emojis allowed
  "body_text": ["Rahul"],             // one sample per body variable, IN ORDER
  "footer": "Thank You!",
  "button_type": "Call To Action",    // or "Quick Replies"; omit for none
  "buttons": [
    {"type": "PHONE_NUMBER", "text": "Call us", "phone_number": "+91..."},
    {"type": "URL", "text": "Visit", "url": "https://example.com/{{1}}"}
  ],
  "button_text": "https://example.com/sample"  // sample for a dynamic URL button
}
```

Response: `data.id` (Interakt UUID), `data.wa_template_id`, `data.approval_status: "WAITING"`,
`data.rejection_reason: null`, `data.name` (the Meta-side name).

### 3. Poll status
`GET /track/organization/templates?offset=0&template_name=<name>&approval_status=...&language=all`
→ `results.templates[]` each with `name`, `approval_status` (`WAITING` / `APPROVED` /
`REJECTED`), `rejection_reason`, `wa_template_id`. Filterable; paginated (`count`, `has_next`).

## Architecture

`rentok-template-approver.html` — separate single file (NOT merged into the poster
generator; different users' workflow moment, different failure domain). Same
environment constraints as the factory: cdnjs-only externals, **no
localStorage/sessionStorage** (API key pasted per session, held in JS memory only,
never embedded in the file), no `<form>` submits.

Flow = 5 screens/tabs:

1. **Setup** — paste API key → "Test connection" (calls Get All Templates, shows count).
2. **Import** — upload/paste the CSV (parse by header name, never column index —
   same rule as the factory's planned bulk mode) + drop the image files referenced
   by the sheet. Rows and images matched by filename.
3. **Validate** — per-row ✓/✗ lint table BEFORE any submission (rules below).
   Nothing submits until the row passes. This is where Meta rejections are
   prevented, not diagnosed.
4. **Submit** — per selected row: upload image (if any) → create template →
   record `id`/`wa_template_id`/status per row. Sequential with a short delay
   (rate limits unpublished); failures recorded per-row, never abort the batch.
5. **Status board** — "Refresh" pulls Get All Templates, matches by `name`, shows
   WAITING/APPROVED/REJECTED + rejection reason. **Export results CSV** (the input
   sheet + status columns) — this is the persistence story, since no storage.

### Client-side lint (blocks submit)

- name: lowercase letters/numbers/underscores only; unique within the sheet AND
  not already on the account (checked against Get All Templates).
- variables sequential from {{1}}, none skipped, none adjacent, body doesn't
  start or end with a variable, no special chars inside braces.
- one sample value per variable, non-empty, not "test"/"xxx" placeholders.
- variable-density guard: words ≥ 3×(variable count)+1.
- lengths: body ≤1024, header ≤60, footer ≤60, button text ≤25.
- buttons: CTA max 2 (≤1 URL + ≤1 phone); quick replies max 3; dynamic URL
  needs a sample.
- no URL shorteners (bit.ly etc.) in body or buttons.
- image: JPG/PNG, ≤5 MB present in the dropped files.
- language Hindi rows must contain Devanagari; English rows must not be
  majority-Devanagari (catches paste mistakes).

## The intake sheet format (one row = one template in one language)

| column | required | rule |
|---|---|---|
| `template_name` | ✓ | lowercase_underscore, unique, `_en`/`_hi` suffix for pairs |
| `language` | ✓ | `English` / `Hindi` |
| `category` | ✓ | `Marketing` / `Utility` |
| `header_type` | ✓ | `none` / `text` / `image` |
| `header_text` | if text | ≤60 chars, ≤1 variable |
| `header_sample` | if header has {{1}} | sample value |
| `header_image_file` | if image | filename of supplied image |
| `body` | ✓ | ≤1024, {{n}} sequential, newlines OK (quoted cell) |
| `body_sample_1..4` | one per variable | realistic values |
| `footer` | | ≤60, no variables |
| `button_type` | | `none` / `cta` / `quick_reply` |
| `button1_type` `button1_text` `button1_value` | | cta: `url`/`phone`; qr: text only |
| `button2_*`, `button3_*` | | same shape |
| `url_button_sample` | if dynamic URL | full example URL |

Output columns (written by the tool, exported): `interakt_id`, `wa_template_id`,
`submitted_at`, `approval_status`, `rejection_reason`.

## Copy rules for the deck (prevents Meta rejection — sourced 2026-07-14)

1. Never start or end the body with a variable ("dangling parameter" — auto-reject).
2. Never place two variables adjacent (`{{1}} {{2}}`).
3. Sequential numbering, no gaps.
4. Realistic sample values — Meta reviews them; "test"/"abc" gets rejected.
5. Enough words around variables (≥ 3×vars+1 words).
6. Full URLs on your own domain; no shorteners.
7. Category honesty: promos/offers = Marketing; account-specific transactional
   (rent due, booking confirmed) = Utility. Wrong category → recategorized or rejected.
8. Hinglish (Latin script) → submit as English. Devanagari → Hindi.
9. Formatting allowed in body: `*bold*` `_italic_` `~strike~`, emojis. Not in name.

Sources: Meta template guidelines via [AWS rejection reasons](https://docs.aws.amazon.com/social-messaging/latest/userguide/managing-templates_rejection.html),
[BusinessChat dangling parameters](https://help.businesschat.io/en/articles/12302864-fixing-whatsapp-template-rejections-caused-by-dangling-parameters),
[Spur common rejections](https://help.spurnow.com/en/articles/11999432-whatsapp-template-rejected-common-reasons-and-how-to-fix),
[Interakt's own approval guide](https://www.interakt.shop/whatsapp-business-api/message-templates-approval/).

## Risks / verify-on-first-live-call (pre-mortem, condensed)

- **`category` exact string**: docs placeholder says `"Utility/Marketing"`; carousel
  example used `"Marketing"`. Send `Marketing`/`Utility`; confirm on first real call.
- **`language` exact string**: examples use `"English"`; Hindi assumed `"Hindi"` —
  unverified until first Hindi submission. If it errors, try ISO `hi`.
- **`display_name` → `name` transformation**: Interakt derives the Meta-side name;
  examples are inconsistent. Mitigation: sheet enforces already-lowercase_underscore
  names so the transform is identity. Status matching keys on the `name` the create
  response returns, not on our input.
- **Rate limits unpublished** → sequential submits + delay + per-row error capture.
- **API key in browser**: acceptable for an internal tool — pasted per session, in
  memory only. Never commit/embed the key.
- **Rejected templates**: same name can't just be resubmitted immediately in some
  states — v1 flow is fix-copy → new row with `_v2` suffix name. (Edit-and-resubmit
  via API not in the collection.)
- **Meta may auto-recategorize** Marketing↔Utility (`allow_category_change: true`
  default) — status board shows final category, not an error.

## Out of scope (v1)

Carousel templates, video/document headers, template deletion/editing, sending
messages (this tool only gets templates approved), auth flows beyond the pasted key.
