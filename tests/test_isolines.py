from unittest.mock import Mock

import flexpolyline
import pandas as pd
import pytest

from aed_placement import isolines

POLYGON = [(51.0, 4.0), (51.1, 4.0), (51.1, 4.1)]


@pytest.fixture
def csv(tmp_path, monkeypatch):
    monkeypatch.setattr(isolines, "SECONDS_BETWEEN_REQUESTS", 0)
    path = tmp_path / "aeds.csv"
    pd.DataFrame(
        {
            "Lat": ["51.10", "51.2", "51.3"],
            "Lon": ["4.1", "4.2", "4.3"],
            "WT_3m1p5": ["done", "", ""],
        }
    ).to_csv(path, index=False)
    return path


def test_requests_only_missing_polygons_and_resumes_after_an_error(csv, monkeypatch):
    body = {"isolines": [{"polygons": [{"outer": flexpolyline.encode(POLYGON)}]}]}
    success = Mock(ok=True, json=lambda: body)
    failure = Mock(ok=False, status_code=429, text="Too many requests")
    get = Mock(side_effect=[success, failure, success])
    monkeypatch.setattr(isolines.requests, "get", get)

    with pytest.raises(RuntimeError, match="429.*Too many requests"):
        isolines.fill_missing(csv, isolines.WALKING_COLUMNS, "secret")
    isolines.fill_missing(csv, isolines.WALKING_COLUMNS, "secret")

    result = pd.read_csv(csv, dtype=str)
    assert result["WT_3m1p5"].tolist() == ["done", str(POLYGON), str(POLYGON)]
    assert result["Lat"].tolist() == ["51.10", "51.2", "51.3"]
    assert [call.kwargs["params"]["origin"] for call in get.call_args_list] == [
        "51.2,4.2",
        "51.3,4.3",
        "51.3,4.3",
    ]
