# Interactive Prompts (Cross-Host UI Picker)

Purpose: identical interactive intake behavior on every host. Load this file in
Stage 1 whenever any required parameter is missing.

## 1. Host detection

| Host class | Examples | UI mechanism |
| :--- | :--- | :--- |
| Structured-tool hosts | Claude Code, Cursor, Codex, Gemini CLI | Call the host's native choice tool: `AskUserQuestion` (Claude Code), `request_user_input` (Cursor/Codex), or the closest equivalent. Use one call per missing parameter or one batched call when the host supports multiple questions. |
| Chat-only web hosts | Claude Web, ChatGPT, Gemini Web, generic web LLMs | Render a numbered markdown option list in chat. Never attempt a tool call. |

Detect once per run. Do not mix styles mid-run.

## 2. Rules for both host classes

1. Ask only for fields missing from the user's prompt. Never re-ask a value
   the user already gave.
2. Batch all missing questions into one interaction (one tool call with
   multiple questions, or one numbered list).
3. Never run a search before `keywords`, `max_past_days`, and `target_country`
   are all confirmed. This is a hard gate (strict blocking gate).
4. Always offer a free-text escape: "Other / custom".
5. Mark exactly one option per question as recommended.
6. State the auto-applied defaults after the gate passes:
   "Writing language: default for <country>. Showing top 10 results."

## 3. Consolidated missing-parameter menu (canonical wording)

### Q1 - Target keywords (`keywords`, required if missing)

Prompt: "Enter one or more job titles or keywords separated by commas (for
example: `Python Backend Developer`, `Digital Marketing Manager`, `Registered
Nurse`)."

AskUserQuestion form: header "Keywords"; options may suggest concrete titles
from the user's phrasing; free text expected.

### Q2 - Maximum post age (`max_past_days`, required if missing)

Prompt: "How fresh should job postings be?"

| Option | Value | Note |
| :--- | :--- | :--- |
| 1 | `1` | Last 24 hours - for hot markets |
| 2 | `3` | Last 3 days |
| 3 | `7` | Last 7 days - Recommended |
| 4 | `14` | Last 14 days - slower markets |
| 5 | custom | Any number of days |

### Q3 - Target country (`target_country`, required if missing)

Prompt: "Which country should the job search target?"

Options: United States (`en-US`), United Kingdom (`en-GB`), India (`en-IN`),
Canada (`en-CA`), Germany (`de`), Australia (`en-AU`), Italy (`it`), Spain
(`es`), France (`fr`), Other country (type the country name).

### Q4 - Blog writing language (`writing_language`, optional)

Prompt: "In which language should the blog post and social copy be written?"

Options: Default for target country (Recommended - resolves via
`data/country_job_portals.json`), English (US), English (UK), Other language
(specify).

Ask this question only when the country answer is ambiguous ("Other country")
or the user's prompt contains conflicting language cues. Otherwise apply the
default silently and state it.

### Q5 - Number of jobs displayed (`result_limit`, optional)

Prompt: "How many jobs should the selection table show?"

Options: Top 5, Top 10 (Recommended), Top 15. Default 10 when not asked.

## 4. Numbered fallback template (chat-only hosts)

Render exactly this shape when no structured tool exists:

```text
To run the job search, I need 2 quick answers:

Q1. Job titles/keywords (comma-separated)?
Q2. Posting freshness:
    1) Last 24 hours
    2) Last 3 days
    3) Last 7 days  [Recommended]
    4) Last 14 days
    5) Custom number of days
Q3. Target country:
    1) United States  2) United Kingdom  3) India  4) Canada  5) Germany
    6) Australia  7) Italy  8) Spain  9) France  10) Other (type it)

Reply with option numbers (for example: `1, 3, 2`) or type your custom answer.
```

Accepted reply formats: `1, 3, 2` (numbers in question order), one answer per
line, or free text. Parse leniently; confirm any ambiguous mapping once.

## 5. AskUserQuestion option rules (structured hosts)

- Header at most 12 characters.
- Option label at most 10 characters; the description carries the detail.
- Exactly one option marked Recommended per question.
- Multi-select allowed only for keywords (comma-separated list).

## 6. Stage 3 selection and Stage 6 follow-up menus

Stage 3 presents the numbered job table (see `adapters/search_engines.md`
section 6). User replies with row numbers, `more` to paginate, or `stop`.

Stage 6 offers the post-publish loop as one menu:

```text
What next?
1) Pick another job from this search (no re-search needed)
2) Regenerate one output box for the current job
3) Start a new job search
```

For option 2, ask which box (1-6) and what to change, then re-run only the
affected synthesis step and its validation. Keep all other boxes byte-identical
unless the change forces a fact update (then re-run the full gate).

## 7. Zero-results recovery menu

When zero valid jobs match after dedup and the freshness gate, present:

```text
No valid jobs matched. Choose:
1) Expand the lookback window (tell me the new window, e.g. 14 days)
2) Broaden keywords (I will suggest 2-3 related job titles)
3) Include remote roles across nearby regions (I will use the region list
   in data/country_job_portals.json)
```

Run the recovered search only after the user picks an option.
