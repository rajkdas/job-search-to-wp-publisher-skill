# Social Playbook (Facebook + LinkedIn, Job-Seeker Optimized)

Purpose: Box 3 and Box 4 rules. The two posts are platform-native, written in
`writing_language`, and never identical. Load in Stage 5 after Box 1 passes.

## 1. Shared rules

1. Language: `writing_language` (locale profile `social` style notes apply).
2. Both boxes contain the literal placeholder `[BLOG_POST_URL]` - never a
   constructed URL.
3. Grounding: every fact (role, city, salary, work model, deadline) comes from
   the JobRecord. Same bar as Box 1. Missing salary -> omit the claim or say
   it is not stated; never dress it up.
4. Hashtags: 3-5 per post (validator-enforced). Draw from the locale profile
   `hashtags_common` plus role/city tags. No banned phrases.
5. Distinctness: Box 3 and Box 4 must differ in hook, structure, and
   vocabulary (validator: similarity < 0.8).
6. No engagement bait ("comment YES", "tag 3 friends", "share for reach").
7. No fake urgency beyond grounded deadlines; a real deadline may be stated
   once.
8. Titles in hooks use the optimized Tier 2 form (Title Case + city) from Box
   6 - never the ALL CAPS employer string ("Visual Merchandiser a Milano",
   not "VISUAL MERCHANDISER (WINDOW DRESSER)").

## 2. Box 3 - Facebook (job-seeker optimized)

Structure:

```text
[Scroll-stopping hook: role + city + salary (if stated), 1-2 lines, plain words]

[1 short connective sentence grounded in the listing]

- [highlight 1: work model or day-to-day]
- [highlight 2: a concrete requirement or perk]
- [highlight 3: deadline or how to apply]

Full details and the official application link:
[BLOG_POST_URL]

[3-5 hashtags]
```

Style: warm, plain-spoken, group-friendly. Short lines. Sentence case. Emoji
at most one, only if the locale profile's facebook_style allows it; default
none.

## 3. Box 4 - LinkedIn (job-seeker optimized)

Structure:

```text
[Professional hook: what the person will own or build, 1-2 lines]

[Qualifications summary: 2-3 concrete requirements from the record,
written as short statements, not a wall of text]

[One grounded context line: team, work model, or deadline]

Apply via the official listing:
[BLOG_POST_URL]

[3-5 industry hashtags]
```

Style: professional and specific. No hype stacks (Tier rules apply to social
too). No first-person job-seeker roleplay - the voice is a job guide sharing
an opening.

## 4. Localization examples

- de (Facebook hook): "Senior Python Backend Developer (m/w/d) in Berlin -
  4.800 bis 5.600 Euro brutto pro Monat im Hybrid-Modell."
- es (LinkedIn hook): "La empresa TechFlow busca Senior Python Backend
  Developer en Austin: modelo hibrido y salario de 128.000 a 156.000 dolares
  al ano." (Write real accents in output; avoid ASCII fallbacks.)
- it (Facebook): "Ricerchiamo Senior Python Backend Developer a Austin (USA)
  - da 128.000 a 156.000 dollari all'anno, annuncio ufficiale dentro."

## 5. Anti-patterns (both platforms)

1. Copy-pasting Box 1 paragraphs as the post body.
2. Salary claims not in the record; "competitive salary" filler.
3. Multiple links or tracking URLs; only `[BLOG_POST_URL]`.
4. Mentioning the blog's own brand more than once; the job is the subject.
5. Hashtag spam (> 5) or banned AI phrases.

## 6. Regeneration rule (Stage 6 option 2)

When the user asks to regenerate a social box, keep the other box untouched
and re-verify distinctness plus hashtag counts after the rewrite.
