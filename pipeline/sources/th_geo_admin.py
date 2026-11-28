"""Administrative boundaries of Thailand: the 928 districts (amphoe, and khet in Bangkok) of the 77 provinces.

HDX COD-AB Thailand (OCHA ROAP, from the Royal Thai Survey Department; CC BY-IGO), shapefile edition. Each district
carries its P-code (TH + the two-digit province code + the two-digit district number, the same codes the Department
of Provincial Administration uses), its English (RTGS) name and its Thai name. A province is the union of its
districts, so the world builder needs only the district outlines.
"""

from __future__ import annotations

import math
import zipfile

from ..core.geo import read_dbf, read_shp
from ..core.source import Source, SourceInfo
from . import th_admin_units as U

URL = ("https://data.humdata.org/dataset/d24bdc45-eb4c-4e3d-8b16-44db02667c27/resource/"
       "10dde461-b781-4904-9559-7deb3e960913/download/tha_admin_boundaries.shp.zip")
FILE = "hdx/tha_admin_boundaries.shp.zip"
STEP_DEG = 0.004  # keep a vertex every ~400 m (the hexes are 5 km)
# HDX notes one wrong Thai name: TH1008 Pom Prap Sattru Phai.
THAI_FIX = {"1008": "\u0e1b\u0e49\u0e2d\u0e21\u0e1b\u0e23\u0e32\u0e1a\u0e28\u0e31\u0e15\u0e23\u0e39\u0e1e\u0e48\u0e32\u0e22"}


def _thin(ring, step):
    out = [ring[0]]
    for p in ring[1:]:
        if abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= step:
            out.append(p)
    if out[-1] != ring[-1]:
        out.append(ring[-1])
    return [(round(x, 5), round(y, 5)) for x, y in out] if len(out) >= 4 else []


def ring_area_km2(ring) -> float:
    """Planar area of a lon/lat ring in km2 (equirectangular at the ring's mean latitude)."""
    lat0 = math.radians(sum(y for _, y in ring) / len(ring))
    kx, ky = 111.32 * math.cos(lat0), 110.57
    a = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        a += (x0 * kx) * (y1 * ky) - (x1 * kx) * (y0 * ky)
    return a / 2


class ThGeoAdmin(Source):
    info = SourceInfo(
        id="th_geo_admin",
        title="Administrative boundaries of Thailand: provinces and districts (HDX COD-AB)",
        publisher="Royal Thai Survey Department; OCHA Regional Office for Asia and the Pacific (Humanitarian Data "
        "Exchange)",
        homepage="https://data.humdata.org/dataset/cod-ab-tha",
        license="CC BY-IGO (Creative Commons Attribution for Intergovernmental Organisations)",
        description="Outlines of the 928 districts (amphoe, and khet in Bangkok) of the 77 provinces, with their "
        "codes and their names in English and in Thai. A province is drawn as the union of its districts; the "
        "land itself is today's OpenStreetMap coastline.",
        used_for=["The 77 provinces and 928 districts on the map", "Province and district names"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        with zipfile.ZipFile(self.raw_dir / FILE) as z:
            names = z.namelist()
            shp_name = next(n for n in names if n.lower().endswith("admin2.shp"))
            dbf_name = shp_name[:-4] + ".dbf"
            recs = read_dbf(z.read(dbf_name))
            shapes = read_shp(z.read(shp_name))
            districts = []
            for rec, (_, parts) in zip(recs, shapes):
                pcode = str(rec.get("adm2_pcode") or rec.get("ADM2_PCODE") or "")
                code = pcode[2:]
                prov = code[:2]
                if prov not in U.PROVINCE_NAME:
                    raise ValueError(f"COD-AB district {pcode} is in no known province")
                rings = [t for t in (_thin(r, STEP_DEG) for r in parts) if t]
                area = sum(ring_area_km2(r) for r in parts)
                name_th = THAI_FIX.get(code) or (rec.get("adm2_name1") or rec.get("ADM2_TH") or "").strip()
                districts.append({"code": code, "name": (rec.get("adm2_name") or rec.get("ADM2_EN") or "").strip(),
                                  "name_th": name_th, "province": prov, "rings": rings,
                                  "area_km2": round(abs(area), 1) if area else rec.get("area_sqkm")})
        districts.sort(key=lambda d: d["code"])
        by_prov = {}
        for d in districts:
            by_prov.setdefault(d["province"], []).append(d["code"])
        missing = sorted(set(U.PROVINCE_NAME) - set(by_prov))
        if missing:
            raise ValueError(f"COD-AB: no districts for provinces {missing}")
        provinces = [{"code": c, "name": en, "name_th": th, "type": "capital" if c == U.BANGKOK else "province",
                      "abbr": c, "region": reg, "former": by_prov[c]} for c, en, th, reg in U.PROVINCES]
        print(f"    {len(districts)} districts in {len(provinces)} provinces")
        return {
            "vintage": "HDX COD-AB Thailand v01 (valid on 2022-01-22)",
            "_files": [FILE],
            "provinces": provinces,
            "former": districts,
            "notes": [],
        }
