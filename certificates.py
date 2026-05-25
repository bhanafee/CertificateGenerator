#!/usr/bin/env python3
"""Generate certificates of achievement by overlaying names onto a PDF template."""

import argparse
import io
import os
import sys
import textwrap

from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pypdf import PdfReader, PdfWriter


STANDARD_FONT_MAP = {
    "times new roman": "Times-Roman",
    "times":           "Times-Roman",
    "times roman":     "Times-Roman",
    "times-roman":     "Times-Roman",
    "helvetica":       "Helvetica",
    "arial":           "Helvetica",
    "courier":         "Courier",
    "courier new":     "Courier",
    "symbol":          "Symbol",
    "zapfdingbats":    "ZapfDingbats",
}

_FONT_DIRS = {
    "darwin": [
        "/System/Library/Fonts/Supplemental",
        "/Library/Fonts",
        "/System/Library/Fonts",
        os.path.expanduser("~/Library/Fonts"),
    ],
    "linux": [
        "/usr/share/fonts",
        "/usr/local/share/fonts",
        os.path.expanduser("~/.fonts"),
    ],
    "win32": [
        os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"),
    ],
}


def _font_search_dirs():
    if sys.platform == "darwin":
        return _FONT_DIRS["darwin"]
    if sys.platform.startswith("linux"):
        return _FONT_DIRS["linux"]
    if sys.platform == "win32":
        return _FONT_DIRS["win32"]
    return []


def _find_font(font_name):
    """Search system font dirs for font_name. Returns (path, subfont_index) or (None, None).

    Checks TTF/OTF files by filename, then searches inside TTC collections by full face name.
    """
    target = font_name.strip().lower()
    ttc_candidates = []

    for directory in _font_search_dirs():
        if not os.path.isdir(directory):
            continue
        for dirpath, _, filenames in os.walk(directory):
            for filename in filenames:
                base, ext = os.path.splitext(filename)
                ext = ext.lower()
                path = os.path.join(dirpath, filename)
                if ext in (".ttf", ".otf") and base.lower() == target:
                    return path, None
                if ext == ".ttc":
                    ttc_candidates.append(path)

    # Fall back to searching face names inside TTC collections.
    for path in ttc_candidates:
        try:
            from fontTools.ttLib import TTCollection
            ttc = TTCollection(path)
            for i, font in enumerate(ttc.fonts):
                full_name = font["name"].getDebugName(4) or ""
                if full_name.strip().lower() == target:
                    return path, i
        except Exception:
            continue

    return None, None


def resolve_font(font_name):
    """Return the reportlab font name, registering the font file if needed."""
    normalized = font_name.strip().lower()
    if normalized in STANDARD_FONT_MAP:
        return STANDARD_FONT_MAP[normalized]

    path, subfont_index = _find_font(font_name)
    if path:
        try:
            kwargs = {} if subfont_index is None else {"subfontIndex": subfont_index}
            pdfmetrics.registerFont(TTFont(font_name, path, **kwargs))
            return font_name
        except Exception as exc:
            print(f"Warning: could not register font '{font_name}' ({exc}); falling back to Times-Roman",
                  file=sys.stderr)
    else:
        print(f"Warning: font '{font_name}' not found on this system; falling back to Times-Roman",
              file=sys.stderr)

    return "Times-Roman"


def _fit_size(text, font_name, max_size, available_width):
    """Return largest size <= max_size at which text fits within available_width."""
    size = max_size
    while size >= 1.0:
        if pdfmetrics.stringWidth(text, font_name, size) <= available_width:
            return size
        size -= 0.5
    return 1.0


def _make_overlay(name, font_name, font_size, page_w, page_h, y_center, margin_pts):
    """Return a BytesIO single-page PDF with the name drawn on a transparent background."""
    actual_size = _fit_size(name, font_name, font_size, page_w - 2 * margin_pts)

    # Compute baseline so the glyph band is centred on y_center.
    try:
        face = pdfmetrics.getFont(font_name).face
        ascent  =  face.ascent  * actual_size / 1000.0
        descent =  face.descent * actual_size / 1000.0  # typically negative
    except Exception:
        ascent  =  actual_size * 0.72
        descent = -actual_size * 0.21

    # glyph midpoint is at baseline + (ascent + descent) / 2
    y_baseline = y_center - (ascent + descent) / 2.0

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(page_w, page_h))
    c.setFont(font_name, actual_size)
    c.drawCentredString(page_w / 2.0, y_baseline, name)
    c.save()
    buf.seek(0)
    return buf


def generate(names, template_path, output, font_name, font_size, vertical_inches, margin_inches):
    template_bytes = open(template_path, "rb").read()

    # Determine page dimensions from the template.
    sample = PdfReader(io.BytesIO(template_bytes))
    box = sample.pages[0].mediabox
    page_w = float(box.width)
    page_h = float(box.height)

    y_center = (page_h / 2.0) if vertical_inches is None else (page_h - vertical_inches * 72.0)
    margin_pts = margin_inches * 72.0

    rl_font = resolve_font(font_name)
    writer = PdfWriter()

    for raw in names:
        name = raw.strip()
        if not name:
            continue

        # Re-open template each iteration so merge_page writes to a fresh page object.
        template_page = PdfReader(io.BytesIO(template_bytes)).pages[0]
        overlay_page  = PdfReader(_make_overlay(name, rl_font, font_size, page_w, page_h, y_center, margin_pts)).pages[0]
        template_page.merge_page(overlay_page)
        writer.add_page(template_page)

    # pypdf requires a seekable stream; buffer first when writing to stdout (pipes are not seekable).
    if not hasattr(output, "seek") or not output.seekable():
        buf = io.BytesIO()
        writer.write(buf)
        output.write(buf.getvalue())
    else:
        writer.write(output)


def main():
    parser = argparse.ArgumentParser(
        prog="certificates.py",
        description=(
            "Overlay student names onto a PDF certificate template, producing one\n"
            "certificate per page in a single output PDF."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            examples:
              # Basic: read names.txt, use template.pdf, write certificates.pdf
              certificates.py -i names.txt -t template.pdf

              # Custom font and size; .pdf extension added automatically
              certificates.py -i names.txt -t template.pdf -o awards -f "Helvetica" -s 48

              # Position name 5 inches from the top of the page
              certificates.py -i names.txt -v 5

              # Pipe names from stdin and stream the PDF to stdout
              echo -e "Alice Smith\\nBob Jones" | certificates.py -o -
        """),
    )

    parser.add_argument("--input",    "-i", default="-",      metavar="FILE",
        help="Text file of names, one per line. Use - for stdin. (default: stdin)")
    parser.add_argument("--output",   "-o", default="certificates.pdf", metavar="FILE",
        help="Output PDF file. .pdf appended if missing. Use - for stdout. (default: certificates.pdf)")
    parser.add_argument("--template", "-t", default="template.pdf", metavar="FILE",
        help="One-page PDF template. (default: template.pdf)")
    parser.add_argument("--font",     "-f", default="Times New Roman", metavar="NAME",
        help="Font name for the printed names. (default: Times New Roman)")
    parser.add_argument("--size",     "-s", type=float, default=36, metavar="PT",
        help="Font size in points; reduced automatically for long names. (default: 36)")
    parser.add_argument("--vertical", "-v", type=float, default=None, metavar="IN",
        help="Inches from the top of the page to the name's centerline. (default: vertical center of page)")
    parser.add_argument("--margin",   "-m", type=float, default=1.5, metavar="IN",
        help="Left and right margin in inches. (default: 1.5)")

    args = parser.parse_args()

    if args.input == "-":
        names = sys.stdin.readlines()
    else:
        with open(args.input, "r", encoding="utf-8") as fh:
            names = fh.readlines()

    if args.output == "-":
        output = sys.stdout.buffer
        close_output = False
    else:
        path = args.output
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        output = open(path, "wb")
        close_output = True

    try:
        generate(names, args.template, output, args.font, args.size, args.vertical, args.margin)
    finally:
        if close_output:
            output.close()
        else:
            output.flush()


if __name__ == "__main__":
    main()
