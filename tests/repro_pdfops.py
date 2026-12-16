#!/usr/bin/env python3
"""Reproduce PDFops bug: image-borne text silently dropped at 200 native chars."""
import io, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pymupdf
from extract import extract, clean_text

def make_pdf(native_chars: int) -> bytes:
    # image containing PO-7314 / $121.50, rendered from a temp page
    tmp = pymupdf.open()
    tp = tmp.new_page(width=400, height=120)
    tp.insert_text((20, 50), "PO-7314", fontsize=28)
    tp.insert_text((20, 95), "$121.50", fontsize=28)
    pix = tp.get_pixmap(dpi=200)
    img = pix.tobytes("png")
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    # native text of exactly native_chars (single block, mid-page to
    # avoid header/footer drop bands)
    # lines of <=90 chars; clean_text keeps the joining newlines, so
    # native total = chars + (lines-1). Solve for exact native_chars.
    if native_chars:
        lines, remaining = [], native_chars
        while remaining > 0:
            take = min(90, remaining)
            lines.append("x" * take)
            remaining -= take
            if remaining > 0:
                remaining -= 1  # newline separator counts as a char
        y = 300
        for ln in lines:
            page.insert_text((72, y), ln, fontsize=11)
            y += 16
    page.insert_image(pymupdf.Rect(72, 72, 472, 192), stream=img)
    return doc.tobytes()

for n in (0, 49, 50, 199, 200, 201, 500):
    data = make_pdf(n)
    # verify native char count as extract() computes it
    d = pymupdf.open(stream=data, filetype="pdf")
    blocks = [b for b in d[0].get_text("blocks") if b[6] == 0]
    native = sum(len(clean_text(b[4])) for b in blocks)
    r = extract(data, 50, 200, "eng")
    md = r["markdown"]
    print(f"target={n} native={native} path={r['extraction_path']} "
          f"used={r['pages'][0]['used']} has_img={r['pages'][0]['has_images']} "
          f"PO_in_md={'PO-7314' in md} warnings={r['warnings']}")
