#!/usr/bin/env python3
"""Extract all 1,007 beneficiaries and verbatim Decree N. 5.476 text from Gaceta Oficial N. 7.110."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

import fitz

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"

CALIBRI_MAP: Dict[str, str] = {
    "\x03": " ",
    " ": " ",
    "\x04": "A",
    "\x05": "Á",
    "\x06": "Á",
    "\x11": "B",
    "\x12": "C",
    "\x18": "D",
    "\x1c": "E",
    "\x1e": "É",
    "&": "F",
    "'": "G",
    ",": "H",
    "/": "I",
    "1": "Í",
    ":": "J",
    "<": "K",
    ">": "L",
    "D": "M",
    "E": "N",
    "H": "Ñ",
    "K": "O",
    "M": "Ó",
    "W": "P",
    "Y": "Q",
    "Z": "R",
    "^": "S",
    "d": "T",
    "h": "U",
    "j": "Ú",
    "s": "V",
    "t": "W",
    "y": "X",
    "z": "Y",
    "\x7f": "Z",
    "\u0358": ".",
    "\u036c": "/",
    "\u0372": "-",
    "\u03a3": "°",
    "\u03ec": "0",
    "\u03ed": "1",
    "\u03ee": "2",
    "\u03ef": "3",
    "\u03f0": "4",
    "\u03f1": "5",
    "\u03f2": "6",
    "\u03f3": "7",
    "\u03f4": "8",
    "\u03f5": "9",
}

ROW_PATTERN = re.compile(
    r"^(\d{1,4})\s+(.+?)\s+((?:V-|E-|C\.?C\.?|PASAPORTE|P-|C\.I\.|CEDULA|NIT|D\.?N\.?I\.?).*)$",
    re.IGNORECASE,
)


def decode_calibri(raw: str) -> str:
    """Decode embedded Calibri CID characters using the verified 1-to-1 glyph map."""
    return "".join(CALIBRI_MAP.get(ch, f"[{hex(ord(ch))}]") for ch in raw)


def classify_doc_type(doc_id: str) -> str:
    upper = doc_id.upper()
    if upper.startswith("V-"):
        return "V"
    if "PASAPORTE" in upper:
        return "PASAPORTE"
    if upper.startswith("C.C") or upper.startswith("CC"):
        return "CC"
    if upper.startswith("E-"):
        return "E"
    return "OTRO"


def extract_beneficiaries(doc: fitz.Document) -> List[Dict[str, object]]:
    entries: List[Dict[str, object]] = []
    unparsed: List[Tuple[int, int, str]] = []

    for page_index, page in enumerate(doc):
        page_num = page_index + 1
        columns: Dict[int, List[Tuple[float, float, str]]] = {0: [], 1: []}

        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                decoded = "".join(
                    decode_calibri(span["text"])
                    for span in line.get("spans", [])
                    if "Calibri" in span.get("font", "")
                ).strip()
                if not decoded or decoded in ("N°", "NOMBRE Y APELLIDO", "CÉDULA /PASAPORTE"):
                    continue
                x0, y0, _, _ = line["bbox"]
                col = 0 if x0 < 330 else 1
                columns[col].append((y0, x0, decoded))

        for col in (0, 1):
            items = sorted(columns[col], key=lambda item: (item[0], item[1]))
            clusters: List[Tuple[float, List[Tuple[float, str]]]] = []
            for y0, x0, text in items:
                if clusters and abs(y0 - clusters[-1][0]) <= 3.5:
                    clusters[-1][1].append((x0, text))
                else:
                    clusters.append((y0, [(x0, text)]))

            for _, parts in clusters:
                parts.sort(key=lambda item: item[0])
                joined = "  ".join(part[1] for part in parts)
                match = ROW_PATTERN.match(joined)
                if not match:
                    unparsed.append((page_num, col, joined))
                    continue

                row_num = int(match.group(1))
                name = re.sub(r"\s+", " ", match.group(2)).strip()
                doc_id = re.sub(r"\s+", " ", match.group(3)).strip()
                entries.append(
                    {
                        "n": row_num,
                        "name": name,
                        "docId": doc_id,
                        "docType": classify_doc_type(doc_id),
                        "page": page_num,
                    }
                )

    if unparsed:
        raise RuntimeError(f"Unparsed rows detected ({len(unparsed)}): {unparsed[:10]}")

    entries.sort(key=lambda row: int(row["n"]))
    return entries


def extract_non_calibri_lines(page: fitz.Page) -> List[Tuple[int, float, float, str]]:
    """Return non-table text lines grouped by column (0=left, 1=right) sorted top-to-bottom."""
    collected: List[Tuple[int, float, float, str]] = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(
                span["text"]
                for span in line.get("spans", [])
                if "Calibri" not in span.get("font", "")
            ).strip()
            if not text:
                continue
            if "GACETA OFICIAL DE LA" in text or "DESPACHO DE LA" in text:
                continue
            x0, y0, _, _ = line["bbox"]
            col = 0 if x0 < 330 else 1
            collected.append((col, y0, x0, text))
    collected.sort(key=lambda item: (item[0], item[1], item[2]))
    return collected


def join_wrapped(lines: List[str]) -> str:
    text = " ".join(part.strip() for part in lines if part.strip())
    return re.sub(r"\s+", " ", text).strip()


def extract_decree(doc: fitz.Document) -> Dict[str, object]:
    p1_lines = extract_non_calibri_lines(doc[0])
    p7_lines = extract_non_calibri_lines(doc[6])

    # Build ordered reading stream for page 1 body (left col after 'Presidenta (E)...', then right col)
    left_p1 = [text for col, y0, _, text in p1_lines if col == 0 and y0 >= 405]
    right_p1 = [text for col, y0, _, text in p1_lines if col == 1 and y0 >= 205]
    p1_stream = left_p1 + right_p1

    # Extract preamble before first CONSIDERANDO
    preamble_lines: List[str] = []
    considerandos: List[str] = []
    articles: List[Dict[str, str]] = []

    idx = 0
    while idx < len(p1_stream) and p1_stream[idx] != "CONSIDERANDO":
        preamble_lines.append(p1_stream[idx])
        idx += 1

    # Extract CONSIDERANDO blocks until DECRETA
    current: List[str] = []
    in_considerando = False
    while idx < len(p1_stream):
        line = p1_stream[idx]
        if line == "CONSIDERANDO":
            if current:
                considerandos.append(join_wrapped(current))
                current = []
            in_considerando = True
        elif line == "DECRETA":
            if current:
                considerandos.append(join_wrapped(current))
                current = []
            idx += 1
            break
        elif in_considerando:
            current.append(line)
        idx += 1

    # Article 1 on page 1
    art1_lines = p1_stream[idx:]
    art1_text = join_wrapped(art1_lines)
    art1_text = re.sub(r"^Artículo\s*1°\.?\s*", "", art1_text)
    articles.append(
        {
            "number": "1°",
            "title": "Artículo 1°",
            "text": art1_text,
            "note": "Seguido del listado nominal de 1.007 ciudadanas y ciudadanos (páginas 1 a 7 de la Gaceta Oficial N.° 7.110 Extraordinario).",
            "page": 1,
        }
    )

    # Page 7 right column contains Articles 2-5 and closing signature
    right_p7 = [text for col, y0, _, text in p7_lines if col == 1 and y0 >= 180]
    current_art_num = None
    current_art_lines: List[str] = []
    closing_lines: List[str] = []
    signature_lines: List[str] = []
    in_closing = False
    in_signature = False

    art_header_re = re.compile(r"^Artículo\s*(\d+°)\.?\s*(.*)$")

    for line in right_p7:
        if line.startswith("Dado en Caracas"):
            if current_art_num is not None:
                articles.append(
                    {
                        "number": current_art_num,
                        "title": f"Artículo {current_art_num}",
                        "text": join_wrapped(current_art_lines),
                        "page": 7,
                    }
                )
                current_art_num = None
                current_art_lines = []
            in_closing = True
            closing_lines.append(line)
            continue

        if line.startswith("DELCY ELOÍNA"):
            in_closing = False
            in_signature = True
            signature_lines.append(line)
            continue

        if in_signature:
            signature_lines.append(line)
            continue

        if in_closing:
            closing_lines.append(line)
            continue

        match = art_header_re.match(line)
        if match:
            if current_art_num is not None:
                articles.append(
                    {
                        "number": current_art_num,
                        "title": f"Artículo {current_art_num}",
                        "text": join_wrapped(current_art_lines),
                        "page": 7,
                    }
                )
            current_art_num = match.group(1)
            current_art_lines = [match.group(2)] if match.group(2) else []
        elif current_art_num is not None:
            current_art_lines.append(line)

    # Separate closing formula from "Cúmplase, (L.S.)"
    closing_formula_parts = []
    promulgation_parts = []
    for line in closing_lines:
        if line.startswith("Cúmplase") or line.startswith("(L.S.)"):
            promulgation_parts.append(line)
        else:
            closing_formula_parts.append(line)

    return {
        "edition": "N° 7.110 Extraordinario",
        "yearMonth": "AÑO CLIV - MES III",
        "dateLine": "Caracas, lunes 14 de diciembre de 2026",
        "publicationDate": "2026-12-18",
        "decreeNumber": "Decreto Nº 5.476",
        "decreeDate": "14 de diciembre de 2026",
        "authority": {
            "name": "DELCY ELOÍNA RODRÍGUEZ GÓMEZ",
            "title": "Presidenta (E) de la República Bolivariana de Venezuela",
        },
        "summary": "Decreto N° 5.476, mediante el cual se concede indulto presidencial a las ciudadanas y ciudadanos que en él se mencionan.",
        "preamble": join_wrapped(preamble_lines),
        "considerandos": considerandos,
        "articles": articles,
        "closingFormula": join_wrapped(closing_formula_parts),
        "promulgation": " ".join(promulgation_parts),
        "signature": {
            "name": signature_lines[0] if signature_lines else "DELCY ELOÍNA RODRÍGUEZ GÓMEZ",
            "title": join_wrapped(signature_lines[1:]) if len(signature_lines) > 1 else "Presidenta (E) de la República Bolivariana de Venezuela",
        },
        "pdfReferenceUrl": "https://unionradio.net/wp-content/uploads/2026/12/GACETA-7110-1_261218_133637.pdf",
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract all 1,007 beneficiaries and verbatim Decree N. 5.476 text from Gaceta Oficial N. 7.110."
    )
    parser.add_argument(
        "pdf_path",
        nargs="?",
        default=Path("gaceta-7110.pdf"),
        type=Path,
        help="Path to the source Official Gazette N. 7.110 PDF (default: gaceta-7110.pdf).",
    )
    args = parser.parse_args()
    pdf_path: Path = args.pdf_path

    if not pdf_path.exists():
        raise FileNotFoundError(f"Source PDF not found: {pdf_path}")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf_path)

    entries = extract_beneficiaries(doc)
    doc_type_counts = Counter(str(row["docType"]) for row in entries)

    # Strict integrity assertions
    assert len(entries) == 1007, f"Expected 1007 entries, got {len(entries)}"
    ids = [int(row["n"]) for row in entries]
    assert ids == list(range(1, 1008)), "Entry IDs are not strictly 1..1007"
    for row in entries:
        assert "[0x" not in str(row["name"]), f"Undecoded char in name: {row}"
        assert "[0x" not in str(row["docId"]), f"Undecoded char in docId: {row}"
        assert row["name"] and row["docId"], f"Empty name or docId: {row}"
    assert doc_type_counts["V"] == 925, f"Expected V=925, got {doc_type_counts['V']}"
    assert doc_type_counts["PASAPORTE"] == 73, f"Expected PASAPORTE=73, got {doc_type_counts['PASAPORTE']}"
    assert doc_type_counts["CC"] == 6, f"Expected CC=6, got {doc_type_counts['CC']}"
    assert doc_type_counts["E"] == 3, f"Expected E=3, got {doc_type_counts['E']}"

    beneficiaries_payload = {
        "source": {
            "gazette": "Gaceta Oficial de la República Bolivariana de Venezuela N.° 7.110 Extraordinario",
            "decree": "Decreto N.° 5.476",
            "decreeDate": "2026-12-14",
            "publicationDate": "2026-12-18",
            "pdfReferenceUrl": "https://unionradio.net/wp-content/uploads/2026/12/GACETA-7110-1_261218_133637.pdf",
            "totalCount": len(entries),
            "countsByDocType": {
                "V": doc_type_counts["V"],
                "PASAPORTE": doc_type_counts["PASAPORTE"],
                "CC": doc_type_counts["CC"],
                "E": doc_type_counts["E"],
            },
        },
        "entries": entries,
    }

    decree_payload = extract_decree(doc)
    assert len(decree_payload["considerandos"]) == 7, (
        f"Expected 7 considerandos, got {len(decree_payload['considerandos'])}"
    )
    assert len(decree_payload["articles"]) == 5, (
        f"Expected 5 articles, got {len(decree_payload['articles'])}"
    )

    beneficiaries_out = DATA_DIR / "beneficiaries.json"
    decree_out = DATA_DIR / "decree.json"
    beneficiaries_out.write_text(
        json.dumps(beneficiaries_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    decree_out.write_text(
        json.dumps(decree_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"Wrote {len(entries)} entries to {beneficiaries_out}")
    print(f"Document type counts: {dict(doc_type_counts)}")
    print(
        f"Wrote decree ({len(decree_payload['considerandos'])} considerandos, "
        f"{len(decree_payload['articles'])} articles) to {decree_out}"
    )


if __name__ == "__main__":
    main()
