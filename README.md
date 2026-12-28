# KUL Datathon 2024: AED placement in Belgium

![Title slide](img/title.png)

Placing AEDs well is crucial to surviving a cardiac arrest. This project combines the locations of
AEDs and emergency vehicles (ambulance, MUG and PIT) with historical cardiac arrest interventions
in Belgium. A dashboard maps the areas that vehicles or AEDs cannot reach in time, to support
proposals for new AED locations.

## Run the dashboard

Requires Python 3.11 or later. All the data the dashboard needs is in the repository.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m aed_placement.dashboard
```

Then open http://127.0.0.1:8050. Run the tests with `python -m pytest`.

## Regenerate the data

These steps are optional and overwrite files in `data/processed/`. The geocoding and cardiac steps
need the files from the [organiser's dataset](https://kul-datathon-jobfair.netlify.app/) in
`data/raw/`, which is not committed.

| Command | Purpose | Needs |
|---|---|---|
| `python -m aed_placement.cardiac` | Extract cardiac arrest and cardiac problem cases | Raw data |
| `python -m aed_placement.geocode` | Add coordinates to the AED, MUG and PIT locations | Raw data, `GOOGLE_MAPS_API_KEY` |
| `python -m aed_placement.isolines DATASET` | Request missing driving or walking polygons | `HERE_API_KEY` |

The API keys are read from environment variables. `DATASET` is the name of a `driving_*`,
`walking_aed` or `proposed_aeds` file without `.csv`. The command only requests polygons that are
missing and saves after each one, so it can be stopped and resumed.

## Processed data

| File | Contents |
|---|---|
| `{aed,mug,pit}_locations.parquet` | Locations with coordinates |
| `driving_{ambulance,mug,pit}.csv` | Areas reachable by car in 3 and 6 minutes (`DT_3`, `DT_6`) |
| `walking_aed.csv` | AEDs in Antwerp, Kortrijk, Leuven and Ostend, with the area within a 3 minute walk at 1.5 m/s (`WT_3m1p5`) |
| `proposed_aeds.csv` | The three AED locations proposed in Antwerp |
| `cardiac_arrest.csv`, `cardiac_problem.csv` | Interventions, with response times in minutes |
| `hospitals.csv` | Hospital campuses |
| `ratio.csv` | AEDs and vehicles per cardiac case by province. The code that produced it is not available |
| `ppp_BEL_2020_1km_Aggregated.csv` | Population density on a 1 km grid. Not used by the code |

## Known limitations

- Only 81 of the 803 AEDs in `walking_aed.csv` have a walking polygon, so the AED accessibility
  layer is incomplete.
- The proposed AEDs have no walking polygons yet and appear only as points.
- Some interventions have missing or impossible coordinates, inherited from the raw
  `interventions1-3` and `cad9` files.
- Some response times are negative or implausibly long, mostly from `cad9`. Filter them before
  computing statistics.
- Ambulance accessibility covers only the provinces of Antwerp, Flemish Brabant and West Flanders.
