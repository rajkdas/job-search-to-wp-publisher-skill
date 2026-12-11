#!/usr/bin/env python3
"""render_html.py -- Box 1 validator and formatter for job-search-to-wp-publisher.

Validates the WordPress post HTML (Box 1) so it pastes cleanly into Gutenberg
("Custom HTML" block) or the Classic Editor ("Text" tab):

  - allowed semantic tags only (no <h1>, no <html>/<head>/<body>, no
    <style>/<script>/<iframe>, no images)
  - zero inline CSS attributes (style=) and zero class/id attributes
  - valid tag nesting and closure (stack-based check)
  - every external <a> carries rel="nofollow noopener" (sponsored optional)
    and target="_blank"

Exit codes (contract, same as the other scripts in this skill):
  0 = valid (zero errors; warnings allowed)
  1 = content errors found (repair Box 1, then re-run)
  2 = script or usage failure (bad arguments, unreadable input, crash)

The report is the only communication channel. Default report goes to stderr so
that formatted HTML (with --format) can go to stdout. Use --report json to get
a machine-readable report instead of text.

Usage:
  render_html.py BOX1.html [--format] [--output OUT.html] [--report json|text]
  render_html.py --payload-json OUTPUT.json [--box box1] [--format] [...]
  render_html.py - < box1.html                  (read HTML from stdin)
"""

import argparse
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

# --- Modularity note: edit these tables to extend allowed tags. The matching
# --- documentation lives in references/html_template.md; keep both in sync.

ALLOWED_TAGS = {
    "h2", "h3", "h4", "p", "ul", "ol", "li", "strong", "em", "a",
    "table", "thead", "tbody", "tr", "th", "td", "blockquote", "hr", "br",
}
VOID_TAGS = {"hr", "br"}
BANNED_TAGS = {
    "html", "head", "body", "style", "script", "iframe", "h1", "img",
    "link", "meta", "form", "input", "button", "select", "textarea",
    "svg", "object", "embed", "video", "audio", "base",
}
BANNED_ATTRS = {"style", "class", "id", "onclick", "onerror", "onload"}
ALLOWED_ATTRS = {"a": {"href", "rel", "target", "title"}}
BLOCK_TAGS = {"h2", "h3", "h4", "p", "ul", "ol", "li", "table", "thead",
              "tbody", "tr", "th", "td", "blockquote", "hr"}
# A tag may only open directly inside one of its parents.
PARENT_RULES = {
    "li": {"ul", "ol"},
    "tr": {"table", "thead", "tbody"},
    "th": {"tr"},
    "td": {"tr"},
    "thead": {"table"},
    "tbody": {"table"},
}
EXTERNAL_RE = re.compile(r"^https?://", re.I)


class Box1Checker(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.errors = []
        self.warnings = []
        self.stack = []
        self.links = []

    def _err(self, msg):
        self.errors.append(msg)

    def _warn(self, msg):
        self.warnings.append(msg)

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in BANNED_TAGS:
            self._err(f"banned tag <{tag}> (WordPress post body must not contain it)")
            if tag not in VOID_TAGS:
                self.stack.append(("$banned$", tag))
            return
        if tag not in ALLOWED_TAGS:
            self._err(f"tag <{tag}> is not in the allowed semantic set")
            self.stack.append(("$unknown$", tag))
            return
        adict = {k.lower(): (v or "") for k, v in attrs}
        for bad in BANNED_ATTRS:
            if bad in adict:
                where = "inline CSS" if bad == "style" else "attribute"
                self._err(f"<{tag}> has banned {where} ({bad}=...)")
        allowed_here = ALLOWED_ATTRS.get(tag)
        if allowed_here is not None:
            for a in adict:
                if a not in allowed_here:
                    self._err(f"<{tag}> has unexpected attribute '{a}'")
        if tag in PARENT_RULES:
            parents = {t for _, t in self.stack}
            if not parents & PARENT_RULES[tag]:
                self._err(
                    f"<{tag}> must sit inside {' or '.join(sorted(PARENT_RULES[tag]))}"
                )
        if tag == "a":
            href = adict.get("href", "").strip()
            if not href:
                self._err("<a> without href")
            elif EXTERNAL_RE.match(href):
                rel = adict.get("rel", "").lower()
                missing = [t for t in ("nofollow", "noopener") if t not in rel]
                if missing:
                    self._err(
                        f"external link {href} missing rel token(s): {', '.join(missing)}"
                    )
                if "sponsored" not in rel:
                    self._warn(
                        f"external link {href} should carry rel=\"nofollow noopener sponsored\""
                    )
                if adict.get("target", "").lower() != "_blank":
                    self._warn(f"external link {href} should carry target=\"_blank\"")
                self.links.append(href)
        if tag not in VOID_TAGS:
            self.stack.append(("ok", tag))

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower()
        if tag in VOID_TAGS:
            return
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1][1] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in VOID_TAGS:
            return
        names = [t for _, t in self.stack]
        if not names:
            self._err(f"closing </{tag}> with empty stack")
            return
        if tag in names:
            while self.stack:
                marker, top = self.stack.pop()
                if top == tag:
                    break
                if marker == "ok":
                    self._err(f"unclosed <{top}> (closed later by </{tag}>)")
        else:
            self._err(f"stray closing tag </{tag}>")

    def finish(self):
        for marker, tag in self.stack:
            if marker == "ok":
                self._err(f"unclosed <{tag}> at end of document")


def _text_from_html(raw):
    parser = Box1Checker()
    try:
        parser.feed(raw)
        parser.close()
    except Exception as exc:  # malformed markup the parser cannot recover from
        return None, [{"severity": "error", "message": f"unparseable HTML: {exc}"}]
    return parser, None


_WS = re.compile(r"\s+")


def format_html(raw):
    """Conservative formatter: newline+indent around block tags, collapsed text."""
    tokens = re.split(r"(<[^>]+>)", raw)
    out, depth = [], 0
    for tok in tokens:
        if not tok.strip():
            continue
        if tok.startswith("<"):
            tagm = re.match(r"<\s*/?\s*([a-zA-Z0-9]+)", tok)
            tag = tagm.group(1).lower() if tagm else ""
            closing = tok.startswith("</")
            if tag in BLOCK_TAGS:
                if closing:
                    depth = max(0, depth - 1)
                    out.append("\n" + "  " * depth)
                else:
                    out.append("\n" + "  " * depth)
                    if tag not in VOID_TAGS and not tok.rstrip().endswith("/>"):
                        depth += 1
                out.append(tok.strip())
                continue
            out.append(tok.strip())
        else:
            out.append(_WS.sub(" ", html.unescape(tok)).strip())
    cleaned = "\n".join(line for line in "".join(out).split("\n") if line.strip())
    return cleaned + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate/format Box 1 WordPress HTML")
    ap.add_argument("input", nargs="?", help="HTML file path, or '-' for stdin")
    ap.add_argument("--payload-json", help="pipeline payload (sample_output_job.json style)")
    ap.add_argument("--box", default="box1_post_html",
                    help="payload key holding the HTML (default: box1_post_html)")
    ap.add_argument("--format", action="store_true", help="print formatted HTML to stdout")
    ap.add_argument("--output", help="write formatted HTML here instead of stdout")
    ap.add_argument("--report", choices=["text", "json"], default="text")
    args = ap.parse_args(argv)

    try:
        if args.payload_json:
            payload = json.loads(Path(args.payload_json).read_text(encoding="utf-8"))
            raw = payload["boxes"][args.box]
        elif args.input == "-":
            raw = sys.stdin.read()
        elif args.input:
            raw = Path(args.input).read_text(encoding="utf-8")
        else:
            ap.error("provide a file, '-', or --payload-json")
            return 2
    except Exception as exc:
        print(json.dumps({"errors": [{"severity": "error", "message": f"input error: {exc}"}]}))
        return 2

    parser, _ = _text_from_html(raw)
    parser.finish()
    findings = []
    findings += [{"severity": "error", "message": m} for m in parser.errors]
    findings += [{"severity": "warning", "message": m} for m in parser.warnings]

    errors = [f for f in findings if f["severity"] == "error"]
    warnings = [f for f in findings if f["severity"] == "warning"]
    summary = {
        "script": "render_html.py",
        "external_links": len(parser.links),
        "errors": len(errors),
        "warnings": len(warnings),
        "findings": findings,
    }
    report = json.dumps(summary, indent=2) if args.report == "json" else (
        "render_html: %d error(s), %d warning(s), %d external link(s)\n" % (
            len(errors), len(warnings), len(parser.links))
        + "\n".join(f"  [{f['severity'].upper()}] {f['message']}" for f in findings)
        or "  clean"
    )
    print(report, file=sys.stderr)

    if args.format and not errors:
        formatted = format_html(raw)
        if args.output:
            Path(args.output).write_text(formatted, encoding="utf-8")
        else:
            print(formatted)

    return 1 if errors else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # crash = exit 2, never a content verdict
        print(json.dumps({"errors": [{"severity": "error", "message": f"script crash: {exc}"}]}))
        sys.exit(2)
