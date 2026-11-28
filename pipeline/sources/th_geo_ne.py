"""Natural Earth 1:10m around Thailand: country outlines, lakes and river names.

The countries come from the default admin-0 file (ne_10m_admin_0_countries). The map uses them only to tell
Thailand's land from its neighbours' land (shown under fog); it draws no border claim lines.
"""

from ..core.geo import TH_LAT, TH_LON, bbox_intersects, geojson_lines, geojson_rings, load_geojson
from ..core.source import Source, SourceInfo

TAG = "v5.1.2"  # pinned release, so the content (and sha256) cannot change under the same URL
BASE = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{TAG}/geojson"
PAD = 1.5  # degrees around the map window, so outlines that cross its edge are kept whole
BBOX = (TH_LON[0] - PAD, TH_LAT[0] - PAD, TH_LON[1] + PAD, TH_LAT[1] + PAD)
COUNTRIES = "ne_10m_admin_0_countries"
FILES = [COUNTRIES, "ne_10m_lakes", "ne_10m_rivers_lake_centerlines"]


class ThGeoNe(Source):
    info = SourceInfo(
        id="th_geo_ne",
        title="Natural Earth 1:10m (countries, lakes, rivers)",
        publisher="Natural Earth",
        homepage="https://www.naturalearthdata.com/",
        license="Public domain",
        description="Outlines of Thailand's neighbours (Myanmar, Laos, Cambodia, Malaysia; shown under fog), the "
        f"larger lakes and river names outside Thailand. Files are pinned to the natural-earth-vector release {TAG}.",
        used_for=["Neighbouring countries", "Lake names", "River names outside Thailand"],
    )

    def _path(self, name):
        return f"{TAG}/{name}.geojson"

    def fetch(self, force=False):
        for name in FILES:
            self.download(f"{BASE}/{name}.geojson", self._path(name), force=force)

    def _features(self, name):
        return load_geojson(self.raw_dir / self._path(name))

    def process(self):
        countries = []
        for f in self._features(COUNTRIES):
            p = f["properties"]
            rings = [r for r in geojson_rings(f["geometry"]) if bbox_intersects(r, BBOX)]
            if rings:
                countries.append({"iso": p.get("ADM0_A3"), "name": p.get("ADMIN"), "rings": rings})
        lakes = []
        for f in self._features("ne_10m_lakes"):
            if not f.get("geometry"):
                continue
            rings = geojson_rings(f["geometry"])
            if rings and bbox_intersects(rings[0], BBOX):
                p = f["properties"]
                lakes.append({"name": p.get("name"), "name_th": p.get("name_th"), "name_en": p.get("name"),
                              "featurecla": p.get("featurecla"), "rings": rings})
        rivers = []
        for f in self._features("ne_10m_rivers_lake_centerlines"):
            if not f.get("geometry"):
                continue
            p = f["properties"]
            for line in geojson_lines(f["geometry"]):
                if bbox_intersects(line, BBOX):
                    rivers.append({"name": p.get("name"), "name_th": p.get("name_th"), "name_en": p.get("name"),
                                   "rank": p.get("scalerank"), "featurecla": p.get("featurecla"), "line": line})
        print(f"    {len(countries)} countries, {len(lakes)} lakes, {len(rivers)} river lines")
        return {
            "vintage": f"Natural Earth {TAG} (1:10m)",
            "_files": [self._path(n) for n in FILES],
            "countries": countries,
            "lakes": lakes,
            "rivers": rivers,
        }
