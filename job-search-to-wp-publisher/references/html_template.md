# HTML Template (Box 1 - WordPress Post)

Purpose: the exact shape of Box 1. Load in Stage 5 when drafting, and in Lite
mode when hand-building HTML.

## 1. Hard rules

1. Omit `<h1>`. WordPress renders the post title as `<h1>`.
2. Allowed tags only: `h2, h3, h4, p, ul, ol, li, strong, em, a, table, thead,
   tbody, tr, th, td, blockquote, hr, br`. Everything else fails validation.
3. Zero `style=` attributes, zero `class`/`id`, zero inline CSS, zero
   `<script>`, `<style>`, `<img>`, `<iframe>`.
4. External links: `<a href="..." rel="nofollow noopener sponsored"
   target="_blank">`. The apply link uses this exact attribute set.
5. Use `[APPLY_URL]` as the apply-link placeholder while drafting; the runtime
   replaces it with `JobRecord.apply_url` (kept verbatim from the source).
6. 700-1,400 words. 5-gram overlap with `raw_source_excerpt` under 30%: write
   fresh prose, never rearranged source sentences.
7. Every fact in the post must exist in the JobRecord or the raw source
   excerpt. Missing fact -> "not specified in source listing" (localized).

## 2. Structure (value-add editorial skeleton)

```html
<p>[2-3 sentence editorial hook: who should read this, what is the role, where, why it matters - all grounded]</p>

<h2>Quick Facts</h2>
<table>
  <thead><tr><th>Item</th><th>Detail</th></tr></thead>
  <tbody>
    <tr><td>Job title</td><td>[job_title verbatim]</td></tr>
    <tr><td>Company</td><td>[company_name]</td></tr>
    <tr><td>Location</td><td>[location_city], [location_country] ([remote_type humanized])</td></tr>
    <tr><td>Employment type</td><td>[employment_type humanized]</td></tr>
    <tr><td>Salary</td><td>[salary_raw or "not specified in source listing"]</td></tr>
    <tr><td>Posted</td><td>[date_posted in locale date format]</td></tr>
    <tr><td>Application deadline</td><td>[valid_through localized or "not specified"]</td></tr>
  </tbody>
</table>

<h2>[Role] - What the Job Actually Involves</h2>
<p>[Editorial synthesis of responsibilities: 2-3 paragraphs. Explain what each
duty means day-to-day and who it fits. Never copy source sentences.]</p>

<h2>Candidate Profile: Is This You?</h2>
<p>[Analysis of qualifications: what is essential vs. preferred, what the
requirements signal about seniority. 2-3 paragraphs or one list + one paragraph.]</p>

<h2>Compensation and Work Model</h2>
<p>[Salary context strictly grounded in salary_raw: state the range, the unit,
and any benefits the source lists. If absent: say it plainly. 1-2 paragraphs.]</p>

<h2>How to Apply (Step by Step)</h2>
<ol>
  <li>Review the requirements above and prepare your application documents.</li>
  <li>Open the official application page: <a href="[APPLY_URL]" rel="nofollow noopener sponsored" target="_blank">[company_name] application form</a>.</li>
  <li>[One grounded step from the source, e.g. reference code, documents, portal].</li>
</ol>
<p>[Application deadline sentence with locale date, grounded.]</p>

<h2>Frequently Asked Questions</h2>
<h3>[Question 1 targeting search intent, e.g. salary]</h3>
<p>[Grounded answer, 2-3 sentences.]</p>
<h3>[Question 2, e.g. work model]</h3>
<p>[Grounded answer.]</p>
<h3>[Question 3, e.g. how to apply / deadline]</h3>
<p>[Grounded answer + apply link sentence.]</p>
```

## 3. Section menu (swap freely; keep Quick Facts + FAQ)

Useful alternatives: "A Day in This Role", "Skills Worth Highlighting",
"Team and Tooling (as stated in the listing)", "Interview Process (when the
source describes one)", "Who Should Not Apply". Every section must add
editorial value beyond the source; a section that only restates the source
raises overlap and adds no SEO value.

## 4. FAQ rules

- Exactly 3 questions unless the user asks otherwise (`seo_geo_rules.md`).
- Target candidate search intent: pay, work model, application mechanics.
- Answers grounded in the record; the phrase "not specified in source
  listing" is a valid, user-friendly answer.

## 5. Language and tone

Write in `writing_language`. Apply the locale profile (`tone`, address form,
date and salary formats). Keep human cadence per `ai_patterns_dictionary.md`.

Title handling inside Box 1 (three-tier strategy, `seo_geo_rules.md` 1a):

1. The Quick Facts "Job title" row carries the employer title VERBATIM (even
   ALL CAPS or parenthesized) - it is data, and the schema title must match it.
2. The WordPress post title (H1, outside Box 1) is the optimized Tier 2 string
   from Box 6: Title Case, no parentheses, role + city + company.
3. In prose and subheadings, pair the title with the local-language synonym
   from the locale profile `job_title_synonyms` once or twice, naturally:
   "la figura di Visual Merchandiser (Vetrinista)", "allestimento vetrine e
   window dressing". H2s may use the synonym form to catch local searches
   ("Il ruolo di vetrinista in boutique"). Never invent a different job title.

## 6. Self-check before rendering (Lite mode)

Run `references/manual_validation_checklist.md` items 1-6. In Full mode,
`render_html.py` and `validate_output.py` check all of this mechanically.
