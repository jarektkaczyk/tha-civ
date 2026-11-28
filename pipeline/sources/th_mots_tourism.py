"""Visitors and tourism revenue by province, Ministry of Tourism and Sports (MOTS), full year.

One workbook per year: a sheet per month and a sheet with the year's total ("yod sasom", cumulative January to
December). Rows are the provinces (Thai names, a few misspelt; see th_admin_units.ALIASES) with regional subtotals;
each measure has three columns: this year, last year, change.
"""

from __future__ import annotations

from ..core.source import Source, SourceInfo
from . import th_admin_units as U
from ._xlsx import read_xlsx, sheet_names

URL = "https://www.mots.go.th/images/v2022_11aeb83a-6afc-4c36-82aa-6ce48b273d4c.xlsx"  # 2025, revised 2026-06-17
FILE = "2025/tourism_2025.xlsx"
YEAR = 2025
TOTAL_SHEET = "\u0e22\u0e2d\u0e14\u0e2a\u0e30\u0e2a\u0e21"  # "cumulative"
COLS = {"occupancy_pct": 2, "guests": 5, "visitors": 8, "visitors_thai": 11, "visitors_foreign": 14,
        "revenue_mthb": 17, "revenue_thai_mthb": 20, "revenue_foreign_mthb": 23}


class ThMotsTourism(Source):
    info = SourceInfo(
        id="th_mots_tourism",
        title="Domestic tourism statistics by province",
        publisher="Ministry of Tourism and Sports, Tourism and Sports Economics Division",
        homepage="https://www.mots.go.th/news/category/829",
        license="Creative Commons Attribution, as the government data catalogue lists the dataset "
        "(gdcatalog.go.th, gdpublish-dataset-21-014). Credit: Ministry of Tourism and Sports.",
        description="Visitors (Thai and foreign, day trippers and overnight guests), hotel occupancy and tourism "
        "revenue in each province over the year.",
        used_for=["Tourism lenses"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        path = self.raw_dir / FILE
        sheet = next(n for n in sheet_names(path) if TOTAL_SHEET in n)
        rows = read_xlsx(path, sheet)
        out = {}
        for r in rows:
            if len(r) < 24 or not isinstance(r[1], str):
                continue
            code = U.province_code(r[1])
            if code is None:
                continue
            out[code] = {k: (r[j] if isinstance(r[j], (int, float)) else None) for k, j in COLS.items()}
        missing = sorted(set(U.PROVINCE_NAME) - set(out))
        if missing:
            raise ValueError(f"MOTS: no row for {missing}")
        tot = sum(v["visitors"] or 0 for v in out.values())
        print(f"    {len(out)} provinces, {tot / 1e6:.1f}M visits, sheet {sheet!r}")
        return {"vintage": f"MOTS domestic tourism {YEAR} (revised)", "_files": [FILE], "year": YEAR, "rows": out}
