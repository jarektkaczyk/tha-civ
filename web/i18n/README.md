# Thai catalogue

`th.json` maps each English source string (exact, as the code or the data file writes it) to its Thai text. The browser (`web/js/i18n.js`) reads it, and `pipeline/build/pages.py` uses it to make `web/th/index.html` from `web/index.html`. `uv run python scripts/i18n-extract.py` lists the strings that have no Thai entry; `uv run python -m pipeline check` fails while any is missing.

## Rules

1. Use the glossary words below every time.
2. Write place names in Thai script, in the official spelling of the Department of Provincial Administration (DOPA).
3. Write numbers with Arabic digits and years in the Common Era, as the English page does.
4. Use "changwat" (Thai script, see `th.json` "Province") for the 77 provinces (Bangkok included), "amphoe" for districts and "khet" for the districts of Bangkok.
5. A religious or memorial site gets neutral words, never game language.
6. A string that a native speaker has not checked yet is listed in `docs/HANDOFF.md`.

## Glossary (binding)

The Thai text of each term is its entry in `th.json`; the table gives the RTGS romanisation.

| English (`th.json` key) | Thai (RTGS) | Notes |
|---|---|---|
| Lenses | chan khomun | |
| Advisors | thi prueksa | |
| Almanac | saranukrom | Sources and method pages |
| Province | changwat | Bangkok included |
| District | amphoe/khet | amphoe, and khet in Bangkok |
| Town | mueang | |
| Electric vehicles | yanyon faifa (EV) | All vehicle types |
| Electric cars by month | rotyon faifa rai duean | Cars only |
| Animations | phap khluean wai | "Moving layers": chan khomun khluean wai |
| Share | chae | |
| Terrain | phumiprathet | |

## Add a string

1. Add the English text as a key in `th.json`, in alphabetical order.
2. Write the Thai text as the value, in UTF-8.
3. Run `uv run python -m pipeline build --deps pages` when the string is in `web/index.html`.
4. Run `uv run python -m pipeline check`.
