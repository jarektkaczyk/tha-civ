"""The 77 provinces (the `states` slot of the contracts) and the national figures (nation.json).

Each province: code, names, kind, its centre, a label anchor, land-cover shares, the registered population and houses
(DOPA, end of 2025, with the change since 2015), area (sum of its district outlines), and a few headline figures:
visits (MOTS 2025), battery electric vehicles on the register (DLT), household income, poverty and unemployment
(NSO surveys, 2023). National figures are the sums of the provinces where a sum makes sense, so the parts add up to
the whole; shares and rates are the national figures the sources publish.
"""

from __future__ import annotations

from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web
from ..sources import th_admin_units as U
from .thunits import label_anchor, land_shares, optional

REQUIRES = ["_world", "th_geo_admin", "th_dopa_population", "th_mots_tourism", "th_dlt_vehicles", "th_nso"]
PRODUCES = ["states.json", "nation.json"]
YIELDS = [
    {"key": "visits", "icon": "\U0001f9f3", "emoji": "\U0001f9f3", "label": "Visits", "color": "#e8c34a", "unit": "count",
     "banner": False, "description": "Visits over the year by Thai and foreign visitors, 2025."},
    {"key": "ev", "icon": "\u26a1", "emoji": "\u26a1", "label": "Electric vehicles", "color": "#7fd0c0", "unit": "count",
     "banner": False, "description": "Battery electric vehicles on the register, all types."},
]


def build() -> None:
    world = load_interim("_world")
    admin = load_interim("th_geo_admin")
    dopa_pay = optional("th_dopa_population")
    dopa = dopa_pay["data"]
    mots_pay, dlt_pay = optional("th_mots_tourism") or {}, optional("th_dlt_vehicles") or {}
    mots, dlt = mots_pay.get("data") or {}, dlt_pay.get("data") or {}
    nso = ((optional("th_nso") or {}).get("data") or {}).get("tables", {})
    grid = HexGrid(**world["grid"])
    owner = world["owner"]
    by_code = {p["code"]: p for p in admin["provinces"]}
    area = {}
    for d in admin["former"]:
        area[d["province"]] = area.get(d["province"], 0.0) + (d["area_km2"] or 0.0)

    def nso_val(table, code):
        return ((nso.get(table) or {}).get("rows") or {}).get(code)

    def shape(code):
        pop = (dopa["provinces"].get(code) if code != "TH" else dopa["nation"]) or {}
        past = dopa["past_total"].get(code)
        ar = area.get(code) if code != "TH" else sum(area.values())
        visits = ((mots.get("rows") or {}).get(code) or {}).get("visitors") if code != "TH" else None
        ev = (((dlt.get("stock") or {}).get(code) or {}).get("all") or {}).get("bev")
        unemp, income, poverty = nso_val("unemployment", code), nso_val("income", code), nso_val("poverty", code)
        return {
            "population": pop.get("total"),
            "houses": pop.get("houses"),
            "growth": round(pop["total"] / past - 1, 4) if pop.get("total") and past else None,
            "growth_years": [dopa["past_year"], 2025],
            "area_km2": round(ar, 1) if ar else None,
            "density": round(pop["total"] / ar, 1) if pop.get("total") and ar else None,
            "yields": {"visits": visits, "ev": ev},
            "jobs": {},
            "unemployment": round(unemp / 100, 4) if unemp is not None else None,
            "income": round(income) if income is not None else None,
            "poverty": round(poverty / 100, 4) if poverty is not None else None,
        }

    states = []
    for i, code in enumerate(world["states"]):
        p = by_code[code]
        cells = sum(1 for o in owner if o == i)
        st = {"fips": code, "abbr": p["abbr"], "name": p["name"], "name_th": p["name_th"], "type": p["type"],
              "region": p["region"],
              "capitals": [{"name": p["name"], "name_th": p["name_th"], "role": "centre"}],
              "former": p["former"], "cells": cells, "land": land_shares(world, i),
              "label": label_anchor(grid, owner, i, p["name"]), "energy": None}
        st.update(shape(code))
        states.append(st)
    for key in ("population", "growth", "visits", "ev"):
        val = (lambda s, k=key: s["yields"].get(k) if k in ("visits", "ev") else s.get(k))
        ranked = sorted((s for s in states if val(s) is not None), key=lambda s: -val(s))
        for r, s in enumerate(ranked, 1):
            s.setdefault("ranks", {})[key] = r
    write_web("states.json", states)
    nat = shape("TH")
    # Sums of the provinces, so the national figure equals the sum of the parts the page shows.
    for key in ("visits", "ev"):
        vals = [s["yields"][key] for s in states]
        nat["yields"][key] = sum(vals) if all(v is not None for v in vals) else None
    pops = [s["population"] for s in states]
    if sum(pops) != nat["population"]:
        raise ValueError(f"DOPA: provinces sum to {sum(pops)}, the kingdom row says {nat['population']}")
    write_web("nation.json", {
        "vintage": dopa_pay["vintage"],
        "year": 2025,
        "population_date": dopa["as_of"],
        "years": {"population": 2025, "visits": mots.get("year"), "unemployment": (nso.get("unemployment") or {}).get("year")},
        "vintages": {"visits": mots_pay.get("vintage"), "ev": dlt_pay.get("vintage")},
        "nation": nat,
        "yields": YIELDS,
        "industries": {},
    })
    print(f"    {len(states)} provinces; Thailand {nat['population']:,} people, {nat['yields']['ev']:,} BEV, "
          f"{(nat['yields']['visits'] or 0) / 1e6:.0f}M visits")
