"""Thai unit tables and the parsers of the Thai sources."""

import unittest

from pipeline.sources import th_admin_units as U
from pipeline.sources.th_dlt_vehicles import be_month, measures, select_after
from pipeline.sources.th_nso import be_years, code_of


class ProvinceTableTest(unittest.TestCase):
    def test_seventy_seven_provinces_with_unique_codes(self):
        self.assertEqual(len(U.PROVINCES), 77)
        self.assertEqual(len({c for c, *_ in U.PROVINCES}), 77)
        self.assertEqual(U.PROVINCE_NAME[U.BANGKOK], "Bangkok")

    def test_names_in_both_scripts_and_short_forms(self):
        self.assertEqual(U.province_code("Chiang Mai"), "50")
        self.assertEqual(U.province_code("\u0e40\u0e0a\u0e35\u0e22\u0e07\u0e43\u0e2b\u0e21\u0e48"), "50")
        self.assertEqual(U.province_code("\u0e08\u0e31\u0e07\u0e2b\u0e27\u0e31\u0e14\u0e40\u0e0a\u0e35\u0e22\u0e07\u0e43\u0e2b\u0e21\u0e48 "), "50")
        self.assertEqual(U.province_code("\u0e01\u0e17\u0e21."), "10")
        self.assertEqual(U.province_code("Bangkok Metropolis"), "10")
        self.assertEqual(U.province_code("Buri Ram"), "31")
        self.assertIsNone(U.province_code("Atlantis"))


class DltTest(unittest.TestCase):
    def test_buddhist_era_month(self):
        self.assertEqual(be_month("\u0e15\u0e38\u0e25\u0e32\u0e04\u0e21 2569"), "2026-10")
        self.assertIsNone(be_month("2569"))

    def test_select_after_heading(self):
        html = ('<h3>Other</h3><select><option value="">-</option><option value="1">a</option></select>'
                '<b>Key words here</b><select><option value="">-</option><option value="7">Oct</option>'
                '<option value="6">Sep</option></select>')
        self.assertEqual(select_after(html, "Key words"), [("7", "Oct"), ("6", "Sep")])

    def test_measures_of_a_sheet(self):
        TOT, BEV = "\u0e23\u0e27\u0e21", "\u0e44\u0e1f\u0e1f\u0e49\u0e32"
        rows = [["title"], [None], ["type", TOT, "petrol", BEV, "\u0e40\u0e1a\u0e19\u0e0b\u0e34\u0e19-" + BEV],
                ["\u0e23\u0e27\u0e21\u0e17\u0e31\u0e49\u0e07\u0e2a\u0e34\u0e49\u0e19", 100, 80, 15, 5],
                ["\u0e23\u0e22.1 car", 40, 25, 10, 5], ["\u0e23\u0e22.12 moto", 50, 45, 5, 0],
                ["\u0e23\u0e22.10 other", 9, 9, 0, 0]]
        m = measures(rows)
        self.assertEqual(m["all"], {"total": 100, "bev": 15, "hybrid": 5})
        self.assertEqual(m["car"], {"total": 40, "bev": 10, "hybrid": 5})
        self.assertEqual(m["moto"]["bev"], 5)


class NsoTest(unittest.TestCase):
    def test_years_and_codes(self):
        self.assertEqual(be_years([None, "x", "2565", 2566.0]), [(2, 2022), (3, 2023)])
        self.assertEqual(code_of("\u0e17\u0e31\u0e48\u0e27\u0e23\u0e32\u0e0a\u0e2d\u0e32\u0e13\u0e32\u0e08\u0e31\u0e01\u0e23"), "TH")
        self.assertEqual(code_of("\u0e2a\u0e38\u0e23\u0e32\u0e29\u0e0f\u0e23\u0e4c\u0e18\u0e32\u0e19\u0e35"), "84")


if __name__ == "__main__":
    unittest.main()
