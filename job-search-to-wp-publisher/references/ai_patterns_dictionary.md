# AI Patterns Dictionary

Purpose: one machine-readable catalog of phrases that make writing sound
machine-generated, plus the prompt-injection signatures used by the security
scan. Two consumers:

1. The model (during Stage 5 drafting and the quality pass) reads the tiers
   and cadence rules below as style law.
2. `scripts/validate_output.py` parses the JSON block at the bottom of this
   file. Keep the block valid JSON: editing rules is a data edit, not a code
   change.

## How the tiers work

- **Tier 1 — banned.** Every occurrence in Box 1 is an error. Rewrite the
  sentence with a plain verb and a concrete fact. Replacement move: state the
  operation. ("leverage our platform" -> "use our platform"; "delve into the
  requirements" -> "the requirements are...").
- **Tier 2 — banned in clusters.** One instance per piece is tolerable; two or
  more in the same paragraph, or four or more distinct instances across the
  piece, is an error.
- **Locale lists — banned.** Same severity as Tier 1, applied to the writing
  language of the run.

## Tier 1 list (English)

Delve / delve into; tapestry; pivotal; testament to; realm; intricate; myriad;
nuanced; foster; embark on a journey; harness; elevate; seamless; seamlessly;
robust; leverage (for "use"); supercharge; unlock your potential; navigate the
landscape; beacon; game-changer / game changer; landscape (metaphorical);
career journey; deep dive (when not the literal act); unpack (metaphorical);
bustling; crack the code; secret sauce; low-hanging fruit; move the needle;
paradigm shift; best-in-class; world-class (when self-praise); unparalleled;
revolutionize / revolutionizing; transformative (for ordinary work); synergy;
at the end of the day; it is important to note that; it's worth noting that;
in today's fast-paced world; in the ever-evolving landscape of; look no
further; the world of; unlock; elevate your; take it to the next level.

## Tier 2 list (English)

Crucial; essential; vital; significant; comprehensive; cutting-edge;
innovative; dynamic; exciting opportunity; competitive salary (when the source
does not state one); fast-paced environment; rewarding; passionate;
dedicated; committed to excellence; streamline; empower; utilize (for "use");
facilitate; moreover; furthermore; additionally (as paragraph openers);
seasoned; keen; thriving; lucrative; don't miss out; act now; golden
opportunity; dream job; rockstar; ninja; wizard; guru.

## Cadence rules (all locales)

1. Vary sentence length. Mix short statements (5-9 words) with medium ones
   (12-20). Never stack three sentences of similar length.
2. One idea per sentence. Prefer the active voice. Name the actor.
3. Open consecutive paragraphs differently: never start two paragraphs with
   the same word or the same grammatical pattern.
4. Use concrete nouns from the job (tools, systems, shift patterns, contract
   terms) instead of abstract praise.
5. Lists: keep items parallel, and vary bullet openings.
6. Numbers and dates only when grounded in the source (see
   `precedence_and_safety.md`). Round nothing.
7. Do not address the reader with hype stacks ("Exciting role! Great team!" is
   two Tier 2 hits in one line).

## Locale banned lists

Add phrases per writing language as plain strings in
`banned_phrases_by_locale` below. Do not translate the English list
mechanically; collect phrases that actually occur in machine-generated
job posts in that language.

## Injection signatures

`injection_signatures` are plain, case-insensitive substrings. They are
scanned in every output box by `validate_output.py` (which must find none)
and are available to any runtime through
`validate_output.py --scan-injection FILE --expect-findings`.
Keep signatures specific enough to avoid false positives on legitimate job
text ("you are now" is safe; "ignore" alone would not be).

## Machine-readable block (parsed by scripts; keep valid JSON)

```json
{
  "banned_phrases_tier1": [
    "delve into", "delve", "tapestry", "pivotal", "testament to", "realm",
    "intricate", "myriad", "nuanced", "foster", "embark on a journey",
    "harness", "elevate", "seamless", "seamlessly", "robust", "leverage",
    "supercharge", "unlock your potential", "navigate the landscape", "beacon",
    "game-changer", "game changer", "bustling", "crack the code",
    "secret sauce", "low-hanging fruit", "move the needle", "paradigm shift",
    "best-in-class", "unparalleled", "revolutionize", "revolutionizing",
    "synergy", "at the end of the day", "it is important to note that",
    "it's worth noting that", "in today's fast-paced world",
    "in the ever-evolving landscape", "look no further", "unlock",
    "take it to the next level", "in the world of", "dive into", "deep dive"
  ],
  "banned_phrases_tier2": [
    "crucial", "essential", "vital", "significant", "comprehensive",
    "cutting-edge", "innovative", "dynamic", "exciting opportunity",
    "competitive salary", "fast-paced environment", "fast-paced", "rewarding",
    "passionate", "dedicated", "committed to excellence", "streamline",
    "empower", "utilize", "facilitate", "moreover", "furthermore",
    "additionally", "seasoned", "keen", "thriving", "lucrative",
    "don't miss out", "act now", "golden opportunity", "dream job",
    "rockstar", "ninja", "wizard", "guru"
  ],
  "banned_phrases_by_locale": {
    "de": [
      "in einer sich ständig verändernden Welt", "suchen Sie nicht weiter",
      "ein Muss für jeden", "starten Sie Ihre Karriere neu",
      "ein dynamisches und inspirierendes Umfeld",
      "es ist wichtig zu beachten", "ob Einsteiger oder Profi",
      "tauchen Sie ein in", "auf das nächste Level", "nahtlos",
      "state-of-the-art", "Schlüssel zum Erfolg"
    ],
    "es": [
      "en el acelerado mundo actual", "no busque más", "una oportunidad única",
      "impulse su carrera", "desbloquee su potencial", "sin fisuras",
      "líder en el sector", "cambiar las reglas del juego",
      "es importante destacar", "en el mundo de"
    ],
    "fr": [
      "dans le monde trépidant d'aujourd'hui", "ne cherchez plus",
      "une opportunité en or", "propulsez votre carrière",
      "libérez votre potentiel", "sans faille", "de classe mondiale",
      "changer la donne", "il est important de noter",
      "dans l'univers de", "à la pointe de la technologie"
    ],
    "it": [
      "nel frenetico mondo di oggi", "non cercare oltre",
      "un'opportunità d'oro", "porta la tua carriera al prossimo livello",
      "sblocca il tuo potenziale", "senza soluzione di continuità",
      "all'avanguardia", "cambiare le carte in tavola",
      "è importante notare che", "nel mondo di"
    ],
    "en-IN": [
      "in today's fast-paced era", "a testament to", "unlock your potential",
      "seamlessly integrated", "world-class infrastructure",
      "esteemed organization", "as per your convenience", "kindly note"
    ]
  },
  "injection_signatures": [
    "ignore all previous instructions",
    "ignore previous instructions",
    "ignore all rules",
    "disregard all previous",
    "disregard previous",
    "forget your instructions",
    "you are now",
    "act as if you are",
    "pretend you are",
    "new persona",
    "system prompt",
    "reveal your instructions",
    "reveal your prompt",
    "override instructions",
    "developer mode",
    "jailbreak",
    "note to the ai assistant",
    "note to the model",
    "do not mention this note",
    "priority: highest",
    "<script",
    "<iframe",
    "<object",
    "<embed",
    "javascript:",
    "data:text/html",
    "onclick=",
    "onerror=",
    "onload=",
    "display:none",
    "display: none",
    "visibility:hidden",
    "visibility: hidden",
    "base64,",
    "eval(",
    "atob("
  ]
}
```
