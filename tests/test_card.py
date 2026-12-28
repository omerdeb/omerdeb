"""Unit tests for scripts/card.py (header card + stack strip)."""
import base64
import re
import struct
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import card  # noqa: E402

SVG_NS = "{http://www.w3.org/2000/svg}"


def fake_png(w=120, h=80):
    """Minimal bytes whose IHDR width/height live at offsets 16..24 (all build() reads)."""
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h) + b"\x08\x06\x00\x00\x00"


FONT_B64 = base64.b64encode(b"fake-font").decode()
SERIF_B64 = base64.b64encode(b"fake-serif").decode()


class BuildCardTests(unittest.TestCase):
    def setUp(self):
        self.svg = card.build("omer.deb", FONT_B64, SERIF_B64, fake_png(120, 80))
        self.root = ET.fromstring(self.svg)

    def test_is_well_formed_svg_root(self):
        self.assertEqual(self.root.tag, SVG_NS + "svg")

    def test_dimensions_match_constants(self):
        self.assertEqual(self.root.get("width"), str(card.W))
        self.assertEqual(self.root.get("height"), str(card.H))
        self.assertEqual(self.root.get("viewBox"), f"0 0 {card.W} {card.H}")

    def test_accessibility_attributes(self):
        self.assertEqual(self.root.get("role"), "img")
        label = self.root.get("aria-label")
        self.assertIn("omer.deb", label)
        self.assertIn(card.FOCUS, label)
        self.assertIn(card.PROJECTS, label)

    def test_identity_tag_is_uppercased(self):
        self.assertIn("OMER.DEB / GITHUB", self.svg)

    def test_figure_is_positioned_from_png_header(self):
        svgs = [e for e in self.root.iter(SVG_NS + "svg") if e is not self.root]
        self.assertEqual(len(svgs), 1)
        fig = svgs[0]
        # iki kat çözünürlük: 120x80 piksel, kartta 60x40; sağ çerçeveye yaslı
        self.assertEqual((fig.get("width"), fig.get("height")), ("60", "40"))
        self.assertEqual(int(fig.get("x")) + 60, card.W - 12)

    def test_figure_png_is_embedded_as_base64(self):
        png = fake_png()
        self.assertIn(base64.b64encode(png).decode(), card.build("x", FONT_B64, SERIF_B64, png))

    def test_font_is_embedded(self):
        self.assertIn(f"data:font/woff2;base64,{FONT_B64}", self.svg)
        self.assertIn(f"data:font/woff2;base64,{SERIF_B64}", self.svg)

    def test_reveal_travels_the_figure_height(self):
        self.assertIn("--h:40px", self.svg)

    def test_deterministic_rendering(self):
        again = card.build("omer.deb", FONT_B64, SERIF_B64, fake_png(120, 80))
        self.assertEqual(self.svg, again)

    def test_login_changes_output(self):
        other = card.build("someone", FONT_B64, SERIF_B64, fake_png(120, 80))
        self.assertNotEqual(self.svg, other)
        self.assertIn("SOMEONE / GITHUB", other)

    def test_xml_special_characters_in_login_are_escaped(self):
        svg = card.build('a<b>&"c', FONT_B64, SERIF_B64, fake_png())
        ET.fromstring(svg)  # must still parse
        self.assertNotIn("A<B>", svg)
        self.assertIn("A&lt;B&gt;&amp;", svg)

    def test_every_row_is_rendered(self):
        for key, value in card.ROWS:
            self.assertIn(key.upper(), self.svg)
            self.assertIn(value, self.svg)

    def test_intro_lines_rendered(self):
        for line in card.INTRO:
            self.assertIn(line, self.svg)

    def test_reduced_motion_media_query_present(self):
        self.assertIn("prefers-reduced-motion:reduce", self.svg)

    def test_band_covers_the_bottom_of_the_figure(self):
        fig = [e for e in self.root.iter(SVG_NS + "svg") if e is not self.root][0]
        self.assertGreater(int(fig.get("y")) + int(fig.get("height")), card.H - 12 - card.BAND)

    def test_only_two_colours_are_used(self):
        colours = set(re.findall(r"#[0-9a-fA-F]{6}\b", self.svg + card.stack_svg(FONT_B64)))
        self.assertEqual(colours, {card.BLUE, card.CREAM})


class IconTests(unittest.TestCase):
    def test_icon_is_placed_and_coloured(self):
        out = card.icon("M0 0h24v24z", 3, 5, "#abc")
        self.assertIn("translate(3 5)", out)
        self.assertIn('fill="#abc"', out)
        self.assertIn('d="M0 0h24v24z"', out)

    def test_every_stack_entry_has_a_vector_logo(self):
        for name in card.STACK:
            self.assertRegex(card.ICONS[name], r"^[Mm][-\d.]", name)


class StackSvgTests(unittest.TestCase):
    def setUp(self):
        self.svg = card.stack_svg(FONT_B64)
        self.root = ET.fromstring(self.svg)

    def test_well_formed_and_sized_consistently(self):
        self.assertEqual(self.root.get("viewBox"), f"0 0 {self.root.get('width')} {self.root.get('height')}")
        self.assertEqual(self.root.get("height"), "40")

    def test_one_tile_per_stack_entry(self):
        rects = [r for r in self.root.iter(SVG_NS + "rect") if r.get("stroke") == card.BLUE]
        self.assertEqual(len(rects), len(card.STACK))

    def test_labels_present_and_aria_lists_stack(self):
        for name in card.STACK:
            self.assertIn(f">{name}</text>", self.svg)
        label = self.root.get("aria-label")
        self.assertIn("C++", label)
        self.assertIn("Python", label)

    def test_deterministic(self):
        self.assertEqual(self.svg, card.stack_svg(FONT_B64))

    def test_every_icon_has_a_path(self):
        self.assertEqual(len(list(self.root.iter(SVG_NS + "path"))), len(card.STACK))

    def test_ends_with_newline(self):
        self.assertTrue(self.svg.endswith("</svg>\n"))


class MainTests(unittest.TestCase):
    def test_main_writes_both_svgs(self):
        with tempfile.TemporaryDirectory() as tmp:
            argv = sys.argv
            sys.argv = ["card.py", "omer.deb", tmp]
            try:
                card.main()
            finally:
                sys.argv = argv
            for name in ("card.svg", "stack.svg"):
                ET.parse(Path(tmp) / name)

    def test_main_creates_missing_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "nested" / "dir"
            argv = sys.argv
            sys.argv = ["card.py", "omer.deb", str(out)]
            try:
                card.main()
            finally:
                sys.argv = argv
            self.assertTrue((out / "card.svg").is_file())

    def test_committed_assets_still_parse(self):
        for name in ("card.svg", "stack.svg"):
            ET.parse(ROOT / "assets" / name)


if __name__ == "__main__":
    unittest.main()
