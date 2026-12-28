#!/usr/bin/env python3
"""Assemble the self-contained single-page CryoCollar HTML engineering report & Kickstarter launch kit."""

from __future__ import annotations

import base64
import html
import io
import re
import sys
from pathlib import Path

ROOT_DIR = Path("/home/antigravity/refrigerator_straw")
BUILD_DIR = ROOT_DIR / "build"
BRAIN_DIR = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/5643375d-61fc-4e13-9285-c23550db9ed4"
)

SHELL_PATH = BUILD_DIR / "shell.html"
PART1_PATH = BUILD_DIR / "sections_part1.html"
ARCH_SVG_PATH = BUILD_DIR / "architecture_svg.html"
SIM_PATH = BUILD_DIR / "simulator.html"
PART2_PATH = BUILD_DIR / "sections_part2.html"
CF_PART1_PATH = BUILD_DIR / "cf_part1_strategy.html"
CF_PART2_PATH = BUILD_DIR / "cf_part2_documents.html"
PYTHON_SRC_PATH = ROOT_DIR / "sim_refrigerator_straw.py"

IMAGE_ASSETS: list[tuple[str, str, Path]] = [
    ("IMG_FORM_FACTORS", "Form Factors JPEG", BRAIN_DIR / "id_form_factors_v2_1798483953129.jpg"),
    ("IMG_CUTAWAY", "Cutaway JPEG", BRAIN_DIR / "hx_cutaway_diagram_v2_1798483895880.jpg"),
    ("IMG_KS_HERO", "KS Hero Lifestyle JPEG", BRAIN_DIR / "ks_hero_lifestyle_v2_1798483885223.jpg"),
    ("IMG_KS_LINEUP", "KS SKU Lineup JPEG", BRAIN_DIR / "ks_sku_lineup_v3_1798483953888.jpg"),
    ("IMG_KS_EXPLODED", "KS Exploded BOM JPEG", BRAIN_DIR / "ks_exploded_knolling_v2_1798483894971.jpg"),
    ("IMG_KS_BOX", "KS What's-in-Box JPEG", BRAIN_DIR / "ks_whats_in_box_v2_1798483946491.jpg"),
]

OUTPUT_PATH = ROOT_DIR / "refrigerator_straw_complete_report.html"


def encode_jpeg_data_uri(path: Path, max_width: int = 1280, quality: int = 80) -> tuple[str, int, int]:
    """Read a JPEG, resize/recompress as progressive JPEG with Pillow, and return (data_uri, orig_bytes, final_bytes)."""
    raw = path.read_bytes()
    orig_size = len(raw)
    out_bytes = raw

    try:
        from PIL import Image

        with Image.open(io.BytesIO(raw)) as img:
            rgb = img.convert("RGB")
            if rgb.width > max_width:
                new_h = round(rgb.height * (max_width / rgb.width))
                rgb = rgb.resize((max_width, new_h), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=quality, optimize=True, progressive=True)
            candidate = buf.getvalue()
            if len(candidate) < orig_size:
                out_bytes = candidate
    except Exception as exc:
        print(f"Note: Pillow optimization skipped for {path.name} ({exc}); embedding original bytes.")

    b64 = base64.b64encode(out_bytes).decode("ascii")
    return f"data:image/jpeg;base64,{b64}", orig_size, len(out_bytes)


def replace_token(doc: str, token: str, value: str) -> str:
    """Replace HTML-commented <!-- {{TOKEN}} --> and/or raw {{TOKEN}} occurrences."""
    comment_form = f"<!-- {{{{{token}}}}} -->"
    raw_form = f"{{{{{token}}}}}"
    found = False
    if comment_form in doc:
        doc = doc.replace(comment_form, value)
        found = True
    if raw_form in doc:
        doc = doc.replace(raw_form, value)
        found = True
    if not found:
        raise ValueError(f"Placeholder {token!r} not found in template.")
    return doc


def main() -> int:
    required = [
        SHELL_PATH,
        PART1_PATH,
        SIM_PATH,
        PART2_PATH,
        CF_PART1_PATH,
        CF_PART2_PATH,
        PYTHON_SRC_PATH,
        *[asset_path for _, _, asset_path in IMAGE_ASSETS],
    ]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        print("ERROR: Missing required input files:", file=sys.stderr)
        for m in missing:
            print(f"  - {m}", file=sys.stderr)
        return 1

    shell_html = SHELL_PATH.read_text(encoding="utf-8")
    part1_html = PART1_PATH.read_text(encoding="utf-8")
    sim_html = SIM_PATH.read_text(encoding="utf-8")
    part2_html = PART2_PATH.read_text(encoding="utf-8")
    cf_part1_html = CF_PART1_PATH.read_text(encoding="utf-8")
    cf_part2_html = CF_PART2_PATH.read_text(encoding="utf-8")
    py_source = PYTHON_SRC_PATH.read_text(encoding="utf-8")

    if ARCH_SVG_PATH.is_file() and (
        "<!-- {{ARCHITECTURE_SVG}} -->" in part1_html or "{{ARCHITECTURE_SVG}}" in part1_html
    ):
        arch_svg = ARCH_SVG_PATH.read_text(encoding="utf-8")
        part1_html = replace_token(part1_html, "ARCHITECTURE_SVG", arch_svg)

    py_escaped = html.escape(py_source, quote=False)
    part2_html = replace_token(part2_html, "PYTHON_SOURCE_ESCAPED", py_escaped)

    crowdfunding_html = cf_part1_html.rstrip() + "\n\n" + cf_part2_html.lstrip()

    assembled = shell_html
    assembled = replace_token(assembled, "SECTIONS_PART_1", part1_html)
    assembled = replace_token(assembled, "SIMULATOR_SECTION", sim_html)
    assembled = replace_token(assembled, "SECTIONS_PART_2", part2_html)
    assembled = replace_token(assembled, "CROWDFUNDING_SECTION", crowdfunding_html)

    img_stats: list[tuple[str, int, int]] = []
    for token, label, img_path in IMAGE_ASSETS:
        data_uri, orig_bytes, final_bytes = encode_jpeg_data_uri(img_path, max_width=1280, quality=80)
        assembled = replace_token(assembled, token, data_uri)
        img_stats.append((label, orig_bytes, final_bytes))

    leftover = re.findall(r"\{\{[A-Z0-9_]+\}\}", assembled)
    if leftover:
        print(f"ERROR: Unreplaced placeholders remain: {sorted(set(leftover))}", file=sys.stderr)
        return 2

    OUTPUT_PATH.write_text(assembled, encoding="utf-8")
    size_bytes = OUTPUT_PATH.stat().st_size
    size_kb = size_bytes / 1024.0
    size_mb = size_bytes / (1024.0 * 1024.0)

    print(f"Assembled: {OUTPUT_PATH}")
    for label, orig_b, final_b in img_stats:
        print(f"  {label + ':':24s} {orig_b / 1024:6.1f} KB -> {final_b / 1024:5.1f} KB")
    print(f"  Final HTML size:         {size_bytes:,} bytes ({size_kb:.1f} KB / {size_mb:.3f} MB)")
    print("  Placeholder check:       PASS (0 unreplaced {{...}} tokens)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
