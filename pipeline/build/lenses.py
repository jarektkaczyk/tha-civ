"""Lenses for Thailand: one value per hex for each measure, grouped for the lens dock, and counties.json (the 928
districts with the measures that exist for them).

A province measure paints every hex of the province (world `owner`); a district measure (DOPA registered population)
every hex of the district (world `county`); a gridded measure is computed per hex by its own builder and read from
its interim (`_grid_lenses`). Land lenses read the hex's own WorldCover shares. Domains are the 2nd to 98th
percentile of hexes.
"""

from __future__ import annotations

from collections import Counter

from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web
from .thunits import optional

REQUIRES = ["_world", "th_geo_admin", "th_dopa_population", "th_nso", "th_dlt_vehicles", "th_mots_tourism", "th_gfw",
            "_grid_lenses"]
PRODUCES = ["lenses.json", "counties.json"]

GROUPS = [
    {"id": "people", "name": "People"},
    {"id": "prosperity", "name": "Income and work"},
    {"id": "vehicles", "name": "Vehicles", "icon": "l-commute"},
    {"id": "tourism", "name": "Tourism"},
    {"id": "enterprise", "name": "Economy", "icon": "i-manufacturing"},
    {"id": "life", "name": "Daily life"},
    {"id": "climate", "name": "Climate and hazards", "icon": "g-hazards"},
    {"id": "land", "name": "Land"},
]

R = {  # ramps, dark to light
    "plum": ["#1b1035", "#4b2377", "#9a3b8a", "#e0645e", "#f9b24a", "#fff3a8"],
    "gold": ["#3a1c0b", "#7a4413", "#b8781f", "#e3b23c", "#f6e27f", "#fffbe0"],
    "teal": ["#0b2a2e", "#165a5c", "#2f8f83", "#7cc29a", "#d4ecb0", "#ffffe0"],
    "fire": ["#03051a", "#4c1d4b", "#a11a5b", "#e83f3f", "#f69c73", "#faebdd"],
    "cividis": ["#00224e", "#35456c", "#666970", "#948e77", "#c8b866", "#fee838"],
    "mako": ["#0b0405", "#382a54", "#395d9c", "#3497a9", "#60ceac", "#def5e5"],
    "blue": ["#08203e", "#0f4c81", "#2a7fc1", "#5fa8e0", "#a6d1f2", "#eaf5ff"],
    "violet": ["#1a0a2e", "#3f1d6b", "#6a3fa0", "#9a72c9", "#c9a9e6", "#f3e8ff"],
    "rose": ["#2b0b1e", "#5e1742", "#93275f", "#c84f7c", "#ea8fa8", "#fbd9e1"],
    "olive": ["#1c1a05", "#45410f", "#76701d", "#a8a033", "#d4ce62", "#f8f6c4"],
    "rust": ["#1a0505", "#4a0f0f", "#80201a", "#b8452b", "#e07b54", "#f9c9a8"],
    "dusk": ["#1a1033", "#3d2466", "#6b3d8f", "#a5649c", "#d99a8f", "#f7dca0"],
    "forest": ["#0b1f0f", "#14401c", "#1f6b2b", "#3a9443", "#7fc07a", "#d5efcd"],
    "farm": ["#141d05", "#2f4510", "#557019", "#84a02a", "#b8cf55", "#eef7b8"],
    "built": ["#121218", "#2c2c3c", "#4b4b66", "#727294", "#a3a3c2", "#e2e2f0"],
    "sea": ["#061a2b", "#0b3552", "#13607e", "#2a91a3", "#74c3bf", "#d8f1e6"],
    "rain": ["#1d1405", "#4a3a12", "#4f6b2a", "#2f8f6b", "#3aa6c4", "#cfeefa"],
    "heat": ["#0d1b3a", "#24508a", "#6d9ec0", "#efe0b0", "#e08a4a", "#a3261f"],
    # Diverging around zero: teal below, parchment at zero, amber above.
    "div": ["#0f5257", "#3c8c8a", "#9cc9bf", "#efe4c6", "#e8b86a", "#c9822a", "#8a4f12"],
}
# Icons (web/js/icons.js) of lenses that name none.
ICONS = {"growth": "l-people", "elderly": "l-age", "children": "l-age", "median_age": "l-age", "births": "l-age",
         "unemployment": "l-poverty", "poverty": "l-poverty", "income": "l-income", "debt": "l-income",
         "beds": "l-uninsured", "internet": "l-broadband", "nightlights": "l-developed",
         "nightlights_growth": "l-developed", "rain": "l-disasters", "typhoons": "l-disasters",
         "forest_loss": "l-forest"}
GROUP_ICON = {"people": "l-people", "prosperity": "l-income", "vehicles": "l-commute", "tourism": "l-amenities",
              "enterprise": "i-manufacturing", "life": "l-amenities", "climate": "l-disasters", "land": "l-forest"}
DOMAIN_NOTE = "Colours span the 2nd to 98th percentile of hexes; values beyond are drawn at the end colours."


def nice(v: float, up: bool) -> float:
    import math

    if v == 0:
        return 0
    mag = 10 ** (math.floor(math.log10(abs(v))) - 1)
    return round((math.ceil if up else math.floor)(v / mag) * mag, 10)


def percentile_domain(values: list, log: bool) -> list[float] | None:
    vals = sorted(v for v in values if v is not None and (v > 0 or not log))
    if not vals:
        return None
    lo, hi = vals[int(0.02 * (len(vals) - 1))], vals[int(0.98 * (len(vals) - 1))]
    lo, hi = nice(lo, False), nice(hi, True)
    return [lo, hi] if hi > lo else [lo, nice(vals[-1], True)]


def ratio(a, b, scale=1.0):
    return None if a is None or not b else a * scale / b


def province_lenses(P: dict) -> list[tuple]:
    """(spec, {province code: value}, digits) for every province measure. P holds the source payloads."""
    pop = {c: v["total"] for c, v in P["dopa"]["provinces"].items()}
    ages = P["dopa"]["ages"]
    age_total = P["dopa"]["age_total"]  # all registered residents, with the people of unknown age
    past = P["dopa"]["past_total"]

    def pop_of(year):
        """Registered population at the end of `year` (a rate divides by the population of its own year)."""
        if str(year) == str(P["dopa"].get("prev_year")):
            return P["dopa"]["prev_total"]
        if str(year) == "2025":
            return pop
        raise ValueError(f"lenses: no DOPA population for {year}")
    nso = P["nso"].get("tables", {})
    stock = P["dlt"].get("stock", {})
    new = P["dlt"].get("new", {})
    months = P["dlt"].get("months", [])[-12:]  # the shares of new registrations cover the newest twelve months
    tour = P["mots"].get("rows", {})
    L = []

    def add(lid, group, name, unit, fmt, ramp, higher, fn, src, desc, scale="linear", short=None, icon=None,
            emoji=None, digits=2, note=None):
        per = {}
        for c in pop:
            try:
                v = fn(c)
            except (TypeError, ZeroDivisionError, KeyError):
                v = None
            per[c] = None if v is None else round(v, digits)
        L.append(({"id": lid, "group": group, "name": name, "short_name": short, "unit": unit, "format": fmt,
                   "scale": scale, "ramp": R[ramp], "higher_is": higher, "source": src, "description": desc,
                   "icon": icon, "emoji": emoji, "note": note}, per))

    def age_share(c, lo, hi):
        return sum(ages[c][lo:hi + 1]) / age_total[c]

    def median_age(c):
        a = ages[c]
        half, run = sum(a) / 2, 0
        for k, n in enumerate(a):
            if run + n >= half:
                return k + (half - run) / n
            run += n
        return None

    y0 = P["dopa"]["past_year"]
    add("growth", "people", f"Population change {y0}-2025", "", "pct", "div", "neutral",
        lambda c: ratio(pop[c], past.get(c)) - 1, "th_dopa_population",
        f"Change in the registered population from the end of {y0} to the end of 2025.", short="Population change",
        emoji="\U0001f4c8", digits=4)
    add("elderly", "people", "Aged 65 and over", "share of residents", "pct", "plum", "neutral",
        lambda c: age_share(c, 65, 101), "th_dopa_population",
        "Share of registered residents aged 65 and over, end of 2025.", emoji="\U0001f9d3", digits=4)
    add("children", "people", "Children under 15", "share of residents", "pct", "teal", "neutral",
        lambda c: age_share(c, 0, 14), "th_dopa_population",
        "Share of registered residents under 15, end of 2025.", emoji="\U0001f9d2", digits=4)
    add("median_age", "people", "Median age", "years", "years", "dusk", "neutral", median_age, "th_dopa_population",
        "Half of the registered residents with a recorded age are younger than this, end of 2025.",
        short="Median age", emoji="\U0001f382", digits=1)
    births = nso.get("births", {})
    add("births", "people", f"Birth rate {births.get('year', '')}".strip(), "per 1,000 residents", "float", "rose",
        "neutral", lambda c: ratio(births["rows"].get(c), pop_of(births["year"]).get(c), 1000), "th_nso",
        f"Live births of {births.get('year', '')} per 1,000 registered residents at the end of {births.get('year', '')}.", short="Birth rate",
        emoji="\U0001f476", digits=1)

    for key, name, unit, fmt, ramp, higher, desc, emoji, scale100 in [
        ("income", "Household income", "baht per month", "thb", "gold", "good",
         "Average monthly income of a household, {y}.", "\U0001f4b0", False),
        ("debt", "Household debt", "baht per household", "thb", "rust", "bad",
         "Average debt of a household, {y}.", "\U0001f4b3", False),
        ("poverty", "Poverty", "share of people", "pct", "rust", "bad",
         "Share of people who live below the poverty line (by spending), {y}.", "\U0001f4c9", True),
        ("unemployment", "Unemployment", "share of the labour force", "pct", "rust", "bad",
         "Unemployed people as a share of the labour force, yearly average of {y}.", "\U0001f610", True),
    ]:
        tab = nso.get(key, {})
        y = tab.get("year", "")
        add(key, "prosperity", f"{name} {y}", unit, fmt, ramp, higher,
            lambda c, t=tab, s100=scale100: (t["rows"].get(c) / 100 if s100 else t["rows"].get(c)), "th_nso",
            desc.format(y=y), short=name, emoji=emoji, digits=4 if scale100 else 0)

    def st(c, kind="all", field="total"):
        return ((stock.get(c) or {}).get(kind) or {}).get(field)

    def new_sum(c, kind, field):
        vals = [((new.get(m, {}).get(c) or {}).get(kind) or {}).get(field) for m in months]
        return None if any(v is None for v in vals) else sum(vals)

    span = f"{months[0]} to {months[-1]}" if months else ""
    as_of = P["dlt"].get("stock_as_of") or ""
    add("vehicles", "vehicles", "Vehicles per 1,000 people", "per 1,000 residents", "int", "cividis", "neutral",
        lambda c: ratio(st(c), pop[c], 1000), "th_dlt_vehicles",
        f"Vehicles of all kinds on the register on {as_of} per 1,000 registered residents.", short="Vehicles",
        emoji="\U0001f697", digits=0)
    add("cars", "vehicles", "Cars per 1,000 people", "per 1,000 residents", "int", "blue", "neutral",
        lambda c: ratio(st(c, "car"), pop[c], 1000), "th_dlt_vehicles",
        f"Private cars of up to 7 seats on the register on {as_of} per 1,000 registered residents.", short="Cars",
        emoji="\U0001f699", digits=0)
    add("motorcycles", "vehicles", "Motorcycles per 1,000 people", "per 1,000 residents", "int", "olive", "neutral",
        lambda c: ratio(st(c, "moto"), pop[c], 1000), "th_dlt_vehicles",
        f"Private motorcycles on the register on {as_of} per 1,000 registered residents.", short="Motorcycles",
        emoji="\U0001f6f5", digits=0)
    add("ev", "vehicles", "Electric vehicles per 1,000 people", "per 1,000 residents", "float", "mako", "neutral",
        lambda c: ratio(st(c, "all", "bev"), pop[c], 1000), "th_dlt_vehicles",
        f"Battery electric vehicles of all kinds on the register on {as_of} per 1,000 registered residents.",
        short="Electric vehicles", scale="log", emoji="\u26a1", digits=2)
    add("ev_share_new", "vehicles", "Electric share of new vehicles", "share of new registrations", "pct", "mako",
        "neutral", lambda c: ratio(new_sum(c, "all", "bev"), new_sum(c, "all", "total")), "th_dlt_vehicles",
        f"Battery electric vehicles as a share of all new registrations, {span}.", short="Electric share",
        emoji="\U0001f50c", digits=4)
    add("ev_share_cars", "vehicles", "Electric share of new cars", "share of new cars", "pct", "mako", "neutral",
        lambda c: ratio(new_sum(c, "car", "bev"), new_sum(c, "car", "total")), "th_dlt_vehicles",
        f"Battery electric cars as a share of new private cars of up to 7 seats, {span}.", short="Electric cars",
        emoji="\U0001f50b", digits=4)
    add("ev_share_moto", "vehicles", "Electric share of new motorcycles", "share of new motorcycles", "pct", "mako",
        "neutral", lambda c: ratio(new_sum(c, "moto", "bev"), new_sum(c, "moto", "total")), "th_dlt_vehicles",
        f"Electric motorcycles as a share of new private motorcycles, {span}.", short="Electric motorcycles",
        emoji="\U0001f6f5", digits=4)
    add("hybrid_share_cars", "vehicles", "Hybrid share of new cars", "share of new cars", "pct", "teal", "neutral",
        lambda c: ratio(new_sum(c, "car", "hybrid"), new_sum(c, "car", "total")), "th_dlt_vehicles",
        f"Hybrid and plug-in hybrid cars as a share of new private cars of up to 7 seats, {span}.",
        short="Hybrid cars", emoji="\U0001f697", digits=4)

    ty = P["mots"].get("year", "")
    add("visits", "tourism", "Visits per resident", "visits per resident", "float", "gold", "neutral",
        lambda c: ratio(tour[c]["visitors"], pop[c]), "th_mots_tourism",
        f"Visits by Thai and foreign visitors in {ty} per registered resident.", scale="log", emoji="\U0001f9f3",
        digits=1)
    add("foreign_visits", "tourism", "Foreign visitors", "share of visits", "pct", "violet", "neutral",
        lambda c: ratio(tour[c]["visitors_foreign"], tour[c]["visitors"]), "th_mots_tourism",
        f"Foreign visitors as a share of all visits, {ty}.", emoji="\U0001f30f", digits=4)
    add("tourism_revenue", "tourism", "Tourism revenue per resident", "baht per resident", "thb", "gold", "neutral",
        lambda c: ratio(tour[c]["revenue_mthb"], pop[c], 1e6), "th_mots_tourism",
        f"Spending of visitors in {ty} per registered resident.", scale="log", short="Tourism revenue",
        emoji="\U0001f4b5", digits=0)
    add("occupancy", "tourism", "Hotel occupancy", "share of rooms", "pct", "dusk", "neutral",
        lambda c: tour[c]["occupancy_pct"] / 100, "th_mots_tourism",
        f"Share of hotel rooms taken over the year, {ty}.", emoji="\U0001f6cf\ufe0f", digits=4)

    inet, beds = nso.get("internet", {}), nso.get("beds", {})
    add("internet", "life", f"Internet at home {inet.get('year', '')}".strip(), "share of households", "pct",
        "violet", "good", lambda c: inet["rows"].get(c) / 100, "th_nso",
        f"Share of households with an internet connection, {inet.get('year', '')}.", short="Internet at home",
        emoji="\U0001f4f6", digits=4)
    add("beds", "life", f"Hospital beds {beds.get('year', '')}".strip(), "per 10,000 residents", "float", "teal",
        "good", lambda c: ratio(beds["rows"].get(c), pop_of(beds["year"]).get(c), 1e4), "th_nso",
        f"Beds in hospitals that admit patients overnight, {beds.get('year', '')}, per 10,000 registered residents "
        f"at the end of {beds.get('year', '')}.",
        short="Hospital beds", emoji="\U0001fa7a", digits=1)

    gfw = P["gfw"]
    if gfw.get("rows"):
        y0g, y1g = gfw["years"]

        def loss(c):
            row = gfw["rows"].get(c) or {}
            ext = row.get("extent_2000_ha")
            return None if not ext else sum(v or 0 for v in row["loss_ha"].values()) / ext

        add("forest_loss", "climate", f"Tree cover loss {y0g}-{y1g}", "share of the tree cover of 2000", "pct",
            "rust", "bad", loss, "th_gfw", f"Tree cover lost from {y0g} to {y1g} as a share of the tree cover of 2000.",
            short="Tree cover loss", icon="l-forest", emoji="\U0001fa93", digits=4)
    return L


def build() -> None:
    world = load_interim("_world")
    admin = load_interim("th_geo_admin")
    grid = HexGrid(**world["grid"])
    owner, county = world["owner"], world["county"]
    states, districts = world["states"], world["counties"]
    P = {k: (optional(src) or {}).get("data") or {} for k, src in
         [("dopa", "th_dopa_population"), ("nso", "th_nso"), ("dlt", "th_dlt_vehicles"), ("mots", "th_mots_tourism"),
          ("gfw", "th_gfw")]}

    lenses = []
    for spec, per in province_lenses(P):
        if not any(v is not None for v in per.values()):
            print(f"    lens {spec['id']}: no data")
            continue
        vals = [per.get(states[o]) if o >= 0 else None for o in owner]
        lenses.append({**{k: v for k, v in spec.items() if v is not None}, "level": "province", "values": vals})

    # District lenses (DOPA registered population, end of 2025).
    dist = P["dopa"]["districts"]
    area = {d["code"]: d["area_km2"] for d in admin["former"]}
    dens = {c: (round(dist[c]["total"] / area[c], 1) if dist.get(c) and area.get(c) else None) for c in districts}
    pph = {c: (round(dist[c]["total"] / dist[c]["houses"], 2) if dist.get(c) and dist[c]["houses"] else None)
           for c in districts}
    for lid, name, unit, fmt, ramp, scale, per, desc, emoji in [
        ("district_density", "Population density by district", "people per km\u00b2", "int", "plum", "log", dens,
         "Registered residents per km\u00b2 of the district (amphoe or khet), end of 2025.", "\U0001f465"),
        ("people_per_house", "People per house", "people per house", "float", "dusk", "linear", pph,
         "Registered residents per registered house in the district (amphoe or khet), end of 2025.", "\U0001f3e0"),
    ]:
        vals = [per[districts[k]] if o >= 0 and k >= 0 else None for o, k in zip(owner, county)]
        lenses.append({"id": lid, "group": "people", "name": name, "unit": unit, "format": fmt, "scale": scale,
                       "ramp": R[ramp], "higher_is": "neutral", "source": "th_dopa_population", "description": desc,
                       "level": "former", "emoji": emoji, "values": vals})

    grid_lenses = (optional("_grid_lenses") or {}).get("data") or {}
    for lens in grid_lenses.get("lenses", []):
        lenses.append(lens)

    pct = world.get("pct")
    cover = world.get("cover")
    for lid, keys, name, icon, emoji, ramp, desc in [
        ("forest", ["forest"], "Tree cover", "l-forest", "\U0001f332", "forest",
         "Share of the land with tree cover, 2021."),
        ("farmland", ["crop"], "Farmland", "l-farmland", "\U0001f69c", "farm",
         "Share of the land in cropland and rice paddies, 2021."),
        ("developed", ["developed"], "Built-up", "l-developed", "\U0001f3d9\ufe0f", "built",
         "Share of the land that is built up, 2021."),
    ]:
        vals = [round(sum(pct[k][i] for k in keys) / 100, 2) if owner[i] >= 0 and cover[i] else None
                for i in range(grid.size)]
        lenses.append({"id": lid, "group": "land", "name": name, "icon": icon, "emoji": emoji, "unit": "share of land",
                       "format": "pct", "scale": "linear", "ramp": R[ramp], "higher_is": "neutral",
                       "source": "th_geo_worldcover", "description": desc, "level": "hex", "values": vals})

    for lens in lenses:
        lens.setdefault("icon", ICONS.get(lens["id"]) or GROUP_ICON.get(lens["group"], "l-people"))
        lens.setdefault("emoji", "")
        if lens.get("unit") is None:
            lens["unit"] = ""
        if "domain" not in lens:
            if lens["format"] == "category":
                lens["domain"] = [0, len(lens["categories"]) - 1]
            else:
                lens["domain"] = percentile_domain(lens["values"], lens["scale"] == "log")
                lens["scale_note"] = DOMAIN_NOTE
        if (lens["ramp"] == R["div"] or lens.get("diverging")) and lens["domain"]:
            m = max(abs(lens["domain"][0]), abs(lens["domain"][1]))
            lens["domain"] = [-m, m]
    groups = [g for g in GROUPS if any(l["group"] == g["id"] for l in lenses)]
    # Values are stored for the land hexes of Thailand only (`cells`, in order); the browser spreads them back over
    # the whole grid (null elsewhere). Every lens is null off Thai land.
    land = [i for i, o in enumerate(owner) if o >= 0]
    for lens in lenses:
        stray = sum(1 for i, o in enumerate(owner) if o < 0 and lens["values"][i] is not None)
        if stray:
            raise ValueError(f"lens {lens['id']}: {stray} values off Thai land")
        lens["values"] = [lens["values"][i] for i in land]
    write_web("lenses.json", {"vintage": "", "groups": groups,
                              "cells": land, "lenses": lenses})
    print(f"    {len(lenses)} lenses: " + ", ".join(l["id"] for l in lenses))

    # counties.json: the 928 districts.
    fields = [
        {"key": "population", "label": "Registered population", "format": "int", "unit": "people",
         "higher_is": "neutral", "source": "th_dopa_population",
         "description": "People on the house registers of the district, end of 2025.", "level": "former",
         "group": "people"},
        {"key": "houses", "label": "Houses", "format": "int", "unit": "houses", "higher_is": "neutral",
         "source": "th_dopa_population", "description": "Registered houses in the district, end of 2025.",
         "level": "former", "group": "people"},
        {"key": "density", "label": "Population density", "format": "int", "unit": "people per km\u00b2",
         "higher_is": "neutral", "source": "th_dopa_population",
         "description": "Registered residents per km\u00b2 of the district, end of 2025.", "level": "former",
         "group": "people"},
    ]
    cells = Counter(k for k in county if k >= 0)
    by_code = {d["code"]: d for d in admin["former"]}
    rows = []
    for k, code in enumerate(districts):
        d, p = by_code[code], dist.get(code) or {}
        rows.append([code, d["name"], d["name_th"], "khet" if d["province"] == "10" else "amphoe", d["province"],
                     d["province"], p.get("total"), p.get("houses"), d["area_km2"], dens.get(code), cells.get(k, 0)])
    write_web("counties.json", {"vintage": (optional("th_dopa_population") or {}).get("vintage") or "", "fields": fields,
                                "columns": ["geoid", "name", "name_th", "type", "province", "state", "population",
                                            "houses", "area_km2", "density", "cells"],
                                "rows": rows})
