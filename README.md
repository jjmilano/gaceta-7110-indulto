# Gaceta Oficial N.° 7.110 — Archivo Documental del Decreto N.° 5.476

Static, zero-dependency public web application presenting the complete, verified list of all **1,007 individuals** included in Venezuela's **Gaceta Oficial Extraordinaria N.° 7.110** (dated Dec 14, 2026; published Dec 18, 2026; **Decreto N.° 5.476**), alongside **27 source-attributed public case dossiers** and the verbatim text of the decree.

## Structure

- `index.html` — Semantic static page layout.
- `styles.css` — Archival broadsheet / legal folio design system using `oklch` CSS variables.
- `app.js` — Client-side search (diacritic-insensitive), filtering, pagination, slide-over dossier drawer, URL deep-linking (`?q=` and `#registro-N`), and UTF-8 CSV export.
- `data/beneficiaries.json` — All 1,007 verified records extracted from the Official Gazette PDF (`925 V-`, `73 PASAPORTE`, `6 CC`, `3 E-`).
- `data/documented_cases.json` — 27 source-attributed public case dossiers matched verbatim to Gazette row numbers and identity numbers.
- `data/decree.json` — Verbatim Decree N.° 5.476 text (preamble, 7 considerandos, Articles 1°–5°, and closing signature).
- `scripts/extract_gazette.py` — Reproducible PyMuPDF extraction and decoding script for the source PDF.
- `scripts/verify_site.py` — Automated integrity, security, neutrality, and local HTTP verification script.

## Local Preview

Because the site fetches local JSON files, run a local HTTP server from this directory:

```bash
python -m http.server 8080
```

Then open `http://localhost:8080`.

## Deployment

This directory can be deployed directly as a static site (no build step required) on:
- **GitHub Pages** (push repo and enable Pages on root)
- **Cloudflare Pages** (framework preset: None, output directory: `/`)
- **Netlify** (drag-and-drop folder or connect repo with no build command)
