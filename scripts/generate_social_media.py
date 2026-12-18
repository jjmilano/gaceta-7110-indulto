#!/usr/bin/env python3
"""Generate 16:9 (1200x675) X/Twitter archival visuals: social-post-1.png and social-preview.gif."""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUT_PNG = PROJECT_DIR / "social-post-1.png"
OUT_GIF = PROJECT_DIR / "social-preview.gif"

WIDTH = 1200
HEIGHT = 675

# Warm archival broadsheet palette matching styles.css
PAPER = "#F5F1E8"
FOLIO = "#FAF8F3"
PARCHMENT = "#EAE3D4"
STRIP = "#24201C"
CRIMSON = "#8F2420"
CIVIC = "#1D4E63"
OCHRE = "#8F6A29"
INK = "#1D1A17"
SECONDARY = "#524C44"
MUTED = "#6E675D"
RULE = "#CFC6B7"
RULE_STRONG = "#8C8272"


def load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fonts_dir = Path(r"C:\Windows\Fonts")
    for name in candidates:
        candidate = fonts_dir / name
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def normalize_text(value: str) -> str:
    nfd = unicodedata.normalize("NFD", value)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn").lower()


def draw_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: str,
    max_width: int,
    line_height: int,
) -> int:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)

    cur_y = y
    for line in lines:
        draw.text((x, cur_y), line, font=font, fill=fill)
        cur_y += line_height
    return cur_y


def draw_base_canvas(page_label: str, step_index: int | None = None, total_steps: int = 5) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    draw = ImageDraw.Draw(img)

    font_strip = load_font(["segoeuib.ttf", "arialbd.ttf"], 16)
    font_url = load_font(["consola.ttf", "cour.ttf"], 18)
    font_meta = load_font(["segoeui.ttf", "arial.ttf"], 15)

    # Outer archival inset hairline
    draw.rectangle([26, 26, WIDTH - 26, HEIGHT - 26], outline=RULE, width=1)

    # Top dark masthead strip + crimson seal line
    draw.rectangle([0, 0, WIDTH, 54], fill=STRIP)
    draw.rectangle([0, 54, WIDTH, 60], fill=CRIMSON)
    draw.text(
        (64, 17),
        "ARCHIVO DOCUMENTAL PÚBLICO  ·  VENEZUELA  ·  14 / 18 DIC. 2026",
        font=font_strip,
        fill="#ECE6DA",
    )
    pl_bbox = draw.textbbox((0, 0), page_label, font=font_strip)
    draw.text(
        (WIDTH - 64 - (pl_bbox[2] - pl_bbox[0]), 17),
        page_label,
        font=font_strip,
        fill="#D9CFC0",
    )

    # Footer bar
    footer_y = 602
    draw.line([(64, footer_y), (WIDTH - 64, footer_y)], fill=RULE, width=1)
    draw.text((64, footer_y + 13), "jjmilano.github.io/gaceta-7110-indulto", font=font_url, fill=CIVIC)

    if step_index is not None:
        # 5-segment editorial pacing bar in the bottom margin
        seg_w = 46
        seg_gap = 8
        total_w = total_steps * seg_w + (total_steps - 1) * seg_gap
        start_x = WIDTH - 64 - total_w
        seg_y = footer_y + 21
        for i in range(total_steps):
            sx = start_x + i * (seg_w + seg_gap)
            color = CRIMSON if i == step_index else RULE
            draw.rectangle([sx, seg_y, sx + seg_w, seg_y + 5], fill=color)
    else:
        right_txt = "Fuentes: Gaceta Oficial 7.110 · MP · Foro Penal · ONG · CIDH/OEA"
        rt_bbox = draw.textbbox((0, 0), right_txt, font=font_meta)
        draw.text((WIDTH - 64 - (rt_bbox[2] - rt_bbox[0]), footer_y + 15), right_txt, font=font_meta, fill=MUTED)

    return img, draw


def compute_charge_stats(cases: list[dict[str, object]]) -> list[tuple[str, int]]:
    buckets = [
        ("Conspiración", lambda c: "conspiracion" in normalize_text(c)),
        ("Terrorismo", lambda c: "terrorismo" in normalize_text(c)),
        ("Traición a la patria", lambda c: "traicion a la patria" in normalize_text(c)),
        ("Asociación para delinquir", lambda c: "asociacion para delinquir" in normalize_text(c) or "concierto para delinquir" in normalize_text(c)),
        ("Espionaje / inteligencia", lambda c: "espionaje" in normalize_text(c)),
        ("Sin cargos formales claros", lambda c: "sin cargos formales" in normalize_text(c)),
    ]
    rows: list[tuple[str, int]] = []
    for label, matcher in buckets:
        count = sum(1 for case in cases if any(matcher(str(ch)) for ch in case.get("officialCharges", [])))
        rows.append((label, count))
    rows.sort(key=lambda pair: -pair[1])
    return rows


def build_static_post(ben_source: dict[str, object], cases: list[dict[str, object]]) -> Image.Image:
    img, draw = draw_base_canvas("G.O. N.° 7.110")

    font_eyebrow = load_font(["segoeuib.ttf", "arialbd.ttf"], 17)
    font_h1 = load_font(["georgiab.ttf", "timesbd.ttf"], 48)
    font_stat = load_font(["georgiab.ttf", "timesbd.ttf"], 46)
    font_label = load_font(["segoeuib.ttf", "arialbd.ttf"], 17)
    font_body = load_font(["segoeui.ttf", "arial.ttf"], 17)
    font_small = load_font(["segoeui.ttf", "arial.ttf"], 14)
    font_mono = load_font(["consola.ttf", "cour.ttf"], 15)

    draw.text(
        (64, 90),
        "GACETA OFICIAL N.° 7.110 EXTRAORDINARIA  ·  DECRETO N.° 5.476",
        font=font_eyebrow,
        fill=CRIMSON,
    )
    draw_wrapped(
        draw,
        "1.007 indultados en Venezuela: quiénes son y de qué se les acusó",
        64,
        120,
        font_h1,
        INK,
        WIDTH - 128,
        56,
    )
    draw.line([(64, 250), (WIDTH - 64, 250)], fill=INK, width=2)
    draw.line([(64, 255), (WIDTH - 64, 255)], fill=RULE_STRONG, width=1)

    # Left column: Headline stats + doc distribution bar
    lx = 64
    lw = 500
    stats = [
        ("1.007", "nombrados en el Art. 1°", "Gaceta Oficial N.° 7.110", INK),
        ("68", "expedientes documentados", "MP, ONG, CIDH/OEA y prensa", CIVIC),
        ("238", "excarcelaciones verificadas", "Foro Penal (al 18 dic. 2026)", CRIMSON),
    ]
    sy = 282
    for num, label, src, color in stats:
        draw.text((lx, sy), num, font=font_stat, fill=color)
        draw.text((lx + 150, sy + 6), label, font=font_label, fill=INK)
        draw.text((lx + 150, sy + 30), src, font=font_small, fill=MUTED)
        sy += 68
        if num != "238":
            draw.line([(lx, sy - 8), (lx + lw, sy - 8)], fill=RULE, width=1)

    # Document bar
    by = 502
    counts = ben_source["countsByDocType"]
    total = int(ben_source["totalCount"])
    draw.text((lx, by), "DISTRIBUCIÓN DOCUMENTAL (NO PUBLICA CARGOS INDIVIDUALES)", font=font_mono, fill=SECONDARY)
    bar_y = by + 26
    segs = [
        (counts["V"], INK),
        (counts["PASAPORTE"], CRIMSON),
        (counts["CC"], CIVIC),
        (counts["E"], OCHRE),
    ]
    cx = lx
    for val, col in segs:
        sw = max(4, round((val / total) * lw))
        draw.rectangle([cx, bar_y, min(lx + lw, cx + sw), bar_y + 18], fill=col)
        cx += sw
    draw.text(
        (lx, bar_y + 28),
        f"{counts['V']} Cédula V-  ·  {counts['PASAPORTE']} Pasaporte  ·  {counts['CC']} C.C.  ·  {counts['E']} E-",
        font=font_small,
        fill=SECONDARY,
    )

    # Vertical divider
    draw.line([(598, 280), (598, 574)], fill=RULE_STRONG, width=1)

    # Right column: Heterogeneous list panel
    rx = 630
    rw = WIDTH - 64 - rx
    draw.text((rx, 284), "UN LISTADO HETEROGÉNEO (68 EXPEDIENTES)", font=font_eyebrow, fill=INK)

    cat_rows = [
        ("Dirigentes y equipo político", sum(1 for c in cases if c["category"] == "politica"), INK),
        ("Extranjeros y doble nac.", sum(1 for c in cases if c["category"] == "extranjeros"), CIVIC),
        ("Militares, policías y seg.", sum(1 for c in cases if c["category"] == "militar"), CRIMSON),
        ("DD. HH., prensa y sindicatos", sum(1 for c in cases if c["category"] == "sociedad"), OCHRE),
    ]
    cy = 314
    for label, count, color in cat_rows:
        draw.text((rx, cy), label, font=font_body, fill=INK)
        val_str = str(count)
        vb = draw.textbbox((0, 0), val_str, font=font_label)
        draw.text((rx + rw - (vb[2] - vb[0]), cy), val_str, font=font_label, fill=color)
        ty = cy + 26
        draw.rectangle([rx, ty, rx + rw, ty + 8], fill=PARCHMENT)
        fill_w = max(8, round((count / 24) * rw))
        draw.rectangle([rx, ty, rx + fill_w, ty + 8], fill=color)
        cy += 44

    # Callout highlighting former officialist / Chavista figures
    box_y = 506
    draw.rectangle([rx, box_y, rx + rw, 580], fill=PARCHMENT, outline=RULE_STRONG, width=1)
    draw.rectangle([rx, box_y, rx + 5, 580], fill=OCHRE)
    draw_wrapped(
        draw,
        "También incluye exfuncionarios chavistas disidentes: M/G Miguel Rodríguez Torres (ex-SEBIN / exministro 2014) y José Gregorio Briceño (exgobernador PSUV).",
        rx + 18,
        box_y + 7,
        font_small,
        INK,
        rw - 30,
        20,
    )

    return img


def build_gif_slides(ben_source: dict[str, object], cases: list[dict[str, object]]) -> list[Image.Image]:
    font_eyebrow = load_font(["segoeuib.ttf", "arialbd.ttf"], 18)
    font_h1 = load_font(["georgiab.ttf", "timesbd.ttf"], 54)
    font_h2 = load_font(["georgiab.ttf", "timesbd.ttf"], 42)
    font_sub = load_font(["segoeui.ttf", "arial.ttf"], 24)
    font_stat = load_font(["georgiab.ttf", "timesbd.ttf"], 60)
    font_label = load_font(["segoeuib.ttf", "arialbd.ttf"], 21)
    font_body = load_font(["segoeui.ttf", "arial.ttf"], 20)
    font_small = load_font(["segoeui.ttf", "arial.ttf"], 17)
    font_mono = load_font(["consola.ttf", "cour.ttf"], 18)

    slides: list[Image.Image] = []
    counts = ben_source["countsByDocType"]
    total = int(ben_source["totalCount"])

    # Slide 1: Masthead
    img, draw = draw_base_canvas("1 / 5", step_index=0)
    draw.text((64, 150), "GACETA OFICIAL N.° 7.110 EXTRAORDINARIA  ·  DECRETO N.° 5.476", font=font_eyebrow, fill=CRIMSON)
    after = draw_wrapped(draw, "Registro público de los 1.007 indultados", 64, 195, font_h1, INK, WIDTH - 140, 68)
    draw_wrapped(
        draw,
        "Un archivo documental abierto con la nómina íntegra oficial, 68 expedientes públicos con fuentes y el texto literal del decreto.",
        64,
        after + 24,
        font_sub,
        SECONDARY,
        WIDTH - 190,
        35,
    )
    draw.line([(64, 490), (WIDTH - 64, 490)], fill=INK, width=2)
    draw.line([(64, 495), (WIDTH - 64, 495)], fill=RULE_STRONG, width=1)
    draw.text((64, 518), "Caracas, 14 dic. 2026 (publicada 18 dic. 2026)  ·  Base legal: Art. 226/236 CRBV y Art. 29 COPP", font=font_small, fill=MUTED)
    slides.append(img)

    # Slide 2: What the Gazette actually publishes
    img, draw = draw_base_canvas("2 / 5", step_index=1)
    draw.text((64, 112), "ALCANCE DEL DOCUMENTO OFICIAL", font=font_eyebrow, fill=CRIMSON)
    draw.text((64, 146), "¿Qué publica exactamente la Gaceta N.° 7.110?", font=font_h2, fill=INK)
    draw.text((64, 224), "1.007 personas identificadas por tipo de documento:", font=font_sub, fill=SECONDARY)

    bar_x, bar_y, bar_w, bar_h = 64, 286, WIDTH - 128, 42
    segs = [
        (counts["V"], INK, f"Cédula V-: {counts['V']} (91,9%)"),
        (counts["PASAPORTE"], CRIMSON, f"Pasaporte: {counts['PASAPORTE']} (7,2%)"),
        (counts["CC"], CIVIC, f"C.C. Colombia: {counts['CC']} (0,6%)"),
        (counts["E"], OCHRE, f"Cédula E-: {counts['E']} (0,3%)"),
    ]
    cx = bar_x
    for val, col, _ in segs:
        sw = max(6, round((val / total) * bar_w))
        draw.rectangle([cx, bar_y, min(bar_x + bar_w, cx + sw), bar_y + bar_h], fill=col)
        cx += sw

    lx = 64
    for idx, (_, col, leg) in enumerate(segs):
        col_x = lx + (idx % 2) * 540
        row_y = 354 + (idx // 2) * 38
        draw.rectangle([col_x, row_y + 5, col_x + 16, row_y + 21], fill=col)
        draw.text((col_x + 28, row_y), leg, font=font_body, fill=INK)

    draw.rectangle([64, 456, WIDTH - 64, 558], fill=PARCHMENT, outline=RULE_STRONG, width=1)
    draw.rectangle([64, 456, 71, 558], fill=CRIMSON)
    draw_wrapped(
        draw,
        "Aclaración clave: la Gaceta Oficial publica únicamente número correlativo, nombre y cédula o pasaporte. No incluye delitos individuales ni expedientes judiciales.",
        94,
        476,
        font_body,
        INK,
        WIDTH - 190,
        30,
    )
    slides.append(img)

    # Slide 3: Heterogeneous list
    img, draw = draw_base_canvas("3 / 5", step_index=2)
    draw.text((64, 102), "68 EXPEDIENTES PÚBLICOS DOCUMENTADOS", font=font_eyebrow, fill=CRIMSON)
    draw.text((64, 134), "Un listado heterogéneo con perfiles muy distintos", font=font_h2, fill=INK)

    cat_rows = [
        ("Dirigentes y equipo político", sum(1 for c in cases if c["category"] == "politica"), INK),
        ("Ciudadanos extranjeros y doble nac.", sum(1 for c in cases if c["category"] == "extranjeros"), CIVIC),
        ("Militares, policías y seguridad", sum(1 for c in cases if c["category"] == "militar"), CRIMSON),
        ("Periodistas, DD. HH., sindicatos y familiares", sum(1 for c in cases if c["category"] == "sociedad"), OCHRE),
    ]
    cy = 216
    track_x = 560
    track_w = WIDTH - 64 - track_x - 64
    for label, count, color in cat_rows:
        draw.text((64, cy + 2), label, font=font_label, fill=INK)
        draw.rectangle([track_x, cy + 5, track_x + track_w, cy + 29], fill=PARCHMENT)
        fill_w = max(14, round((count / 24) * track_w))
        draw.rectangle([track_x, cy + 5, track_x + fill_w, cy + 29], fill=color)
        draw.text((track_x + track_w + 18, cy + 1), str(count), font=font_label, fill=color)
        cy += 58

    draw.rectangle([64, 462, WIDTH - 64, 566], fill=PARCHMENT, outline=RULE_STRONG, width=1)
    draw.rectangle([64, 462, 71, 566], fill=OCHRE)
    draw_wrapped(
        draw,
        "También incluye exfuncionarios chavistas disidentes: M/G (r) Miguel Rodríguez Torres (exdirector del SEBIN y ministro de Interior en 2014) y José Gregorio Briceño (exgobernador PSUV investigado por presunta corrupción).",
        94,
        476,
        font_small,
        INK,
        WIDTH - 190,
        26,
    )
    slides.append(img)

    # Slide 4: Top reported charges
    img, draw = draw_base_canvas("4 / 5", step_index=3)
    draw.text((64, 102), "PATRONES REPORTADOS (MP / INTERIOR / TRIBUNALES / ONG)", font=font_eyebrow, fill=CRIMSON)
    draw.text((64, 134), "Cargos más frecuentes en los 68 expedientes", font=font_h2, fill=INK)

    charge_rows = compute_charge_stats(cases)
    max_val = max(1, charge_rows[0][1])
    ry = 216
    tx = 420
    tw = WIDTH - 64 - tx - 70
    for label, count in charge_rows:
        draw.text((64, ry + 3), label, font=font_label, fill=INK)
        draw.rectangle([tx, ry + 6, tx + tw, ry + 28], fill=PARCHMENT)
        fw = max(12, round((count / max_val) * tw))
        col = CIVIC if "Sin cargos" in label else CRIMSON
        draw.rectangle([tx, ry + 6, tx + fw, ry + 28], fill=col)
        draw.text((tx + tw + 18, ry + 2), str(count), font=font_label, fill=col)
        ry += 54

    draw.text(
        (64, 548),
        "Un mismo expediente puede acumular varios delitos reportados. Cada caso cita sus fuentes públicas.",
        font=font_small,
        fill=MUTED,
    )
    slides.append(img)

    # Slide 5: CTA + Verified numbers
    img, draw = draw_base_canvas("5 / 5", step_index=4)
    draw.text((64, 114), "CONSULTA ABIERTA, VERIFICABLE Y GRATUITA", font=font_eyebrow, fill=CRIMSON)
    draw.text((64, 148), "Explora la lista completa y cada expediente", font=font_h2, fill=INK)

    draw.line([(64, 224), (WIDTH - 64, 224)], fill=INK, width=2)
    draw.line([(64, 229), (WIDTH - 64, 229)], fill=RULE_STRONG, width=1)

    end_stats = [
        ("1.007", "nombrados", "Gaceta Oficial 7.110", INK),
        ("68", "expedientes", "con fuentes públicas", CIVIC),
        ("238", "excarcelaciones", "Foro Penal · 18 dic.", CRIMSON),
    ]
    cw = (WIDTH - 128) // 3
    for i, (num, lab, sub, col) in enumerate(end_stats):
        cx = 64 + i * cw
        if i > 0:
            draw.line([(cx - 24, 260), (cx - 24, 412)], fill=RULE, width=1)
        draw.text((cx, 264), num, font=font_stat, fill=col)
        draw.text((cx, 336), lab, font=font_label, fill=INK)
        draw.text((cx, 368), sub, font=font_small, fill=MUTED)

    draw.rectangle([64, 444, WIDTH - 64, 542], fill=STRIP)
    draw.text((96, 466), "jjmilano.github.io/gaceta-7110-indulto", font=font_mono, fill="#F5F1E8")
    draw.text((96, 498), "Buscador sin tildes  ·  Filtros por delito  ·  Descarga CSV  ·  Texto literal del decreto", font=font_small, fill="#CFC6B7")
    slides.append(img)

    return slides


def main() -> None:
    ben_data = json.loads((DATA_DIR / "beneficiaries.json").read_text(encoding="utf-8"))
    doc_data = json.loads((DATA_DIR / "documented_cases.json").read_text(encoding="utf-8"))

    static_img = build_static_post(ben_data["source"], doc_data["cases"])
    static_img.save(OUT_PNG, format="PNG", optimize=True)
    print(f"Generated {OUT_PNG} ({static_img.size[0]}x{static_img.size[1]}, {OUT_PNG.stat().st_size} bytes)")

    slides = build_gif_slides(ben_data["source"], doc_data["cases"])
    quantized = [s.quantize(colors=64, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for s in slides]
    durations = [2800, 3200, 3600, 3200, 3400]
    quantized[0].save(
        OUT_GIF,
        format="GIF",
        save_all=True,
        append_images=quantized[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print(f"Generated {OUT_GIF} ({len(slides)} frames, {OUT_GIF.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
