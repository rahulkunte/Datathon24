"""Extract cardiac arrest and cardiac problem cases from the raw intervention data."""

from dataclasses import dataclass

import pandas as pd

from aed_placement.paths import PROCESSED, RAW

COMPACT_FORMAT = "%d%b%y:%H:%M:%S"  # e.g. 01JUN22:06:45:53


@dataclass(frozen=True)
class Source:
    file: str
    arrest_label: str = "P003 - Cardiac arrest"
    problem_label: str = "P039 - Cardiac problem (other than thoracic pain)"
    event: str = "EventType Trip"
    lat: str = "Latitude intervention"
    lon: str = "Longitude intervention"
    city: str = "CityName permanence"
    times: tuple[str, str, str] = ("T0", "T2", "T3")
    time_formats: tuple[str | None, str | None, str | None] = (COMPACT_FORMAT, None, None)
    utc_times: bool = False
    integer_coordinates: bool = False
    city_prefix_length: int = 0


SOURCES = [
    Source("interventions1.parquet"),
    Source("interventions2.parquet"),
    Source("interventions3.parquet"),
    Source(
        "interventions_bxl.parquet.gzip",
        event="eventtype_trip",
        lat="latitude_intervention",
        lon="longitude_intervention",
        city="cityname_permanence",
        times=("t0", "t2", "t3"),
        time_formats=(None, None, None),
        utc_times=True,
        integer_coordinates=True,
    ),
    Source(
        "interventions_bxl2.parquet.gzip",
        arrest_label="P003",
        problem_label="CARDIAAL PROBLEEM (ANDERE DAN PIJN AAN DE BORST)",
        event="EventType and EventLevel",
        city="Cityname Intervention",
        time_formats=(COMPACT_FORMAT, COMPACT_FORMAT, COMPACT_FORMAT),
        integer_coordinates=True,
        city_prefix_length=5,  # postal code and a space
    ),
    Source(
        "cad9.parquet.gzip",
        arrest_label="P003 - HARTSTILSTAND - DOOD - OVERLEDEN",
        problem_label="P039 - CARDIAAL PROBLEEM (NIET PIJN OP DE BORST)",
        city="CityName intervention",
        time_formats=(None, None, None),
    ),
]


def restore_decimal_point(values: pd.Series, integer_digits: int) -> pd.Series:
    """Turn coordinates stored without a decimal point (5085123) into degrees (50.85123)."""
    digits = values.astype(int).astype(str)
    return (digits.str[:integer_digits] + "." + digits.str[integer_digits:]).astype(float)


def parse_times(values: pd.Series, time_format: str | None, utc: bool) -> pd.Series:
    times = pd.to_datetime(values, format=time_format, utc=utc)
    if utc:
        times = times.dt.tz_convert("Europe/Brussels").dt.tz_localize(None)
    return times.dt.floor("s")


def extract_cases(raw: pd.DataFrame, source: Source, label: str) -> pd.DataFrame:
    """Select the events matching a label and convert them to the common columns."""
    rows = raw[raw[source.event].str.contains(label, na=False, regex=False)]

    cases = pd.DataFrame(
        {
            "Lat": rows[source.lat],
            "Lon": rows[source.lon],
            "City": rows[source.city].str[source.city_prefix_length :].str.lower(),
        }
    )
    if source.integer_coordinates:
        cases["Lat"] = restore_decimal_point(cases["Lat"], integer_digits=2)
        cases["Lon"] = restore_decimal_point(cases["Lon"], integer_digits=1)

    for name, column, time_format in zip(("T0", "T2", "T3"), source.times, source.time_formats):
        cases[name] = parse_times(rows[column], time_format, source.utc_times)
    for end, start in (("T3", "T0"), ("T2", "T0"), ("T3", "T2")):
        cases[f"{end}-{start}"] = (cases[end] - cases[start]).dt.total_seconds() / 60
    return cases


def main() -> None:
    arrests, problems = [], []
    for source in SOURCES:
        raw = pd.read_parquet(RAW / source.file)
        arrests.append(extract_cases(raw, source, source.arrest_label))
        problems.append(extract_cases(raw, source, source.problem_label))

    pd.concat(arrests).to_csv(PROCESSED / "cardiac_arrest.csv", index=False)
    pd.concat(problems).drop(columns="City").to_csv(PROCESSED / "cardiac_problem.csv", index=False)


if __name__ == "__main__":
    main()
