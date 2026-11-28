"""Registered vehicles of Thailand by province and fuel, from the Department of Land Transport (DLT) statistics.

* Stock: "registered vehicles (cumulative) by fuel type" at the newest month end, one sheet per province.
* New registrations by fuel type, per province, month by month, over the newest two years the monthly selector lists
  (the older year's files are .xls, read by pipeline.sources._xls).

The DLT lists its files in two selector pages; each option value is a file id. The newest option of a selector is
the newest file. Vehicle types follow the Motor Vehicle Act: "rai yo 1" is a private car of up to 7 seats, "rai yo 12"
a private motorcycle. The fuel column "fai fa" (electricity) is a battery electric vehicle (BEV).
"""

from __future__ import annotations

import re

from ..core.source import Source, SourceInfo
from . import th_admin_units as U
from . import _xls, _xlsx

BASE = "https://web.dlt.go.th/statistics/"
STOCK_PAGE, NEW_PAGE = "m1_collect_new_car.php", "m1_new_car.php"
# Selector titles (Thai, escaped): the fuel-type stock and the monthly new registrations by fuel type.
STOCK_TITLE = "\u0e08\u0e33\u0e41\u0e19\u0e01\u0e0a\u0e19\u0e34\u0e14\u0e40\u0e0a\u0e37\u0e49\u0e2d\u0e40\u0e1e\u0e25\u0e34\u0e07"
NEW_TITLE = "\u0e08\u0e33\u0e41\u0e19\u0e01\u0e15\u0e32\u0e21\u0e0a\u0e19\u0e34\u0e14\u0e40\u0e0a\u0e37\u0e49\u0e2d\u0e40\u0e1e\u0e25\u0e34\u0e07"
MONTHLY = "\u0e23\u0e32\u0e22\u0e40\u0e14\u0e37\u0e2d\u0e19"  # "monthly"
TOTAL = "\u0e23\u0e27\u0e21"  # the "total" fuel column
GRAND = "\u0e23\u0e27\u0e21\u0e17\u0e31\u0e49\u0e07\u0e2a\u0e34\u0e49\u0e19"  # the grand-total row
BEV = "\u0e44\u0e1f\u0e1f\u0e49\u0e32"  # electricity
HYBRID = re.compile("\u0e44\u0e1f\u0e1f\u0e49\u0e32")  # any fuel column that names electricity
PLUG = "\u0e41\u0e1a\u0e1a\u0e40\u0e2a\u0e35\u0e22\u0e1a\u0e1b\u0e25\u0e31\u0e4a\u0e01"  # plug-in
RY = "\u0e23\u0e22."  # "rai yo" (vehicle type under the Motor Vehicle Act)
NATION = "\u0e17\u0e31\u0e48\u0e27\u0e1b\u0e23\u0e30\u0e40\u0e17\u0e28"  # whole kingdom
REGIONAL = ("\u0e2a\u0e48\u0e27\u0e19\u0e20\u0e39\u0e21\u0e34\u0e20\u0e32\u0e04", "\u0e20\u0e39\u0e21\u0e34\u0e20\u0e32\u0e04")
MONTHS_TH = ["\u0e21\u0e01\u0e23\u0e32\u0e04\u0e21", "\u0e01\u0e38\u0e21\u0e20\u0e32\u0e1e\u0e31\u0e19\u0e18\u0e4c",
             "\u0e21\u0e35\u0e19\u0e32\u0e04\u0e21", "\u0e40\u0e21\u0e29\u0e32\u0e22\u0e19", "\u0e1e\u0e24\u0e29\u0e20\u0e32\u0e04\u0e21",
             "\u0e21\u0e34\u0e16\u0e38\u0e19\u0e32\u0e22\u0e19", "\u0e01\u0e23\u0e01\u0e0e\u0e32\u0e04\u0e21",
             "\u0e2a\u0e34\u0e07\u0e2b\u0e32\u0e04\u0e21", "\u0e01\u0e31\u0e19\u0e22\u0e32\u0e22\u0e19", "\u0e15\u0e38\u0e25\u0e32\u0e04\u0e21",
             "\u0e1e\u0e24\u0e28\u0e08\u0e34\u0e01\u0e32\u0e22\u0e19", "\u0e18\u0e31\u0e19\u0e27\u0e32\u0e04\u0e21"]


def file_url(t: int, fid: str) -> str:
    return f"{BASE}load_file_select_new_car.php?t={t}&tmp=1&data_file={fid}"


def select_after(html: str, *keys: str) -> list[tuple[str, str]]:
    """(value, label) options of the first <select> after the first place where all `keys` appear in one heading.
    Empty option values (the "choose" prompt) are dropped."""
    for m in re.finditer(r"<select[^>]*>(.*?)</select>", html, re.S):
        head = html[max(0, m.start() - 600):m.start()]
        head = re.sub(r"<[^>]+>", " ", head)
        tail = head[-400:]
        if all(k in tail for k in keys):
            return [(v, re.sub(r"\s+", " ", lab).strip())
                    for v, lab in re.findall(r'<option[^>]*value="?([^" >]*)"?[^>]*>([^<]*)', m.group(1)) if v]
    return []


def be_month(label: str) -> str | None:
    """ "<Thai month> 2569" -> "2026-10" (Buddhist Era year minus 543)."""
    for k, name in enumerate(MONTHS_TH):
        if name in label:
            y = re.search(r"(25\d\d)", label)
            return f"{int(y.group(1)) - 543}-{k + 1:02d}" if y else None
    return None


def sheet_table(rows: list[list]) -> tuple[list[str], dict[str, list]]:
    """(fuel headers, {row label: values}) of one DLT sheet. The header row is the first one with a "total" cell
    in its second column."""
    h = next(k for k, r in enumerate(rows) if len(r) > 1 and isinstance(r[1], str) and r[1].strip() == TOTAL)
    head = [str(c or "").strip() for c in rows[h]]
    body = {}
    for r in rows[h + 1:]:
        if r and isinstance(r[0], str) and r[0].strip():
            body.setdefault(re.sub(r"\s+", " ", r[0]).strip(), r)
    return head, body


def measures(rows: list[list]) -> dict:
    """Totals of one sheet: all vehicles, private cars (rai yo 1), private motorcycles (rai yo 12), and the battery
    electric, hybrid and plug-in hybrid counts of each."""
    head, body = sheet_table(rows)
    col = {name: j for j, name in enumerate(head) if name}
    j_tot, j_bev = col[TOTAL], col.get(BEV)
    j_hyb = [j for name, j in col.items() if HYBRID.search(name) and name != BEV]

    def num(r, j):
        v = r[j] if j is not None and j < len(r) else None
        return v if isinstance(v, (int, float)) else 0

    def row_of(pred):
        return next((r for lab, r in body.items() if pred(lab)), None)

    grand = row_of(lambda lab: lab.startswith(GRAND))
    car = row_of(lambda lab: re.match(re.escape(RY) + r"\s*1(?!\d)", lab) is not None)
    moto = row_of(lambda lab: re.match(re.escape(RY) + r"\s*12(?!\d)", lab) is not None)
    out = {}
    for key, r in (("all", grand), ("car", car), ("moto", moto)):
        if r is None:
            out[key] = None
            continue
        out[key] = {"total": num(r, j_tot), "bev": num(r, j_bev), "hybrid": sum(num(r, j) for j in j_hyb)}
    return out


def new_rel(ym: str, fid: str) -> str:
    """Cache path of a monthly file; the DLT serves the months before 2026 as .xls and the later ones as .xlsx."""
    return f"new/{ym}_{fid}." + ("xls" if ym < "2026" else "xlsx")


def sheet_code(name: str) -> str | None:
    s = name.strip()
    if s == NATION:
        return "TH"
    if s in REGIONAL:
        return None
    return U.province_code(s)


class ThDltVehicles(Source):
    info = SourceInfo(
        id="th_dlt_vehicles",
        title="Registered vehicles and new registrations by province and fuel type",
        publisher="Department of Land Transport, Transport Statistics Group, Planning Division",
        homepage="https://web.dlt.go.th/statistics/",
        license="Published openly for download without registration. The statistics site (web.dlt.go.th/statistics), "
        "where these monthly workbooks come from, carries no licence and states \"Copyright (c) 2018 Transport "
        "Statistics Group, Planning Division, Department of Land Transport. All rights reserved.\" The DLT "
        "government data catalogue (gdcatalog.dlt.go.th) lists the vehicle registration series (the tabien group) "
        "under the Open Data Common licence. "
        "Credit: Department of Land Transport.",
        description="Vehicles on the register at the newest month end and new registrations month by month, per "
        "province, by vehicle type and fuel. A battery electric vehicle is one whose fuel is electricity; hybrids "
        "and plug-in hybrids are counted apart.",
        used_for=["Vehicle and electric vehicle lenses", "Electric vehicle registrations month by month (moving layer)"],
    )

    def _pages(self, force=False):
        return (self.download(BASE + STOCK_PAGE, f"pages/{STOCK_PAGE}.html", force=force),
                self.download(BASE + NEW_PAGE, f"pages/{NEW_PAGE}.html", force=force))

    def _plan(self, force=False):
        sp, np_ = self._pages(force=force)
        stock_opts = select_after(sp.read_text(encoding="utf-8", errors="replace"), STOCK_TITLE)
        new_opts = select_after(np_.read_text(encoding="utf-8", errors="replace"), NEW_TITLE, MONTHLY)
        if not stock_opts or not new_opts:
            raise ValueError("DLT: a selector was not found on the statistics pages")
        stock = stock_opts[0]
        months = []
        for fid, lab in new_opts:
            ym = be_month(lab)
            if ym:
                months.append((ym, fid))
        newest_year = max(int(ym[:4]) for ym, _ in months)
        months = sorted((ym, fid) for ym, fid in months if int(ym[:4]) >= newest_year - 1)
        return stock, months

    def fetch(self, force=False):
        (sid, _), months = self._plan(force=force)
        self.download(file_url(3, sid), f"stock/{sid}.xlsx", force=force, expect_binary=True)
        for ym, fid in months:
            self.download(file_url(1, fid), new_rel(ym, fid), force=force, expect_binary=True)

    def _read(self, rel):
        path = self.raw_dir / rel
        xl = _xls if path.read_bytes()[:4] == b"\xd0\xcf\x11\xe0" else _xlsx
        out = {}
        for name in xl.sheet_names(path):
            code = sheet_code(name)
            if code is None:
                continue
            rows = xl.read_xls(path, name) if xl is _xls else xl.read_xlsx(path, name)
            out[code] = measures(rows)
        missing = sorted(set(U.PROVINCE_NAME) - set(out))
        if missing:
            raise ValueError(f"DLT {rel}: no sheet for {missing}")
        return out

    def process(self):
        (sid, slabel), months = self._plan()
        files = [f"stock/{sid}.xlsx"]
        stock = self._read(files[0])
        monthly = {}
        for ym, fid in months:
            rel = new_rel(ym, fid)
            files.append(rel)
            monthly[ym] = self._read(rel)
        nat = stock["TH"]["all"]
        print(f"    stock {slabel}: {nat['total']:,} vehicles, {nat['bev']:,} BEV; new registrations "
              f"{months[0][0]} to {months[-1][0]}")
        stock_date = re.search(r"(\d{1,2})\s+(\S+)\s+(25\d\d)", slabel)
        as_of = None
        if stock_date:
            ym = be_month(f"{stock_date.group(2)} {stock_date.group(3)}")
            as_of = f"{ym}-{int(stock_date.group(1)):02d}" if ym else None
        return {
            "vintage": f"DLT register {as_of or slabel}; new registrations {months[0][0]} to {months[-1][0]}",
            "_files": files,
            "stock_as_of": as_of,
            "stock": stock,
            "months": [ym for ym, _ in months],
            "new": monthly,
        }
