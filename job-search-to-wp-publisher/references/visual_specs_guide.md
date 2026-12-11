# Visual Specs Guide (16:9 Featured Job-Post Banner)

Purpose: exact rules for the featured image deliverable. The deliverable is
ALWAYS a **designed job-post banner**: a background (photo or gradient) that
carries a locale-aware text panel with the job's key facts. A bare scene photo
with no job information is a failed deliverable, no matter how good it looks.

## 1. The banner-always contract

Every delivered image must contain, in the locale of `writing_language`
(labels come from `data/locale_profiles/<locale>.json` -> `visual_banner`):

| Panel element | Content | Source |
| :--- | :--- | :--- |
| Kicker | `kicker_label` + optional industry (`OPPORTUNITÀ DI CARRIERA \| FASHION RETAIL`) | locale profile + sector descriptor from the run keywords |
| Eyebrow | `offer_label` (e.g. `OFFERTA DI LAVORO`) | locale profile |
| Role title | Job title, large, up to 3 lines (display case: uppercase unless `--no-uppercase`) | `job_title` |
| Qualifier | Parenthetical content of the title on its own smaller line (`WINDOW DRESSER`) | `job_title` |
| Location | `CITY — COUNTRY` or an override (e.g. `Area Nord — Milano`) | record |
| Company | Company name | `company_name` |
| Salary chip | `salary_raw` verbatim, accent chip; omitted when unknown | record |
| Focus line | First responsibility, trimmed to one line | record |
| Footer | `footer_label` + optional brand (`· VM BLOG`) | locale profile + `--brand` |

Why text belongs inside the image: the banner is the post's visual hook. Job
boards, social feeds, and SERP previews crop images; a photo of a shop interior
says nothing, while `OFFERTA DI LAVORO VISUAL MERCHANDISER — MILANO` plus a
salary chip communicates the entire offer at a glance and raises click-through.

## 2. Dimensions, ratio, and format

- Ratio: 16:9, mandatory. Standard sizes: 1200x675 (default) or 1280x720.
- **Format: WebP, mandatory.** Filename `<seo-slug>-featured.webp`.
  - WebP renders on every modern browser, is accepted by WordPress, Google
    Images, Facebook, and LinkedIn, and is 25-35% smaller than JPEG/PNG.
  - Deliver `.png`/`.jpg` ONLY when the target platform provably rejects
    WebP, and say so in the delivery note. `.svg` is a local no-Pillow
    fallback only, never the primary deliverable.
- Alt text: descriptive, <= 125 characters, no "image of". Locale follows
  `writing_language`.

## 3. Execution priority (exactly one per run)

### Priority 1 - host image tool available -> photo background + overlay

The host image tool generates **only the background photo**. All text is
composited programmatically, so the banner text is always crisp and correctly
spelled:

1. Generate a 16:9 background photo with the host tool using the prompt in
   section 5 (domain scene, subject right, negative space left, **no text**).
2. Composite the text panel:
   ```bash
   python3 scripts/render_overlay.py --job-record RECORD.json \
       --out <slug>-featured.webp --background generated-background.webp \
       --locale <locale> --industry "Fashion Retail" --brand "<site brand>"
   ```
3. Never deliver the raw generated photo without the overlay; never let the
   host tool render the job text itself (AI lettering garbles accents like
   "OPPORTUNITÀ").
4. Record filename + alt text in Box 6.

### Priority 2 - Full edition, no image tool -> gradient banner

Same script, gradient background (locale theme colors):

```bash
python3 scripts/render_overlay.py --job-record RECORD.json \
    --out <slug>-featured.webp --locale <locale>
```

### Priority 3 - Lite / text-only runtime -> prompt + overlay spec

Output inside Box 6: `Image Prompt` (background photo only, section 5) plus an
`Image Overlay Text:` line listing the exact panel strings (kicker, offer
label, title, location, company, salary chip, footer) so the user can assemble
the banner in Canva/Photoshop/Figma or a text-capable generator. Never leave
either line empty; the validator warns when the overlay spec is missing.

## 4. Alt-text rules

1. Describes the background scene, not the job ad ("Visual merchandiser
   arranging a boutique window display" not "Job posting").
2. <= 125 characters (validator warns above).
3. One or two keywords naturally, no keyword stuffing.

## 5. Background-photo prompt template (Priorities 1 and 3)

```text
[Subject: one person of the job's domain working in a recognizable scene of
the sector, e.g. "a retail visual merchandiser styling a mannequin in an
elegant boutique, men's suits on wooden rails"], [composition: wide 16:9
editorial hero, subject and scene on the RIGHT two-thirds, soft empty wall or
blur on the LEFT third as negative space for a text panel], [style:
photorealistic, professional, warm natural light, shallow depth of field,
muted premium colors], [restrictions: no text, no letters, no signs, no
logos, no watermarks, no identifiable real people]
--ar 16:9
```

Keep the restrictions clause verbatim: the overlay adds the text, so the
background must contain none.

## 6. Selection logic (Stage 5)

| Condition | Priority used |
| :--- | :--- |
| Host has an image-generation tool | 1 (photo background + overlay) |
| No image tool, Full edition (scripts runnable) | 2 (gradient banner, WebP) |
| No image tool, Lite edition / script-free web LLM | 3 (prompt + overlay spec) |

State in the delivery which priority was used, the final format, and what the
user must do next (upload the file, or run the script, or assemble from the
prompt + overlay spec).
