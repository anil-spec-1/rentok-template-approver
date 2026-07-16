# WhatsApp Template Approver — design v2: Meta direct + AI compliance layer

**Status:** built and verified 2026-07-16 (stubbed-API end-to-end test — no real Meta/OpenAI
credentials available in-session). Live in `rentok-template-approver.html`. Supersedes
[2026-07-14-whatsapp-template-approver-design.md](2026-07-14-whatsapp-template-approver-design.md)
(Interakt BSP version).

## What changed and why

1. **Interakt → Meta Graph API directly.** Anil is providing WABA ID, access token,
   phone number ID directly; no BSP middleman.
2. **Added an OpenAI-based compliance layer.** Anil's instruction: "check all the
   templates... if not going with what Meta has described, like policies... we have to
   change every template in the utility." See the design decision below — this is
   built as an *honest* compliance checker, not a category-evasion tool.

### The compliance-layer design decision (important — read before changing this)

Anil's literal ask, when pushed on the team-visit template's category mismatch, was:
*"you have to change it to utility criteria... the underlying communication shouldn't
be changed."* That is, in effect, "always find a way to relabel this as Utility while
keeping the same pitch."

That was declined as a design goal. Reasoning: Utility eligibility is a fact about
whether the message is tied to an existing transaction/order/subscription/account
action the customer already has — not a wording problem. Meta's `TAG_CONTENT_MISMATCH`
rejection code and its post-April-2025 enforcement (silent recategorization, no
warning, account-level restriction on future Utility approvals for repeat offenders)
specifically target automated attempts to disguise marketing content as utility. A
system built to "always make it pass" is a policy-evasion tool against a real anti-abuse
system, and building it — especially "for every template," at scale — is a bigger
red flag to Meta than any single mislabeled template.

**What was built instead:** the AI check classifies honestly. If a Utility-tagged
template doesn't fit, it looks for a genuine existing-account hook in the given content;
if one plausibly exists, it suggests a rewrite that surfaces that real fact. If none
exists, it says so and recommends Marketing — it does not manufacture a fake
transactional excuse. This is enforced in the system prompt (`AI_SYSTEM_PROMPT` in the
HTML file) — if this ever needs to change, that's the line not to cross.

## Verified Meta Graph API contract (fetched/tested 2026-07-16)

- **Base:** `https://graph.facebook.com/{version}` — default version `v23.0`, exposed
  as an editable Setup-tab field so it can be bumped without a code change when Meta
  deprecates the current one (~2-year lifecycle).
- **Auth:** `Authorization: Bearer <system_user_access_token>` for normal calls;
  the resumable-upload byte-push step uses `Authorization: OAuth <token>` instead (verified
  against the docs — a real scheme difference between the two steps, not a typo).
- **CORS:** verified open (`access-control-allow-origin: *`) on both
  `graph.facebook.com` and `api.openai.com` — browser-direct calls work, so the
  single-file/no-backend architecture from v1 holds.
- **Credentials required:** WABA ID, access token, phone number ID (collected, not yet
  used — no send-message feature in v1/v2) — **and a Facebook App ID**, which Anil's
  original credential list didn't include. It's required for the header-image upload
  API specifically (a different API from template creation, scoped to the app, not the
  WABA). Flagged to Anil before building.

### 1. Create template
`POST /{WABA_ID}/message_templates`
```json
{
  "name": "rent_reminder_hi",
  "category": "UTILITY",
  "language": "hi",
  "parameter_format": "POSITIONAL",
  "components": [
    { "type": "HEADER", "format": "TEXT", "text": "Sale starts {{1}}!", "example": { "header_text": ["Monday"] } },
    { "type": "BODY", "text": "Hi {{1}}, get {{2}}% off.", "example": { "body_text": [["Rahul", "20"]] } },
    { "type": "FOOTER", "text": "RentOk" },
    { "type": "BUTTONS", "buttons": [
      { "type": "URL", "text": "Book", "url": "https://rentok.com/{{1}}", "example": ["https://rentok.com/abc123"] },
      { "type": "PHONE_NUMBER", "text": "Call", "phone_number": "+919999999999" }
    ]}
  ]
}
```
Notes verified against docs + own testing:
- `parameter_format: "POSITIONAL"` sent explicitly (defaults to positional if omitted,
  but explicit avoids ambiguity — the alternative is Meta's newer named-parameter style,
  not used here to keep the existing `{{1}}`-based sheet/lint unchanged).
- Omit the `example` key entirely when a component has no variables — don't send an
  empty object.
- Language codes: `en` (generic English — used for Hinglish in Latin script too, same
  as v1's convention) / `hi` (Hindi). Not `en_US` — kept the generic code to match the
  existing sheet's language column semantics.
- Category enum: `MARKETING` / `UTILITY` (uppercase — different from Interakt's
  capitalized-word strings).
- **Button limits corrected from v1's Interakt-based assumption**: Meta allows up to
  **2 URL buttons + 1 phone button** in a CTA set (v1 wrongly capped at 1 URL, inherited
  from Interakt's example payload, not from Meta's actual limit). Quick replies: up to
  10 per Meta, sheet still caps at 3 (unchanged, sheet-schema limit not an API limit).
- Response: `{id, status, category}` directly — no separate "wa_template_id" concept
  like Interakt had; Meta's own `id` is canonical. `status` immediately after creation
  is typically `PENDING` (confirmed via live Interakt pass-through in v1 testing that
  Meta uses `PENDING`, not `WAITING` as some docs examples show).

### 2. Upload header image — resumable upload API (two steps, different from v1's single multipart POST)
```
1. POST /{APP_ID}/uploads?file_name=...&file_length=...&file_type=...
   Authorization: Bearer <token>
   → { "id": "upload:<SESSION_ID>" }

2. POST /{that same id, e.g. "upload:SESSION_ID"}
   Authorization: OAuth <token>      // note: OAuth scheme, not Bearer, for this call only
   file_offset: 0
   body: <raw file bytes>
   → { "h": "<HEADER_HANDLE>" }
```
The handle (`h`) goes into the template's `HEADER` component as
`example.header_handle: [handle]`.

### 3. List / poll status
`GET /{WABA_ID}/message_templates?fields=id,name,status,category,language,rejected_reason&limit=100`,
paginate via `paging.next` (a full follow-up URL, re-fetched with the same
`Authorization` header). Status values include `PENDING`, `APPROVED`, `REJECTED`,
`IN_APPEAL`, `PENDING_DELETION`. `rejected_reason` includes real enum values like
`TAG_CONTENT_MISMATCH` (category/content or category/language mismatch — the exact
failure mode the AI compliance layer exists to prevent), `INVALID_FORMAT`, etc.

### Unverified / first-live-call risks (same transparency pattern as v1)
- **`appsecret_proof`**: not implemented. If the Facebook App has "Require App Secret"
  enabled, calls will fail with an appsecret_proof error — would need HMAC-SHA256
  signing added, which requires collecting the App Secret too (not currently asked for).
- **Rate limit**: Meta documents 100 template creations per WABA per hour — submission
  loop already paces at 1/sec, well under it.
- **Graph API version drift**: `v23.0` hardcoded as the default; exposed as an editable
  field since Meta deprecates versions roughly every 2 years.

## AI compliance layer — architecture (token-optimized by design)

Runs as a distinct, explicit, opt-in step on the Validate tab ("🤖 Run AI compliance
check"), separate from the free/instant deterministic lint, so cost is never incurred
without the user asking for it.

**Token-optimization measures, in order of impact:**
1. **Only checks rows that already passed deterministic validation** — no point
   spending tokens on a row that's blocked for a structural reason anyway.
2. **Batches up to 12 templates per OpenAI request** instead of one call per template —
   amortizes the fixed system-prompt cost across many rows.
3. **Content-hash caching** (`aiContentHash` — a cheap non-cryptographic hash over
   category/language/header/body/footer/buttons): re-running the check after an
   unrelated edit costs zero tokens for unchanged rows.
4. **Minimal per-row payload** sent to the model — just category/language/header/body/
   footer/buttons-summary, no sample values, no CSV metadata, no image bytes/filenames
   (irrelevant to the category judgment).
5. **Structured outputs** (`response_format: json_schema`, strict mode) — forces a
   compact, directly-parseable JSON array, no prose padding, minimizing output tokens
   (which cost more than input tokens on most models).
6. **`temperature: 0`** — deterministic classification, no wasted sampling variance.
7. **Live token-usage display** after every run (prompt + completion tokens, running
   session total) — visible cost, not a black box.
8. **Model is a configurable text field**, defaulting to `gpt-4.1-mini` — a small/cheap
   model is intentional (classification + short rewrite, not deep reasoning); the field
   exists so Anil can swap in whatever's cheapest on OpenAI's current price sheet
   without a code change.

**Submission gate:** Utility-category rows cannot be submitted until they have a
`PASS` AI verdict (`rowStatus()` in the code is the single source of truth for this —
both the Validate tab's pill and `submittableRows()` read from it, so the gate can't
drift out of sync). Marketing-category rows don't require the AI gate (already the
"safe" category) but are still checked when the button is clicked, per Anil's "check
all templates" instruction — informationally, non-blocking.

**Suggested-rewrite flow:** when the AI finds a genuine existing-account hook, it
proposes rewritten body text; the Validate table shows a collapsible preview and an
"Apply suggested rewrite" button, which writes it into `row.data.body` (and
`row.data.category` if the AI also suggests a category change), clears the row's
stale AI verdict, and re-runs deterministic validation. It does **not** auto-re-run
the AI check (that would spend tokens without being asked) — the user clicks "Run AI
compliance check" again to confirm.

## What stayed the same from v1

Sheet schema/columns, deterministic lint rules (lengths, variable sequencing, dangling
parameters, URL shorteners, placeholder-sample detection, Devanagari/English
language-content mismatch), the 5-tab flow, single-file/no-backend/no-storage
architecture, in-memory-only credential handling. The CSV template's two example rows
are unchanged (still valid content — only the underlying submission payload differs).

## Verification performed 2026-07-16

No real Meta/OpenAI credentials were available in-session, so verification used the
browser preview with `window.fetch` stubbed to return realistic Meta/OpenAI response
shapes (schema copied from official docs), while exercising the *real* application
code (`buildComponents`, `uploadHeaderImage`, `runAICheck`, `submitSelected`,
`refreshStatus`, etc.) unmodified. Confirmed:
- `buildComponents()` output matches Meta's documented component schema exactly
  (including omitting `example` when no variables, array-of-arrays `body_text` shape,
  dynamic-URL button `example`).
- Two-step resumable upload sends the right URLs, the right auth scheme per step
  (`Bearer` then `OAuth`), and the right `file_offset` header.
- AI check: correct batching (only non-blocked rows sent), correct verdict-to-row
  mapping, correct submission gate (Utility+FAIL → blocked, Utility+PASS → ready,
  Marketing unaffected by verdict), correct token-usage accumulation.
- Cache: re-running the AI check with no content changes made **zero** new API calls.
- `applyAISuggestion()`: correctly rewrites body/category, clears stale verdict,
  re-validates — verified against the exact team-visit-style case from the earlier
  conversation (no genuine utility hook → suggested Marketing, no fabricated rewrite).
- Full submit → status-refresh loop, including a simulated `TAG_CONTENT_MISMATCH`
  rejection rendering correctly in the Status tab.

Not verified (no real credentials): actual Meta API error responses (exact wording,
`appsecret_proof` behavior), actual OpenAI structured-outputs response shape for the
configured model, real submission rate-limit behavior. Treat these as the same kind of
"unverified until first live call" risk flagged throughout this project.

## Out of scope (unchanged from v1)

Carousel templates, video/document headers, template deletion/editing, sending
messages (this tool only gets templates approved).
