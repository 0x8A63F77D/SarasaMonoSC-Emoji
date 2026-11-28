from unittest.mock import MagicMock, patch

import pytest
import yaml

from sc.colrv1_budget import configure


@pytest.mark.parametrize("italic,expected", [(56000, 8450), (57221, 8134), (65535, None)])
def test_budget_uses_largest_style_and_preserves_limit(tmp_path, italic, expected):
    counts = {"Regular": 56000, "Italic": italic, "Bold": 56000, "BoldItalic": 56001}
    config = {"styles": {name: {"base_font": name} for name in counts},
              "colrv1": {"max_new_glyphs": 8450, "priority_codepoints": ["U+1F469"],
                        "priority_sequences": ["U+1F469 U+200D U+1F4BB"]}}
    (tmp_path / "config.yaml").write_text(yaml.safe_dump(config))

    def open_font(path, lazy):
        font = MagicMock()
        font.__enter__.return_value["maxp"].numGlyphs = counts[path.name]
        return font

    with patch("sc.colrv1_budget.TTFont", side_effect=open_font):
        if expected is None:
            with pytest.raises(ValueError, match="No COLRv1 glyph budget"):
                configure(tmp_path)
        else:
            configure(tmp_path)
            generated = yaml.safe_load((tmp_path / "config-colrv1.yaml").read_text())
            assert generated["colrv1"]["max_new_glyphs"] == expected
            assert generated["colrv1"]["priority_codepoints"] == ["U+1F469", "U+200D", "U+1F4BB"]
