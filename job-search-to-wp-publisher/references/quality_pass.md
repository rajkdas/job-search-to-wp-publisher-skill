# Quality Pass (Duplicate-Content Prevention + Readability)

Purpose: the Stage 5 editing discipline that turns an extracted JobRecord into
original, human-sounding editorial prose. Load after the first draft exists.

## 1. Duplicate-content rule (<30% 5-gram overlap)

Measure: `validate_output.py --max-overlap 30` computes the share of the
post's 5-word sequences that also occur in `raw_source_excerpt`. Under 30%
passes.

Why 5-grams: shorter windows flag normal vocabulary reuse; longer windows
miss stitched-together copying. 30% is the ceiling, not a target: aim under
15%.

Rewriting technique (synthesis, not synonym-swapping):

1. Read the responsibility bullets, close the source, then explain in your
   own structure what the work means day-to-day, who it suits, and what the
   requirements signal. Never re-walk the source's sentence order.
2. Merge related bullets into narrative paragraphs; split long requirements
   into analysis ("essential" vs "preferred").
3. Add value the listing lacks: application guidance, reading-the-requirements
   context, candidate fit framing - all clearly general advice, no invented
   company facts.
4. Keep quoted fragments under 12 words and always attributed.
5. Quick Facts table rows may echo record fields verbatim (titles, salary,
   dates) - tables are data, not prose; the overlap gate measures prose.

## 2. Readability targets

| Metric | Target |
| :--- | :--- |
| Average sentence length | <= 22 words |
| Sentence length spread | mix 5-9 word sentences with 15-25 word ones |
| Paragraph length | 2-4 sentences; one idea each |
| H2 cadence | a new H2 every 150-300 words |
| FAQ | exactly 3 questions unless the user requests otherwise |
| Word count | 700-1,400 (validator default) |

## 3. Anti-AI cadence pass

1. Apply `ai_patterns_dictionary.md`: Tier 1 zero occurrences; Tier 2 no
   clustering (2+ per paragraph or 4+ per piece).
2. Vary paragraph openers; never start two paragraphs with the same word.
3. Prefer verbs over nominalizations ("you will configure pipelines" not
   "the configuration of pipelines will be undertaken").
4. Replace praise with facts: not "an exciting opportunity at a dynamic
   company", but "a 45-engineer platform team, hybrid in Austin".
5. Read the draft aloud; anything you would not say to a candidate, rewrite.

## 4. Fact-freeze rule

After the first gate pass, edits may not introduce new facts. Structural and
tone edits only. Any edit that adds or moves a number, date, name, or claim
requires re-running the full gate (`validate_output.py` + `fact_diff.py` in
Full mode; the checklist in Lite mode).

## 5. Title-format pass

Run the three-tier title check once per draft (`seo_geo_rules.md` 1a):

1. JSON-LD title equals the employer title character-for-character (validator
   errors otherwise). No "improvement" of casing or parentheses there.
2. Box 6 SEO Post Title is Title Case, parenthesis-free, carries the city,
   50-60 chars; the same string is the WordPress post title (H1).
3. Box 1 pairs the title with the locale `job_title_synonyms` term once or
   twice; Quick Facts keeps the verbatim string.

## 6. Repair semantics

1. Fix exactly what the check names. Never edit to silence a check while
   keeping the underlying issue.
2. Re-run the gate after every repair batch.
3. Maximum 3 failed full runs: stop and present the diagnostics plus the
   draft to the user. Do not deliver an unvalidated draft as final.

## 7. Lite-mode manual twins

Checklist items: `manual_validation_checklist.md` 1-8 (Box 1), 15-17
(overlap approximation: compare sentence starts and any 10-word runs against
the source), 22 (injection sweep), 26-30 (title strategy + image format).
