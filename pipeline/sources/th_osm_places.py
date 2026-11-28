"""Place names of Thailand from OpenStreetMap (Overpass API): every named city and town node, with its Thai name and
its English (RTGS) name. The town builder uses them to name the urban centres of the GHSL database in both scripts."""

from __future__ import annotations

from ..core.source import Source, SourceInfo
from ._osm import ODBL_NOTE, el_lonlat, osm_elements, osm_timestamp, overpass_tiled, TH_WHOLE

BODY = 'node["place"~"^(city|town)$"]["name"](area.th)({bbox});'


class ThOsmPlaces(Source):
    info = SourceInfo(
        id="th_osm_places",
        title="Place names of Thailand (OpenStreetMap)",
        publisher="OpenStreetMap contributors (via the Overpass API)",
        homepage="https://www.openstreetmap.org/",
        license="ODbL 1.0. " + ODBL_NOTE,
        description="Named cities and towns mapped in OpenStreetMap in Thailand, with the Thai name and the "
        "English (RTGS) name. They name the towns in both scripts.",
        used_for=["Town names in Thai and English"],
    )

    def _paths(self, force=False):
        return overpass_tiled(self, BODY, "places", force=force, out="out body qt;", tiles=TH_WHOLE)

    def fetch(self, force=False):
        self._paths(force=force)

    def process(self):
        paths = self._paths()
        places = []
        for el in osm_elements(paths):
            tags = el.get("tags") or {}
            pos = el_lonlat(el)
            name_th = tags.get("name:th") or tags.get("name")
            if pos is None or not name_th:
                continue
            places.append({"name": tags.get("name:en"), "name_th": name_th, "place": tags["place"],
                           "population": tags.get("population"), "lon": round(pos[0], 5), "lat": round(pos[1], 5)})
        stamp = osm_timestamp(paths)
        print(f"    {len(places)} named places")
        return {
            "vintage": f"OpenStreetMap extract {stamp[:10]}" if stamp else "OpenStreetMap",
            "places": places,
            "notes": [ODBL_NOTE],
            "_files": [str(p.relative_to(self.raw_dir)) for p in paths],
        }
