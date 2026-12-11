#!/usr/bin/env python3
"""validate_output.py -- the delivery gate for job-search-to-wp-publisher.

Runs automated assertions across all 6 output boxes:

  Box 1  WordPress post   : 700-1,400 words; valid H2/H3 hierarchy; zero
                            banned AI phrases (Tier 1 + Tier 2 cluster rule
                            from references/ai_patterns_dictionary.md);
                            < 30% 5-gram overlap with raw_source_excerpt;
                            external links carry rel/target.
  Box 2  JSON-LD          : parseable <script type="application/ld+json">
                            with required JobPosting properties; zero
                            hallucinated baseSalary / validThrough (presence
                            must match the JobRecord exactly); title equals
                            the employer title VERBATIM (Google rule: never
                            rewrite the schema title, casing included).
  Box 3  Facebook post    : non-empty; contains [BLOG_POST_URL]; 3-5 hashtags.
  Box 4  LinkedIn post    : same, plus distinctness vs Box 3.
  Box 5  Salary + Expiry  : exactly one blank-2-line gap (\\n\\n\\n); labels
                            match the locale profile; salary/expiry match the
                            JobRecord or use the "not specified" phrase.
  Box 6  SEO metadata     : SEO title Title Case (never ALL CAPS, never
                            parentheses), role + city present; featured-image
                            filename .webp (png/jpg = error, svg = fallback).
  All boxes               : prompt-injection signature scan.

Exit codes (contract, same as the other scripts in this skill):
  0 = pass (zero error-severity failures)
  1 = content failures found (repair and re-run)
  2 = script or usage failure (bad arguments, unreadable input, crash).
      Exit 2 is never a content verdict: Lite runtimes switch to the manual
      checklist in that case.

Warnings never change the exit code. The model parses the report; it never
accepts a prose "looks clean".

Anti-gaming contract (enforced by SKILL.md, not by this script):
  - Never edit a draft only to make a check stop firing; fix what the check names.
  - Never drop an input field or a flag to get a pass.
  - Treat warnings as questions to answer, not orders.

Usage:
  validate_output.py --payload-json OUTPUT.json [--job-record RECORD.json] [options]
  validate_output.py --input-dir BOXDIR --job-record RECORD.json [options]
  validate_output.py --input-file COMBINED.md --job-record RECORD.json [options]

Options:
  --locale XX          locale code (default: derived from location_country)
  --min-words N        Box 1 minimum words (default 700)
  --max-words N        Box 1 maximum words (default 1400)
  --max-overlap N      max 5-gram overlap percent (default 30)
  --salary-label TXT   override Box 5 first label (default: locale profile)
  --expiry-label TXT   override Box 5 second label (default: locale profile)
  --report json|text   report format (default: text on stderr, JSON on stdout)
  --strict             treat warnings as errors
  --list-checks        print the check catalog and exit 0
  --scan-injection F   standalone mode: scan a text file for injection
                       signatures; use --expect-findings to invert the verdict
"""

import argparse
import difflib
import html as html_mod
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
REFERENCES_DIR = REPO_ROOT / "references"
DATA_DIR = REPO_ROOT / "data"
LOCALES_DIR = DATA_DIR / "locale_profiles"

BOX_KEYS = {1: "box1_post_html", 2: "box2_jsonld", 3: "box3_facebook",
            4: "box4_linkedin", 5: "box5_salary_expiry", 6: "box6_seo_meta"}
BOX_FILES = {1: "box1_post.html", 2: "box2_jsonld.txt", 3: "box3_facebook.txt",
             4: "box4_linkedin.txt", 5: "box5_salary_expiry.txt",
             6: "box6_seo_meta.txt"}

DEFAULT_NOT_SPECIFIED = ["not specified in source listing", "not specified"]
DEFAULT_SALARY_LABEL = "Salary"
DEFAULT_EXPIRY_LABEL = "Expiry Date"
COUNTRY_LOCALE_OVERRIDES = {
    "united states": "en-US", "usa": "en-US", "us": "en-US",
    "united kingdom": "en-GB", "uk": "en-GB",
    "india": "en-IN", "canada": "en-CA", "germany": "de", "deutschland": "de",
    "australia": "en-AU", "italy": "it", "italia": "it",
    "spain": "es", "españa": "es", "france": "fr",
}

TAG_RE = re.compile(r"<[^>]+>")
HEADING_RE = re.compile(r"<(h[1-6])[^>]*>", re.I)
LDJSON_RE = re.compile(
    r"<script[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
    re.S | re.I,
)
EXTERNAL_A_RE = re.compile(
    r"<a\s[^>]*href=[\"'](https?://[^\"']+)[\"'][^>]*>", re.I)
HASHTAG_RE = re.compile(r"#\w+")
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
FILENAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*-featured\.(webp|png|jpg|jpeg|svg)$")
UPPER_TITLE_MIN_LETTERS = 6   # below this, case ratio is meaningless
UPPER_TITLE_RATIO = 0.8       # uppercase share that reads as ALL CAPS


# ---------------------------------------------------------------------------
# Loading helpers (kept in sync with fact_diff.py -- same parsing contracts)
# ---------------------------------------------------------------------------

def strip_tags(raw):
    return re.sub(r"\s+", " ", html_mod.unescape(TAG_RE.sub(" ", raw))).strip()


def parse_combined_md(raw):
    boxes = {}
    parts = re.split(r"(?im)^#{1,6}\s*Box\s*([1-6])\b.*$", raw)
    for i in range(1, len(parts) - 1, 2):
        n = int(parts[i])
        body = parts[i + 1]
        fence = re.search(r"```[a-zA-Z]*\s*\n(.*?)```", body, re.S)
        boxes[n] = fence.group(1).strip() if fence else body.strip()
    return boxes


def load_inputs(args):
    record = None
    boxes = {}
    if args.payload_json:
        payload = json.loads(Path(args.payload_json).read_text(encoding="utf-8"))
        record = payload.get("job_record")
        raw_boxes = payload.get("boxes", {})
        boxes = {n: raw_boxes.get(k, "") for n, k in BOX_KEYS.items()}
    elif args.input_dir:
        base = Path(args.input_dir)
        boxes = {n: (base / f).read_text(encoding="utf-8")
                 for n, f in BOX_FILES.items()}
    elif args.input_file:
        boxes = parse_combined_md(Path(args.input_file).read_text(encoding="utf-8"))
    if args.job_record:
        record = json.loads(Path(args.job_record).read_text(encoding="utf-8"))
    if record is None:
        raise SystemExit(json.dumps({"errors": [
            {"message": "no JobRecord: pass --job-record or a payload with job_record"}]}))
    return boxes, record


def load_pattern_dictionary():
    """Parse the machine-readable JSON block inside references/ai_patterns_dictionary.md."""
    path = REFERENCES_DIR / "ai_patterns_dictionary.md"
    data = {"banned_phrases_tier1": [], "banned_phrases_tier2": [],
            "banned_phrases_by_locale": {}, "injection_signatures": []}
    try:
        text = path.read_text(encoding="utf-8")
        m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
        if m:
            loaded = json.loads(m.group(1))
            data.update({k: v for k, v in loaded.items() if k in data})
    except Exception:
        pass  # missing dictionary degrades to structural checks only
    return data


def resolve_locale(args, record):
    if args.locale:
        return args.locale
    country = str(record.get("location_country", "")).strip().lower()
    if country in COUNTRY_LOCALE_OVERRIDES:
        return COUNTRY_LOCALE_OVERRIDES[country]
    try:
        portals = json.loads((DATA_DIR / "country_job_portals.json").read_text(encoding="utf-8"))
        for slug, c in portals.get("countries", {}).items():
            names = [c.get("country_name", "").lower()] + [a.lower() for a in c.get("aliases", [])]
            if country in names:
                return c.get("locale", "en-US")
    except Exception:
        pass
    return "en-US"


def load_locale_profile(locale):
    path = LOCALES_DIR / f"{locale}.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


# ---------------------------------------------------------------------------
# Text analysis helpers
# ---------------------------------------------------------------------------

def words_of(text):
    return re.findall(r"\S+", strip_tags(text))


def ngram_tokens(text):
    t = strip_tags(text).lower()
    t = re.sub(r"[^a-z0-9àâäéèêëíìîóòôúùûüçñß]+", " ", t)
    return t.split()


def five_gram_overlap(source, output):
    def grams(tokens, n=5):
        return set(tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1))
    src, out = grams(ngram_tokens(source)), grams(ngram_tokens(output))
    if not out:
        return 0.0, 0, 0
    shared = len(src & out)
    return 100.0 * shared / len(out), shared, len(out)


def paragraphs_of(text):
    return [p for p in re.split(r"\n{2,}|(?=#{1,6}\s)|</(?:h2|h3|p)>", text) if p and p.strip()]


class Report:
    def __init__(self):
        self.findings = []

    def add(self, box, check, severity, message):
        self.findings.append({"box": box, "check": check, "severity": severity,
                              "message": message})

    def error(self, box, check, message):
        self.add(box, check, "error", message)

    def warn(self, box, check, message):
        self.add(box, check, "warning", message)

    def info(self, box, check, message):
        self.add(box, check, "info", message)


# ---------------------------------------------------------------------------
# Box checks. Each takes (boxes, record, ctx, report). To add a new check,
# write a function and register it in CHECKS below -- nothing else changes.
# ---------------------------------------------------------------------------

def check_b1_word_count(boxes, record, ctx, rep):
    n = len(words_of(boxes.get(1, "")))
    if n < ctx["min_words"]:
        rep.error("box1", "b1_word_count", f"{n} words < minimum {ctx['min_words']}")
    elif n > ctx["max_words"]:
        rep.error("box1", "b1_word_count", f"{n} words > maximum {ctx['max_words']}")
    else:
        rep.info("box1", "b1_word_count", f"{n} words (target {ctx['min_words']}-{ctx['max_words']})")


def check_b1_heading_hierarchy(boxes, record, ctx, rep):
    html_text = boxes.get(1, "")
    headings = [m.group(1).lower() for m in HEADING_RE.finditer(html_text)]
    if any(h == "h1" for h in headings):
        rep.error("box1", "b1_heading_hierarchy", "Box 1 must not contain <h1> (WordPress renders the post title)")
    h2s = [h for h in headings if h == "h2"]
    if not h2s:
        rep.error("box1", "b1_heading_hierarchy", "Box 1 needs at least one <h2> section")
    first_h2 = next((i for i, h in enumerate(headings) if h == "h2"), None)
    if first_h2 is not None:
        for i, h in enumerate(headings[:first_h2]):
            if h in ("h3", "h4", "h5", "h6"):
                rep.error("box1", "b1_heading_hierarchy",
                          f"<{h}> appears before the first <h2>")
                break
    else:
        for h in headings:
            if h in ("h3", "h4"):
                rep.error("box1", "b1_heading_hierarchy",
                          f"<{h}> present without any <h2>")
                break


def check_b1_banned_phrases(boxes, record, ctx, rep):
    text = strip_tags(boxes.get(1, "")).lower()
    dic = ctx["dictionary"]
    for phrase in dic.get("banned_phrases_tier1", []):
        c = text.count(phrase.lower())
        if c:
            rep.error("box1", "b1_banned_phrases",
                      f"Tier 1 AI phrase \"{phrase}\" used {c}x - rewrite it")
    tier2 = dic.get("banned_phrases_tier2", [])
    if tier2:
        per_para_total = {}
        total_hits = set()
        paras = [strip_tags(p).lower() for p in paragraphs_of(boxes.get(1, ""))]
        for phrase in tier2:
            hits = [i for i, p in enumerate(paras) if phrase.lower() in p]
            if hits:
                total_hits.add(phrase)
            for i in hits:
                per_para_total.setdefault(i, set()).add(phrase)
        for i, phrases in per_para_total.items():
            if len(phrases) >= 2:
                rep.error("box1", "b1_banned_phrases",
                          f"Tier 2 AI phrases clustered in one paragraph: {sorted(phrases)[:3]}")
        if len(total_hits) >= 4:
            rep.error("box1", "b1_banned_phrases",
                      f"{len(total_hits)} distinct Tier 2 AI phrases across the piece "
                      f"(max 3): {sorted(total_hits)[:5]}")
    locale_phrases = dic.get("banned_phrases_by_locale", {}).get(ctx["locale"], [])
    for phrase in locale_phrases:
        if phrase.lower() in text:
            rep.error("box1", "b1_banned_phrases",
                      f"locale AI phrase \"{phrase}\" found (locale {ctx['locale']})")


def check_b1_overlap(boxes, record, ctx, rep):
    src = record.get("raw_source_excerpt") or ""
    if not src.strip():
        rep.warn("box1", "b1_overlap", "raw_source_excerpt empty - overlap not verifiable")
        return
    pct, shared, out_n = five_gram_overlap(src, boxes.get(1, ""))
    if pct >= ctx["max_overlap"]:
        rep.error("box1", "b1_overlap",
                  f"5-gram overlap {pct:.1f}% >= {ctx['max_overlap']}% ({shared}/{out_n} grams shared) - rewrite closer to the source")
    else:
        rep.info("box1", "b1_overlap", f"5-gram overlap {pct:.1f}% ({shared}/{out_n} grams, limit {ctx['max_overlap']}%)")


def check_b1_external_links(boxes, record, ctx, rep):
    for m in EXTERNAL_A_RE.finditer(boxes.get(1, "")):
        tag = m.group(0)
        href = m.group(1)
        rel_m = re.search(r"rel=[\"']([^\"']*)[\"']", tag)
        rel = (rel_m.group(1).lower() if rel_m else "")
        missing = [t for t in ("nofollow", "noopener") if t not in rel]
        if missing:
            rep.error("box1", "b1_external_links",
                      f"link {href} missing rel token(s): {', '.join(missing)}")
        if 'target="_blank"' not in tag and "target='_blank'" not in tag:
            rep.warn("box1", "b1_external_links", f"link {href} should open in a new tab (target=\"_blank\")")


def check_injection(boxes, record, ctx, rep):
    dic = ctx["dictionary"]
    sigs = dic.get("injection_signatures", [])
    for n in sorted(boxes):
        raw = boxes.get(n, "")
        if n == 2:
            # The ld+json wrapper itself is legitimate; scan only its payload.
            m = LDJSON_RE.search(raw)
            raw = m.group(1) if m else raw
        # Scan RAW text: tag-stripping would hide leaked <script>/<iframe> tags.
        text = raw.lower()
        for sig in sigs:
            if sig.lower() in text:
                rep.error(f"box{n}", "injection_signature",
                          f"injection signature \"{sig}\" leaked into Box {n} - strip it and re-render")


def check_b1_title_presence(boxes, record, ctx, rep):
    """The verbatim employer title must anchor the post (Quick Facts row or
    prose). Synonym pairings per locale profile are additional, never a
    replacement - see references/seo_geo_rules.md section 1a."""
    title = re.sub(r"\s+", " ", str(record.get("job_title", ""))).strip()
    if title and re.sub(r"\s+", " ", strip_tags(boxes.get(1, ""))).lower().find(title.lower()) < 0:
        rep.warn("box1", "b1_title_presence",
                 f"verbatim job title {title!r} not found in Box 1 (Quick Facts must carry it)")


def check_b2_jsonld(boxes, record, ctx, rep):
    raw = boxes.get(2, "")
    m = LDJSON_RE.search(raw)
    if not m:
        rep.error("box2", "b2_valid_json", "no <script type=\"application/ld+json\"> block found")
        return
    try:
        obj = json.loads(m.group(1))
    except Exception as exc:
        rep.error("box2", "b2_valid_json", f"JSON-LD does not parse: {exc}")
        return
    if "schema.org" not in str(obj.get("@context", "")):
        rep.error("box2", "b2_required_props", "@context must reference schema.org")
    if str(obj.get("@type", "")) != "JobPosting":
        rep.error("box2", "b2_required_props", f"@type must be JobPosting, found {obj.get('@type')!r}")
    for prop in ("title", "description", "datePosted", "employmentType"):
        if not obj.get(prop):
            rep.error("box2", "b2_required_props", f"missing required JobPosting property '{prop}'")
    # Tier 1 of the three-tier title strategy: the schema title passes the
    # employer string through EXACTLY as received (casing included), even
    # when it is ALL CAPS - Google's JobPosting rule for third-party hosts.
    schema_title = re.sub(r"\s+", " ", str(obj.get("title", ""))).strip()
    record_title = re.sub(r"\s+", " ", str(record.get("job_title", ""))).strip()
    if schema_title and record_title and schema_title != record_title:
        rep.error("box2", "b2_title_verbatim",
                  f"JSON-LD title {schema_title!r} must be the employer title verbatim "
                  f"({record_title!r}) - optimize the visible title in Box 6, never the schema")
    org = obj.get("hiringOrganization")
    if not isinstance(org, dict) or not org.get("name"):
        rep.error("box2", "b2_required_props", "hiringOrganization.name is required")
    if not obj.get("jobLocation") and obj.get("jobLocationType") != "TELECOMMUTE":
        rep.error("box2", "b2_required_props",
                  "jobLocation required (or jobLocationType=TELECOMMUTE for remote roles)")
    # datePosted must match the record exactly
    dp = str(obj.get("datePosted", ""))
    if dp and record.get("date_posted") and not dp.startswith(record["date_posted"]):
        rep.error("box2", "b2_dates", f"datePosted {dp} != JobRecord date_posted {record['date_posted']}")
    # validThrough: presence must match the record exactly
    has_vt = "validThrough" in obj and obj.get("validThrough")
    if record.get("valid_through_iso"):
        if not has_vt:
            rep.warn("box2", "b2_valid_through", "JobRecord has valid_through_iso but JSON-LD omits validThrough")
        elif not str(obj["validThrough"]).startswith(str(record["valid_through_iso"])):
            rep.error("box2", "b2_valid_through",
                      f"validThrough {obj['validThrough']} != JobRecord valid_through_iso {record['valid_through_iso']}")
    elif has_vt:
        rep.error("box2", "b2_valid_through",
                  "hallucinated validThrough: JobRecord.valid_through_iso is null")
    # baseSalary: presence must match the record exactly
    salary_known = record.get("salary_min") is not None or record.get("salary_raw")
    has_salary = "baseSalary" in obj and obj.get("baseSalary")
    if salary_known:
        if not has_salary:
            rep.warn("box2", "b2_base_salary", "JobRecord has salary data but JSON-LD omits baseSalary")
        else:
            bs = obj["baseSalary"]
            val = bs.get("value") or {}
            lo, hi = record.get("salary_min"), record.get("salary_max")
            if lo is not None and val.get("minValue") is not None and float(val["minValue"]) != float(lo):
                rep.error("box2", "b2_base_salary", f"baseSalary.minValue {val['minValue']} != salary_min {lo}")
            if hi is not None and val.get("maxValue") is not None and float(val["maxValue"]) != float(hi):
                rep.error("box2", "b2_base_salary", f"baseSalary.maxValue {val['maxValue']} != salary_max {hi}")
            if record.get("salary_unit"):
                unit = bs.get("unitText") or (bs.get("value") or {}).get("unitText")
                if unit != record["salary_unit"]:
                    rep.warn("box2", "b2_base_salary",
                             f"unitText {unit!r} != salary_unit {record['salary_unit']!r}")
            if record.get("salary_currency") and bs.get("currency") != record["salary_currency"]:
                rep.warn("box2", "b2_base_salary",
                         f"currency {bs.get('currency')!r} != salary_currency {record['salary_currency']!r}")
    elif has_salary:
        rep.error("box2", "b2_base_salary",
                  "hallucinated baseSalary: JobRecord has no salary data")


def _hashtag_count(text):
    return len(set(HASHTAG_RE.findall(text)))


def _social_checks(n, name, boxes, ctx, rep):
    text = boxes.get(n, "").strip()
    if len(text) < 40:
        rep.error(f"box{n}", f"b{n}_social_nonempty", f"{name} post is empty or too short")
        return
    if "[BLOG_POST_URL]" not in text:
        rep.error(f"box{n}", f"b{n}_social_link", f"{name} post must contain the [BLOG_POST_URL] placeholder")
    tags = _hashtag_count(text)
    if not (3 <= tags <= 5):
        rep.error(f"box{n}", f"b{n}_social_hashtags",
                  f"{name} post needs 3-5 hashtags, found {tags}")
    else:
        rep.info(f"box{n}", f"b{n}_social_hashtags", f"{tags} hashtags")


def check_b3_facebook(boxes, record, ctx, rep):
    _social_checks(3, "Facebook", boxes, ctx, rep)


def check_b4_linkedin(boxes, record, ctx, rep):
    _social_checks(4, "LinkedIn", boxes, ctx, rep)
    a, b = strip_tags(boxes.get(3, "")).lower(), strip_tags(boxes.get(4, "")).lower()
    if a and b and difflib.SequenceMatcher(None, a, b).ratio() >= 0.8:
        rep.error("box4", "b4_distinct", "Box 3 and Box 4 are near-identical - write separate platform-native copy")


def check_b5_salary_expiry(boxes, record, ctx, rep):
    raw = boxes.get(5, "").replace("\r\n", "\n")
    parts = raw.split("\n\n\n")
    if len(parts) != 2:
        rep.error("box5", "b5_gap",
                  f"Box 5 must contain exactly one 2-blank-line gap (\\n\\n\\n); found {len(parts) - 1}")
        return
    salary_part, expiry_part = parts[0].strip(), parts[1].strip()
    sal_label, exp_label = ctx["salary_label"], ctx["expiry_label"]
    if not salary_part.lower().startswith(sal_label.lower()):
        rep.error("box5", "b5_labels", f"first line must start with '{sal_label}:' (found: {salary_part[:40]!r})")
    if not expiry_part.lower().startswith(exp_label.lower()):
        rep.error("box5", "b5_labels", f"second line must start with '{exp_label}:' (found: {expiry_part[:40]!r})")
    ns_phrases = [p.lower() for p in ctx["not_specified"]]
    sal_ns = any(p in salary_part.lower() for p in ns_phrases)
    exp_ns = any(p in expiry_part.lower() for p in ns_phrases)
    if record.get("salary_raw"):
        if sal_ns:
            rep.error("box5", "b5_salary_grounded",
                      "JobRecord has salary data but Box 5 says 'not specified'")
    else:
        if not sal_ns:
            rep.error("box5", "b5_salary_grounded",
                      "JobRecord has no salary: Box 5 must use the 'not specified' phrase (values checked by fact_diff.py)")
        else:
            rep.info("box5", "b5_salary_grounded", "salary correctly marked not specified")
    if record.get("valid_through"):
        if exp_ns:
            rep.error("box5", "b5_expiry_grounded",
                      "JobRecord has valid_through but Box 5 says 'not specified'")
    else:
        if not exp_ns:
            rep.error("box5", "b5_expiry_grounded",
                      "JobRecord has no valid_through: Box 5 must use the 'not specified' phrase")
        else:
            rep.info("box5", "b5_expiry_grounded", "expiry correctly marked not specified")


def check_b6_title_format(title, record, rep):
    """Tier 2 of the three-tier title strategy (references/seo_geo_rules.md
    section 1a): the visible/SEO title is optimized for search - Title Case,
    no parentheses, role + city + company. The ALL CAPS employer string is
    reserved for JSON-LD (Tier 1)."""
    if not title:
        return
    letters = [c for c in title if c.isalpha()]
    if len(letters) >= UPPER_TITLE_MIN_LETTERS:
        upper_ratio = sum(1 for c in letters if c.isupper()) / len(letters)
        if upper_ratio >= UPPER_TITLE_RATIO:
            rep.error("box6", "b6_title_format",
                      f"SEO title is ALL CAPS ({upper_ratio:.0%} uppercase letters) - Google's "
                      "editorial guidelines flag shouting capitalization; use Title Case "
                      "(e.g. 'Visual Merchandiser Window Dresser Milano: Swatch Group')")
    if "(" in title or ")" in title:
        rep.error("box6", "b6_title_format",
                  "SEO title contains parentheses - parentheses dilute keyword focus; "
                  "integrate the qualifier as plain words ('Visual Merchandiser Window Dresser Milano')")
    city = str(record.get("location_city", "") or "").strip()
    if city and city.lower() not in title.lower():
        rep.warn("box6", "b6_title_format",
                 f"SEO title omits the city '{city}' - candidates search role + city; "
                 "add the city for high-intent local queries")


def check_b6_image_filename(fname, rep):
    if not fname:
        return
    if not FILENAME_RE.match(fname):
        rep.warn("box6", "b6_image_filename",
                 f"filename {fname!r} should look like '<slug>-featured.webp'")
        return
    ext = fname.rsplit(".", 1)[1].lower()
    if ext == "webp":
        rep.info("box6", "b6_image_filename", "featured image format webp (recommended)")
    elif ext == "svg":
        rep.warn("box6", "b6_image_filename",
                 "svg is a no-Pillow fallback only - deliver .webp as the primary format")
    else:  # png / jpg / jpeg
        rep.error("box6", "b6_image_filename",
                  f".{ext} featured image: use .webp instead (25-35% smaller, "
                  "accepted by WordPress, Google Images, Facebook, LinkedIn)")


def check_b6_seo_meta(boxes, record, ctx, rep):
    text = boxes.get(6, "")
    lines = {}
    labels = ["SEO Post Title", "URL Slug", "Focus Keyphrase", "Secondary Keywords",
              "Meta Description", "WordPress Category", "WordPress Tags",
              "Featured Image Filename", "Alt Text", "Image Prompt",
              "Image Overlay Text"]
    for label in labels:
        m = re.search(r"(?im)^\s*" + re.escape(label) + r"\s*:\s*(.+)$", text)
        lines[label] = m.group(1).strip() if m else None
    for label in ("SEO Post Title", "URL Slug", "Focus Keyphrase", "Meta Description",
                  "Featured Image Filename", "Alt Text", "Image Prompt"):
        if lines[label] is None:
            rep.error("box6", "b6_required_fields", f"missing '{label}:' line")
    for label in ("Secondary Keywords", "WordPress Category", "WordPress Tags",
                  "Image Overlay Text"):
        if lines[label] is None:
            rep.warn("box6", "b6_recommended_fields", f"missing '{label}:' line")
    title = lines.get("SEO Post Title") or ""
    if title:
        if len(title) > 60:
            rep.error("box6", "b6_title_length", f"SEO title {len(title)} chars > 60")
        elif len(title) < 50:
            rep.warn("box6", "b6_title_length", f"SEO title {len(title)} chars < 50 (aim 50-60)")
        else:
            rep.info("box6", "b6_title_length", f"SEO title {len(title)} chars")
    check_b6_title_format(title, record, rep)
    meta = lines.get("Meta Description") or ""
    if meta:
        if len(meta) > 160:
            rep.error("box6", "b6_meta_length", f"meta description {len(meta)} chars > 160")
        elif len(meta) < 145:
            rep.warn("box6", "b6_meta_length", f"meta description {len(meta)} chars < 145 (aim 145-158)")
        else:
            rep.info("box6", "b6_meta_length", f"meta description {len(meta)} chars")
    slug = lines.get("URL Slug") or ""
    if slug and not SLUG_RE.match(slug):
        rep.error("box6", "b6_slug", f"slug {slug!r} is not ASCII kebab-case")
    fname = lines.get("Featured Image Filename") or ""
    check_b6_image_filename(fname, rep)
    alt = lines.get("Alt Text") or ""
    if alt and len(alt) > 125:
        rep.warn("box6", "b6_alt_length", f"alt text {len(alt)} chars > 125")
    kp = lines.get("Focus Keyphrase") or ""
    if kp and title and kp.lower() not in title.lower():
        rep.warn("box6", "b6_keyphrase_in_title", "focus keyphrase should appear in the SEO title")


CHECKS = [
    ("b1_word_count", check_b1_word_count),
    ("b1_heading_hierarchy", check_b1_heading_hierarchy),
    ("b1_banned_phrases", check_b1_banned_phrases),
    ("b1_overlap", check_b1_overlap),
    ("b1_external_links", check_b1_external_links),
    ("b1_title_presence", check_b1_title_presence),
    ("injection_signature", check_injection),
    ("b2_jsonld", check_b2_jsonld),
    ("b3_facebook", check_b3_facebook),
    ("b4_linkedin", check_b4_linkedin),
    ("b5_salary_expiry", check_b5_salary_expiry),
    ("b6_seo_meta", check_b6_seo_meta),
]

CHECK_CATALOG = """
b1_word_count          Box 1  700-1,400 words (tunable via --min-words/--max-words)
b1_heading_hierarchy   Box 1  no <h1>; >= 1 <h2>; no <h3>/<h4> before the first <h2>
b1_banned_phrases      Box 1  Tier 1 phrases = error; Tier 2 clustered (2+/para or 4+/piece) = error; locale list
b1_overlap             Box 1  < 30% 5-gram containment vs raw_source_excerpt
b1_external_links      Box 1  external <a> needs rel nofollow+noopener; target=_blank recommended
b1_title_presence      Box 1  verbatim employer title present (Quick Facts anchor; synonyms are additions)
injection_signature    All    prompt-injection signatures from ai_patterns_dictionary.md
b2_jsonld              Box 2  parseable ld+json; JobPosting required props; dates/salary match record; no hallucinated optionals; title = employer title verbatim (ALL CAPS kept)
b3_facebook            Box 3  non-empty; [BLOG_POST_URL]; 3-5 hashtags
b4_linkedin            Box 4  same as Box 3; distinct from Box 3 (similarity < 0.8)
b5_salary_expiry       Box 5  exactly one \\n\\n\\n gap; locale labels; grounded value or 'not specified'
b6_seo_meta            Box 6  title <= 60 (aim 50-60), Title Case, no parentheses, city present; meta <= 160 (aim 145-158); ASCII kebab slug; filename .webp (png/jpg = error)
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description="Delivery gate for the 6-box output")
    ap.add_argument("--payload-json")
    ap.add_argument("--input-dir")
    ap.add_argument("--input-file")
    ap.add_argument("--job-record")
    ap.add_argument("--locale")
    ap.add_argument("--min-words", type=int, default=700)
    ap.add_argument("--max-words", type=int, default=1400)
    ap.add_argument("--max-overlap", type=float, default=30.0)
    ap.add_argument("--salary-label")
    ap.add_argument("--expiry-label")
    ap.add_argument("--report", choices=["text", "json"], default="text")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--list-checks", action="store_true")
    ap.add_argument("--scan-injection")
    ap.add_argument("--expect-findings", action="store_true")
    args = ap.parse_args(argv)

    if args.list_checks:
        print(CHECK_CATALOG)
        return 0

    if args.scan_injection:
        dic = load_pattern_dictionary()
        text = Path(args.scan_injection).read_text(encoding="utf-8").lower()
        findings = [s for s in dic.get("injection_signatures", []) if s.lower() in text]
        ok = bool(findings) == bool(args.expect_findings)
        print(json.dumps({"scan": args.scan_injection,
                          "findings": findings,
                          "verdict": "ok" if ok else "unexpected"}))
        return 0 if ok else 1

    if not (args.payload_json or args.input_dir or args.input_file):
        ap.error("one of --payload-json / --input-dir / --input-file is required")
        return 2

    try:
        boxes, record = load_inputs(args)
    except SystemExit:
        raise
    except Exception as exc:
        print(json.dumps({"errors": [{"message": f"input error: {exc}"}]}))
        return 2

    locale = resolve_locale(args, record)
    profile = load_locale_profile(locale)
    dic = load_pattern_dictionary()
    ctx = {
        "locale": locale,
        "profile": profile,
        "dictionary": dic,
        "min_words": args.min_words,
        "max_words": args.max_words,
        "max_overlap": args.max_overlap,
        "salary_label": args.salary_label or profile.get("box5_labels", {}).get("salary", DEFAULT_SALARY_LABEL),
        "expiry_label": args.expiry_label or profile.get("box5_labels", {}).get("expiry", DEFAULT_EXPIRY_LABEL),
        "not_specified": list(profile.get("not_specified_phrases") or DEFAULT_NOT_SPECIFIED),
    }

    rep = Report()
    for _name, fn in CHECKS:
        try:
            fn(boxes, record, ctx, rep)
        except Exception as exc:
            rep.error("all", "check_crash", f"{_name} crashed: {exc}")

    if args.strict:
        for f in rep.findings:
            if f["severity"] == "warning":
                f["severity"] = "error"

    errors = [f for f in rep.findings if f["severity"] == "error"]
    warnings = [f for f in rep.findings if f["severity"] == "warning"]
    infos = [f for f in rep.findings if f["severity"] == "info"]
    summary = {
        "script": "validate_output.py",
        "edition": "full",
        "locale": locale,
        "checks_run": len(CHECKS),
        "errors": len(errors), "warnings": len(warnings), "info": len(infos),
        "verdict": "pass" if not errors else "fail",
        "findings": rep.findings,
    }
    if args.report == "json":
        print(json.dumps(summary, indent=2))
    else:
        print(f"validate_output [{locale}]: {summary['verdict']} - {len(errors)} error(s), "
              f"{len(warnings)} warning(s), {len(infos)} info | checks={len(CHECKS)}", file=sys.stderr)
        for f in rep.findings:
            if f["severity"] != "info" or errors:
                print(f"  [{f['severity'].upper()}] {f['box']} {f['check']}: {f['message']}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:
        print(json.dumps({"errors": [{"message": f"script crash: {exc}"}]}))
        sys.exit(2)
