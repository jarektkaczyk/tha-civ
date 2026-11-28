# tha-civ: Thailand, the Civ way

**Live map:** [English](https://softonsofa.com/tha-civ/) | [Thai](https://softonsofa.com/tha-civ/th/)

![Thailand, the Civ way: painted hex terrain of the central plain, the Khorat Plateau and the Gulf of Thailand, with provinces and town banners](docs/images/hero.jpg)

A visualizer (not a game) that draws the **real** Thailand, the Civ way. Hex terrain comes from elevation and land-cover data. Town banners carry their population. Roads, railways, airports, ports and storm tracks sit on the tiles. Every number traces back to a public source in the in-app **Almanac**. The page is in English and Thai (`/th/`).

## What is on the map

- **The map.** 7,918 land hexes of 5 km: the northern mountains, the central plain and the Chao Phraya delta, the Khorat Plateau, the long southern peninsula and the islands of both coasts (Phuket, Ko Samui, Ko Chang and more), drawn from today's OpenStreetMap coastline.
- **Provinces and towns.** The 77 provinces (76 changwat and Bangkok) with their 928 districts (amphoe, and khet in Bangkok), and 94 towns: the urban centres and city municipalities, plus every provincial centre.
- **Lenses.** 34 lenses in eight groups: people (growth, age, births, density), income and work (household income and debt, poverty, unemployment), vehicles (cars, motorcycles, electric vehicles per 1,000 people, electric share of new cars and motorcycles), tourism (visits, foreign visitors, revenue, hotel occupancy), economy (night lights and their growth), daily life (internet at home, hospital beds), climate and hazards (rainfall, tropical storms, tree cover loss), land (tree cover, farmland, built-up).
- **Layers.** 10,516 km of national highways, 829 km of motorways and 5,830 km of railway, 73 airports and 14 port areas drawn as areas, and 171 tropical storm tracks.
- **Animations.** The electric share of new cars month by month (January 2025 to October 2026) and night lights from 2014 to 2024.
- **Advisors.** Six advisors (people, income and work, vehicles, tourism, daily life, land) and the Cartographer, which turns any column into a table and a chart linked to the map.

## Quick start

You need [uv](https://docs.astral.sh/uv/) (Python 3.11+). Nothing else.

```bash
uv run python -m pipeline serve --port 5981        # http://127.0.0.1:5981/ (English) and /th/ (Thai)
```

The built data (`web/data/`) is included. `web/` is a static site: plain ES modules and Canvas 2D, no framework, no build step.

To rebuild the data from the publishers:

```bash
uv run python -m pipeline all                      # download (cached in data/raw/), process, build, check
uv run python -m unittest discover -s tests
```

NSO asks users not to download its tables by script, so the NSO tables are saved by hand into `data/raw/th_nso/` (see `pipeline/sources/th_nso.py`); every other source downloads itself. The pipeline is standard-library Python. Sources live in `pipeline/sources/`, builders in `pipeline/build/`, and the shape of every data file in `docs/DATA_CONTRACTS.md`. The Thai texts are in `web/i18n/th.json`; `scripts/i18n-extract.py` lists the strings that still need a translation.

## Data sources

21 public sources, none needing an account or an API key. The Almanac (Sources page) and `web/data/sources.json` give each one's publisher, licence, vintage and files. Main publishers:

| Publisher | Used for |
|---|---|
| Department of Provincial Administration (DOPA) | Registered population by province, district and age; town municipalities |
| Department of Land Transport (DLT) | Registered vehicles and new registrations by province and fuel type |
| National Statistical Office (NSO) | Household income and debt, poverty, labour force, internet, hospital beds, births |
| Ministry of Tourism and Sports (MOTS) | Visitors, tourism revenue and hotel occupancy by province |
| OCHA (COD-AB, Royal Thai Survey Department) | Province and district outlines and names |
| OpenStreetMap contributors (Overpass, osmdata) | Coast, roads, railways, airports, ports, towns |
| European Commission JRC (GHSL), WorldPop | Urban centres, population grid |
| ESA WorldCover, Copernicus Global Land Service, NOAA ETOPO 2022, HydroSHEDS, Natural Earth | Land cover, relief, rivers |
| NOAA IBTrACS, CHIRPS, Global Forest Watch, VIIRS night lights | Tropical storms, rainfall, tree cover loss, night lights |
| OurAirports | Airports |

## Reading the map honestly

- **Positions are schematic.** Each hex shows the place it covers.
- **Missing data stays missing.** It is null, never 0.
- **Selections are rules.** Towns and airports are picked by rules published in the data files and shown in the app.

## Licence and credits

A fork of pol-civ by Jarek Tkaczyk (https://softonsofa.com/pol-civ/), itself a fork of usaciv by Andrej Karpathy (MIT).

The code is MIT-licensed (see [LICENSE](LICENSE)). The licence covers the code only. The data belong to their publishers and are used under their terms, listed per source in the Almanac: OpenStreetMap data (c) OpenStreetMap contributors under the ODbL, so the derived coast, road, rail, airport, port and town data in `web/data/` stay under the ODbL; the OCHA boundaries are CC BY-IGO; NSO tables are CC BY 4.0; DOPA, DLT and MOTS figures are reused with the source named; ESA WorldCover, GHSL, WorldPop, Global Forest Watch and the VIIRS series are CC BY 4.0.
