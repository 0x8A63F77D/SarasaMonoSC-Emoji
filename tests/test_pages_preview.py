import json
import sys
import tempfile
import unittest
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

sys.path.insert(0, str(Path(__file__).parents[1]))
from sc.preview.build_pages import build_site, collect_preview_codepoints


def _make_dummy_ttf(path: Path) -> None:
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder([".notdef", "A", "B", "C"])
    fb.setupCharacterMap({0x41: "A", 0x42: "B", 0x43: "C"})
    pen = TTGlyphPen(None)
    pen.moveTo((0, 0))
    pen.lineTo((500, 0))
    pen.lineTo((500, 700))
    pen.lineTo((0, 700))
    pen.closePath()
    glyph = pen.glyph()
    fb.setupGlyf({".notdef": glyph, "A": glyph, "B": glyph, "C": glyph})
    fb.setupHorizontalMetrics({g: (500, 0) for g in [".notdef", "A", "B", "C"]})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "TestFont", "styleName": "Regular"})
    fb.setupOS2()
    fb.setupPost()
    fb.save(str(path))


class PagesPreviewTests(unittest.TestCase):
    def test_collect_preview_codepoints_includes_ascii_and_cjk(self):
        html_path = Path(__file__).resolve().parents[1] / "sc" / "preview" / "typography.html"
        cps = collect_preview_codepoints(html_path)
        self.assertIn(ord("A"), cps)
        self.assertIn(ord("汉"), cps)
        self.assertIn(0x1F600, cps)  # 😀
        self.assertIn(0xE0B0, cps)   # Powerline

    def test_build_site_without_fonts(self):
        html_path = Path(__file__).resolve().parents[1] / "sc" / "preview" / "typography.html"
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "_site"
            manifest = build_site(html_src=html_path, out_dir=out_dir, ttf_dir=None, tag="v-test")
            self.assertEqual(manifest["tag"], "v-test")
            self.assertEqual(manifest["fonts"], [])
            self.assertTrue((out_dir / "index.html").is_file())
            saved = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(saved, manifest)

    def test_build_site_subsets_matching_ttf(self):
        html_path = Path(__file__).resolve().parents[1] / "sc" / "preview" / "typography.html"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ttf_dir = root / "ttfs"
            ttf_dir.mkdir()
            _make_dummy_ttf(ttf_dir / "SarasaMonoSCEmoji-Regular.ttf")
            _make_dummy_ttf(ttf_dir / "UnrelatedFont.ttf")

            out_dir = root / "_site"
            manifest = build_site(
                html_src=html_path,
                out_dir=out_dir,
                ttf_dir=ttf_dir,
                tag="sc-auto-test",
            )
            self.assertEqual(len(manifest["fonts"]), 1)
            self.assertEqual(manifest["fonts"][0]["family"], "SarasaMonoSCEmoji")
            self.assertEqual(manifest["fonts"][0]["style"], "Regular")
            self.assertTrue((out_dir / "fonts" / "SarasaMonoSCEmoji-Regular.ttf").is_file())
            self.assertFalse((out_dir / "fonts" / "UnrelatedFont.ttf").exists())

    def test_build_site_clears_invalid_glyf_bit6_for_ots(self):
        import ots
        from fontTools.ttLib import TTFont

        html_path = Path(__file__).resolve().parents[1] / "sc" / "preview" / "typography.html"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ttf_dir = root / "ttfs"
            ttf_dir.mkdir()
            src = ttf_dir / "SarasaMonoSCEmojiLiteNerd-Regular.ttf"
            _make_dummy_ttf(src)
            font = TTFont(str(src))
            font["glyf"]["A"].flags[1] |= 0x40
            font.save(str(src))
            font.close()

            out_dir = root / "_site"
            build_site(html_src=html_path, out_dir=out_dir, ttf_dir=ttf_dir, tag="ots-test")
            out_ttf = out_dir / "fonts" / "SarasaMonoSCEmojiLiteNerd-Regular.ttf"
            res = ots.sanitize(str(out_ttf), "/dev/null")
            self.assertEqual(res.returncode, 0)


if __name__ == "__main__":
    unittest.main()
