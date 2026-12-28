import pandas as pd

from aed_placement.geocode import aed_addresses, mug_addresses, pit_addresses
from aed_placement.paths import PROCESSED


def test_addresses_match_processed_data():
    for name, build in {"aed": aed_addresses, "mug": mug_addresses, "pit": pit_addresses}.items():
        df = pd.read_parquet(PROCESSED / f"{name}_locations.parquet")
        assert build(df).tolist() == df["Full_Address"].tolist()
