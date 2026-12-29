"""Fill in missing polygons of the areas reachable by car (HERE) or on foot (openrouteservice)."""

import argparse
import os
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path

import flexpolyline
import pandas as pd
import requests

from aed_placement.paths import PROCESSED

HERE_URL = "https://isoline.router.hereapi.com/v8/isolines"
ORS_URL = "https://api.heigit.org/openrouteservice/v2/isochrones/foot-walking"
ORS_MAX_LOCATIONS = 5
SECONDS_BETWEEN_REQUESTS = 3

# openrouteservice has no walking speed option, so request the distance covered instead.
WALKING_METRES = 270  # 3 minutes at 1.5 m/s

Point = tuple[float, float]  # latitude, longitude
Outline = list[Point]


def read_json(response: requests.Response) -> dict:
    if not response.ok:
        # raise_for_status() would include the URL, which contains the HERE API key.
        raise RuntimeError(f"Request failed ({response.status_code}): {response.text}")
    return response.json()


def fetch_driving_areas(locations: list[Point], minutes: int) -> list[Outline]:
    """Return the area reachable by car from the single location given."""
    [(lat, lon)] = locations
    response = requests.get(
        HERE_URL,
        params={
            "origin": f"{lat},{lon}",
            "range[type]": "time",
            "range[values]": minutes * 60,
            "transportMode": "car",
            "departureTime": "2021-02-22T10:00:00",
            "apikey": os.environ["HERE_API_KEY"],
        },
        timeout=30,
    )
    return [flexpolyline.decode(read_json(response)["isolines"][0]["polygons"][0]["outer"])]


def fetch_walking_areas(locations: list[Point]) -> list[Outline]:
    """Return the area within walking distance of each location."""
    response = requests.post(
        ORS_URL,
        headers={"Authorization": os.environ["ORS_API_KEY"]},
        json={
            "locations": [[lon, lat] for lat, lon in locations],
            "range_type": "distance",
            "range": [WALKING_METRES],
        },
        timeout=60,
    )
    outlines = {
        feature["properties"]["group_index"]: feature["geometry"]["coordinates"][0]
        for feature in read_json(response)["features"]
    }
    return [[(lat, lon) for lon, lat in outlines[index]] for index in range(len(locations))]


# Polygon columns of each dataset, with the function that fetches them and its batch size.
DRIVING = {
    "DT_3": (partial(fetch_driving_areas, minutes=3), 1),
    "DT_6": (partial(fetch_driving_areas, minutes=6), 1),
}
WALKING = {"WT_3m1p5": (fetch_walking_areas, ORS_MAX_LOCATIONS)}
DATASETS = {
    "driving_ambulance": DRIVING,
    "driving_mug": DRIVING,
    "driving_pit": DRIVING,
    "walking_aed": WALKING,
    "proposed_aeds": WALKING,
}


def fill_missing(
    path: Path, column: str, fetch: Callable[[list[Point]], list[Outline]], batch_size: int
) -> None:
    """Request the polygons missing from a CSV file, saving after each request."""
    # Read as text so that saving leaves the existing values unchanged.
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = df.index[df[column] == ""]
    for start in range(0, len(missing), batch_size):
        rows = missing[start : start + batch_size]
        locations = [(float(df.at[row, "Lat"]), float(df.at[row, "Lon"])) for row in rows]
        df.loc[rows, column] = [str(outline) for outline in fetch(locations)]
        df.to_csv(path, index=False)
        print(f"{path.name} {column}: {start + len(rows)}/{len(missing)}", flush=True)
        time.sleep(SECONDS_BETWEEN_REQUESTS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=DATASETS)
    dataset = parser.parse_args().dataset
    for column, (fetch, batch_size) in DATASETS[dataset].items():
        fill_missing(PROCESSED / f"{dataset}.csv", column, fetch, batch_size)


if __name__ == "__main__":
    main()
