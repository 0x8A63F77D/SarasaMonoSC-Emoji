#!/usr/bin/env python3
"""Build static GitHub Pages site with subsetted preview fonts and manifest.json."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

FAMILIES = (
    "SarasaMonoSCEmoji",
    "SarasaMonoSCEmojiLite",
    "SarasaMonoSCEmojiCOLRv1",
    "SarasaMonoSCEmojiLiteNerd",
)
STYLES = ("Regular", "Italic", "Bold", "BoldItalic")
TTF_NAME_RE = re.compile(
    rf"^({'|'.join(FAMILIES)})-(Regular|Italic|BoldItalic|Bold)\.ttf$"
)

# Extra characters so interactive editing in the preview page works smoothly
EXTRA_CHARS = (
    "".join(chr(cp) for cp in range(0x0020, 0x007F))
    + "".join(chr(cp) for cp in range(0x2500, 0x2580))  # Box Drawing
    + "，。、；：？！“”‘’（）【】《》「」『』—…·～"
    + "简体中文汉字更纱黑体等宽字体排版预览代码终端对齐标尺行高字号"
    + "😀🚀🎉❤️⚠️👨‍💻👋🏻🇨🇳✨🌍✅"
    + "\ue0a0\ue0b0\ue0b1\ue0b2\ue0b3\ue702\ue5fa\uea60\ueb50\uf126\uf400\ue73c"
)


NERD_PUA_RANGES = (
    (0xE0A0, 0xE0D7),
    (0xE5FA, 0xE6FF),
    (0xE700, 0xE7FF),
    (0xEA60, 0xEBEB),
    (0xF400, 0xF4FF),
)


def collect_preview_codepoints(html_path: Path, include_nerd_pua: bool = False) -> list[int]:
    """Collect all codepoints from the preview HTML plus curated extra characters."""
    raw = html_path.read_text(encoding="utf-8")
    # Strip tags/scripts roughly or just unescape entities and take all non-ASCII + ASCII
    text = html.unescape(raw) + EXTRA_CHARS
    cps = {ord(ch) for ch in text if ord(ch) >= 0x20}
    # Add common variation selectors and ZWJ for emoji sequences
    cps.update({0x200D, 0xFE0E, 0xFE0F})
    if include_nerd_pua:
        for start, end in NERD_PUA_RANGES:
            cps.update(range(start, end + 1))
    return sorted(cps)


def subset_font(src_ttf: Path, dst_ttf: Path, codepoints: list[int]) -> None:
    """Create a lightweight subset TTF preserving color/layout tables for preview."""
    dst_ttf.parent.mkdir(parents=True, exist_ok=True)
    options = subset.Options()
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.name_legacy = True
    options.name_languages = ["*"]
    options.notdef_outline = True
    options.glyph_names = True
    options.drop_tables = []

    font = TTFont(str(src_ttf))
    try:
        subsetter = subset.Subsetter(options=options)
        subsetter.populate(unicodes=codepoints)
        subsetter.subset(font)
        if "glyf" in font:
            glyf = font["glyf"]
            for gname in font.getGlyphOrder():
                gl = glyf[gname]
                if hasattr(gl, "flags") and len(gl.flags) > 1:
                    for i in range(1, len(gl.flags)):
                        gl.flags[i] &= ~0x40
        font.save(str(dst_ttf))
    finally:
        font.close()


def build_site(
    html_src: Path,
    out_dir: Path,
    ttf_dir: Path | None = None,
    tag: str = "",
) -> dict:
    """Build `_site/` with `index.html`, `manifest.json`, and subsetted fonts."""
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(html_src, out_dir / "index.html")

    base_codepoints = collect_preview_codepoints(html_src, include_nerd_pua=False)
    nerd_codepoints = collect_preview_codepoints(html_src, include_nerd_pua=True)
    fonts_meta: list[dict[str, str]] = []

    if ttf_dir and ttf_dir.is_dir():
        ttf_files = sorted(ttf_dir.rglob("*.ttf"))
        for ttf_path in ttf_files:
            match = TTF_NAME_RE.match(ttf_path.name)
            if not match:
                continue
            family, style = match.group(1), match.group(2)
            rel_path = f"fonts/{ttf_path.name}"
            dst_ttf = out_dir / rel_path
            cps = nerd_codepoints if family == "SarasaMonoSCEmojiLiteNerd" else base_codepoints
            subset_font(ttf_path, dst_ttf, cps)
            fonts_meta.append(
                {
                    "family": family,
                    "style": style,
                    "path": rel_path,
                }
            )

    manifest = {
        "tag": tag,
        "fonts": fonts_meta,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Build GitHub Pages typography preview.")
    parser.add_argument(
        "--html",
        type=Path,
        default=Path(__file__).resolve().parent / "typography.html",
        help="Path to typography.html template",
    )
    parser.add_argument(
        "--ttf-dir",
        type=Path,
        default=None,
        help="Directory containing extracted release TTF files",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("_site"),
        help="Output directory for GitHub Pages artifact",
    )
    parser.add_argument(
        "--tag",
        default="",
        help="Release tag label shown in preview badge",
    )
    args = parser.parse_args()

    manifest = build_site(
        html_src=args.html,
        out_dir=args.out_dir,
        ttf_dir=args.ttf_dir,
        tag=args.tag,
    )
    print(f"Built {args.out_dir} with {len(manifest['fonts'])} subsetted font(s).")


if __name__ == "__main__":
    main()
