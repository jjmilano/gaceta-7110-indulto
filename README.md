# Gaceta Oficial N.° 7.110 — Archivo Documental del Decreto N.° 5.476

Static, zero-dependency public web application presenting the complete, verified list of all **1,007 individuals** included in Venezuela's **Gaceta Oficial Extraordinaria N.° 7.110** (dated Dec 14, 2026; published Dec 18, 2026; **Decreto N.° 5.476**), alongside **68 source-attributed public case dossiers** and the verbatim text of the decree.

Live site: https://jjmilano.github.io/gaceta-7110-indulto/

## Structure

- `index.html` — Semantic static page layout with Open Graph, Twitter Card, and canonical metadata.
- `styles.css` — Archival broadsheet / legal folio design system (`oklch` tokens, print stylesheet, responsive touch targets, `content-visibility`).
- `app.js` — Client-side debounced search (diacritic-insensitive, `/` shortcut), interactive charge frequency chart, filtering, pagination, slide-over dossier drawer with focus trap + prev/next + official citation copy, URL deep-linking (`?q=`, `?tipo=`, `?pag=`, `#registro-N`), and UTF-8 CSV export.
- `favicon.svg` & `og-card.png` — Archival monogram favicon and 1200×630 social preview card.
- `data/beneficiaries.json` — All 1,007 verified records extracted from the Official Gazette PDF (`925 V-`, `73 PASAPORTE`, `6 CC`, `3 E-`).
- `data/documented_cases.json` — 68 source-attributed public case dossiers across 4 categories (`24 politica`, `11 militar`, `9 sociedad`, `24 extranjeros`), matched verbatim to Gazette row numbers and identity numbers.
- `data/decree.json` — Verbatim Decree N.° 5.476 text (preamble, 7 considerandos, Articles 1°–5°, and closing signature).
- `scripts/extract_gazette.py` — Reproducible PyMuPDF extraction and decoding script (`python scripts/extract_gazette.py <pdf_path>`).
- `scripts/generate_og_card.py` — Pillow generator for `og-card.png`.
- `scripts/verify_site.py` — Automated integrity, quality, security, neutrality, and local HTTP verification suite.

## Local Preview

```bash
python -m http.server 8080
```

Then open `http://localhost:8080`.
