#!/usr/bin/env python3
"""Hard tests for the PDFops image-boundary silent-loss fix (1.1.5).

Invariant under test: a page with a content-sized image must never
produce output missing the image-borne text with warnings == [].
Either OCR recovers it, or a warning says it may be missing.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pymupdf
import extract as ex
from extract import extract, clean_text

PASS = FAIL = 0
def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"PASS {name}")
    else:
        FAIL += 1
        print(f"FAIL {name} {detail}")

def image_bytes(text="PO-7314 $121.50"):
    tmp = pymupdf.open()
    tp = tmp.new_page(width=400, height=120)
    tp.insert_text((20, 60), text, fontsize=26)
    return tp.get_pixmap(dpi=200).tobytes("png")

IMG = image_bytes()

def make_pdf(native_chars, img_rect=(72, 72, 472, 192), pages=1):
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page(width=612, height=792)
        if native_chars:
            lines, remaining = [], native_chars
            while remaining > 0:
                take = min(90, remaining)
                lines.append("x" * take)
                remaining -= take
                if remaining > 0:
                    remaining -= 1
            y = 300
            for ln in lines:
                page.insert_text((72, y), ln, fontsize=11)
                y += 16
        if img_rect:
            page.insert_image(pymupdf.Rect(*img_rect), stream=IMG)
    return doc.tobytes()

def silent_loss(result):
    return "PO-7314" not in result["markdown"] and not result["warnings"]

# --- boundary sweep, big image (10% coverage), OCR unavailable here ---
for n in (0, 1, 49, 50, 51, 100, 198, 199, 200, 201, 202, 500, 2000):
    r = extract(make_pdf(n), 50, 200, "eng")
    check(f"boundary native={n} big-image not silent", not silent_loss(r),
          f"warnings={r['warnings']}")

# --- exact boundary routing: 200 must attempt OCR (inclusive) ---
r200 = extract(make_pdf(200), 50, 200, "eng")
check("200 attempts OCR or warns image",
      any("OCR" in w or "image" in w for w in r200["warnings"]),
      str(r200["warnings"]))
r201 = extract(make_pdf(201), 50, 200, "eng")
check("201 warns image not extracted",
      any("text inside images was not extracted" in w
          for w in r201["warnings"]), str(r201["warnings"]))

# --- small decorative image (logo ~0.3% coverage): no image warning ---
r = extract(make_pdf(500, img_rect=(72, 72, 112, 84)), 50, 200, "eng")
check("small logo image no image-warning",
      not any("image(s) cover" in w for w in r["warnings"]),
      str(r["warnings"]))

# --- no image, plenty of text: clean, no warnings ---
r = extract(make_pdf(500, img_rect=None), 50, 200, "eng")
check("text-only 500 no warnings", r["warnings"] == [], str(r["warnings"]))

# --- custom threshold boundary ---
r = extract(make_pdf(100), 50, 100, "eng")
check("custom threshold 100/100 not silent", not silent_loss(r))
r = extract(make_pdf(101), 50, 100, "eng")
check("custom threshold 101/100 warns",
      any("image" in w for w in r["warnings"]), str(r["warnings"]))

# --- multi-page: page1 clean text, page2 boundary image ---
doc = pymupdf.open()
p1 = doc.new_page(width=612, height=792)
p1.insert_text((72, 300), "y" * 90, fontsize=11)
p1.insert_text((72, 316), "y" * 90, fontsize=11)
p2 = doc.new_page(width=612, height=792)
lines, remaining = [], 200
while remaining > 0:
    take = min(90, remaining); lines.append("x" * take)
    remaining -= take
    if remaining > 0: remaining -= 1
y = 300
for ln in lines:
    p2.insert_text((72, y), ln, fontsize=11); y += 16
p2.insert_image(pymupdf.Rect(72, 72, 472, 192), stream=IMG)
r = extract(doc.tobytes(), 50, 200, "eng")
check("multi-page boundary page not silent", not silent_loss(r),
      str(r["warnings"]))

# --- mocked OCR success at exactly 200: PO recovered ---
orig = ex.ocr_page_text
ex.ocr_page_text = lambda page, lang="eng": ("x" * 210 + " PO-7314 $121.50", 0.9)
try:
    r = extract(make_pdf(200), 50, 200, "eng")
    check("OCR success at 200 recovers PO", "PO-7314" in r["markdown"])
    check("OCR success at 200 used=ocr", r["pages"][0]["used"] == "ocr")
    # OCR success but less than native at 150: kept native + warning
    ex.ocr_page_text = lambda page, lang="eng": ("short", 0.9)
    r = extract(make_pdf(150), 50, 200, "eng")
    check("OCR-less-than-native warns image may be missing",
          any("may be missing" in w for w in r["warnings"]),
          str(r["warnings"]))
    # OCR raises at 200: warning, not silent
    def boom(page, lang="eng"):
        raise RuntimeError("tesseract missing")
    ex.ocr_page_text = boom
    r = extract(make_pdf(200), 50, 200, "eng")
    check("OCR failure at 200 warns", bool(r["warnings"]))
finally:
    ex.ocr_page_text = orig

# --- corrupted variant: truncated boundary PDF must not be silent-clean ---
data = make_pdf(200)
for frac in (0.5, 0.8, 0.95):
    try:
        r = extract(data[:int(len(data) * frac)], 50, 200, "eng")
        check(f"truncated {frac} not silent-clean",
              bool(r["warnings"]) or r["document_repaired"],
              str(r["warnings"]))
    except RuntimeError:
        check(f"truncated {frac} loud error", True)

# --- rotated page at boundary ---
doc = pymupdf.open(stream=make_pdf(200), filetype="pdf")
doc[0].set_rotation(180)
r = extract(doc.tobytes(), 50, 200, "eng")
check("rotated 180 boundary not silent", not silent_loss(r), str(r["warnings"]))

# --- two content images, native above threshold ---
doc = pymupdf.open()
page = doc.new_page(width=612, height=792)
page.insert_text((72, 300), "x" * 90, fontsize=11)
page.insert_text((72, 316), "x" * 90, fontsize=11)
page.insert_text((72, 332), "x" * 30, fontsize=11)
page.insert_image(pymupdf.Rect(72, 72, 372, 162), stream=IMG)
page.insert_image(pymupdf.Rect(72, 500, 372, 590), stream=IMG)
r = extract(doc.tobytes(), 50, 200, "eng")
check("two images above threshold warns", not silent_loss(r), str(r["warnings"]))

# --- image-only page (0 native) ---
r = extract(make_pdf(0), 50, 200, "eng")
check("image-only page not silent", not silent_loss(r), str(r["warnings"]))

# --- coverage helper sanity ---
d = pymupdf.open(stream=make_pdf(500), filetype="pdf")
cov = ex.page_image_coverage(d[0])
check("coverage big image ~10%", 0.05 < cov < 0.2, str(cov))
d = pymupdf.open(stream=make_pdf(500, img_rect=None), filetype="pdf")
check("coverage no image = 0", ex.page_image_coverage(d[0]) == 0.0)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
