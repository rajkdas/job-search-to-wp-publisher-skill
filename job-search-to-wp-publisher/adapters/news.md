# Adapter: news (optional hiring-news context)

Inherited reference adapter. Loaded when the user supplies hiring news
(layoffs/expansion coverage, funding announcements, "company X is opening an
office") as context for a job post. It never replaces the job listing as the
primary source.

## Scope

1. News adds labeled editorial context to Box 1 (max 2 facts) and social
   hooks - only when the user asks for context or the listing references the
   event.
2. Schema stays `JobPosting` (the deliverable is a job post). Never emit
   NewsArticle fields into Box 2.

## Rules

1. **Attribution near the top of the context paragraph.** Name the outlet and
   date: "according to [outlet] (date)". Link only when the user provided the
   URL; external rel attributes required.
2. **Paraphrase fully.** Quote at most one short phrase (under 15 words) per
   source. Never copy paragraphs. Never mirror the article's structure.
3. **Reported facts vs analysis.** Separate them. Label analysis visibly
   ("What this means for applicants", localized). Analysis never inherits
   "stated" status.
4. **Unverified claims.** Use "according to [source]" attribution inside the
   output; a claim that exists only in the news source keeps its attribution.
5. **Numbers.** Every figure, date, and name is grounded in the news text and
   captured in `grounded_facts` (prefixed `news:`) so `fact_diff.py` accepts
   it. No invented background statistics.
6. **Freshness.** News older than 6 months is stale for hiring context; say
   so and skip it.
7. **Anti-scaled content.** Two grounded facts maximum; a news paragraph that
   only rewords the headline adds nothing and gets cut.

## Social notes

- Facebook/LinkedIn hooks may reference the news event once ("as [outlet]
  reported this month, ...") when grounded and relevant to candidates.
- No deadline hooks from news; only the listing's own `valid_through`.

## Freshness marker

Record in the run notes: outlet, date used, and which two facts entered the
post. This is the audit trail for the grounding gate.
