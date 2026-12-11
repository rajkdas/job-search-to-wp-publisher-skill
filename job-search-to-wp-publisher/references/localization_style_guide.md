# Localization Style Guide

Purpose: country/language conventions for dates, salaries, numbers, tone, and
social copy. The machine-readable twin of this guide is
`data/locale_profiles/<locale>.json` - the profile wins when the two disagree,
and this file explains the reasoning.

## 1. Date formats

| Country | Locale | Compact format | Example | Long form example |
| :--- | :--- | :--- | :--- | :--- |
| United States | en-US | MM/DD/YYYY | 01/15/2027 | January 15, 2027 |
| United Kingdom | en-GB | DD/MM/YYYY | 15/01/2027 | 15 January 2027 |
| India | en-IN | DD/MM/YYYY | 15/01/2027 | 15 January 2027 |
| Canada | en-CA | YYYY-MM-DD | 2027-01-15 | January 15, 2027 |
| Germany | de | DD.MM.YYYY | 15.01.2027 | 15. Januar 2027 |
| Australia | en-AU | DD/MM/YYYY | 15/01/2027 | 15 January 2027 |
| Italy | it | DD/MM/YYYY | 15/01/2027 | 15 gennaio 2027 |
| Spain | es | DD/MM/YYYY | 15/01/2027 | 15 de enero de 2027 |
| France | fr | DD/MM/YYYY | 15/01/2027 | 15 janvier 2027 |

Rules:

1. Visible prose and Box 5 use the compact locale format.
2. JSON-LD (Box 2) always uses ISO 8601 regardless of locale.
3. Ambiguous numeric dates in source snippets: resolve using the source
   portal's own convention (portal domain TLD or the locale table above),
   then normalize the record to ISO. When unresolvable, quote the portal's
   relative phrasing ("2 days ago") in `grounded_facts` and set
   `date_posted` conservatively to the search date minus that age.

## 2. Salary formats

| Locale | Convention | Example | Unit mapping |
| :--- | :--- | :--- | :--- |
| en-US | Annual, symbol first, comma thousands | $128,000 – $156,000 a year | YEAR |
| en-GB | Annual, "per annum" | £52,000 – £61,000 per annum | YEAR |
| en-IN | Annual CTC in LPA; Indian digit grouping | ₹12 – ₹18 LPA (₹1,00,000 – ₹1,50,000 per annum) | YEAR |
| en-CA | Annual or hourly | $95,000 – $110,000 a year | YEAR / HOUR |
| en-AU | Annual + super | $120,000 – $135,000 + superannuation | YEAR |
| de | Monthly gross, symbol after, dot thousands | 4.800 € – 5.600 € brutto pro Monat | MONTH |
| it | Monthly or RAL | € 1.500 – € 1.900 al mese | MONTH |
| es | Annual gross, "12 pagas" when stated | 24.000 € – 28.000 € al año (12 pagas) | YEAR |
| fr | Annual brut, symbol after, space grouping | 38 000 € – 45 000 € par an | YEAR |

Rules:

1. Never convert currency, never switch MONTH<->YEAR, never net<->gross. Copy
   `salary_raw` semantics; `salary_min` / `salary_max` / `salary_unit` carry
   the exact stated unit.
2. Digit grouping follows the locale (1,50,000 in India; 4.800 in Germany;
   2 800 in France).
3. Box 5 repeats the salary exactly as Box 1 states it.

## 3. Tone and address

| Locale | Formality | Address form | Notes |
| :--- | :--- | :--- | :--- |
| en-US | informal | direct "you" | US spelling; "resume" |
| en-GB | semi-formal | direct "you" | British spelling; "CV" |
| en-IN | semi-formal | direct "you" | CTC, notice period, WFH terminology; avoid officialese |
| en-CA | informal- semi-formal | direct "you" | mixed spelling conventions; "resume" |
| en-AU | informal | direct "you" | plain Australian English; "plus super" |
| de | formal | "Sie" | capitalize nouns; Vollzeit/Teilzeit/unbefristet |
| it | formal or friendly (source sets register) | "Lei" / "tu" | CCNL, RAL, "tempo indeterminato" |
| es | sector-dependent | "tú" / "usted" | contrato indefinido, salario bruto anual |
| fr | formal | "vous" | CDI/CDD; space before double punctuation |

Title handling (three-tier strategy, `seo_geo_rules.md` 1a): the employer
title stays verbatim in the JSON-LD schema and the Quick Facts table in every
locale; the visible SEO/H1 title is Title Case + city + company; and in body
prose you pair the title with the local-language synonym listed in the locale
profile's `job_title_synonyms` key (Italian: Visual Merchandiser -> Vetrinista;
Spanish: visual merchandiser -> escaparatista; French: visual merchandiser ->
décorateur vitriniste). Translate surrounding prose, not proper nouns.

## 4. Box 5 labels per locale

| Locale | Salary label | Expiry label | Not-specified phrase |
| :--- | :--- | :--- | :--- |
| en-* | Salary | Expiry Date | Not specified in source listing |
| de | Gehalt | Bewerbungsfrist | Nicht in der Quellanzeige angegeben |
| it | Salario | Data di scadenza | Non indicato nell'annuncio originale |
| es | Salario | Fecha límite | No especificado en la oferta original |
| fr | Salaire | Date d'expiration | Non précisé dans l'annonce source |

The validator reads labels from the locale profile; override per run with
`--salary-label` / `--expiry-label` when the user requests custom wording.

## 5. Social copy per locale

- Hashtag language follows `writing_language`; mixing one English hashtag
  (#Jobs) into non-English posts is acceptable when the locale profile lists
  it.
- Facebook: warmer, shorter sentences; groups are the destination.
- LinkedIn: professional register; no emoji stacks; no engagement bait.
- Localized examples per platform live in `references/social_playbook.md`.

## 6. Adding a locale (modularity)

1. Create `data/locale_profiles/<locale>.json` with all required keys (see an
   existing profile).
2. Add the country to `data/country_job_portals.json` (or reuse the fallback
   rule).
3. Add month names to the `MONTH` tables in `scripts/fact_diff.py` when the
   language is new.
4. Add locale banned phrases to `references/ai_patterns_dictionary.md`.
5. Bump `EXPECTED_LOCALES` in `scripts/build_dist.py`.
