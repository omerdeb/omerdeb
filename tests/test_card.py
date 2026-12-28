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
DATA = {"stack": "Rust · Python", "stars": "65 stars · 9 public repos", "projects": "one · two"}
SERIF_B64 = base64.b64encode(b"fake-serif").decode()


class BuildCardTests(unittest.TestCase):
    def setUp(self):
        self.svg = card.build("omer.deb", FONT_B64, SERIF_B64, fake_png(120, 80), DATA)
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
        self.assertIn(DATA["projects"], label)
        self.assertIn(DATA["stars"], label)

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
        self.assertIn(base64.b64encode(png).decode(), card.build("x", FONT_B64, SERIF_B64, png, DATA))

    def test_font_is_embedded(self):
        self.assertIn(f"data:font/woff2;base64,{FONT_B64}", self.svg)
        self.assertIn(f"data:font/woff2;base64,{SERIF_B64}", self.svg)

    def test_reveal_travels_the_figure_height(self):
        self.assertIn("--h:40px", self.svg)

    def test_deterministic_rendering(self):
        again = card.build("omer.deb", FONT_B64, SERIF_B64, fake_png(120, 80), DATA)
        self.assertEqual(self.svg, again)

    def test_login_changes_output(self):
        other = card.build("someone", FONT_B64, SERIF_B64, fake_png(120, 80), DATA)
        self.assertNotEqual(self.svg, other)
        self.assertIn("SOMEONE / GITHUB", other)

    def test_xml_special_characters_in_login_are_escaped(self):
        svg = card.build('a<b>&"c', FONT_B64, SERIF_B64, fake_png(), DATA)
        ET.fromstring(svg)  # must still parse
        self.assertNotIn("A<B>", svg)
        self.assertIn("A&lt;B&gt;&amp;", svg)

    def test_every_row_is_rendered(self):
        for value in (card.AGENTS, card.SECURITY, card.SYSTEM, *DATA.values()):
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


def node(name, stars):
    return {"name": name, "stargazerCount": stars}


class LiveDataTests(unittest.TestCase):
    USER = {"repositories": {"totalCount": 4, "nodes": [node("small", 1), node("me", 50), node("big", 1200), node("mid", 9)]}}

    def test_projects_are_ranked_by_stars_without_the_profile_repo(self):
        self.assertEqual(card.live("Me", self.USER, {})["projects"], "big · mid · small")

    def test_stars_are_summed_over_every_repo(self):
        self.assertEqual(card.live("me", self.USER, {})["stars"], "1,260 stars · 4 public repos")

    def test_stack_follows_the_language_sizes_and_skips_markup(self):
        self.assertEqual(card.live("me", self.USER, {"Python": 5, "HTML": 99, "Rust": 4})["stack"], "Python · Rust")
        self.assertEqual(card.live("me", self.USER, {"Python": 5, "HTML": 99, "Rust": 6})["stack"], "Rust · Python")

    def test_long_lists_are_cut_at_a_whole_name(self):
        self.assertEqual(card.fit(["aaaa", "bbbb", "cccc"], 11), "aaaa · bbbb")

    def test_empty_account(self):
        data = card.live("me", {"repositories": {"totalCount": 0, "nodes": []}}, {})
        self.assertEqual(data, {"stack": "-", "stars": "0 stars · 0 public repos", "projects": "-"})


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
    def test_main_writes_the_stack_strip_and_creates_the_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "nested" / "dir"
            argv = sys.argv
            sys.argv = ["card.py", str(out)]
            try:
                card.main()
            finally:
                sys.argv = argv
            ET.parse(out / "stack.svg")

    def test_committed_stack_strip_is_up_to_date(self):
        font = base64.b64encode((ROOT / "assets" / "card-font.woff2").read_bytes()).decode()
        self.assertEqual((ROOT / "assets" / "stack.svg").read_text(encoding="utf-8"), card.stack_svg(font))


if __name__ == "__main__":
    unittest.main()
