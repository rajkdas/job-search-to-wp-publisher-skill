# Adapter: search_engines (country routing + multi-keyword query builder)

Implements Stage 2. Inputs: `keywords`, `max_past_days`, `target_country`,
`result_limit` (resolved by Stage 1). Output: a deduplicated, fresh, fully
retained candidate list handed to `adapters/job.md` section 1.

## 1. Country routing

1. Load `data/country_job_portals.json`.
2. Match `target_country` against `country_name` and `aliases`
   (case-insensitive; "USA" -> united-states).
3. Unlisted country -> use `fallback_rule` (three generic query shapes;
   writing language defaults to the country's official primary language;
   date format DD/MM/YYYY unless the portal shows otherwise).
4. Record the resolved route in one line for the user: "Routing: Germany ->
   Google Jobs + LinkedIn, Stepstone, XING, Arbeitsagentur (de)".

## 2. Multi-keyword batching

1. Split `keywords` on commas; trim each term. Maximum 5 terms (spec limit).
2. More than 5 terms: run the first 5, then tell the user how many remain
   and offer a follow-up batch. Never merge keywords into one AND query.
3. Run each keyword's queries in parallel when the host supports parallel
   tool calls; otherwise run sequentially in template order.

## 3. Query templates

Per keyword, build queries from the country entry:

```text
{query_templates from country_job_portals.json with {keyword}, {recency}}
{site_scopes}: one query per scope, e.g. "site:stepstone.de {keyword}"
```

`{recency}`: apply the host search tool's recency/time filter when it exists
(verify with one freshness probe query); otherwise append explicit recency
words ("past week", "last 3 days") and filter again after extraction.
The freshness gate in `adapters/job.md` section 2 always applies, whatever
the tool filtered.

## 4. Freshness filtering at result level

Discard results the portal labels older than `max_past_days` (e.g. "30+ days
ago" on a 7-day run). Do not fetch blocked/withdrawn listings. Every
discard is counted for the one-line rejection report.

## 5. Deduplication and retention

1. Key = `normalize(company_name) + normalize(job_title) + normalize(city)`
   (lowercase, strip punctuation).
2. Duplicates: keep the record with the highest metadata completeness (count
   non-null fields; salary and deadline weigh double).
3. Retention: keep every valid record in working memory for the whole run -
   `result_limit` controls only how many are DISPLAYED in Stage 3, never how
   many are kept. No silent truncation, ever.
4. Track the counts: found -> after freshness gate -> after dedup. Report
   all three numbers in one line.

## 6. Stage 3 selection table format

```text
Top N results (M more retained - reply 'more' to see them):

| # | Job Title | Company | Location | Posted | Salary | Work Model | Portal |
|---|-----------|---------|----------|--------|--------|------------|--------|
| 1 | Senior Python Backend Developer | TechFlow Solutions | Austin, US | 12/01/2026 | $128k-$156k | Hybrid | Indeed |
| 2 | ...                                              |        |            |        |

Reply with one or more row numbers (e.g. `2`), `more` to paginate, or `stop`.
```

Rules: N = `result_limit` (default 10); salary cell compressed ("$128k-$156k
/yr", "12-18 LPA", "4.800-5.600 EUR/Mo"); missing values read "not stated";
the table is markdown, one row per job, numbers stable within the run.

## 7. Zero-results handling

When found-after-gate == 0: present the 3-option recovery menu from
`interactive_prompts.md` section 7. Do not loosen the gate silently.

## 8. Runtime portability

- Structured hosts (Claude Code, Cursor, Codex, Gemini CLI): use the native
  web-search tool with parallel calls.
- Web LLMs (script-free): use built-in browsing if present; otherwise state
  plainly that live search is unavailable and offer the two offline paths:
  paste-a-listing (`adapters/document.md`) or paste search-result text for
  extraction.
