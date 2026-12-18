#!/usr/bin/env python3
"""Generate the 1200x630 archival social preview image (og-card.png)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUT_PATH = PROJECT_DIR / "og-card.png"

WIDTH = 1200
HEIGHT = 630

# Archival broadsheet palette matching styles.css
PAPER = "#F5F1E8"
FOLIO = "#FAF8F3"
STRIP = "#24201C"
CRIMSON = "#8F2420"
CIVIC = "#1D4E63"
INK = "#1D1A17"
SECONDARY = "#554F47"
MUTED = "#6F685E"
RULE = "#C9C0B0"
RULE_STRONG = "#8C8272"


def load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    fonts_dir = Path(r"C:\Windows\Fonts")
    for name in candidates:
        candidate = fonts_dir / name
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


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


def main() -> None:
    img = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    draw = ImageDraw.Draw(img)

    font_strip = load_font(["segoeuib.ttf", "arialbd.ttf"], 17)
    font_eyebrow = load_font(["segoeuib.ttf", "arialbd.ttf"], 18)
    font_title = load_font(["georgiab.ttf", "timesbd.ttf"], 62)
    font_sub = load_font(["segoeui.ttf", "arial.ttf"], 25)
    font_stat_num = load_font(["georgiab.ttf", "timesbd.ttf"], 54)
    font_stat_label = load_font(["segoeuib.ttf", "arialbd.ttf"], 19)
    font_stat_src = load_font(["segoeui.ttf", "arial.ttf"], 15)
    font_url = load_font(["consola.ttf", "cour.ttf"], 19)

    # Outer subtle archival folio inset border
    draw.rectangle([28, 28, WIDTH - 28, HEIGHT - 28], outline=RULE, width=1)

    # Top dark archival strip + crimson seal line
    draw.rectangle([0, 0, WIDTH, 56], fill=STRIP)
    draw.rectangle([0, 56, WIDTH, 63], fill=CRIMSON)
    draw.text(
        (72, 18),
        "ARCHIVO DOCUMENTAL PÚBLICO  ·  VENEZUELA  ·  14 / 18 DIC. 2026",
        font=font_strip,
        fill="#ECE6DA",
    )
    draw.text(
        (WIDTH - 210, 18),
        "G.O. N.° 7.110",
        font=font_strip,
        fill="#D9CFC0",
    )

    # Eyebrow
    draw.text(
        (72, 108),
        "GACETA OFICIAL N.° 7.110 EXTRAORDINARIA  ·  DECRETO N.° 5.476",
        font=font_eyebrow,
        fill=CRIMSON,
    )

    # Main serif headline
    after_title = draw_wrapped(
        draw,
        "Registro público de los 1.007 indultados",
        72,
        146,
        font_title,
        INK,
        WIDTH - 144,
        74,
    )

    # Supporting subtitle
    draw_wrapped(
        draw,
        "Nómina íntegra oficial, 68 expedientes públicos documentados con cargos reportados y fuentes, y texto literal del decreto.",
        72,
        after_title + 16,
        font_sub,
        SECONDARY,
        WIDTH - 160,
        36,
    )

    # Double horizontal rule before stats ledger
    rule_y = 408
    draw.line([(72, rule_y), (WIDTH - 72, rule_y)], fill=INK, width=2)
    draw.line([(72, rule_y + 5), (WIDTH - 72, rule_y + 5)], fill=RULE_STRONG, width=1)

    # 3-column stat ledger
    stats = [
        ("1.007", "nombrados", "Gaceta Oficial N.° 7.110", INK),
        ("68", "expedientes documentados", "MP, ONG y prensa verificada", CIVIC),
        ("238", "excarcelaciones verificadas", "Foro Penal (18 dic. 2026)", CRIMSON),
    ]
    col_width = (WIDTH - 144) // 3
    base_y = 434
    for idx, (num, label, src, color) in enumerate(stats):
        cx = 72 + idx * col_width
        if idx > 0:
            draw.line([(cx - 22, base_y + 4), (cx - 22, base_y + 106)], fill=RULE, width=1)
        draw.text((cx, base_y), num, font=font_stat_num, fill=color)
        draw.text((cx, base_y + 62), label, font=font_stat_label, fill=INK)
        draw.text((cx, base_y + 88), src, font=font_stat_src, fill=MUTED)

    # Bottom URL bar
    draw.line([(72, 554), (WIDTH - 72, 554)], fill=RULE, width=1)
    draw.text(
        (72, 567),
        "jjmilano.github.io/gaceta-7110-indulto",
        font=font_url,
        fill=CIVIC,
    )
    footer_right = "Consulta ciudadana · CSV · Enlaces directos"
    fr_bbox = draw.textbbox((0, 0), footer_right, font=font_stat_src)
    draw.text(
        (WIDTH - 72 - (fr_bbox[2] - fr_bbox[0]), 569),
        footer_right,
        font=font_stat_src,
        fill=MUTED,
    )

    img.save(OUT_PATH, format="PNG", optimize=True)
    print(f"Generated {OUT_PATH} ({img.size[0]}x{img.size[1]})")


if __name__ == "__main__":
    main()
