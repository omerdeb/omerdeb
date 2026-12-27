"""Unit tests for scripts/badges.py. No network access."""
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import badges  # noqa: E402

SVG_NS = "{http://www.w3.org/2000/svg}"


def release(tag, prerelease=False, **files):
    return {"tag_name": tag, "prerelease": prerelease, "draft": False, "assets": [{"name": n.replace("__", "."), "download_count": c} for n, c in files.items()]}


def texts(svg):
    return [t.text for t in ET.fromstring(svg).iter(SVG_NS + "text")]


class Badges(unittest.TestCase):
    def test_short(self):
        self.assertEqual([badges.short(n) for n in (0, 999, 1000, 1234, 15000, 999_999, 2_500_000)], ["0", "999", "1k", "1.2k", "15k", "1M", "2.5M"])

    def test_only_packages_are_downloads(self):
        all_ = [release("v2", app__deb=5, demo__mp4=9, SHA256SUMS__txt=4), release("v1", setup__exe=7, install__sh=3)]
        self.assertEqual(badges.downloads(all_), 12)

    def test_names_and_texts(self):
        made = badges.badges("x", 42, [release("v2-beta", True, app__deb=1), release("v1", app__deb=2)], "#3a8bff")
        self.assertEqual(texts(made["x-stars.svg"]), ["stars", "42"])
        self.assertEqual(texts(made["x-stars-only.svg"]), ["42"])
        self.assertEqual(texts(made["x-downloads.svg"]), ["downloads", "3"])
        self.assertEqual(texts(made["x-release.svg"]), ["release", "v1"])

    def test_nothing_to_download_without_a_release(self):
        self.assertEqual(sorted(badges.badges("x", 1, [], "#3a8bff")), ["x-stars-only.svg", "x-stars.svg"])

    def test_clones(self):
        self.assertEqual(texts(badges.clones_badge({"label": "Clones", "message": "1.1k", "color": "1b5ea8"})), ["clones", "1.1k"])

    def test_escapes(self):
        self.assertEqual(texts(badges.badge("a<b", "&", "#ffffff")), ["a<b", "&"])


if __name__ == "__main__":
    unittest.main()
