# Job Search to WordPress Content Publisher (job-search-to-wp-publisher)

Search live jobs across Google, LinkedIn, and country-specific job portals
through interactive selection menus, then transform any chosen listing into an
original, human-written, SEO-optimized WordPress post, JobPosting JSON-LD,
Facebook and LinkedIn posts, a salary/expiry line pair, SEO metadata, and a
16:9 featured **job-post banner** (WebP, locale text panel) . Runs on Claude
Code, Claude Web, Cursor, OpenAI Codex / ChatGPT, Gemini Web, and script-free
web LLMs. Python 3.10+ standard library only; Pillow optional for raster output.

Two hard rules the skill never breaks:

1. **Truth.** No invented fact. Missing data reads "not specified in source
   listing".
2. **Approval.** Nothing is published. You get copy-ready boxes; you paste
   and publish.

---

## 1. What you get (the 6-box contract)

| Box | Content | Copy destination |
| :--- | :--- | :--- |
| 1 | WordPress semantic HTML post (700-1,400 words, no `<h1>`, clean tags) | Gutenberg "Custom HTML" block or Classic "Text" tab |
| 2 | `<script type="application/ld+json">` JobPosting block | HTML block at post end, or your SEO plugin's schema field |
| 3 | Facebook post (job-seeker optimized, 3-5 hashtags) | Facebook groups / career pages |
| 4 | LinkedIn post (distinct from Box 3, 3-5 hashtags) | LinkedIn feed |
| 5 | Salary + Expiry Date (one box, one 2-blank-line gap, locale format) | Anywhere your template shows salary/deadline |
| 6 | SEO title, slug, keyphrase, meta description, category, tags, image filename/alt/prompt | Rank Math / Yoast fields and WordPress settings |

Plus one 16:9 featured **job-post banner** (1200x675 WebP): a background
(AI photo or gradient) carrying a locale text panel - kicker, offer label,
role title, location, company, salary chip, focus line, footer. Built with
the host image tool + `scripts/render_overlay.py` (Full), the script alone
(gradient, Full), or a prompt + overlay spec (Lite). A bare scene photo
without the text panel is never delivered.

### 1.1 The three-tier title strategy (v2.1)

Employer titles arrive in ATS shapes like `VISUAL MERCHANDISER (WINDOW
DRESSER)`. The skill ships each title in three optimized forms:

| Tier | Where | Treatment | Example |
| :--- | :--- | :--- | :--- |
| 1 | JSON-LD `title` (Box 2) | Employer string VERBATIM - casing and parentheses untouched (Google rule) | `VISUAL MERCHANDISER (WINDOW DRESSER)` |
| 2 | SEO Post Title + WordPress H1 (Box 6) | Title Case, parentheses integrated, city + brand added | `Visual Merchandiser Window Dresser Milano: Swatch Group` |
| 3 | Body text + H2s (Box 1) | Verbatim title in Quick Facts; Title Case in prose; paired with the local synonym from the locale profile | "la figura di Visual Merchandiser (Vetrinista)" |

`validate_output.py` enforces Tier 1 exactly (schema title must match the
employer string) and Tier 2 mechanically (ALL-CAPS ratio, parentheses, city
presence). Tier 3 synonyms live in `data/locale_profiles/<locale>.json` ->
`job_title_synonyms` (it: visual merchandiser -> vetrinista; es ->
escaparatista; fr -> décorateur vitriniste; and more).

## 2. Package contents

```text
job-search-to-wp-publisher-main/
├── README.md                              <- this file
├── job-search-to-wp-publisher-lite.zip    <- script-free bundle for web LLMs
└── job-search-to-wp-publisher/            <- Full edition
    ├── SKILL.md                           <- 6-stage state machine + frontmatter
    ├── adapters/                          <- job, search_engines, document, news
    ├── data/                              <- country portals, JobRecord schema, 9 locales
    ├── evals/evals.json                   <- test cases (some runnable, some behavioral)
    ├── examples/                          <- golden input/output + 3 scenario fixtures
    ├── references/                        <- 12 guides (menus, safety, SEO, schema, image...)
    └── scripts/                           <- 5 stdlib-only Python tools
```

| | Full edition | Lite edition |
| :--- | :--- | :--- |
| For | Claude Code, Cursor, Codex, Gemini CLI, any runtime with Python | Claude Web, ChatGPT, Gemini Web, script-free web LLMs |
| Validation | `validate_output.py` + `fact_diff.py` + `render_html.py` | `references/manual_validation_checklist.md` by hand |
| Featured banner | Host photo background + overlay, or `render_overlay.py` (WebP with Pillow; SVG stdlib fallback) | Background prompt + overlay text spec in Box 6 |
| Everything else | Identical | Identical |

## 3. Quick start (30 seconds)

Paste this into your agent:

```text
Use the job-search-to-wp-publisher skill. Find Senior Python Backend Developer
jobs in the United States posted in the last 7 days, show me the top 10, and
publish-ready the first good one: WordPress post, schema, Facebook, LinkedIn,
salary/expiry, SEO metadata, featured image. Writing language: English (US).
```

The skill asks nothing else (all parameters present), runs the search, shows a
numbered table, gates the chosen job through extraction and validation, then
outputs the 6 boxes + image.

## 4. Installation

### Claude Code

1. Unzip `job-search-to-wp-publisher-main.zip`.
2. Copy the inner `job-search-to-wp-publisher/` folder to `~/.claude/skills/`
   (personal) or `.claude/skills/` (project).
3. Restart the session. Ask: "find me backend jobs in Berlin and turn the best
   one into a WordPress post". The skill auto-triggers on job-search-to-WordPress
   phrasing, or call it by name.

### Claude Web (Lite edition)

1. Unzip the main package; locate `job-search-to-wp-publisher-lite.zip`.
2. Upload the lite zip to the conversation (or unzip and upload the files).
3. Say: "Load the attached skill and follow SKILL.md. Find [keywords] jobs in
   [country] posted in the last [N] days." Web runs Lite: validation is the
   manual checklist, image is the prompt fallback.

### Cursor / Codex / ChatGPT with tools

1. Place the `job-search-to-wp-publisher/` folder in the workspace (Cursor:
   `.cursor/skills/` or project root; Codex: working directory).
2. Reference the skill in your prompt: "Follow
   job-search-to-wp-publisher/SKILL.md stages 1-6 for: [your request]."
3. Scripts are stdlib-only; run them anywhere Python 3.10+ exists.

### Script-free web LLM (no upload slot either)

Paste the contents of `SKILL.md` + `references/interactive_prompts.md` +
`adapters/search_engines.md` + `adapters/job.md` + the relevant locale JSON
into the chat, or simply paste a job listing and ask for the 6-box output
(see section 7.2).

## 5. Parameters: every option and its best-use example

Five parameters control a run. Three are required; two are optional with
defaults. Below: every option, when to use it, and a copy-paste example.

### 5.1 `keywords` (required) - what jobs to search

Comma-separated job titles. Up to 5 terms per search; more are batched.

| Style | Example prompt | Best used when |
| :--- | :--- | :--- |
| Single keyword | `Find Registered Nurse jobs in Germany posted in the last 7 days` | You know the exact role |
| Multi-keyword | `Find Python Backend Developer, Data Engineer, DevOps Engineer jobs in India posted in the last 3 days` | You are mapping a skill cluster; each keyword gets its own parallel query set (never one merged AND query) |
| Long-tail title | `Find Senior React Frontend Engineer jobs in Canada posted in the last 14 days` | Titles like "Senior React Frontend Engineer" match board titles better than generic ones |
| Local-language title | `Find Fachinformatiker jobs in Germany posted in the last 7 days` | German boards index German titles; the post can still be written in English via 5.3 |

Best practice: give the title as boards write it. "Digital Marketing Manager"
outperforms "marketing guy for campaigns".

### 5.2 `max_past_days` (required) - freshness window

| Option | Value | Best-use example |
| :--- | :--- | :--- |
| Last 24 hours | `1` | `Find Data Analyst jobs in the US posted in the last 24 hours` - hot markets (US tech metros) where listings are gone in 48h |
| Last 3 days | `3` | `Find UI Developer jobs in Spain posted in the last 3 days` - active boards (InfoJobs) with fast turnover |
| Last 7 days | `7` (recommended) | `Find Civil Engineer jobs in Canada posted in the last 7 days` - the default sweet spot: fresh enough for Google, wide enough for weekly reposts |
| Last 14 days | `14` | `Find Electrical Engineer jobs in Australia posted in the last 14 days` - slow-moving boards (SEEK trades, government) where good listings stay open |
| Custom | any number | `Find Interior Designer jobs in Italy posted in the last 21 days` - niche roles with low posting frequency |

Best practice: start at 7. If the recovery menu appears (section 9), widening
to 14 is the first lever; dropping to 1 is only for trend-chasing content
("jobs added today").

### 5.3 `target_country` (required) - where to search

Nine built-in countries route to Google Jobs + LinkedIn + local portals
(`data/country_job_portals.json`); anything else uses the fallback rule.

| Option | Locale | Portals used | Best-use example |
| :--- | :--- | :--- | :--- |
| United States | en-US | Indeed, Glassdoor, ZipRecruiter, LinkedIn | `Find Machine Learning Engineer jobs in the United States posted in the last 7 days` |
| United Kingdom | en-GB | Reed, Totaljobs, CV-Library, Indeed UK | `Find Social Worker jobs in the United Kingdom posted in the last 14 days` |
| India | en-IN | Naukri, Foundit, Shine, Indeed IN | `Find SAP Consultant jobs in India posted in the last 3 days` - salary renders in LPA |
| Canada | en-CA | Job Bank, Indeed CA, Workopolis | `Find Truck Driver jobs in Canada posted in the last 7 days` |
| Germany | de | Stepstone, XING, Arbeitsagentur, Indeed DE | `Find Pflegefachkraft jobs in Germany posted in the last 7 days` |
| Australia | en-AU | SEEK, Jora, Indeed AU | `Find Electrician jobs in Australia posted in the last 14 days` |
| Italy | it | InfoJobs, Subito, Monster IT | `Find Magazziniere jobs in Italy posted in the last 7 days` |
| Spain | es | InfoJobs, Tecnoempleo, Indeed ES | `Find Profesor de Secundaria jobs in Spain posted in the last 7 days` |
| France | fr | HelloWork, APEC, Welcome to the Jungle | `Find Developpeur Python jobs in France posted in the last 7 days` |
| Other country | fallback | Google + LinkedIn + generic career queries | `Find Hotel Receptionist jobs in Portugal posted in the last 7 days` - writing language auto-defaults to Portuguese; date format DD/MM/YYYY |

Best practice: pick the country where the JOB sits, not where you write from.
The country choice drives portals, currency, date format, and the default
writing language.

### 5.4 `writing_language` (optional - auto-defaults)

Defaults to the target country's primary language (Italy -> Italian, Germany
-> German, India -> English en-IN). Ask for it only when you want a different
combination.

| Option | Example prompt | Best used when |
| :--- | :--- | :--- |
| Default for country (recommended) | `Find Buchhalter jobs in Germany posted in the last 7 days` (German output) | Your blog audience matches the job market |
| English (US) for a non-US market | `Find Software Engineer jobs in Germany posted in the last 7 days. Write in English (US).` | Expat/relocation blog: readers search in English, listing stays German |
| English (UK) | `Find Project Manager jobs in Spain posted in the last 7 days. Writing language: English (UK).` | UK-audience site covering EU jobs |
| Other language | `Find Warehouse Associate jobs in Canada posted in the last 7 days. Write the post in French (fr).` | Canadian bilingual blog: en-CA country + fr output |

Best practice: matching audience matters more than matching the listing.
Box 5 labels, hashtags, date and salary formats follow this setting
automatically (`data/locale_profiles/<locale>.json`).

### 5.5 `result_limit` (optional - default 10)

How many rows the Stage 3 selection table shows. All valid records stay
retained either way; `more` pages through the rest.

| Option | Example prompt | Best used when |
| :--- | :--- | :--- |
| Top 5 | `Find UX Designer jobs in the UK posted in the last 3 days, show top 5` | You only want the strongest candidates and a quick decision |
| Top 10 (default) | `Find Backend Developer jobs in India posted in the last 7 days` (no mention -> 10) | Standard run |
| Top 15 | `Find Registered Nurse jobs in Australia posted in the last 14 days, show top 15` | High-volume search (broad keyword + wide window) where you want a wide menu |

Best practice: leave it at 10 unless the table feels crowded (5) or you are
hunting niche matches across many portals (15).

### 5.6 One combined example (every parameter explicit)

```text
Use job-search-to-wp-publisher.
Keywords: Software Tester, QA Automation Engineer
Max past days: 14
Target country: Germany
Writing language: English (US)
Result limit: 5
Then publish-ready my chosen job: WordPress HTML, JobPosting JSON-LD,
Facebook post, LinkedIn post, salary/expiry box, SEO metadata, featured image.
```

## 6. Input styles beyond live search

### 6.1 Paste a listing (works on every host, even without web search)

```text
Use job-search-to-wp-publisher in paste-a-listing mode. Target country: Italy.
Writing language: Italian. Here is the listing:
--- 
CERCHIAMO VISUAL MERCHANDISER - MESTRE (VE) ... (paste the full text)
---
```

The skill builds the JobRecord from your text (same extraction, sanitization,
and grounding rules), skips Stages 2-3, and runs Stages 5-6. This is the
standard path for web LLMs without browsing (`adapters/document.md`).

### 6.2 Add hiring-news context (optional)

```text
... Also mention, per references/news adapter: according to RetailDive
(2026-11-20), this company is opening two new Veneto stores. Max 2 facts.
```

News adds labeled context, always attributed, never replacing the listing as
the fact source (`adapters/news.md`).

## 7. Stage-by-stage walkthrough (what you will see)

1. **Intake.** The skill confirms the run config in one line and asks only for
   missing parameters (one interaction). Example ask: "Which country? 1) US
   2) UK 3) India 4) Canada 5) Germany 6) Australia 7) Italy 8) Spain
   9) France 10) Other".
2. **Search.** Routing line + counts: "Routing: Germany -> Google Jobs +
   LinkedIn, Stepstone, XING, Arbeitsagentur (de). Found 23 -> 17 after
   freshness gate -> 12 after dedup."
3. **Selection.** Numbered table; reply `2`, `more`, or `stop`.
4. **Extraction.** Fetch with 3-tier fallback (direct -> ATS mirror ->
   snippets). Paywalled? It says which tier worked and what stayed null.
5. **Synthesis + gate.** Drafts all 6 boxes + image, then runs
   `fact_diff.py` + `validate_output.py` (Full) or the manual checklist
   (Lite). Failures are repaired before you see them (max 3 full runs).
6. **Delivery.** Six fenced boxes in order, the image (or prompt), a line
   stating the image priority and every "not specified" field, then the
   follow-up menu.

## 8. Stage 6 post-publish loop (and how to use it)

After delivery, the skill offers three actions. Examples:

| Option | Example reply | What happens |
| :--- | :--- | :--- |
| Pick another job from this search | `2` (or `pick job 5 from the list`) | The retained list is reused - no re-search. Stages 4-6 run for the new job. Best when a portal listing turned out to be a duplicate of what you already published. |
| Regenerate one box | `Regenerate box 4 - make the LinkedIn post shorter and drop the salary line` | Only that box is re-synthesized and re-validated; the other five stay byte-identical unless a fact forces an update. Best for per-platform voice tweaks. |
| Start a new search | `Start a new search: DevOps Engineer, Germany, last 3 days` | Full reset through Stage 1 with the new parameters. |

## 9. Zero-results recovery (and how to use it)

When the freshness gate + dedup leave zero jobs, you get three levers:

| Option | Example reply | Best used when |
| :--- | :--- | :--- |
| Expand lookback window | `Expand to 21 days` | Niche keyword, slow board |
| Broaden keywords | `Broaden it - suggest related titles` (skill proposes e.g. "QA Analyst", "Test Engineer" for "Software Tester") | Your title is too specific for board vocabulary |
| Include remote roles nearby | `Include remote roles across nearby regions` (uses `nearby_remote_regions`, e.g. Austria + Switzerland + EU-remote for Germany) | Local market is dry; your blog covers regional remote work |

The gate is never loosened silently; the skill re-quotes the new parameters
before searching.

## 10. Using the output (WordPress paste guide)

1. **Box 1** -> Gutenberg: add a "Custom HTML" block, paste, done (or Classic
   editor "Text" tab). No `<h1>`: set the post title yourself, exactly as
   Box 6's SEO Post Title (the optimized Tier 2 string - never the raw ALL
   CAPS employer title).
2. **Box 2** -> add one more "Custom HTML" block at the end of the post and
   paste the `<script>` block, or paste its JSON into your SEO plugin's schema
   field. Exactly once per page. The ALL CAPS employer title inside the schema
   is intentional and Google-required; do not "fix" it.
3. **Box 3 / Box 4** -> paste into Facebook / LinkedIn. Replace
   `[BLOG_POST_URL]` with your published post URL (publish first, then post
   socials).
4. **Box 5** -> paste wherever your template shows salary/deadline; the two
   lines are separated by a visible 2-blank-line gap.
5. **Box 6** -> fill Rank Math / Yoast: title, description, slug, focus
   keyphrase; set category + tags; upload the featured **WebP** banner and
   paste the alt text.
6. After publishing: run Google's Rich Results Test on the live URL once.

## 11. The CLI scripts (Full edition)

All five scripts are stdlib-only, uniform in exit codes (0 pass, 1 content
verdict, 2 usage/script failure), and report via stderr (text) or stdout
(`--report json`).

### 11.1 validate_output.py - the delivery gate

```bash
# Golden run (payload mode - both record and boxes in one JSON)
python3 scripts/validate_output.py --payload-json examples/sample_output_job.json \
    --job-record examples/sample_input_job.json

# Separate box files
python3 scripts/validate_output.py --input-dir boxes/ --job-record record.json --locale de

# Combined markdown (one file, "#### Box N" headers + fenced blocks)
python3 scripts/validate_output.py --input-file delivery.md --job-record record.json

# Tune the contract
python3 scripts/validate_output.py --payload-json out.json --job-record rec.json \
    --min-words 500 --max-words 1200 --max-overlap 25 --strict

# Box 5 labels override (default comes from the locale profile)
python3 scripts/validate_output.py --payload-json out.json --job-record rec.json \
    --salary-label "Gehalt" --expiry-label "Bewerbungsfrist"

# Standalone injection scan (e.g. over a raw scraped listing)
python3 scripts/validate_output.py --scan-injection listing.txt --expect-findings

# See every check
python3 scripts/validate_output.py --list-checks
```

Checks: Box 1 word count / H2-H3 hierarchy / banned AI phrases / <30%
5-gram overlap / external-link rel attributes; all-box injection scan; Box 2
JSON-LD parse + required props + zero-hallucinated `baseSalary`/`validThrough`
+ exact value parity; Boxes 3-4 non-empty + `[BLOG_POST_URL]` + 3-5 hashtags +
distinctness; Box 5 single `\n\n\n` gap + locale labels + grounded-vs-"not
specified"; Box 6 title <= 60, meta <= 160, ASCII kebab slug, image fields.

### 11.2 fact_diff.py - fact grounding gate

```bash
# Golden run: every number, date, currency amount, and org name in boxes 1/2/5
# must exist in the JobRecord or raw_source_excerpt
python3 scripts/fact_diff.py --payload-json examples/sample_output_job.json \
    --job-record examples/sample_input_job.json --current-date 2026-12-11

# Scan different boxes, JSON report, strict small-numbers mode
python3 scripts/fact_diff.py --input-dir boxes/ --job-record rec.json \
    --boxes 1,2,3,4,5 --report json --strict-numeric

# Extra grounded tokens (e.g. facts the user confirmed in chat)
python3 scripts/fact_diff.py --payload-json out.json --job-record rec.json \
    --allowlist extra_facts.json
```

### 11.3 render_html.py - Box 1 validator/formatter

```bash
python3 scripts/render_html.py --payload-json examples/sample_output_job.json
python3 scripts/render_html.py box1_post.html --format --output clean.html
python3 scripts/render_html.py --payload-json out.json --report json
cat box1.html | python3 scripts/render_html.py -
```

### 11.4 render_overlay.py - 16:9 featured job-post banner

```bash
# Gradient banner as WebP (recommended default; Pillow required)
python3 scripts/render_overlay.py --job-record record.json \
    --out senior-python-backend-developer-austin-featured.webp --locale en-US

# Priority 1 composite: AI background photo + locale text panel -> WebP
python3 scripts/render_overlay.py --job-record record.json \
    --out visual-merchandiser-milano-featured.webp \
    --background boutique-photo.webp --locale it \
    --industry "Fashion Retail" --brand "VM Blog"

# SVG fallback (stdlib only, no Pillow needed)
python3 scripts/render_overlay.py --job-record record.json \
    --out senior-python-backend-developer-austin-featured.svg

# Every panel line is overridable
python3 scripts/render_overlay.py --job-record record.json --out banner.webp \
    --title "Visual Merchandiser (Window Dresser)" --no-uppercase \
    --kicker "OPPORTUNITÀ DI CARRIERA" --industry "Fashion Retail" \
    --location-line "Area Nord — Milano" --company "Swatch Group Italia" \
    --salary-chip "RAL: €35.000 – €45.000" \
    --focus-line "Allestimento vetrine e Standard Operativi di negozio" \
    --width 1280 --height 720 --accent "#C9A227"

# Inspect the resolved labels + theme for a locale
python3 scripts/render_overlay.py --job-record record.json \
    --out banner.webp --locale it --list-labels
```

Panel strings default from the locale profile (`visual_banner` key): kicker,
offer label, and footer are pre-translated for all 9 locales. The role title,
parenthetical qualifier, location, company, salary chip, and focus line come
from the JobRecord. `--no-salary-chip` omits the chip when no salary exists.

### 11.5 build_dist.py - validate, eval, package

```bash
python3 scripts/build_dist.py                 # validate + build lite & main zips + verify
python3 scripts/build_dist.py --validate-only # structure/schema/scripts checks only
python3 scripts/build_dist.py --run-evals     # validation + every automated check in evals.json
python3 scripts/build_dist.py --output-dir /tmp/dist --quiet
```

## 12. Modularity: how to change things safely

Every extension is a data edit first; code only when adding a rule class.

| I want to... | Do this | Also update |
| :--- | :--- | :--- |
| Add a country | Add one object to `data/country_job_portals.json` (`countries.<slug>` with aliases, locale, currency, date format, `site_scopes`, `query_templates`, `nearby_remote_regions`) | Optional locale profile (below); bump nothing |
| Add a locale/language | Create `data/locale_profiles/<locale>.json` copying an existing profile's key set (labels, not_specified_phrases, hashtags, theme, visual_banner, job_title_synonyms) | Month names in `scripts/fact_diff.py` if a new language; locale banned phrases in `references/ai_patterns_dictionary.md`; `EXPECTED_LOCALES` in `build_dist.py` |
| Add a banned AI phrase | Add to the tier lists in the ```json block of `references/ai_patterns_dictionary.md` | Nothing else - the validator parses the block |
| Add an injection signature | Add a substring to `injection_signatures` in the same JSON block | Nothing else |
| Add a validation rule | Write a `check_*(boxes, record, ctx, rep)` function and append it to `CHECKS` in `scripts/validate_output.py` | Document it in the check catalog string + the box's reference guide |
| Change word/overlap limits | Flags per run (`--min-words` etc.) or the defaults in `validate_output.py` | `references/quality_pass.md` if the contract changes |
| Add portals to a country | Extend `site_scopes` + `local_portals` in that country entry | Nothing else |
| Change banner wording/colors | `visual_banner` + `theme` keys in the locale profile (per-language labels) | Layout constants (CHAR_W, PANEL_FRAC) in `scripts/render_overlay.py` only for structural changes |
| Force a different image format | Pass `--out banner.svg` (stdlib fallback) | `.png`/`.jpg` output is discouraged; the validator flags non-webp filenames |
| Add an eval case | Append a case to `evals/evals.json` (with `automated_checks` where scriptable) | Nothing else - `--run-evals` picks it up |
| Change packaging | Edit the CONFIG constants (`EXPECTED_*`, `LITE_INCLUDE_FIXED`) in `scripts/build_dist.py` | Nothing else |
| Add a new output box | Extend the 6-box contract in `SKILL.md` + payload keys + loader maps in both gate scripts | This is a version bump (semver in SKILL.md frontmatter) |

Design invariants that keep it modular:

1. Scripts never hardcode locales - they read `data/` files with safe
   fallbacks.
2. Banned phrases and injection signatures have ONE home (the dictionary JSON
   block) shared by the model and the scripts.
3. Exit-code contract (0/1/2) is identical across scripts, so runtimes can
   switch to the Lite fallback on any exit 2.
4. The 6-box loader accepts three input shapes (payload JSON, box directory,
   combined markdown) - feeds stay swappable.
5. `build_dist.py --run-evals` is the regression harness; run it after any
   edit.

## 13. Troubleshooting

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `validate_output` errors "SEO title is ALL CAPS" or "contains parentheses" | Employer title pasted verbatim into Box 6 | Optimize the visible title (Tier 2): Title Case + qualifier + city + company; keep the verbatim string ONLY in Box 2 |
| `validate_output` errors "JSON-LD title must be the employer title verbatim" | Schema title edited to the optimized form | Restore the exact employer string in Box 2 - Google requires it unaltered |
| `validate_output` errors "use .webp instead" | Featured image delivered as .png/.jpg | Render WebP (`render_overlay.py --out banner.webp`) or convert; SVG only without Pillow |
| WebP overlay exits 2 | Pillow not installed | `pip install Pillow`, or use `.svg` fallback |
| Banner background photo rejected | Not loadable / wrong format | Check the path; any Pillow-readable raster works (webp, png, jpg) - it is center-cropped to 16:9 |
| `fact_diff` exits 1 on a number you know is real | Token missing from record/excerpt | Add it to `grounded_facts` (at extraction) or pass `--allowlist` |
| `validate_output` complains "hallucinated validThrough" | JSON-LD includes a deadline the record does not have | Fix the record (Tier 1-3 fetch) or delete the JSON-LD line - never both-keep |
| Box 5 gap error | One blank line instead of two | Exactly two blank lines = one `\n\n\n` |
| Search returns nothing on every keyword | Country alias not matching | Check `aliases` in `country_job_portals.json`, or use the exact country name |
| LinkedIn listing blocked at fetch | Auth wall | Expected: the skill auto-runs Tier 2 (ATS mirror); check `fetch_tier` |
| `validate_output.py` exit 2 | Script/usage failure | Switch that run to the manual checklist (Lite behavior), report the bug |
| Meta description flagged < 145 | Too short | Aim 145-158 characters; the validator prints the current count |
| Overlap failure | Source sentences reused | Rewrite per `references/quality_pass.md` synthesis technique |

## 14. FAQ

**Can it publish to WordPress directly?** No, by design. It produces
copy-ready boxes; publishing stays a human action.

**Does it need API keys?** No. Search uses the host's web tool; scripts are
stdlib-only.

**What if the listing has no salary or deadline?** Boxes show "not specified
in source listing" (localized), JSON-LD omits `baseSalary`/`validThrough`,
the banner omits the salary chip, and the delivery note lists the missing
fields.

**Which languages can it write in?** Nine built-in locales (en-US, en-GB,
en-IN, en-CA, en-AU, de, it, es, fr) plus any language you configure per
section 12.

**How is duplicate content prevented?** A 5-gram overlap gate (< 30% vs the
source excerpt) plus the anti-AI cadence dictionary - the post is a rewrite,
not a scrape.

**Is the schema Google-compliant?** Box 2 follows the Google JobPosting rich
results contract (`references/jobposting_schema_rules.md`), including the
verbatim employer title; confirm on the live URL with the Rich Results Test
after publishing.

**Why does the featured image contain text?** Because a banner with
`OFFERTA DI LAVORO - VISUAL MERCHANDISER - MILANO - €35.000–€45.000` sells
the click in the feed; a generic store photo says nothing. The text panel is
composited programmatically (never AI-rendered), so spelling and accents are
always correct.

**Why is the JSON-LD title ALL CAPS while the SEO title is Title Case?**
Google's JobPosting guidelines ask third-party hosts to pass the employer's
title through unaltered in structured data, but its editorial guidelines
discourage ALL-CAPS in the visible title. Hence three tiers (section 1.1).

**How do I verify my install?** Run
`python3 scripts/build_dist.py --run-evals` inside
`job-search-to-wp-publisher/`. Every automated check green = install intact.

## 15. License and credits

Architecture adapted from the `source-to-content-publisher` reference skill
(module layout, adapter pattern, fact-ledger discipline, exit-code contract).
Ban-list seed concepts credit the MIT-licensed humanize catalogs referenced
there. This package's text, data, and code were written new for v2.0.0;
v2.1.0 added the featured job-post banner (WebP, locale overlay panel) and
the three-tier title strategy.
