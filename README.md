# AED placement in Belgium

**Winner of Best Model and Best Overall at the KU Leuven Datathon 2024.**

**[Open the interactive dashboard](https://rahulkunte.github.io/Datathon24/)**

[![Dashboard showing AED coverage and proposed AEDs in Antwerp](img/dashboard.png)](https://rahulkunte.github.io/Datathon24/)

Placing AEDs well is crucial to surviving a cardiac arrest. This project combines the locations of
AEDs and emergency vehicles (ambulance, MUG and PIT) with historical cardiac arrest interventions
in Belgium. A dashboard maps the areas that vehicles or AEDs cannot reach in time, to support
proposals for new AED locations.

![Title slide](img/title.png)

## What we did

- Combined the locations of about 15,000 AEDs with those of ambulances, MUGs (emergency doctor
  teams) and PITs (paramedic teams), and with past cardiac arrest interventions.
- Calculated the area each vehicle can reach within 6 minutes by car, and the area within a
  3 minute walk of an AED in Antwerp, Kortrijk, Leuven and Ostend.
- Merged those areas to find the gaps, and proposed three new AED locations in Merksem, Antwerp.

One lesson: being close is not the same as being reachable. Some places right next to a covered
road fall outside the coverage because of how the roads connect.

## Team

This was a team project with [Shinichi99](https://github.com/Shinichi99) and
[aphdinh](https://github.com/aphdinh). [Rahul Kunte](https://rahulkunte.com) did the travel-time and
coverage gap analysis and built the maps. The code was refactored and the dashboard rebuilt after the
datathon.

## Run the dashboard locally

Requires Python 3.11 or later. All the data the dashboard needs is in the repository.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m aed_placement.export_map
python -m http.server --directory site
```

Then open http://localhost:8000. Run the tests with `python -m pytest`.

The dashboard is a static page in `site/`, drawn with [MapLibre](https://maplibre.org/).
`export_map` converts the processed data to the map layers it loads. Every push to `main` runs the
tests and publishes the page to GitHub Pages.

## Regenerate the data

These steps are optional and overwrite files in `data/processed/`. The geocoding and cardiac steps
need the files from the [organiser's dataset](https://kul-datathon-jobfair.netlify.app/) in
`data/raw/`, which is not committed.

| Command | Purpose | Needs |
|---|---|---|
| `python -m aed_placement.cardiac` | Extract cardiac arrest and cardiac problem cases | Raw data |
| `python -m aed_placement.geocode` | Add coordinates to the AED, MUG and PIT locations | Raw data, `GOOGLE_MAPS_API_KEY` |
| `python -m aed_placement.isolines DATASET` | Request missing driving or walking polygons | `HERE_API_KEY` (driving) or `ORS_API_KEY` (walking) |

The API keys are read from environment variables. Driving areas come from the HERE API and walking
areas from [openrouteservice](https://openrouteservice.org/) (get a key at
[account.heigit.org](https://account.heigit.org)). `DATASET` is the name of a `driving_*`,
`walking_aed` or `proposed_aeds` file without `.csv`. The command only requests polygons that are
missing and saves after each one, so it can be stopped and resumed.

## Processed data

| File | Contents |
|---|---|
| `{aed,mug,pit}_locations.parquet` | Locations with coordinates |
| `driving_{ambulance,mug,pit}.csv` | Areas reachable by car in 3 and 6 minutes (`DT_3`, `DT_6`) |
| `walking_aed.csv` | AEDs in Antwerp, Kortrijk, Leuven and Ostend, with the area within a 270 m walk, or 3 minutes at 1.5 m/s (`WT_3m1p5`) |
| `proposed_aeds.csv` | The three AED locations proposed in Antwerp, with the same walking area |
| `cardiac_arrest.csv`, `cardiac_problem.csv` | Interventions, with response times in minutes |
| `hospitals.csv` | Hospital campuses |
| `ratio.csv` | AEDs and vehicles per cardiac case by province. The code that produced it is not available |
| `ppp_BEL_2020_1km_Aggregated.csv` | Population density on a 1 km grid. Not used by the code |

## Known limitations

- The walking areas are approximate. openrouteservice outlines whole blocks where HERE, used during
  the datathon, followed the streets. Its areas are about four times larger, so gaps in AED coverage
  look smaller than in the original presentation.
- Some walking areas extend well beyond 270 m from the AED, mostly in the port of Antwerp, and a few
  do not contain the AED because the nearest path is some distance away.
- Some interventions have missing or impossible coordinates, inherited from the raw
  `interventions1-3` and `cad9` files.
- Some response times are negative or implausibly long, mostly from `cad9`. Filter them before
  computing statistics.
- The dashboard leaves out interventions without valid coordinates in Belgium and rounds the rest to
  about 100 m. It shows AEDs only for the cities in `walking_aed.csv`.

Walking areas: © openrouteservice.org by HeiGIT | Map data © OpenStreetMap contributors
