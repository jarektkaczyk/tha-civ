"""Registered population of Thailand, Department of Provincial Administration (DOPA), at the end of the newest year.

* Tambon file (stat_t<yy>.txt): residents (male, female, total) and houses for every tambon and khwaeng. A district
  (amphoe or khet) is the sum of its tambon rows, keyed by the first four digits of the tambon code. The office file
  (stat_a) is by registration office, which splits a district between its municipalities, so it is not used.
* Office file (stat_a<yy>.txt): one row per registration office; the offices of the city and town municipalities
  (thesaban nakhon, thesaban mueang) give the registered population of each municipality.
* Age files (<yymm>cc<code>.txt, one per province): residents by single year of age and sex; the first row is the
  province.

Files are UTF-8 text, "|"-separated, numbers with thousands commas. Years are Buddhist Era (minus 543 for CE).
"""

from __future__ import annotations

from ..core.source import Source, SourceInfo
from . import th_admin_units as U

BASE = "https://stat.bora.dopa.go.th/new_stat/file/"
# Registration offices of the city and town municipalities: "local office, city municipality <name>".
CITY = "\u0e17\u0e49\u0e2d\u0e07\u0e16\u0e34\u0e48\u0e19\u0e40\u0e17\u0e28\u0e1a\u0e32\u0e25\u0e19\u0e04\u0e23"
TOWN = "\u0e17\u0e49\u0e2d\u0e07\u0e16\u0e34\u0e48\u0e19\u0e40\u0e17\u0e28\u0e1a\u0e32\u0e25\u0e40\u0e21\u0e37\u0e2d\u0e07"
PAST_BE_YEAR = 58  # 2015: the base of the ten-year growth
PREV_BE_YEAR = 67  # 2024: the population for rates of that year (births, hospital beds)
BE_YEAR = 68  # 2568 = 2025, the newest full year (the 2569 files are not out until the year ends)


def _int(s: str):
    s = (s or "").replace(",", "").strip()
    return int(s) if s.lstrip("-").isdigit() else None


class ThDopaPopulation(Source):
    info = SourceInfo(
        id="th_dopa_population",
        title="Registered population by province and district, and by age",
        publisher="Department of Provincial Administration (DOPA), Ministry of Interior, Bureau of Registration "
        "Administration",
        homepage="https://stat.bora.dopa.go.th/new_stat/webPage/statByYear.php",
        license="Published openly for download without registration; the statistics site carries no licence text. "
        "Credit: Department of Provincial Administration.",
        description="People on the house registers (Thai nationals and registered non-Thai residents) and houses at "
        "the end of the year, for every province and district, and the people of each province by single year of "
        "age. People living away from their registered home are counted where they are registered.",
        used_for=["Population, density and houses (provinces and districts)", "Age lenses", "Top bar population"],
    )

    def _files(self):
        yy = BE_YEAR
        return ([f"{yy}/stat_t{yy}.txt", f"{yy}/stat_a{yy}.txt"] + [f"{yy}12/{yy}12cc{c}.txt" for c in U.PROVINCE_NAME]
                + [f"{PAST_BE_YEAR}/stat_c{PAST_BE_YEAR}.txt", f"{PREV_BE_YEAR}/stat_c{PREV_BE_YEAR}.txt"])

    def fetch(self, force=False):
        for rel in self._files():
            self.download(BASE + rel, rel, force=force)

    def _rows(self, rel):
        text = (self.raw_dir / rel).read_text(encoding="utf-8-sig", errors="replace")
        return [line.split("|") for line in text.splitlines() if line.strip()]

    def process(self):
        files = self._files()
        nation = None
        prov: dict[str, dict] = {}
        dist: dict[str, dict] = {}
        for r in self._rows(files[0]):
            if len(r) < 13:
                continue
            pc, tambon = r[1].strip(), r[5].strip()
            vals = [_int(x) for x in r[9:13]]
            rec = dict(zip(("male", "female", "total", "houses"), vals))
            if pc == "0":
                nation = rec
            elif r[3].strip() == "0" and tambon == "0":
                prov[pc.zfill(2)] = rec
            elif tambon not in ("", "0"):
                d = dist.setdefault(tambon[:4], {"male": 0, "female": 0, "total": 0, "houses": 0})
                for k, v in rec.items():
                    d[k] += v or 0
        missing = sorted(set(U.PROVINCE_NAME) - set(prov))
        if missing:
            raise ValueError(f"DOPA: no province row for {missing}")
        for c in U.PROVINCE_NAME:
            s = sum(d["total"] for k, d in dist.items() if k[:2] == c)
            if s != prov[c]["total"]:
                raise ValueError(f"DOPA: districts of {c} sum to {s}, province row says {prov[c]['total']}")
        ages, age_unknown, age_total = {}, {}, {}
        towns = []
        for r in self._rows(files[1]):
            if len(r) < 13:
                continue
            office = r[4].strip()
            for kind, prefix in (("nakhon", CITY), ("mueang", TOWN)):
                if office.startswith(prefix):
                    towns.append({"province": r[1].strip().zfill(2), "office": r[3].strip(), "kind": kind,
                                  "name_th": office[len(prefix):].strip(), "population": _int(r[11]),
                                  "houses": _int(r[12])})
        def province_totals(rel):
            out = {}
            for r in self._rows(rel):
                if len(r) >= 13 and r[3].strip() == "0" and r[1].strip() != "0":
                    out[r[1].strip().zfill(2)] = _int(r[11])
                elif len(r) >= 13 and r[1].strip() == "0":
                    out["TH"] = _int(r[11])
            return out

        past, prev = province_totals(files[-2]), province_totals(files[-1])
        for c, rel in zip(U.PROVINCE_NAME, files[2:-2]):
            row = self._rows(rel)[0]
            nums = [_int(x) for x in row[1:]]
            pairs = [(nums[2 * k] or 0) + (nums[2 * k + 1] or 0) for k in range(102)]  # ages 0..100, then over 100
            ages[c] = pairs
            # After the ages: four groups of people without a usable age (male, female, total each), then the total.
            # Age shares divide by all registered residents (age_total), so the unknown-age groups count too.
            extra = nums[204:219]
            unknown = sum(extra[k] or 0 for k in (2, 5, 8, 11)) if len(extra) == 15 else 0
            if len(extra) == 15 and extra[14] and sum(pairs) + unknown != extra[14]:
                raise ValueError(f"DOPA ages of {c}: the parts do not add up to the total {extra[14]}")
            age_unknown[c] = unknown
            age_total[c] = sum(pairs) + unknown
        print(f"    {len(prov)} provinces, {len(dist)} districts, {len(towns)} municipalities, {nation['total']:,} people, {nation['houses']:,} houses")
        return {
            "vintage": f"DOPA register, 31 December {2500 + BE_YEAR - 543}",
            "as_of": f"{2500 + BE_YEAR - 543}-12-31",
            "_files": files,
            "nation": nation,
            "provinces": prov,
            "districts": dist,
            "ages": ages,
            "age_unknown": age_unknown,
            "age_total": age_total,
            "municipalities": towns,
            "past_year": 2500 + PAST_BE_YEAR - 543,
            "past_total": past,
            "prev_year": 2500 + PREV_BE_YEAR - 543,
            "prev_total": prev,
        }
