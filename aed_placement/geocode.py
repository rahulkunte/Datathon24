"""Add coordinates to the raw AED, MUG and PIT locations with the Google Maps API."""

import os

import googlemaps
import pandas as pd

from aed_placement.paths import PROCESSED, RAW

# AEDs whose listed address Google cannot find, by row number.
AED_ADDRESS_CORRECTIONS = {
    12251: "Rue des Horticulteurs 89, 1020 Bruxelles",
    13094: "Marneflaan 3, 2660 Antwerpen",
}


def mug_addresses(mug: pd.DataFrame) -> pd.Series:
    return mug["address_campus"] + "," + mug["province"] + ",Belgium"


def pit_addresses(pit: pd.DataFrame) -> pd.Series:
    # "... Campus/Site: 1270 - RUMST" -> "1270 RUMST"
    campus = pit["campus"].str.replace(r".*Campus/Site: (\d+) - (.+)$", r"\1 \2", regex=True)
    # "Antwerpen/Anvers" -> "Antwerpen"
    province = pit["province"].fillna("").str.split("/").str[0]
    return campus + "," + province + ",Belgium"


def aed_addresses(aed: pd.DataFrame) -> pd.Series:
    number = aed["number"].map(lambda value: "" if pd.isna(value) else str(value))
    return aed["address"].fillna("") + "," + number + "," + aed["province"].fillna("") + ",Belgium"


def geocode(client: googlemaps.Client, address: str) -> tuple[float | None, float | None]:
    results = client.geocode(address)
    if not results:
        print(f"No geocode result for {address!r}")
        return None, None
    location = results[0]["geometry"]["location"]
    return location["lat"], location["lng"]


def add_coordinates(
    locations: pd.DataFrame,
    addresses: pd.Series,
    client: googlemaps.Client,
    corrections: dict[int, str] | None = None,
) -> pd.DataFrame:
    queries = addresses.copy()
    for row, address in (corrections or {}).items():
        queries[row] = address
    coordinates = [geocode(client, query) for query in queries]
    lat, lon = zip(*coordinates)
    return locations.assign(Full_Address=addresses, Lat=lat, Lon=lon)


def main() -> None:
    client = googlemaps.Client(key=os.environ["GOOGLE_MAPS_API_KEY"])

    mug = pd.read_parquet(RAW / "mug_locations.parquet.gzip")
    mug = add_coordinates(mug, mug_addresses(mug), client)
    mug.to_parquet(PROCESSED / "mug_locations.parquet", compression="gzip")

    pit = pd.read_parquet(RAW / "pit_locations.parquet.gzip")
    pit = add_coordinates(pit, pit_addresses(pit), client)
    pit.to_parquet(PROCESSED / "pit_locations.parquet", compression="gzip")

    aed = pd.read_parquet(RAW / "aed_locations.parquet.gzip")
    aed = add_coordinates(aed, aed_addresses(aed), client, AED_ADDRESS_CORRECTIONS)
    aed.to_parquet(PROCESSED / "aed_locations.parquet", compression="gzip")


if __name__ == "__main__":
    main()
