"""Towns (cities.json) in English (RTGS) and Thai.

* The urban centres of the GHSL Urban Centre Database R2024A in Thailand (dense clusters of 50,000 people or more),
  with their urban-area population of 2025.
* The city municipalities (thesaban nakhon) and the town municipality of each provincial centre (thesaban mueang),
  with their registered population (DOPA, end of 2025), placed at the OpenStreetMap city or town of the same Thai
  name in their province. A municipality within MERGE_KM of an urban centre is that centre: the town keeps the
  urban-area population and takes the municipality's names.
* Bangkok is the centre of the urban centre that covers it.

Names: a GHSL centre takes the English and Thai names of the nearest OpenStreetMap place of the same English name,
else of the municipality merged into it, else of its district ("Mueang X" gives "X"). Each town takes the hex under
it; when two towns share a hex the smaller moves to the nearest free land hex of the same province.
"""

from __future__ import annotations

import math
import re

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web
from ..sources import th_admin_units as U

REQUIRES = ["_world", "th_geo_admin", "th_ghsl_ucdb", "th_osm_places", "th_dopa_population"]
PRODUCES = ["cities.json"]
RULE = ("Every urban centre of the GHSL Urban Centre Database R2024A in Thailand (a dense cluster of 50,000 people or "
        "more; population estimate for 2025), every city municipality, and the town municipality of every provincial "
        "centre (registered population, DOPA).")
MERGE_KM = 8.0
NAME_KM = 20.0
MUEANG_EN = re.compile(r"^Mueang\s+", re.I)
MUEANG_TH = "\u0e40\u0e21\u0e37\u0e2d\u0e07"


def projection(world: dict) -> MapProjection:
    """lon/lat -> map km of the world grid (the Albers parameters are core.geo's defaults)."""
    p = world["projection"]
    return MapProjection(p["min_x"], p["max_y"], p.get("margin", 0))


def km(a_lon, a_lat, b_lon, b_lat) -> float:
    return math.hypot((a_lon - b_lon) * 111.0 * math.cos(math.radians(a_lat)), (a_lat - b_lat) * 111.0)


def build() -> None:
    world = load_interim("_world")
    admin = load_interim("th_geo_admin")
    ucdb = load_interim("th_ghsl_ucdb")["centres"]
    places = [p for p in load_interim("th_osm_places")["places"] if p.get("name_th")]
    dopa = load_interim("th_dopa_population")
    grid = HexGrid(**world["grid"])
    proj = projection(world)
    owner = world["owner"]
    county = world["county"]
    codes = world["states"]
    dcodes = world["counties"]
    district = {d["code"]: d for d in admin["former"]}
    prov_name = {p["code"]: p["name"] for p in admin["provinces"]}

    shapes = [Shape([[proj(x, y) for x, y in r] for r in d["rings"]]) for d in admin["former"]]
    outline_idx = ShapeIndex(shapes, cell_km=12)

    def district_at(lon, lat):
        """The district whose outline holds a point; a town on the shore or a river bank outside every outline takes
        the district of the nearest land hex around it (two rings)."""
        k = outline_idx.locate(*proj(lon, lat))
        if k >= 0:
            return admin["former"][k]
        cell = grid.cell_at(*proj(lon, lat))
        if cell < 0:
            return None
        ring = [cell]
        for _ in range(2):
            if any(county[c] >= 0 for c in ring):
                break
            ring = sorted({n for c in ring for n in grid.neighbours(c)} | set(ring))
        x, y = proj(lon, lat)
        land = [c for c in ring if county[c] >= 0]
        if not land:
            return None
        best = min(land, key=lambda c: math.dist(grid.center(*grid.col_row(c)), (x, y)))
        return district.get(dcodes[county[best]])

    def place_th(name_th, prov):
        """The OSM city or town of this Thai name in this province (a city before a town)."""
        best = None
        for p in places:
            if p["name_th"] != name_th:
                continue
            d = district_at(p["lon"], p["lat"])
            if d is None or d["province"] != prov:
                continue
            if best is None or (p["place"] == "city" and best["place"] != "city"):
                best = p
        return best

    # Municipalities: every city municipality, and the town municipality named after its province.
    munis = []
    for m in dopa["municipalities"]:
        prov = m["province"]
        is_centre = m["name_th"] == U.PROVINCE_NAME_TH[prov] or (prov == "14" and m["kind"] == "nakhon")
        if m["kind"] != "nakhon" and not is_centre:
            continue
        p = place_th(m["name_th"], prov)
        if p is None:
            print(f"    ! municipality {m['name_th'].encode('unicode_escape').decode()} ({prov}): no OSM place; left out")
            continue
        en = p.get("name") or (prov_name[prov] if is_centre else None)
        if not en:
            print(f"    ! municipality {m['name_th'].encode('unicode_escape').decode()} ({prov}): no English name; left out")
            continue
        munis.append({"name": en, "name_th": m["name_th"], "province": prov, "centre": is_centre,
                      "lon": p["lon"], "lat": p["lat"], "population": m["population"], "used": False})

    # A province whose centre has no town yet (the OSM town is spelt otherwise, or the municipality has another name,
    # like Sukhothai Thani): the OSM city or town in its Mueang district (code xx01) that names one of the province's
    # municipalities, else the first city or town there, with that municipality's population if it has one.
    have = {m["province"] for m in munis if m["centre"]}
    for prov in U.PROVINCE_NAME:
        if prov in have or prov == U.BANGKOK:
            continue
        pop_of = {m["name_th"]: m["population"] for m in dopa["municipalities"] if m["province"] == prov}
        inside = [p for p in places if (d := district_at(p["lon"], p["lat"])) and d["code"] == prov + "01"]
        inside.sort(key=lambda p: (p["name_th"] != U.PROVINCE_NAME_TH[prov], p["name_th"] not in pop_of,
                                   p["place"] != "city"))
        if not inside:
            print(f"    ! no OSM town in Mueang district {prov}01")
            continue
        p = inside[0]
        name_th = p["name_th"]
        munis.append({"name": p.get("name") or prov_name[prov], "name_th": name_th, "province": prov, "centre": True,
                      "lon": p["lon"], "lat": p["lat"], "used": False,
                      # Sukhothai's town municipality is "Sukhothai Thani" (thani: town)
                      "population": pop_of.get(name_th) or pop_of.get(name_th + "\u0e18\u0e32\u0e19\u0e35")})

    towns = []
    for c in ucdb:
        t = {"id": c["id"], "name": c["name"], "name_th": None, "lon": c["lon"], "lat": c["lat"],
             "population": c["population"], "basis": "urban", "centre": None}
        near = sorted((km(c["lon"], c["lat"], m["lon"], m["lat"]), k) for k, m in enumerate(munis) if not m["used"])
        if c["name"] == "Bangkok":
            t["name"], t["name_th"], t["centre"] = U.PROVINCE_NAME["10"], U.PROVINCE_NAME_TH["10"], "10"
        elif near and near[0][0] <= MERGE_KM:
            m = munis[near[0][1]]
            m["used"] = True
            t.update(name=m["name"], name_th=m["name_th"], lon=m["lon"], lat=m["lat"],
                     centre=m["province"] if m["centre"] else None)
        else:
            key = U.fold(c["name"])
            same = [p for p in places if p.get("name") and U.fold(p["name"]) == key
                    and km(c["lon"], c["lat"], p["lon"], p["lat"]) <= NAME_KM]
            if same:
                t["name"], t["name_th"] = same[0]["name"], same[0]["name_th"]
            else:
                d = district_at(c["lon"], c["lat"])
                if d and U.fold(MUEANG_EN.sub("", d["name"])) == key:
                    t["name_th"] = d["name_th"].removeprefix(MUEANG_TH)
        towns.append(t)
    for k, m in enumerate(munis):
        if not m["used"]:
            towns.append({"id": f"muni{m['province']}{k}", "name": m["name"], "name_th": m["name_th"], "lon": m["lon"],
                          "lat": m["lat"], "population": m["population"], "basis": "municipality" if m["population"] else None,
                          "centre": m["province"] if m["centre"] else None})
    for c in admin["provinces"]:
        if not any(t["centre"] == c["code"] for t in towns):
            print(f"    ! no town for the centre of {c['name']}")

    # Banner cells: the hex under the town (land of Thailand), unique where possible.
    taken = set()
    towns.sort(key=lambda t: (t["population"] is None, -(t["population"] or 0)))
    out = []
    state_idx = {c: k for k, c in enumerate(codes)}
    for t in towns:
        x, y = proj(t["lon"], t["lat"])
        cell = grid.cell_at(x, y)
        d = district_at(t["lon"], t["lat"])
        want = state_idx[d["province"]] if d else None  # the town's own province, by its district outline
        if cell < 0 or owner[cell] < 0 or cell in taken or (want is not None and owner[cell] != want):
            ring = sorted((i for i in range(max(0, cell - 3 * grid.cols - 3), min(grid.size, cell + 3 * grid.cols + 4))
                           if owner[i] >= 0 and i not in taken and (want is None or owner[i] == want)),
                          key=lambda i: math.dist(grid.center(*grid.col_row(i)), (x, y)))
            if not ring:
                print(f"    ! {t['name']}: no land hex near it; left out")
                continue
            cell = ring[0]
        taken.add(cell)
        st = codes[owner[cell]]
        out.append({
            "id": t["id"], "name": t["name"], "name_th": t["name_th"],
            "full": f"{t['name']}, {prov_name[st]}",
            "full_th": f"{t['name_th'] or t['name']}, {U.PROVINCE_NAME_TH[st]}",
            "states": [st], "province": st, "kind": "town",
            "centre": t["centre"] is not None, "capital": t["centre"] == "10",
            "city_view": False, "metro": False,
            "x": round(x, 1), "y": round(y, 1), "cell": cell,
            "population": t["population"], "population_basis": t["basis"], "yields": {}, "jobs": {},
        })
    no_th = [c["name"] for c in out if not c["name_th"]]
    write_web("cities.json", out)
    print(f"    {len(out)} towns ({sum(1 for c in out if c['centre'])} provincial centres, "
          f"{sum(1 for c in out if c['population_basis'] == 'municipality')} municipalities); no Thai name: {no_th}")
