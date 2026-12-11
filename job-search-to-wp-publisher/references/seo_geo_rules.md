# SEO and GEO Rules (On-Page + Generative Engine Optimization)

Purpose: make Box 1 and Box 6 rank in classic search and get cited correctly
by AI answer engines. Load in Stage 5 after drafting the structure.

## 1. SEO metadata (Box 6) - exact limits

| Field | Rule |
| :--- | :--- |
| SEO Post Title | 50-60 characters; validator errors above 60, warns below 50. Title Case only (never ALL CAPS, never parentheses - validator errors). Pattern: `<Role> <Qualifier> <City>: <Company>`, role first. See the three-tier title strategy in section 1a. |
| URL Slug | ASCII kebab-case, lowercase, 3-6 words; derived from role + qualifier + city (e.g. `visual-merchandiser-milano`). No accents, no underscores. |
| Focus Keyphrase | The exact search phrase a candidate types (e.g. "Visual Merchandiser Milano"). Must appear in the SEO title. |
| Secondary Keywords | 2-4 variants (role without city, local-language synonym from the locale profile, "[role] salary [city]", "[role] remote"). |
| Meta Description | 145-158 characters; validator errors above 160, warns below 145. Front-load role + location + one grounded differentiator (salary or work model). |
| Category | One WordPress category (e.g. Jobs, Careers). |
| Tags | 4-8 tags: role, qualifier, city, country, work model, industry. |
| Featured Image Filename | `<slug>-featured.webp` (WebP mandatory; .png/.jpg = validator error, .svg = no-Pillow fallback only). |
| Image Overlay Text | The exact text panel strings of the banner (kicker, offer label, role, location, company, salary chip, footer) per `visual_specs_guide.md`. |
| Alt Text | <= 125 characters, descriptive, no "image of". |

## 1a. The three-tier title strategy (mandatory)

Employer titles arrive in ATS shapes: `VISUAL MERCHANDISER (WINDOW DRESSER)`. One
title, three destinations, three treatments:

**Tier 1 - JSON-LD `title` (Box 2): pass through verbatim.** Keep the exact
employer-provided string, ALL CAPS included. Google's JobPosting documentation
requires third-party hosts to transmit the employer title unaltered in
structured data; rewriting it risks a rich-results mismatch. The validator
errors on any deviation.

**Tier 2 - SEO Post Title + WordPress post title/H1 (Box 6): optimize for
search.** Convert to Title Case, strip parentheses, add the city and, when the
employer is recognizable, the brand:

```text
Employer string: VISUAL MERCHANDISER (WINDOW DRESSER)
Tier 2 result:   Visual Merchandiser Window Dresser Milano: Swatch Group
```

Rules: Title Case (ALL CAPS reads as shouting in SERPs and slows mobile
scanning); no parentheses (they dilute keyword focus - integrate the
qualifier as plain words); role first, then qualifier, then city, then
company; 50-60 characters. This same string is the WordPress post title (the
page's single `<h1>`), not just the SEO plugin field.

**Tier 3 - body text and subheadings (Box 1): pair with the local synonym.**
Keep the verbatim title in the Quick Facts table, use Title Case in prose, and
naturally pair the title with the local-language equivalent the locale profile
lists in `job_title_synonyms` (e.g. "Visual Merchandiser (Vetrinista)" or
"allestimento vetrine e vetrinista" for Italian candidates searching in
Italian). One or two natural placements; never stuff. Subheadings may use the
synonym form (e.g. an H2 such as "Il lavoro di vetrinista: cosa prevede").

The validator enforces Tier 1 exactly and Tier 2 mechanically (case ratio,
parentheses, city presence); Tier 3 is a checklist item and a style rule.

## 2. On-page structure rules (Box 1)

1. One H1 exists only as the WordPress post title; the body starts with an
   intro paragraph, then H2 sections (see `html_template.md`).
2. The focus keyphrase appears in: first 100 words, one H2, the FAQ, and the
   meta description. Natural placements only - never stuff.
3. Quick Facts table early (above the second H2): search engines and answer
   engines both extract tables cleanly.
4. Internal linking is the publisher's task: the skill outputs no internal
   links because it cannot know the site's URLs. Keep one placeholder
   sentence ready when the user wants one.
5. The apply link is the only external link; `rel="nofollow noopener
   sponsored" target="_blank"` required.

## 3. Generative Engine Optimization (GEO)

Answer engines cite pages that are (a) extractable and (b) grounded:

1. **Answer-first paragraphs.** Each section opens with a 1-2 sentence direct
   answer before elaboration. Example: "TechFlow's Austin role pays $128,000
   to $156,000 a year, as stated in the listing." - then context.
2. **Entity coverage.** Name the entities once, plainly: company, role, city,
   country, work model, employment type, salary figure, deadline. These are
   the extraction anchors.
3. **FAQ = query targets.** The three FAQ questions map to real candidate
   searches: "[role] salary [city]", "is the [company] role remote/hybrid",
   "how to apply for [role] at [company]". Answer in 2-3 sentences each.
4. **Dates stay fresh.** Include the posted date and deadline in visible
   prose; engines demote undated job content.
5. **No invented specifics.** GEO amplifies whatever is published; a fabricated
   number cited by an engine is a reputational failure. The grounding gate
   applies to every box equally.

## 4. Content-integrity guards

1. The post describes one job from one source; do not blend multiple
   listings into one post.
2. Do not promise outcomes ("guaranteed interviews"); describe the listing.
3. Affiliate-style framing is allowed only through the rel attributes; never
   label the apply link as the company's own page unless it is.

## 5. Post-publish checklist (user-facing)

1. Paste Box 1 into a Custom HTML block (Gutenberg) or the Text tab
   (Classic).
2. Set the post title exactly as Box 6's SEO Post Title - the optimized Tier 2
   string (Title Case + city + company), never the raw ALL CAPS employer
   string. The H1 stays unique and matches the SEO title.
3. Add Box 2 through an HTML block at the end of the post or via an SEO
   plugin's schema field; it must appear in the served page exactly once.
4. Upload the featured image; set alt text from Box 6.
5. Paste Box 5 values into the page where the user's template shows salary
   and deadline (or leave in the post body - it is already formatted).
6. Run Google's Rich Results Test on the live URL once published.
