#!/usr/bin/env python3
"""fact_diff.py -- fact-grounding gate for job-search-to-wp-publisher.

Verifies that every checkable fact in the generated output exists in the
source. It scans Box 1 (WordPress post), Box 2 (JSON-LD) and Box 5
(Salary + Expiry) for:

  - currency amounts        -> must appear in the JobRecord / raw source excerpt
  - dates (ISO, numeric,    -> must match date_posted / valid_through /
    and month-name forms)      the current date, or a date in the source
  - bare numbers            -> must be grounded (value < 10 = informational)
  - multi-word proper nouns -> grounded via record fields or source text;
                               an ORG-SUFFIX name that is not grounded is an
                               ERROR (fabricated company), other ungrounded
                               names are WARNINGS (heuristic, documented)
  - Box 5 salary/expiry     -> must match salary_min/max / valid_through, or
                               carry the locale "not specified" phrase

Ground truth = every string value in the JobRecord (including
raw_source_excerpt and grounded_facts) plus the optional --allowlist file.
Missing from ground truth => error (exit 1). Warnings never change the exit
code by themselves.

Exit codes (contract, same as the other scripts in this skill):
  0 = grounded (zero errors)
  1 = ungrounded facts found (repair the boxes, then re-run)
  2 = script or usage failure (bad arguments, unreadable input, crash)

Usage:
  fact_diff.py --payload-json OUTPUT.json [--job-record RECORD.json] [options]
  fact_diff.py --input-dir BOXDIR --job-record RECORD.json [options]
  fact_diff.py --input-file COMBINED.md --job-record RECORD.json [options]

Options:
  --boxes 1,2,5        which boxes to scan (default: 1,2,5)
  --current-date DATE  YYYY-MM-DD; default: today (UTC)
  --allowlist FILE     JSON array of extra grounded token strings
  --report json|text   report format (default: text on stderr, JSON on stdout)
  --strict-numeric     flag ALL bare numbers as errors, not just value >= 10
  --lenient            hide informational findings
"""

import argparse
import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

# --------------------------------------------------------------------------
# Locale month names for date parsing (add a language here when adding a
# locale profile; keep in sync with data/locale_profiles/).
_MONTH_FULL = {
    "en": ["january", "february", "march", "april", "may", "june", "july",
           "august", "september", "october", "november", "december"],
    "de": ["januar", "februar", "märz", "april", "mai", "juni", "juli",
           "august", "september", "oktober", "november", "dezember"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "it": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno",
           "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"],
}
_MONTH_ABBR = {
    "en": ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep",
           "sept", "oct", "nov", "dec"],
    "de": ["jan", "feb", "mrz", "mär", "apr", "mai", "jun", "jul", "aug",
           "sep", "okt", "nov", "dez"],
    "fr": ["janv", "févr", "mars", "avr", "mai", "juin", "juil", "août",
           "sept", "oct", "nov", "déc"],
    "es": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep",
           "sept", "oct", "nov", "dic"],
    "it": ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set",
           "ott", "nov", "dic"],
}
MONTH_INDEX = {}
for _lang, _names in _MONTH_FULL.items():
    for _i, _n in enumerate(_names):
        MONTH_INDEX[_n] = _i + 1
    for _a in _MONTH_ABBR[_lang]:
        MONTH_INDEX.setdefault(_a, None)
    for _i, _a in enumerate(_MONTH_ABBR[_lang]):
        MONTH_INDEX[_a] = min(_i + 1, 12)
for _i, _n in enumerate(_MONTH_FULL["en"]):
    MONTH_INDEX[_n[:3]] = _i + 1
MONTH_INDEX["sept"] = 9
ALL_MONTHS = sorted(MONTH_INDEX, key=len, reverse=True)
MONTH_RE = "|".join(re.escape(m) for m in ALL_MONTHS)

CURRENCY_TOKENS = ["USD", "EUR", "GBP", "INR", "CAD", "AUD", "CHF", "SEK",
                   "NOK", "DKK", "PLN", "CZK", "RON"]
CURRENCY_SUFFIX = r"(?:\s?(?:" + "|".join(CURRENCY_TOKENS) + r")\b)"
ORG_SUFFIXES = [
    "inc", "llc", "ltd", "gmbh", "s.r.l", "srl", "s.l", "sl", "sas", "s.a.s",
    "s.a", "sa", "ag", "corp", "corporation", "co", "company", "group",
    "holdings", "solutions", "technologies", "technology", "labs", "retail",
    "consulting", "partners", "ventures", "systems", "services", "gmbh & co. kg",
]

ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
NUM_DATE_RE = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](\d{2,4})\b")
MDY_RE = re.compile(r"\b(" + MONTH_RE + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.I)
DMY_RE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th|er|º|°)?\.?\s+(?:de\s+)?(" + MONTH_RE + r")\.?,?\s+(?:de\s+)?(\d{4})\b", re.I)
AMOUNT_RE = re.compile(
    r"[$€£₹]\s?\d[\d\s.,']*"                      # $128,000 / € 1.500
    r"|\d[\d\s.,']*\s?[$€£₹]"                      # 4.800 € (symbol after)
    r"|\d[\d\s.,']*\s?(?:" + "|".join(CURRENCY_TOKENS) + r")\b"
    r"|\d[\d\s.,']*\s?(?:LPA|lakhs?|crores?)",
    re.I,
)
BARE_NUM_RE = re.compile(r"\d[\d.,']*\d|\d")
TIME_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
URL_RE = re.compile(r"https?://\S+|\b[\w.-]+\.(?:example|com|org|de|co\.uk|it|fr|es|in|ca|com\.au|net)\S*", re.I)
CAPSEQ_RE = re.compile(r"\b[A-ZÀ-ÖØ-Þ][\w&.'’-]*(?:[ \t]+(?:von |van |de |di |der |d')?[A-ZÀ-ÖØ-Þ][\w&.'’-]*){1,3}\b")
TAG_RE = re.compile(r"<[^>]+>")


def normalize_text(s):
    s = unicodedata.normalize("NFKC", str(s or ""))
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    s = s.replace("\u00a0", " ")
    return s


def parse_number(tok):
    """Return int, float, or None from a number token."""
    tok = tok.strip().replace("'", "").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", tok):
        return int(re.sub(r"[.,]", "", tok))
    if re.fullmatch(r"\d{1,2}(?:,\d{2})*(?:,\d{3})+", tok):  # Indian 1,50,000
        return int(tok.replace(",", ""))
    if re.fullmatch(r"\d+[.,]\d{1,2}", tok):
        return float(tok.replace(",", "."))
    digits = re.sub(r"\D", "", tok)
    return int(digits) if digits else None


def month_to_num(name):
    return MONTH_INDEX.get(name.lower().rstrip("."))


def norm_date(y, m, d):
    try:
        y, m, d = int(y), int(m), int(d)
    except (TypeError, ValueError):
        return None
    if y < 100:
        y += 2000
    if not (1 <= m <= 12 and 1 <= d <= 31):
        return None
    return f"{y:04d}-{m:02d}-{d:02d}"


def extract_dates(text):
    """Return a set of ISO candidate dates found in text (ambiguous numeric
    dates produce both day-first and month-first candidates)."""
    out = set()
    for m in ISO_DATE_RE.finditer(text):
        d = norm_date(m.group(1), m.group(2), m.group(3))
        if d:
            out.add(d)
    for m in NUM_DATE_RE.finditer(text):
        a, b, y = m.group(1), m.group(2), m.group(3)
        c1 = norm_date(y, b, a)  # DD/MM/YYYY
        c2 = norm_date(y, a, b)  # MM/DD/YYYY
        out.update(x for x in (c1, c2) if x)
    for m in MDY_RE.finditer(text):
        mo = month_to_num(m.group(1))
        if mo:
            d = norm_date(m.group(3), mo, m.group(2))
            if d:
                out.add(d)
    for m in DMY_RE.finditer(text):
        mo = month_to_num(m.group(2))
        if mo:
            d = norm_date(m.group(3), mo, m.group(1))
            if d:
                out.add(d)
    return out


def extract_amounts(text):
    out = []
    for m in AMOUNT_RE.finditer(text):
        tok = m.group(0)
        digits = re.sub(r"[^\d]", "", tok.split("LPA")[0] if "lpa" in tok.lower() else tok)
        num = parse_number(digits) if digits else None
        out.append((tok.strip(), num))
    return out


def extract_bare_numbers(text):
    out = []
    for m in BARE_NUM_RE.finditer(text):
        num = parse_number(m.group(0))
        if num is not None:
            out.append((m.group(0), num))
    return out


def strip_tags(raw):
    return re.sub(r"\s+", " ", html_unescape(TAG_RE.sub(" ", raw))).strip()


def html_unescape(s):
    import html as _h

    return _h.unescape(s)


class FactDiff:
    def __init__(self, record, current_date, allowlist=None, strict_numeric=False,
                 lenient=False):
        self.record = record
        self.current_date = current_date
        self.strict = strict_numeric
        self.lenient = lenient
        self.findings = []
        truth_parts = [str(v) for k, v in record.items() if isinstance(v, str) and v]
        for key in ("responsibilities", "qualifications", "benefits",
                    "grounded_facts"):
            truth_parts.extend(str(x) for x in record.get(key) or [])
        if allowlist:
            truth_parts.extend(str(x) for x in allowlist)
        self.truth_text = normalize_text(" \n".join(truth_parts)).lower()
        self.truth_dates = extract_dates(self.truth_text)
        for d in (record.get("date_posted"), record.get("valid_through"),
                  current_date):
            if d:
                self.truth_dates.add(str(d))
        self.truth_ints, self.truth_decs = set(), set()
        for tok, num in extract_bare_numbers(self.truth_text):
            if isinstance(num, int):
                self.truth_ints.add(num)
            elif isinstance(num, float):
                self.truth_decs.add(num)
        for k in ("salary_min", "salary_max"):
            v = record.get(k)
            if isinstance(v, (int, float)):
                self.truth_ints.add(int(v))
        self.company_norm = normalize_text(record.get("company_name", "")).lower()

    def report(self, box, category, severity, token, message):
        if severity == "info" and self.lenient:
            return
        self.findings.append(
            {"box": box, "category": category, "severity": severity,
             "token": token, "message": message}
        )

    def check_amounts(self, box, text):
        for tok, num in extract_amounts(text):
            if num is None:
                continue
            if isinstance(num, int) and num in self.truth_ints:
                continue
            if isinstance(num, float) and num in self.truth_decs:
                continue
            if str(num) in re.sub(r"[^\d]", "", self.truth_text):
                continue  # digit-string containment (grouping variants)
            self.report(box, "currency", "error", tok,
                        f"currency amount {tok} ({num}) not grounded in JobRecord or source excerpt")

    def check_dates(self, box, text):
        allowed = set(self.truth_dates)
        for tok_num in NUM_DATE_RE.finditer(text):
            a, b, y = tok_num.group(1), tok_num.group(2), tok_num.group(3)
            cands = {c for c in (norm_date(y, b, a), norm_date(y, a, b)) if c}
            if cands and not cands & allowed:
                self.report(box, "date", "error", tok_num.group(0),
                            f"date {tok_num.group(0)} matches none of {sorted(allowed)[:6]}...")
        for rx in (ISO_DATE_RE, MDY_RE, DMY_RE):
            for m in rx.finditer(text):
                tok = m.group(0)
                if NUM_DATE_RE.search(tok):
                    continue
                found = extract_dates(tok)
                if found and not found & allowed:
                    self.report(box, "date", "error", tok,
                                f"date {tok} matches none of {sorted(allowed)[:6]}...")

    def check_bare_numbers(self, box, text):
        # Remove already-checked spans (dates, amounts, times) before bare scan.
        leftover = NUM_DATE_RE.sub(" ", AMOUNT_RE.sub(" ", ISO_DATE_RE.sub(" ", text)))
        leftover = MDY_RE.sub(" ", DMY_RE.sub(" ", TIME_RE.sub(" ", leftover)))
        for tok, num in extract_bare_numbers(leftover):
            if isinstance(num, float):
                continue  # decimals: percentages/probabilities, checked via amounts
            grounded = num in self.truth_ints
            if grounded:
                continue
            small = isinstance(num, int) and abs(num) < 10
            if small and not self.strict:
                self.report(box, "number", "info", tok,
                            f"small number {tok} not grounded (allowed; verify manually)")
            else:
                self.report(box, "number", "error", tok,
                            f"number {tok} not grounded in JobRecord or source excerpt")

    def check_names(self, box, raw, fallback_text):
        # Prose-only scan: drop tables (field/value rows are data, not prose),
        # then split sentences so a trailing period cannot glue two sequences
        # together ("Kubernetes. Python").
        if box == "box1":
            no_tables = re.sub(r"<table.*?</table>", " ", raw, flags=re.S | re.I)
            text = re.sub(r"\s+", " ", html_unescape(TAG_RE.sub(" ", no_tables))).strip()
        else:
            text = fallback_text
        text = URL_RE.sub(" ", text)
        text = re.sub(r"(?<=[.!?])\s+", "\n", text)
        for m in CAPSEQ_RE.finditer(text):
            seq = m.group(0).strip()
            seq_norm = normalize_text(seq).lower()
            words = seq_norm.split()
            if len(words) < 2:
                continue
            if any(w.strip(".") in ALL_MONTHS for w in words):
                continue
            grounded = seq_norm in self.truth_text or seq_norm == self.company_norm
            if not grounded:
                # Suffix grounding: a leading label ("Company TechFlow Solutions Inc")
                # grounds through its grounded tail.
                for i in range(1, len(words)):
                    sub = " ".join(words[i:])
                    if len(sub.split()) >= 2 and (sub in self.truth_text or sub == self.company_norm):
                        grounded = True
                        break
            if grounded:
                continue
            suffix = any(f" {s}" in f" {seq_norm}" or seq_norm.endswith(s)
                         for s in ORG_SUFFIXES)
            if suffix:
                self.report(box, "company", "error", seq,
                            f"possible fabricated company/org name '{seq}' (not in JobRecord or source)")
            else:
                self.report(box, "location", "warning", seq,
                            f"proper noun '{seq}' not grounded (verify it comes from the source)")

    def check_box5(self, box, salary_part, expiry_part):
        rec = self.record
        salary_digits = re.sub(r"\D", "", salary_part)
        not_specified = any(
            p.lower() in salary_part.lower()
            for p in ("not specified", "nicht angegeben", "non indicato",
                      "no especificado", "non précisé", "not stated")
        )
        rec_raw = rec.get("salary_raw")
        if rec_raw:
            raw_digits = re.sub(r"\D", "", normalize_text(rec_raw))
            lo = rec.get("salary_min")
            hi = rec.get("salary_max")
            ok = (
                (raw_digits and raw_digits in salary_digits)
                or (lo is not None and str(int(lo)) in salary_digits
                    and (hi is None or str(int(hi)) in salary_digits))
            )
            if not ok:
                self.report(box, "salary", "error", salary_part.strip()[:60],
                            "Box 5 salary does not match salary_min/salary_max/salary_raw in JobRecord")
        elif not not_specified:
            self.report(box, "salary", "error", salary_part.strip()[:60],
                        "JobRecord has no salary but Box 5 does not use the 'not specified' phrase")
        if rec.get("valid_through"):
            cands = extract_dates(expiry_part)
            if str(rec["valid_through"]) not in cands:
                self.report(box, "expiry", "error", expiry_part.strip()[:60],
                            f"Box 5 expiry does not match valid_through ({rec['valid_through']})")
        else:
            ns = any(
                p.lower() in expiry_part.lower()
                for p in ("not specified", "nicht angegeben", "non indicato",
                          "no especificado", "non précisé", "not stated")
            )
            if not ns:
                self.report(box, "expiry", "error", expiry_part.strip()[:60],
                            "JobRecord has no valid_through but Box 5 states an expiry date")


def load_inputs(args):
    """Return (boxes: dict[int, str], record: dict)."""
    record = None
    boxes = {}
    if args.payload_json:
        payload = json.loads(Path(args.payload_json).read_text(encoding="utf-8"))
        record = payload.get("job_record")
        boxes_raw = payload.get("boxes", {})
        keymap = {1: "box1_post_html", 2: "box2_jsonld", 3: "box3_facebook",
                  4: "box4_linkedin", 5: "box5_salary_expiry", 6: "box6_seo_meta"}
        boxes = {n: boxes_raw.get(k, "") for n, k in keymap.items()}
    elif args.input_dir:
        base = Path(args.input_dir)
        fmap = {1: "box1_post.html", 2: "box2_jsonld.txt", 3: "box3_facebook.txt",
                4: "box4_linkedin.txt", 5: "box5_salary_expiry.txt",
                6: "box6_seo_meta.txt"}
        boxes = {n: (base / f).read_text(encoding="utf-8") for n, f in fmap.items()}
    elif args.input_file:
        raw = Path(args.input_file).read_text(encoding="utf-8")
        boxes = parse_combined_md(raw)
    if args.job_record:
        record = json.loads(Path(args.job_record).read_text(encoding="utf-8"))
    if record is None:
        raise SystemExit(json.dumps({"errors": [{"message": "no JobRecord: pass --job-record or a payload with job_record"}]}))
    return boxes, record


def parse_combined_md(raw):
    """Parse the 6 fenced boxes from a combined markdown file.

    A box starts at a heading line matching 'Box N' and is the first fenced
    code block after it."""
    boxes = {}
    parts = re.split(r"(?im)^#{1,6}\s*Box\s*([1-6])\b.*$", raw)
    # parts: [preamble, n1, body1, n2, body2, ...]
    for i in range(1, len(parts) - 1, 2):
        n = int(parts[i])
        body = parts[i + 1]
        fence = re.search(r"```[a-zA-Z]*\s*\n(.*?)```", body, re.S)
        boxes[n] = fence.group(1).strip() if fence else body.strip()
    return boxes


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fact-grounding gate (fact_diff)")
    ap.add_argument("--payload-json")
    ap.add_argument("--input-dir")
    ap.add_argument("--input-file")
    ap.add_argument("--job-record")
    ap.add_argument("--boxes", default="1,2,5")
    ap.add_argument("--current-date", default=None)
    ap.add_argument("--allowlist")
    ap.add_argument("--report", choices=["text", "json"], default="text")
    ap.add_argument("--strict-numeric", action="store_true")
    ap.add_argument("--lenient", action="store_true")
    args = ap.parse_args(argv)

    if not (args.payload_json or args.input_dir or args.input_file):
        ap.error("one of --payload-json / --input-dir / --input-file is required")
        return 2

    current_date = args.current_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    allowlist = None
    if args.allowlist:
        allowlist = json.loads(Path(args.allowlist).read_text(encoding="utf-8"))
        if not isinstance(allowlist, list):
            raise SystemExit(json.dumps({"errors": [{"message": "--allowlist must be a JSON array"}]}))

    try:
        boxes, record = load_inputs(args)
    except SystemExit:
        raise
    except Exception as exc:
        print(json.dumps({"errors": [{"severity": "error", "message": f"input error: {exc}"}]}))
        return 2

    fd = FactDiff(record, current_date, allowlist, args.strict_numeric, args.lenient)
    wanted = {int(x) for x in re.split(r"[,\s]+", args.boxes.strip()) if x.strip().isdigit()}

    for n in sorted(wanted):
        raw = boxes.get(n, "")
        if not raw.strip():
            fd.report(f"box{n}", "structure", "error", "", f"box {n} is empty")
            continue
        text = strip_tags(raw) if n == 1 else normalize_text(raw)
        scan = URL_RE.sub(" ", text)
        fd.check_amounts(f"box{n}", scan)
        fd.check_dates(f"box{n}", scan)
        fd.check_bare_numbers(f"box{n}", scan)
        if n != 5:  # box5 holds only the salary/expiry labels; name scan there is noise
            fd.check_names(f"box{n}", raw, scan)
        if n == 5:
            parts = raw.split("\n\n\n")
            if len(parts) == 2:
                fd.check_box5(f"box{n}", URL_RE.sub(" ", parts[0]), URL_RE.sub(" ", parts[1]))
            else:
                fd.report(f"box{n}", "structure", "error", "",
                          "Box 5 must contain exactly one '\\n\\n\\n' gap")

    errors = [f for f in fd.findings if f["severity"] == "error"]
    warnings = [f for f in fd.findings if f["severity"] == "warning"]
    infos = [f for f in fd.findings if f["severity"] == "info"]
    summary = {
        "script": "fact_diff.py",
        "checked_boxes": sorted(f"box{n}" for n in wanted),
        "errors": len(errors), "warnings": len(warnings), "info": len(infos),
        "findings": fd.findings,
    }
    if args.report == "json":
        print(json.dumps(summary, indent=2))
    else:
        lines = [
            "fact_diff: %d error(s), %d warning(s), %d info | boxes=%s" % (
                len(errors), len(warnings), len(infos), ",".join(summary["checked_boxes"]))
        ]
        lines += [f"  [{f['severity'].upper()}] {f['box']} {f['category']}: {f['message']}"
                  for f in fd.findings]
        print("\n".join(lines) if len(lines) > 1 else "fact_diff: clean", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:
        print(json.dumps({"errors": [{"severity": "error", "message": f"script crash: {exc}"}]}))
        sys.exit(2)
