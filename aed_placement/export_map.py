"""Convert the processed data to the GeoJSON files shown by the dashboard in site/."""

import ast
import json

import pandas as pd
import shapely
from shapely import Polygon, unary_union
from shapely.geometry.base import BaseGeometry

from aed_placement.paths import PROCESSED, SITE_DATA

SIMPLIFY_DEGREES = 1e-4  # about 10 m
BELGIUM = {"Lat": (49.4, 51.6), "Lon": (2.5, 6.5)}


def merge_areas(outlines: pd.Series) -> BaseGeometry:
    """Union (lat, lon) outlines stored as text into one simplified (lon, lat) geometry."""
    polygons = [Polygon([(lon, lat) for lat, lon in ast.literal_eval(text)]) for text in outlines]
    return unary_union(polygons).simplify(SIMPLIFY_DEGREES)


def group_arrests(arrests: pd.DataFrame) -> pd.DataFrame:
    """Count interventions per location, rounded to about 100 m so that homes are not pinpointed.

    Rows with missing coordinates, or coordinates outside Belgium, are dropped.
    """
    for column, bounds in BELGIUM.items():
        arrests = arrests[arrests[column].between(*bounds)]
    rounded = arrests[["Lat", "Lon"]].round(3)
    return rounded.groupby(["Lat", "Lon"]).size().reset_index(name="count")


def points(df: pd.DataFrame, **properties: pd.Series) -> dict:
    """Build a feature collection from the Lat and Lon columns."""
    columns = pd.DataFrame(properties, index=df.index).to_dict("records")
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [round(lon, 5), round(lat, 5)]},
                "properties": values,
            }
            for lat, lon, values in zip(df["Lat"], df["Lon"], columns)
        ],
    }


def join(first: pd.Series, second: pd.Series) -> pd.Series:
    """Join two text columns with a comma, leaving out missing parts."""
    return (first.fillna("").str.strip() + ", " + second.fillna("").str.strip()).str.strip(", ")


def write(name: str, geojson: dict) -> None:
    text = json.dumps(geojson, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    (SITE_DATA / f"{name}.geojson").write_text(text, encoding="utf-8")


def write_area(name: str, area: BaseGeometry) -> None:
    write(name, json.loads(shapely.to_geojson(shapely.set_precision(area, 1e-5))))


def main() -> None:
    SITE_DATA.mkdir(parents=True, exist_ok=True)

    ambulances = pd.read_csv(PROCESSED / "driving_ambulance.csv")
    mugs = pd.read_csv(PROCESSED / "driving_mug.csv")
    pits = pd.read_csv(PROCESSED / "driving_pit.csv")
    write("ambulance", points(ambulances, label=ambulances["departure_location"]))
    write("mug", points(mugs, label=join(mugs["name_hospital"], mugs["name_campus"])))
    write("pit", points(pits, label=pits["unit"].str.replace(r"^\d+: ", "", regex=True)))

    drives = {"ambulance": ambulances["DT_6"], "mug": mugs["DT_6"], "pit": pits["DT_6"]}
    drives["any"] = pd.concat(drives.values())
    for name, outlines in drives.items():
        write_area(f"drive_{name}", merge_areas(outlines))

    aeds = pd.read_csv(PROCESSED / "walking_aed.csv", dtype={"number": "Int64"})
    number = aeds["number"].astype("string").fillna("")
    address = aeds["address"].fillna("").str.strip() + " " + number
    write("aed", points(aeds, label=join(address, aeds["municipality"])))
    write_area("walk_aed", merge_areas(aeds["WT_3m1p5"]))

    proposed = pd.read_csv(PROCESSED / "proposed_aeds.csv")
    write("proposed", points(proposed))
    write_area("walk_proposed", merge_areas(proposed["WT_3m1p5"]))

    hospitals = pd.read_csv(PROCESSED / "hospitals.csv")
    hospitals = hospitals.rename(columns={"Latitude": "Lat", "Longitude": "Lon"})
    write("hospital", points(hospitals, label=join(hospitals["Ziekenhuis"], hospitals["Campus"])))

    arrests = group_arrests(pd.read_csv(PROCESSED / "cardiac_arrest.csv"))
    write("arrest", points(arrests, count=arrests["count"]))


if __name__ == "__main__":
    main()
