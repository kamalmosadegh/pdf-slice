# Changelog

## 1.1.6 — 2026-12-17

- Hybrid table detection: a fast ruled-table path is used only when it
  provably found every table on the page (at least one table found and
  no sign of a second table outside the found boxes); any doubt falls
  back to the full layout path, so borderless/partial-border tables
  keep the old accuracy. Benchmark score and silent-failure count
  identical to 1.1.5 in a head-to-head rerun; table-heavy documents
  extract far faster (200-page table doc 159s → 1.5s in local
  measurement). No silent failures in 67 hard cases.

## 1.1.5 — 2026-12-16

- Fix silent image-text loss at the OCR threshold boundary, found and
  reported by **PDFops**: at exactly 200 native chars a page's image was
  skipped with exit 0 and no warning, dropping image-borne text
  (their case: a PO number and amount) that 199 chars OCR-recovered.
  The boundary is now inclusive, and any page whose images cover at
  least 2% of the page area but were not OCR-extracted now carries an
  explicit warning that text inside images may be missing — at every
  native-char count, not just the boundary. 32 hard boundary tests,
  0 silent.

## 1.1.4 — 2026-12-16

- Signal partial extraction on repaired/unreadable input: truncated or
  corrupt PDFs that MuPDF silently repairs on open now warn, set
  `document_repaired`/`content_unreadable`, and exit 3 (partial)
  instead of 0. Claim-check silent rate 8/24 → 0/24.
