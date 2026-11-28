"""Generate the SC builder's COLRv1 config after the base fonts are downloaded."""
from pathlib import Path

import yaml
from fontTools.ttLib import TTFont


def configure(root: Path) -> None:
    config = yaml.safe_load((root / "config.yaml").read_text(encoding="utf-8"))
    fonts = root / config.get("fonts_dir", "fonts")
    counts = {}
    for style, settings in config["styles"].items():
        with TTFont(fonts / settings["base_font"], lazy=True) as font:
            counts[style] = font["maxp"].numGlyphs

    # Keep the 180-slot headroom used to size the original COLRv1 budget.
    available = 65535 - max(counts.values()) - 180
    budget = min(config["colrv1"]["max_new_glyphs"], available)
    if budget <= 0:
        raise ValueError(f"No COLRv1 glyph budget available for base fonts {counts}")
    colrv1 = config["colrv1"]
    colrv1["max_new_glyphs"] = budget
    # A ligature is usable only when its input characters survive the greedy cut.
    inputs = [cp for sequence in colrv1.get("priority_sequences", [])
              for cp in sequence.split()]
    colrv1["priority_codepoints"] = list(dict.fromkeys(
        [*colrv1.get("priority_codepoints", []), *inputs]
    ))
    print(f"COLRv1 base glyphs {counts}, shared new glyph budget {budget}")
    (root / "config-colrv1.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")


if __name__ == "__main__":
    configure(Path.cwd())
