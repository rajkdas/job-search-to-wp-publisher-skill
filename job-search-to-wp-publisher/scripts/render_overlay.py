#!/usr/bin/env python3
"""render_overlay.py -- job-post hero banner engine (Full edition, v2).

Generates the 16:9 featured image as a DESIGNED JOB-POST BANNER: a photo or
gradient background carrying a locale-aware text panel with kicker, offer
label, role title, location, company, salary chip, focus line, and footer.
A bare scene photo with no job info is a failed deliverable
(references/visual_specs_guide.md, "banner-always contract").

Layout (defaults match the golden example: dark left panel over a photo,
subject visible on the right):

  | accent bar  KICKER LABEL | INDUSTRY          |
  | OFFER LABEL (eyebrow)                              |
  | ROLE TITLE (big, wrapped, up to 3 lines)           |
  | parenthetical qualifier (smaller line)             |
  | CITY — COUNTRY                                     |
  | ---- accent divider ----                           |
  | Company name                                       |
  | [ salary chip ]                                    |
  | focus line (first responsibility, trimmed)         |
  | FOOTER LABEL · BRAND                               |

Outputs:
  - .webp  recommended WordPress format (needs Pillow)
  - .png   legacy raster (needs Pillow)
  - .svg   stdlib-only vector fallback (gradient background, no photo)

Usage:
  render_overlay.py --job-record RECORD.json --out banner.webp
  render_overlay.py --job-record RECORD.json --out banner.webp \
      --background photo.webp --locale it --industry "Fashion Retail"
  render_overlay.py --job-record RECORD.json --out banner.svg --brand "VM Blog"
  render_overlay.py --job-record RECORD.json --out banner.webp \
      --title "Custom Title" --location-line "Area Nord — Milano" \
      --width 1280 --height 720 --accent "#F4A261"

Exit codes: 0 = generated, 1 = not used (no content verdict), 2 = usage/IO/
missing Pillow/crash.
"""

import argparse
import html
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
DATA_DIR = REPO_ROOT / "data"
LOCALES_DIR = DATA_DIR / "locale_profiles"

# ----------------------------------------------------------- CONFIG -------
DEFAULT_THEME = {"bg1": "#0F172A", "bg2": "#1E40AF", "accent": "#F59E0B",
                 "text": "#F8FAFC", "muted": "#CBD5E1"}
DEFAULT_BANNER_LABELS = {
    "kicker_label": "CAREER OPPORTUNITY",
    "offer_label": "NOW HIRING",
    "footer_label": "FULL ROLE ANALYSIS & REQUIREMENTS",
}
COUNTRY_TO_LOCALE = {
    "united states": "en-US", "usa": "en-US", "us": "en-US",
    "united kingdom": "en-GB", "uk": "en-GB", "britain": "en-GB",
    "india": "en-IN", "canada": "en-CA", "germany": "de", "deutschland": "de",
    "australia": "en-AU", "italy": "it", "italia": "it", "spain": "es",
    "españa": "es", "france": "fr",
}
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
CHAR_W = 0.62      # rough average glyph width / font-size (bold sans)
LINE_F = 1.16      # title line height / font-size
PANEL_FRAC = 0.52  # left text panel width as fraction of canvas width
RASTER_QUALITY = 92


def load_theme(locale=None, theme_file=None, country=None):
    path = None
    if theme_file:
        path = Path(theme_file)
    elif locale:
        path = LOCALES_DIR / f"{locale}.json"
    if path is None and country:
        loc = COUNTRY_TO_LOCALE.get(str(country).strip().lower())
        if loc:
            path = LOCALES_DIR / f"{loc}.json"
    if path and path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            theme = data.get("theme") or {}
            labels = dict(DEFAULT_BANNER_LABELS)
            labels.update(data.get("visual_banner") or {})
            return {**DEFAULT_THEME, **theme}, labels
        except Exception:
            pass
    return dict(DEFAULT_THEME), dict(DEFAULT_BANNER_LABELS)


def esc(s):
    return html.escape(str(s), quote=True)


def hex_rgb(h):
    h = str(h).lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) if len(h) == 6 else (15, 23, 42)


def mix(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def split_paren(title):
    """'VISUAL MERCHANDISER (WINDOW DRESSER)' -> ('VISUAL MERCHANDISER', 'WINDOW DRESSER')."""
    m = re.search(r"\(([^)]+)\)", str(title))
    if not m:
        return str(title).strip(), ""
    main = re.sub(r"\s*\([^)]*\)\s*", " ", str(title)).strip()
    return re.sub(r"\s{2,}", " ", main), m.group(1).strip()


def wrap_by_width(text, max_w, size, measure):
    """Greedy word wrap against a measure(text, size) -> width function."""
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if measure(trial, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_lines(text, max_w, max_lines, size_start, size_min, measure):
    """Largest size in [size_min, size_start] whose wrap fits max_lines."""
    size = size_start
    while size > size_min:
        lines = wrap_by_width(text, max_w, size, measure)
        if len(lines) <= max_lines:
            return lines, size
        size -= 2
    return wrap_by_width(text, max_w, size_min, measure)[:max_lines], size_min


def trim_line(text, max_w, size, measure):
    if measure(text, size) <= max_w:
        return text
    words = str(text).split()
    while words and measure(" ".join(words) + " …", size) > max_w:
        words.pop()
    return " ".join(words) + " …"


# ------------------------------------------------------------ Pillow ------
def _load_font(size):
    from PIL import ImageFont
    for cand in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(cand, size)
        except Exception:
            continue
    for name in ("DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def make_photo_layer(photo_path, w, h, scrim_rgb, panel_end, quality="high"):
    """Load a photo, center-crop to 16:9, resize, and apply the left scrim."""
    from PIL import Image
    img = Image.open(photo_path).convert("RGB")
    tgt = w / h
    sw, sh = img.size
    if sw / sh > tgt:            # too wide -> crop sides
        nw = int(sh * tgt)
        x0 = (sw - nw) // 2
        img = img.crop((x0, 0, x0 + nw, sh))
    else:                        # too tall -> crop top/bottom
        nh = int(sw / tgt)
        y0 = (sh - nh) // 2
        img = img.crop((0, y0, sw, y0 + nh))
    img = img.resize((w, h), Image.LANCZOS if quality != "fast" else Image.BILINEAR)

    scrim = Image.new("L", (w, h), 0)
    px = scrim.load()
    fade = max(1, panel_end)
    for x in range(w):
        a = max(0.0, 1.0 - x / fade)
        col = int(235 * (a ** 1.25))
        if col:
            for y in range(h):
                px[x, y] = col
    bottom = int(h * 0.20)
    for y in range(h - bottom, h):
        add = int(150 * (y - (h - bottom)) / bottom)
        if add:
            for x in range(w):
                px[x, y] = min(255, px[x, y] + add)
    overlay = Image.new("RGB", (w, h), scrim_rgb)
    img = Image.composite(overlay, img, scrim)
    return img


def make_gradient_layer(w, h, bg1, bg2, accent):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        d.line([(0, y), (w, y)], fill=mix(bg1, bg2, y / max(1, h - 1)))
    glow = mix(bg2, accent, 0.25)
    d.ellipse([w - int(w * 0.34), -int(h * 0.18), w + int(w * 0.10), int(h * 0.55)],
              fill=glow)
    return img


def render_raster(rec, content, theme, labels, args, out_path):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print("Pillow is not installed. Install it (pip install Pillow) for .webp/.png, "
              "or use --out banner.svg (stdlib).", file=sys.stderr)
        return None

    w, h = args.width, args.height
    scrim_rgb = hex_rgb(theme["bg1"])
    if args.background:
        try:
            img = make_photo_layer(args.background, w, h, scrim_rgb, panel_end(w))
        except Exception as exc:
            print(f"could not load background photo {args.background}: {exc}", file=sys.stderr)
            return None
    else:
        img = make_gradient_layer(w, h, hex_rgb(theme["bg1"]),
                                  hex_rgb(theme["bg2"]), hex_rgb(theme["accent"]))

    draw = ImageDraw.Draw(img)
    x0 = int(w * 0.06)
    text_w = int(w * PANEL_FRAC) - x0
    fonts = {}
    fcache = {}

    def F(size):
        if size not in fcache:
            fcache[size] = _load_font(size)
        return fcache[size]

    def measure(text, size):
        return F(size).getlength(text)

    y = int(h * 0.085)
    # kicker (accent bar + label)
    kick = content["kicker"]
    draw.rectangle([x0, y - 4, x0 + 7, y + int(20 * LINE_F)], fill=theme["accent"])
    draw.text((x0 + 22, y), kick, font=F(19), fill=theme["text"])
    y += int(19 * LINE_F) + int(h * 0.045)
    # eyebrow
    draw.text((x0, y), content["offer"], font=F(30), fill=theme["text"])
    y += int(30 * LINE_F) + int(h * 0.035)
    # role title
    t_size = content["title_size"]
    for line in content["title_lines"]:
        draw.text((x0, y), line, font=F(t_size), fill=theme["text"])
        y += int(t_size * LINE_F)
    if content["qualifier"]:
        y += int(t_size * 0.18)
        draw.text((x0, y), content["qualifier"], font=F(int(t_size * 0.52)),
                  fill=theme["muted"])
        y += int(t_size * 0.52 * LINE_F)
    y += int(h * 0.028)
    # location
    draw.text((x0, y), content["location"], font=F(27), fill=theme["text"])
    y += 27 + int(h * 0.030)
    # divider
    draw.rectangle([x0, y, x0 + int(text_w * 0.24), y + 6], fill=theme["accent"])
    y += 6 + int(h * 0.030)
    # company
    draw.text((x0, y), content["company"], font=F(26), fill=theme["text"])
    y += 26 + int(h * 0.036)
    # salary chip
    if content["salary"]:
        f_chip = F(22)
        cw = int(f_chip.getlength(content["salary"])) + 44
        chip_y = y
        draw.rounded_rectangle([x0, chip_y, x0 + cw, chip_y + 46], radius=10,
                               fill=theme["accent"])
        draw.text((x0 + 22, chip_y + 10), content["salary"], font=f_chip,
                  fill=hex_rgb("#0F172A"))
        y = chip_y + 46 + int(h * 0.034)
    # focus line
    if content["focus"]:
        draw.text((x0, y), content["focus"], font=F(21), fill=theme["muted"])
    # footer
    draw.text((x0, h - int(h * 0.082)), content["footer"], font=F(18),
              fill=theme["muted"])

    fmt = out_path.suffix.lower().lstrip(".")
    save_kwargs = {"quality": RASTER_QUALITY, "method": 6} if fmt == "webp" else {}
    img.save(out_path, fmt.upper() if fmt != "webp" else "WEBP", **save_kwargs)
    return img


# --------------------------------------------------------------- SVG ------
def build_svg(rec, content, theme, labels, w, h):
    bg1, bg2 = theme["bg1"], theme["bg2"]
    accent, text, muted = theme["accent"], theme["text"], theme["muted"]
    x0 = int(w * 0.06)
    panel_end_x = panel_end(w)
    text_w = int(w * PANEL_FRAC) - x0
    t_size = content["title_size"]

    def svg_w(t, s):
        return len(t) * s * CHAR_W

    els = [
        f'<rect width="{w}" height="{h}" fill="{bg1}"/>',
        f'<circle cx="{int(w * 0.88)}" cy="{int(h * 0.24)}" r="{int(h * 0.42)}" fill="{accent}" opacity="0.12"/>',
        f'<linearGradient id="panel" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{bg1}" stop-opacity="0.96"/>'
        f'<stop offset="1" stop-color="{bg1}" stop-opacity="0"/></linearGradient>',
        f'<rect x="0" y="0" width="{panel_end_x}" height="{h}" fill="url(#panel)"/>',
    ]
    y = int(h * 0.085)
    els.append(f'<rect x="{x0}" y="{y - 4}" width="7" height="{int(19 * LINE_F + 8)}" fill="{accent}"/>')
    els.append(f'<text x="{x0 + 22}" y="{y + 16}" font-family="Arial, Helvetica, sans-serif" '
               f'font-size="19" font-weight="bold" fill="{text}">{esc(content["kicker"])}</text>')
    y += int(19 * LINE_F) + int(h * 0.045)
    els.append(f'<text x="{x0}" y="{y + 22}" font-family="Arial, Helvetica, sans-serif" '
               f'font-size="30" font-weight="bold" fill="{text}">{esc(content["offer"])}</text>')
    y += int(30 * LINE_F) + int(h * 0.035)
    for line in content["title_lines"]:
        els.append(f'<text x="{x0}" y="{y + int(t_size * 0.8)}" font-family="Arial, Helvetica, sans-serif" '
                   f'font-size="{t_size}" font-weight="bold" fill="{text}">{esc(line)}</text>')
        y += int(t_size * LINE_F)
    if content["qualifier"]:
        q_size = int(t_size * 0.52)
        els.append(f'<text x="{x0}" y="{y + q_size}" font-family="Arial, Helvetica, sans-serif" '
                   f'font-size="{q_size}" fill="{muted}">{esc(content["qualifier"])}</text>')
        y += int(q_size * LINE_F)
    y += int(h * 0.028)
    els.append(f'<text x="{x0}" y="{y + 20}" font-family="Arial, Helvetica, sans-serif" '
               f'font-size="27" fill="{text}">{esc(content["location"])}</text>')
    y += 27 + int(h * 0.030)
    els.append(f'<rect x="{x0}" y="{y}" width="{int(text_w * 0.24)}" height="6" fill="{accent}"/>')
    y += 6 + int(h * 0.030)
    els.append(f'<text x="{x0}" y="{y + 19}" font-family="Arial, Helvetica, sans-serif" '
               f'font-size="26" fill="{text}">{esc(content["company"])}</text>')
    y += 26 + int(h * 0.036)
    if content["salary"]:
        cw = int(svg_w(content["salary"], 22)) + 44
        els.append(f'<rect x="{x0}" y="{y}" width="{cw}" height="46" rx="10" fill="{accent}"/>')
        els.append(f'<text x="{x0 + 22}" y="{y + 31}" font-family="Arial, Helvetica, sans-serif" '
                   f'font-size="22" font-weight="bold" fill="#0F172A">{esc(content["salary"])}</text>')
        y += 46 + int(h * 0.034)
    if content["focus"]:
        els.append(f'<text x="{x0}" y="{y + 16}" font-family="Arial, Helvetica, sans-serif" '
                   f'font-size="21" fill="{muted}">{esc(content["focus"])}</text>')
    els.append(f'<text x="{x0}" y="{h - int(h * 0.082) + 14}" font-family="Arial, Helvetica, sans-serif" '
               f'font-size="18" letter-spacing="2" fill="{muted}">{esc(content["footer"])}</text>')
    body = "\n  ".join(els)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(content["alt_base"])}">\n'
            f'  {body}\n</svg>\n')


def panel_end(w):
    return int(w * 0.64)


# ------------------------------------------------------- content model ----
def build_content(rec, theme, labels, measure_svg, args, w, h):
    """All banner text, sized and trimmed. measure_svg(text,size)->width is the
    stdlib width estimator; the raster path re-fits with real font metrics."""
    x0 = int(w * 0.06)
    text_w = int(w * PANEL_FRAC) - x0

    kicker = args.kicker or labels["kicker_label"]
    if args.industry:
        kicker = f"{kicker} | {args.industry.strip().upper()}"
    offer = args.offer_label or labels["offer_label"]
    footer = labels["footer_label"]
    if args.brand:
        footer = f"{footer} · {args.brand.strip().upper()}"

    title_raw, qualifier_raw = split_paren(args.title or rec.get("job_title", "Job Opportunity"))
    if not args.no_uppercase:
        title_raw, qualifier_raw = title_raw.upper(), qualifier_raw.upper()
    title_size_start = min(58, int(h * 0.086))
    title_lines, title_size = fit_lines(title_raw, text_w, 3, title_size_start,
                                        30, measure_svg)

    location = args.location_line or " — ".join(
        x for x in (rec.get("location_city", ""), rec.get("location_country", "")) if x
    ) or "Location not specified"
    location = trim_line(location, text_w, 27, measure_svg)

    company = args.company or rec.get("company_name", "")
    company = trim_line(company, text_w, 26, measure_svg)

    salary = None
    if not args.no_salary_chip:
        salary = args.salary_chip or rec.get("salary_raw") or None
        if salary:
            salary = trim_line(salary, text_w - 40, 22, measure_svg)

    focus = args.focus_line
    if focus is None:
        resp = rec.get("responsibilities") or []
        focus = resp[0] if resp else ""
    focus = trim_line(focus, text_w, 21, measure_svg) if focus else ""

    return {
        "kicker": kicker,
        "offer": offer,
        "title_lines": title_lines,
        "title_size": title_size,
        "qualifier": trim_line(qualifier_raw, text_w, int(title_size * 0.52), measure_svg)
        if qualifier_raw else "",
        "location": location,
        "company": company,
        "salary": salary,
        "focus": focus,
        "footer": footer,
        "alt_base": f"{rec.get('job_title', 'Job')} - {rec.get('company_name', '')} "
                    f"featured banner",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Generate a 16:9 job-post hero banner (photo/gradient + text overlay)")
    ap.add_argument("--job-record", required=True)
    ap.add_argument("--out", required=True,
                    help="output path; extension decides format: .webp (recommended), .png, .svg")
    ap.add_argument("--width", type=int, default=1200)
    ap.add_argument("--height", type=int, default=675)
    ap.add_argument("--background",
                    help="background photo (16:9 preferred); text panel composited on top")
    ap.add_argument("--title", help="override the role title text")
    ap.add_argument("--kicker", help="override the kicker line (top label)")
    ap.add_argument("--industry", help="short sector descriptor appended to the kicker (e.g. 'Fashion Retail')")
    ap.add_argument("--offer-label", help="override the eyebrow/offer label")
    ap.add_argument("--location-line", help="override the location line (e.g. 'Area Nord — Milano')")
    ap.add_argument("--company", help="override the company line")
    ap.add_argument("--salary-chip", help="override the salary chip text")
    ap.add_argument("--no-salary-chip", action="store_true", help="omit the salary chip")
    ap.add_argument("--focus-line", help="one-line role focus (default: first responsibility)")
    ap.add_argument("--footer", help="override the footer line completely")
    ap.add_argument("--brand", help="blog/site brand shown after the footer label")
    ap.add_argument("--no-uppercase", action="store_true", help="keep title case instead of uppercase display")
    ap.add_argument("--locale", help="locale profile for theme + labels (e.g. it)")
    ap.add_argument("--theme-file", help="path to a locale profile JSON (overrides --locale)")
    ap.add_argument("--accent", help="override accent color, e.g. #F4A261")
    ap.add_argument("--list-labels", action="store_true",
                    help="print the resolved banner labels for the locale and exit")
    args = ap.parse_args(argv)

    try:
        rec = json.loads(Path(args.job_record).read_text(encoding="utf-8"))
        if isinstance(rec, dict) and "job_record" in rec and "boxes" in rec:
            rec = rec["job_record"]  # accept a full payload too
    except Exception as exc:
        print(json.dumps({"errors": [{"message": f"cannot read job record: {exc}"}]}))
        return 2

    w, h = args.width, args.height
    if h * 16 != w * 9:
        print(f"warning: {w}x{h} is not 16:9; expected height {int(w * 9 / 16)}", file=sys.stderr)
    theme, labels = load_theme(args.locale, args.theme_file, rec.get("location_country"))
    if args.accent:
        theme["accent"] = args.accent
    if args.footer:
        labels["footer_label"] = args.footer

    def measure_svg(text, size):
        return len(str(text)) * size * CHAR_W

    if args.list_labels:
        print(json.dumps({"theme": theme, "labels": labels}, indent=2))
        return 0

    content = build_content(rec, theme, labels, measure_svg, args, w, h)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fmt = out.suffix.lower()

    if fmt == ".svg":
        out.write_text(build_svg(rec, content, theme, labels, w, h), encoding="utf-8")
    elif fmt in (".webp", ".png", ".jpg", ".jpeg"):
        if render_raster(rec, content, theme, labels, args, out) is None:
            return 2
        if fmt in (".jpg", ".jpeg"):
            print("note: .webp is the preferred format; deliver .jpg only when "
                  "webp is unavailable (references/visual_specs_guide.md)", file=sys.stderr)
    else:
        print(f"unsupported output extension {fmt!r}: use .webp, .png or .svg", file=sys.stderr)
        return 2

    bg = "photo" if args.background else "gradient"
    print(f"generated: {out} ({fmt[1:].upper()}, {w}x{h}, {bg} background, "
          f"accent {theme['accent']}, locale labels {args.locale or 'default'})")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:
        print(json.dumps({"errors": [{"message": f"script crash: {exc}"}]}))
        sys.exit(2)
