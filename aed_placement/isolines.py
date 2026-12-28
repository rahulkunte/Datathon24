"""Fill in missing driving and walking time polygons with the HERE isoline API."""

import argparse
import os
import time
from pathlib import Path

import flexpolyline
import pandas as pd
import requests

from aed_placement.paths import PROCESSED

ISOLINE_URL = "https://isoline.router.hereapi.com/v8/isolines"
SECONDS_BETWEEN_REQUESTS = 1

DRIVING = {"transportMode": "car", "departureTime": "2021-02-22T10:00:00"}
WALKING = {"transportMode": "pedestrian", "pedestrian[speed]": 1.5}  # metres per second

# Polygon columns, with their travel time in minutes and routing options.
DRIVING_COLUMNS = {"DT_3": (3, DRIVING), "DT_6": (6, DRIVING)}
WALKING_COLUMNS = {"WT_3m1p5": (3, WALKING)}
DATASETS = {
    "driving_ambulance": DRIVING_COLUMNS,
    "driving_mug": DRIVING_COLUMNS,
    "driving_pit": DRIVING_COLUMNS,
    "walking_aed": WALKING_COLUMNS,
    "proposed_aeds": WALKING_COLUMNS,
}


def fetch_isoline(
    lat: str, lon: str, minutes: int, options: dict, api_key: str
) -> list[tuple[float, float]]:
    """Return the (lat, lon) outline of the area reachable within the given time."""
    response = requests.get(
        ISOLINE_URL,
        params={
            "origin": f"{lat},{lon}",
            "range[type]": "time",
            "range[values]": minutes * 60,
            "apikey": api_key,
            **options,
        },
        timeout=30,
    )
    if not response.ok:
        # raise_for_status() would include the URL, and with it the API key.
        raise RuntimeError(f"HERE request failed ({response.status_code}): {response.text}")
    return flexpolyline.decode(response.json()["isolines"][0]["polygons"][0]["outer"])


def fill_missing(path: Path, columns: dict[str, tuple[int, dict]], api_key: str) -> None:
    """Request the polygons missing from a CSV file, saving after each one."""
    # Read as text so that saving leaves the existing values unchanged.
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    for column, (minutes, options) in columns.items():
        missing = df.index[df[column] == ""]
        for count, row in enumerate(missing, start=1):
            polygon = fetch_isoline(df.at[row, "Lat"], df.at[row, "Lon"], minutes, options, api_key)
            df.at[row, column] = str(polygon)
            df.to_csv(path, index=False)
            print(f"{path.name} {column}: {count}/{len(missing)}")
            time.sleep(SECONDS_BETWEEN_REQUESTS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=DATASETS)
    dataset = parser.parse_args().dataset
    fill_missing(PROCESSED / f"{dataset}.csv", DATASETS[dataset], os.environ["HERE_API_KEY"])


if __name__ == "__main__":
    main()
