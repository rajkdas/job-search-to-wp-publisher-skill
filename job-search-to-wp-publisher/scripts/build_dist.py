#!/usr/bin/env python3
"""build_dist.py -- repo validator, eval runner, and deterministic zip packager.

Pipeline (default, all stages):
  1. Validate the repository (files present, JSON parses, locale profiles and
     schema conform, references complete, scripts compile).
  2. Optionally run the automated checks declared in evals/evals.json
     (--run-evals).
  3. Build job-search-to-wp-publisher-lite.zip  (script-free runtime files).
  4. Build job-search-to-wp-publisher-main.zip  (README + lite zip + full dir).
  5. Verify both archives (zipfile testzip + member-count parity) and print
     SHA-256 digests.

Exit codes: 0 = success, 1 = validation/eval failures, 2 = usage/IO/crash.

Usage:
  python3 scripts/build_dist.py                    # validate + build + verify
  python3 scripts/build_dist.py --validate-only    # stage 1 only
  python3 scripts/build_dist.py --run-evals        # stages 1,2 (no zips)
  python3 scripts/build_dist.py --output-dir DIR   # default: repo parent

To add a file to the package: drop it in place and, if it is a runtime file,
add it to LITE_INCLUDE / a glob below. To support a 13th reference guide, bump
EXPECTED_REFERENCES. Every constant that shapes the distribution lives in the
CONFIG section -- nothing else needs to change.
"""

import argparse
import hashlib
import json
import py_compile
import re
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------- CONFIG ---
SCRIPT_DIR = Path(__file__).resolve().parent
# repo root = the directory containing README.md + the full-edition folder
DEFAULT_REPO_ROOT = SCRIPT_DIR.parent.parent

EXPECTED_REFERENCES = 12
EXPECTED_ADAPTERS = 4
EXPECTED_SCRIPTS = 5
EXPECTED_LOCALES = 9
LITE_ROOT_FOLDER = "job-search-to-wp-publisher-lite"

LITE_INCLUDE_FIXED = [
    "SKILL.md",
    "adapters/job.md",
    "adapters/search_engines.md",
    "data/country_job_portals.json",
    "data/job_record.schema.json",
]
JUNK_NAMES = {"__pycache__", ".DS_Store", "Thumbs.db", "*.pyc"}

LOCALE_REQUIRED_KEYS = ["locale", "language_name", "date_format", "currency",
                        "currency_symbol", "salary", "box5_labels",
                        "not_specified_phrases", "hashtags_common", "theme",
                        "visual_banner", "job_title_synonyms"]
COUNTRY_REQUIRED_KEYS = ["country_name", "aliases", "locale",
                         "default_writing_language", "currency", "date_format",
                         "site_scopes", "query_templates"]
SCHEMA_REQUIRED_PROPS = ["job_id", "job_title", "company_name", "location_city",
                         "location_country", "remote_type", "employment_type",
                         "date_posted", "source_portal", "source_url",
                         "responsibilities", "qualifications"]


def is_junk(path: Path) -> bool:
    return path.name in {"__pycache__", ".DS_Store", "Thumbs.db"} or path.suffix == ".pyc"


# ------------------------------------------------- minimal JSON-Schema ------
def mini_validate(instance, schema, path="$"):
    """Subset of JSON Schema draft 2020-12 sufficient for JobRecord:
    type (incl. union lists), required, properties, additionalProperties:false,
    enum, pattern, minItems, items."""
    problems = []
    types = schema.get("type")
    if types:
        types = [types] if isinstance(types, str) else types
        ok = False
        for t in types:
            ok = ok or {
                "object": lambda v: isinstance(v, dict),
                "array": lambda v: isinstance(v, list),
                "string": lambda v: isinstance(v, str),
                "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
                "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
                "boolean": lambda v: isinstance(v, bool),
                "null": lambda v: v is None,
            }[t](instance)
        if not ok:
            problems.append(f"{path}: expected type {'|'.join(types)}, got {type(instance).__name__}")
            return problems
    if "enum" in schema and instance is not None and instance not in schema["enum"]:
        problems.append(f"{path}: value {instance!r} not in enum {schema['enum']}")
    if "pattern" in schema and isinstance(instance, str) and not re.search(schema["pattern"], instance):
        problems.append(f"{path}: {instance!r} does not match pattern {schema['pattern']}")
    if isinstance(instance, dict):
        for req in schema.get("required", []):
            if req not in instance:
                problems.append(f"{path}: missing required property '{req}'")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for k in instance:
                if k not in props:
                    problems.append(f"{path}: unexpected property '{k}'")
        for k, v in instance.items():
            if k in props:
                problems.extend(mini_validate(v, props[k], f"{path}.{k}"))
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            problems.append(f"{path}: needs >= {schema['minItems']} items, has {len(instance)}")
        if "items" in schema:
            for i, item in enumerate(instance):
                problems.extend(mini_validate(item, schema["items"], f"{path}[{i}]"))
    return problems


# ----------------------------------------------------------- validation -----
def validate_repo(repo_root: Path):
    problems = []
    full = repo_root / "job-search-to-wp-publisher"

    def need(rel):
        p = full / rel
        if not p.exists() or p.stat().st_size == 0:
            problems.append(f"missing or empty file: job-search-to-wp-publisher/{rel}")

    need("SKILL.md")
    for rel in ("adapters/job.md", "adapters/search_engines.md", "adapters/document.md",
                "adapters/news.md", "data/country_job_portals.json",
                "data/job_record.schema.json", "evals/evals.json",
                "examples/input_missing_fields.json", "examples/input_expired.json",
                "examples/input_with_injection.json", "examples/sample_input_job.json",
                "examples/sample_output_job.json"):
        need(rel)
    for rel in ("scripts/fact_diff.py", "scripts/render_html.py", "scripts/render_overlay.py",
                "scripts/validate_output.py", "scripts/build_dist.py"):
        need(rel)

    readme = repo_root / "README.md"
    if not readme.exists() or readme.stat().st_size == 0:
        problems.append("missing or empty file: README.md")

    # SKILL.md frontmatter
    skill = (full / "SKILL.md").read_text(encoding="utf-8")
    fm = re.match(r"^---\s*\n(.*?)\n---\s*\n", skill, re.S)
    if not fm:
        problems.append("SKILL.md: YAML frontmatter block not found")
    else:
        for field in ("name:", "description:", "version:"):
            if field not in fm.group(1):
                problems.append(f"SKILL.md frontmatter missing '{field}'")
        if "job-search-to-wp-publisher" not in fm.group(1):
            problems.append("SKILL.md frontmatter name must be job-search-to-wp-publisher")

    # JSON files parse
    json_files = sorted(full.glob("data/*.json")) + sorted(full.glob("data/locale_profiles/*.json"))
    json_files += sorted(full.glob("evals/*.json")) + sorted(full.glob("examples/*.json"))
    parsed = {}
    for jf in json_files:
        try:
            parsed[jf] = json.loads(jf.read_text(encoding="utf-8"))
        except Exception as exc:
            problems.append(f"{jf.relative_to(repo_root)}: invalid JSON ({exc})")

    # locale profiles
    locales = sorted((full / "data" / "locale_profiles").glob("*.json"))
    if len(locales) != EXPECTED_LOCALES:
        problems.append(f"expected {EXPECTED_LOCALES} locale profiles, found {len(locales)} "
                        f"(update EXPECTED_LOCALES in build_dist.py when intentional)")
    for lf in locales:
        data = parsed.get(lf)
        if not isinstance(data, dict):
            continue
        missing = [k for k in LOCALE_REQUIRED_KEYS if k not in data]
        if missing:
            problems.append(f"{lf.name}: missing keys {missing}")

    # country portals
    portals = parsed.get(full / "data" / "country_job_portals.json")
    if isinstance(portals, dict):
        countries = portals.get("countries", {})
        if len(countries) < EXPECTED_LOCALES:
            problems.append(f"country_job_portals.json: expected >= {EXPECTED_LOCALES} countries, found {len(countries)}")
        for slug, c in countries.items():
            missing = [k for k in COUNTRY_REQUIRED_KEYS if k not in (c or {})]
            if missing:
                problems.append(f"country_job_portals.json[{slug}]: missing keys {missing}")
        if not isinstance(portals.get("fallback_rule"), dict):
            problems.append("country_job_portals.json: missing fallback_rule")

    # JSON Schema + fixture conformance
    schema = parsed.get(full / "data" / "job_record.schema.json")
    if isinstance(schema, dict):
        missing_props = [p for p in SCHEMA_REQUIRED_PROPS
                         if p not in schema.get("properties", {})]
        if missing_props:
            problems.append(f"job_record.schema.json: missing property definitions {missing_props}")
        sample_in = parsed.get(full / "examples" / "sample_input_job.json")
        if isinstance(sample_in, dict):
            problems.extend(mini_validate(sample_in, schema, "sample_input_job"))
        for fx_name in ("input_expired.json", "input_with_injection.json"):
            fx = parsed.get(full / "examples" / fx_name)
            if isinstance(fx, dict) and isinstance(fx.get("job_record"), dict):
                problems.extend(mini_validate(fx["job_record"], schema, f"{fx_name}:job_record"))
        payload = parsed.get(full / "examples" / "sample_output_job.json")
        if isinstance(payload, dict):
            if not isinstance(payload.get("boxes"), dict) or len(payload.get("boxes", {})) != 6:
                problems.append("sample_output_job.json: 'boxes' must contain all 6 boxes")
            jr = payload.get("job_record")
            if isinstance(jr, dict):
                problems.extend(mini_validate(jr, schema, "sample_output_job:job_record"))

    # references and adapters
    refs = sorted((full / "references").glob("*.md"))
    if len(refs) != EXPECTED_REFERENCES:
        problems.append(f"expected {EXPECTED_REFERENCES} reference guides, found {len(refs)} "
                        f"(update EXPECTED_REFERENCES in build_dist.py when intentional)")
    for rf in refs:
        text = rf.read_text(encoding="utf-8")
        if not re.search(r"^#\s+\S", text, re.M):
            problems.append(f"references/{rf.name}: no H1 heading")
    adapters = sorted((full / "adapters").glob("*.md"))
    if len(adapters) != EXPECTED_ADAPTERS:
        problems.append(f"expected {EXPECTED_ADAPTERS} adapters, found {len(adapters)}")

    # machine-readable AI patterns block
    ai_path = full / "references" / "ai_patterns_dictionary.md"
    if ai_path.exists():
        m = re.search(r"```json\s*(\{.*?\})\s*```", ai_path.read_text(encoding="utf-8"), re.S)
        if not m:
            problems.append("ai_patterns_dictionary.md: machine-readable ```json block missing")
        else:
            try:
                block = json.loads(m.group(1))
                for key in ("banned_phrases_tier1", "banned_phrases_tier2",
                            "banned_phrases_by_locale", "injection_signatures"):
                    if key not in block:
                        problems.append(f"ai_patterns_dictionary.md JSON block missing '{key}'")
            except Exception as exc:
                problems.append(f"ai_patterns_dictionary.md JSON block invalid: {exc}")

    # evals.json shape
    evals = parsed.get(full / "evals" / "evals.json")
    if isinstance(evals, dict):
        cases = evals.get("cases")
        if not isinstance(cases, list) or not cases:
            problems.append("evals.json: 'cases' must be a non-empty list")
        else:
            for c in cases:
                for key in ("id", "category", "name", "expected"):
                    if key not in (c or {}):
                        problems.append(f"evals.json case missing '{key}': {c.get('id', '?') if isinstance(c, dict) else c}")

    # scripts compile
    for sp in sorted((full / "scripts").glob("*.py")):
        try:
            py_compile.compile(str(sp), doraise=True, cfile=str(sp.with_suffix(".pyc.tmp")))
        except Exception as exc:
            problems.append(f"scripts/{sp.name}: does not compile ({exc})")
        finally:
            tmp = sp.with_suffix(".pyc.tmp")
            if tmp.exists():
                tmp.unlink()

    return problems


def run_evals(repo_root: Path):
    full = repo_root / "job-search-to-wp-publisher"
    evals_path = full / "evals" / "evals.json"
    evals = json.loads(evals_path.read_text(encoding="utf-8"))
    results = []
    for case in evals.get("cases", []):
        for chk in case.get("automated_checks", []) or []:
            script = chk.get("script", "")
            sp = full / "scripts" / script
            if not sp.exists():
                results.append({"case": case["id"], "script": script,
                                "status": "SKIP (script missing)"})
                continue
            args = [a.replace("{REPO}", str(repo_root)) for a in chk.get("args", [])]
            expect = chk.get("expect_exit", 0)
            try:
                proc = subprocess.run([sys.executable, str(sp)] + args,
                                      capture_output=True, text=True, timeout=120)
                status = "PASS" if proc.returncode == expect else f"FAIL (exit {proc.returncode}, expected {expect})"
            except Exception as exc:
                status = f"FAIL ({exc})"
            results.append({"case": case["id"], "script": script, "status": status})
    return results


# ------------------------------------------------------------- packaging ----
def collect_lite_members(full: Path):
    members = list(LITE_INCLUDE_FIXED)
    members += [str(p.relative_to(full)).replace("\\", "/")
                for p in sorted((full / "data" / "locale_profiles").glob("*.json"))]
    members += [str(p.relative_to(full)).replace("\\", "/")
                for p in sorted((full / "references").glob("*.md"))]
    return members


def zip_files(zip_path: Path, entries):
    """entries: list of (arcname, source_path)."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for arc, src in entries:
            zf.write(src, arc)


def build_lite(repo_root: Path, out_dir: Path):
    full = repo_root / "job-search-to-wp-publisher"
    lite_zip = out_dir / "job-search-to-wp-publisher-lite.zip"
    entries = [(f"{LITE_ROOT_FOLDER}/{m}", full / m) for m in collect_lite_members(full)]
    zip_files(lite_zip, entries)
    return lite_zip, len(entries)


def build_main(repo_root: Path, out_dir: Path, lite_zip: Path):
    full = repo_root / "job-search-to-wp-publisher"
    main_zip = out_dir / "job-search-to-wp-publisher-main.zip"
    entries = [("README.md", repo_root / "README.md"),
               ("job-search-to-wp-publisher-lite.zip", lite_zip)]
    for p in sorted(full.rglob("*")):
        if p.is_dir() or is_junk(p):
            continue
        arc = "job-search-to-wp-publisher/" + str(p.relative_to(full)).replace("\\", "/")
        entries.append((arc, p))
    zip_files(main_zip, entries)
    return main_zip, len(entries)


def verify_zips(lite_zip: Path, lite_n: int, main_zip: Path, main_n: int, repo_root: Path):
    full = repo_root / "job-search-to-wp-publisher"
    problems = []
    expected_lite = {f"{LITE_ROOT_FOLDER}/{m}" for m in collect_lite_members(full)}
    expected_main_base = {"README.md", "job-search-to-wp-publisher-lite.zip"}
    expected_main = expected_main_base | {
        "job-search-to-wp-publisher/" + str(p.relative_to(full)).replace("\\", "/")
        for p in full.rglob("*")
        if p.is_file() and not is_junk(p)}
    for zpath, expected in ((lite_zip, expected_lite), (main_zip, expected_main)):
        with zipfile.ZipFile(zpath) as zf:
            bad = zf.testzip()
            if bad is not None:
                problems.append(f"{zpath.name}: corrupt member {bad}")
            names = set(zf.namelist())
            if names != expected:
                problems.append(f"{zpath.name}: member mismatch; missing="
                                f"{sorted(expected - names)[:5]} extra={sorted(names - expected)[:5]}")
            if len(names) != len(expected):
                problems.append(f"{zpath.name}: expected {len(expected)} members, found {len(names)}")
    digests = {}
    for zpath in (lite_zip, main_zip):
        digests[zpath.name] = {
            "bytes": zpath.stat().st_size,
            "sha256": hashlib.sha256(zpath.read_bytes()).hexdigest(),
        }
    return problems, digests


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate repo and build distribution zips")
    ap.add_argument("--repo-root", default=str(DEFAULT_REPO_ROOT))
    ap.add_argument("--output-dir", default=None)
    ap.add_argument("--validate-only", action="store_true")
    ap.add_argument("--run-evals", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    # Default: write the zips at the repo root, so the embedded lite zip sits
    # next to README.md exactly as in the documented package layout.
    out_dir = Path(args.output_dir).resolve() if args.output_dir else repo_root
    q = args.quiet

    def log(msg):
        if not q:
            print(msg)

    log(f"== build_dist: repo={repo_root}")

    problems = validate_repo(repo_root)
    if problems:
        print("VALIDATION FAILED:")
        for p in problems:
            print(f"  - {p}")
        return 1
    log("validation: OK (repo structure, JSON, schema conformance, references, scripts)")

    if args.run_evals:
        results = run_evals(repo_root)
        failed = [r for r in results if not r["status"].startswith("PASS")]
        for r in results:
            log(f"  eval {r['case']}: {r['script']} -> {r['status']}")
        if failed:
            print(f"EVALS FAILED: {len(failed)}/{len(results)} checks failed")
            return 1
        log(f"evals: OK ({len(results)} automated checks)")

    if args.validate_only:
        log("--validate-only: stopping before packaging")
        return 0

    try:
        lite_zip, lite_n = build_lite(repo_root, out_dir)
        main_zip, main_n = build_main(repo_root, out_dir, lite_zip)
        vproblems, digests = verify_zips(lite_zip, lite_n, main_zip, main_n, repo_root)
    except Exception as exc:
        print(f"PACKAGING FAILED: {exc}")
        return 2
    if vproblems:
        print("ZIP VERIFICATION FAILED:")
        for p in vproblems:
            print(f"  - {p}")
        return 1

    log(f"lite zip: {lite_zip} ({lite_n} files)")
    log(f"main zip: {main_zip} ({main_n} files)")
    log("integrity (sha256):")
    for name, d in digests.items():
        log(f"  {name}: {d['bytes']} bytes, sha256={d['sha256']}")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    log(f"built at {stamp}")
    print("BUILD OK")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:
        print(f"script crash: {exc}")
        sys.exit(2)
