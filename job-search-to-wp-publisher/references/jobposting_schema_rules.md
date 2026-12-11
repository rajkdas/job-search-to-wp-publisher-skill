# JobPosting Schema Rules (Google Rich Results)

Purpose: keep Box 2 eligible for Google Jobs rich results. Load in Stage 5
before filling `jsonld_template.md`.

## 1. Required properties (Google JobPosting)

| Property | Rule |
| :--- | :--- |
| `@context` | `"https://schema.org"` |
| `@type` | `"JobPosting"` |
| `title` | The job title as received, verbatim from the source. Do not editorialize - keep ALL CAPS and parentheses exactly as the employer wrote them (Google requires the employer-provided string; the visible/SEO title is optimized separately, see `seo_geo_rules.md` 1a). |
| `description` | Plain-text or restricted-HTML description of the role. Write it from the JobRecord; it must match the visible post. |
| `datePosted` | ISO 8601 date (`YYYY-MM-DD`) = `JobRecord.date_posted`. Never future-dated. |
| `employmentType` | One of `FULL_TIME`, `PART_TIME`, `CONTRACT`, `TEMPORARY`, `INTERN`, `OTHER`, `VOLUNTEER`, `PER_DIEM` (uppercase). |
| `hiringOrganization` | Object with `name` (= `company_name`). Optional `sameAs` / `logo` only when the source provides the URL. |

## 2. Required depending on shape

| Situation | Property |
| :--- | :--- |
| Location-based role (ON_SITE / HYBRID) | `jobLocation` array with `PostalAddress` (`addressLocality` = city, `addressCountry` = country). |
| 100% remote role | `jobLocationType: "TELECOMMUTE"` plus `applicantLocationRequirements` when the source restricts countries. |
| Deadline stated | `validThrough` ISO 8601 datetime = `JobRecord.valid_through_iso`. |
| Salary stated by the employer and visible | `baseSalary` (`MonetaryAmount` with `currency`, `value.minValue` / `value.maxValue` / `value` single point, `unitText` one of `HOUR DAY WEEK MONTH YEAR`). |

## 3. Conditional presence = zero hallucination

The validator enforces presence parity with the JobRecord:

- `baseSalary` present in JSON-LD **iff** the JobRecord has salary data.
- `validThrough` present **iff** `JobRecord.valid_through_iso` is non-null.
- Values must match the record exactly: no rounding, no currency conversion,
  no unit switching (`MONTH` stays `MONTH`).

Google's policy note: only the employer (or its authorized agency) may state
`baseSalary`. This skill publishes third-party job guides; when
`JobRecord.salary_raw` is non-null it is quoted verbatim as source data, and
the visible post must attribute it the same way.

## 4. Formatting rules

1. All dates ISO 8601: `2026-12-01` or `2026-12-01T09:00:00Z`. Never locale
   formats (`01.12.2026` is invalid in JSON-LD).
2. `validThrough` must be in the future at publish time; if the deadline has
   passed, the post is stale - re-run the search (Stage 6, option 3).
3. Country codes ISO 3166-1 alpha-2 (`addressCountry: "DE"`).
4. No extra objects: do not attach `Review`, `AggregateRating`, or `FAQPage`
   in Box 2. (FAQPage is a possible future extension; the 6-box contract
   keeps Box 2 as JobPosting only.)
5. Escape the description: no raw `<script>` inside it; allowed inline tags in
   `description` are `p`, `ul`, `li`, `br`, `strong`, `em`.
6. Optional but useful when the source states them: `identifier` (name/value),
   `directApply` (true when the apply URL goes straight to the employer),
   `industry`, `occupationalCategory`.

## 5. Common validation failures (and their fixes)

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| Rich Results Test: missing field "hiringOrganization.name" | org given as string | Use object form `{ "name": ... }` |
| "datePosted in the future" | source portal shows a future repost date | Use the original `date_posted`; note the anomaly to the user |
| Salary mismatch warning | unit or value edited | Copy `salary_min` / `salary_max` / `salary_unit` unchanged |
| Expired listing | `validThrough` in the past | Job is stale: go back to Stage 6 |
| Remote role flagged | missing `jobLocationType` | Add `TELECOMMUTE` when `remote_type` is `REMOTE` |

## 6. Pre-delivery test (Full edition)

`validate_output.py` enforces this file's contract. After it passes, the
manual confirmation step remains Google's Rich Results Test on the published
URL (needs a live page, so it happens after publishing).
