"""Checks on the published Thailand files for defects found in review: rate vintages, age wording, no crown,
ASCII documentation, the electric-car layer in the Animations panel."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def lenses():
    doc = json.loads((ROOT / "web/data/lenses.json").read_text(encoding="utf-8"))
    return {lens["id"]: lens for lens in doc["lenses"]}


class TestThReview(unittest.TestCase):
    def test_rates_divide_by_the_population_of_their_own_year(self):
        L = lenses()
        for lid in ("births", "beds"):
            years = re.findall(r"\b(20\d\d)\b", L[lid]["description"])
            self.assertGreaterEqual(len(years), 2, L[lid]["description"])
            self.assertEqual(len(set(years)), 1, L[lid]["description"])

    def test_median_age_names_its_base(self):
        self.assertIn("with a recorded age", lenses()["median_age"]["description"])

    def test_no_crown_for_the_capital(self):
        for rel in ("web/js/render/banners.js", "web/js/render/art/city.js"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?i)gold crown|three-pointed crown", rel)

    def test_public_readmes_are_ascii(self):
        for rel in ("README.md", "web/i18n/README.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertTrue(text.isascii(), rel)

    def test_electric_car_layer_in_the_animations_panel(self):
        text = (ROOT / "web/js/ext/motion/panel.js").read_text(encoding="utf-8")
        self.assertIn('lens: "ev_share_cars"', text)


if __name__ == "__main__":
    unittest.main()
