"""Provincial statistics tables of the National Statistical Office (NSO), one xlsx per table.

NSO licenses its statistics under CC BY 4.0 (website policy, clause 4.5), but clause 4.3 of the same policy asks
users not to fetch its services by script without NSO's permission. So this source never downloads: the tables
are saved by hand into data/raw/th_nso/ (the file name is the table key) and `fetch` only checks that they are there.

Tables (newest year in each): household income (jj), household debt (jm), poverty headcount (jP), labour force (yn),
households with internet (AQ), hospital beds (8E), live births (8b). Rows are the kingdom, the regions and the
provinces by Thai name; years are Buddhist Era (minus 543 for CE).
"""

from __future__ import annotations

from ..core.source import Source, SourceInfo
from . import th_admin_units as U
from ._xlsx import read_xlsx

PAGE = "https://www.nso.go.th/nsoweb/downloadFile/stat_impt/{key}/file_xls_th"
KEYS = ["jj", "jm", "jP", "yn", "AQ", "8E", "8b"]
TOTAL_DEBT = "\u0e2b\u0e19\u0e35\u0e49\u0e2a\u0e34\u0e19\u0e17\u0e31\u0e49\u0e07\u0e2a\u0e34\u0e49\u0e19"
LABOUR_NOW = "\u0e01\u0e33\u0e25\u0e31\u0e07\u0e41\u0e23\u0e07\u0e07\u0e32\u0e19\u0e1b\u0e31\u0e08\u0e08\u0e38\u0e1a\u0e31\u0e19"
UNEMPLOYED = "\u0e1c\u0e39\u0e49\u0e27\u0e48\u0e32\u0e07\u0e07\u0e32\u0e19"
AVERAGE = "\u0e40\u0e09\u0e25\u0e35\u0e48\u0e22"
ALL_AREAS = "\u0e23\u0e27\u0e21"
NATION = "\u0e17\u0e31\u0e48\u0e27\u0e23\u0e32\u0e0a\u0e2d\u0e32\u0e13\u0e32\u0e08\u0e31\u0e01\u0e23"


def num(v):
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def code_of(cell) -> str | None:
    if not isinstance(cell, str) or not cell.strip():
        return None
    if cell.strip().startswith(NATION[:10]):
        return "TH"
    return U.province_code(cell)


def be_years(row) -> list[tuple[int, int]]:
    """(column, CE year) of every Buddhist Era year cell of a header row."""
    out = []
    for j, c in enumerate(row):
        v = num(c)
        if v and 2500 <= v <= 2600 and float(v).is_integer():
            out.append((j, int(v) - 543))
    return out


def by_year_last(rows, name_col, pick=lambda r: True, offset=0):
    """{code: value} from the newest year's column; the header is the first row with year cells."""
    head = next(r for r in rows if len(be_years(r)) >= 2)
    j, year = max(be_years(head), key=lambda t: t[1])
    out = {}
    for r in rows:
        if len(r) <= j + offset:
            continue
        code = code_of(r[name_col])
        if code and code not in out and pick(r):
            out[code] = num(r[j + offset])
    return year, out


class ThNso(Source):
    info = SourceInfo(
        id="th_nso",
        title="Provincial statistics: household income and debt, poverty, labour force, internet, hospital beds, births",
        publisher="National Statistical Office of Thailand (NSO)",
        homepage="https://www.nso.go.th/nsoweb/nso/statistics_and_indicators",
        license="CC BY 4.0 (NSO website policy, clause 4.5). Credit: National Statistical Office.",
        description="Household Socio-Economic Survey 2023 (average household income and debt, share of people below "
        "the poverty line), Labour Force Survey 2023 (yearly average), households with an internet connection "
        "(fourth quarter of the newest year), hospital beds and live births by province.",
        used_for=["Income, debt, poverty, work, internet, health and births lenses"],
    )

    def fetch(self, force=False):
        missing = [k for k in KEYS if not (self.raw_dir / f"{k}.xlsx").exists()]
        if missing:
            raise FileNotFoundError(
                "th_nso: save these NSO tables by hand into data/raw/th_nso/<key>.xlsx (NSO asks that its site is not "
                "read by script): " + ", ".join(f"{k} = {PAGE.format(key=k)}" for k in missing))

    def _rows(self, key):
        return read_xlsx(self.raw_dir / f"{key}.xlsx", 0)

    def process(self):
        self.fetch()
        T = {}
        y, v = by_year_last(self._rows("jj"), 2)
        T["income"] = {"year": y, "unit": "baht per household per month", "rows": v}
        y, v = by_year_last(self._rows("jm"), 1, pick=lambda r: isinstance(r[2], str) and r[2].startswith(TOTAL_DEBT))
        T["debt"] = {"year": y, "unit": "baht per household", "rows": v}
        y, v = by_year_last(self._rows("jP"), 1)
        T["poverty"] = {"year": y, "unit": "% of people", "rows": v}
        # Labour force: the yearly-average block of "total" columns; a province's block starts on its name row.
        rows = self._rows("yn")
        jq = next(j for r in rows[:6] for j, c in enumerate(r) if isinstance(c, str) and AVERAGE in c)
        year = next(int(num(c)) - 543 for r in rows[:6] for c in r if num(c) and 2500 <= num(c) <= 2600)
        lab: dict[str, dict] = {}
        cur = None
        for r in rows:
            c = code_of(r[1]) if len(r) > 1 else None
            cur = c or cur
            if cur is None or len(r) <= jq:
                continue
            label = next((str(x).strip() for x in r[2:5] if isinstance(x, str) and x.strip()), "")
            if label.startswith(LABOUR_NOW):
                lab.setdefault(cur, {})["labour"] = num(r[jq])
            elif label.startswith(UNEMPLOYED):
                lab.setdefault(cur, {})["unemployed"] = num(r[jq])
        T["unemployment"] = {"year": year, "unit": "% of the labour force",
                             "rows": {c: (100 * d["unemployed"] / d["labour"] if d.get("labour") and d.get("unemployed")
                                          is not None else None) for c, d in lab.items()}}
        # Internet: province, area (all, municipal, outside), year, quarter, households, connected, share.
        rows = self._rows("AQ")
        cur = area = yr = None
        best: dict[str, tuple] = {}
        for r in rows[3:]:
            if len(r) < 7:
                continue
            c = code_of(r[1])
            if c:
                cur, area = c, None
            area = r[2].strip() if isinstance(r[2], str) and r[2].strip() else area
            yr = int(num(r[3])) if num(r[3]) else yr
            q = r[4] if isinstance(r[4], str) else ""
            # Provinces have no area split (area stays None); the share column is empty in the newer years, so the
            # share is connected households over all households. A share over 100% is a broken row (2023).
            hh, conn = num(r[5]), num(r[6])
            share = 100 * conn / hh if hh and conn is not None else None
            if cur and area in (None, ALL_AREAS) and yr and share is not None and share <= 100:
                key = (yr, q)
                if cur not in best or key > best[cur][0]:
                    best[cur] = (key, share)
        newest = max(k for k, _ in best.values())
        T["internet"] = {"year": newest[0] - 543, "unit": "% of households",
                         "rows": {c: v for c, (k, v) in best.items() if k == newest}}
        # Hospital beds: (places, beds) per year; births: (live births, in hospital, %) per year.
        y, v = by_year_last(self._rows("8E"), 1, offset=1)
        T["beds"] = {"year": y, "unit": "beds", "rows": v}
        y, v = by_year_last(self._rows("8b"), 1)
        T["births"] = {"year": y, "unit": "live births", "rows": v}
        for k, t in T.items():
            miss = sorted(set(U.PROVINCE_NAME) - {c for c, x in t["rows"].items() if x is not None})
            if miss:
                raise ValueError(f"NSO {k}: no value for {miss}")
        print("    " + ", ".join(f"{k} {t['year']}" for k, t in T.items()))
        return {"vintage": ", ".join(f"{k} {t['year']}" for k, t in T.items()),
                "_files": [f"{k}.xlsx" for k in KEYS], "tables": T}
