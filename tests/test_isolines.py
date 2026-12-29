from unittest.mock import Mock

import flexpolyline
import pandas as pd
import pytest

from aed_placement import isolines


def test_fill_missing_requests_batches_and_resumes_after_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(isolines, "SECONDS_BETWEEN_REQUESTS", 0)
    path = tmp_path / "aeds.csv"
    pd.DataFrame(
        {"Lat": ["51.10", "51.2", "51.3", "51.4"], "Lon": ["4.0"] * 4, "area": ["done", "", "", ""]}
    ).to_csv(path, index=False)
    fetch = Mock(side_effect=[[[(1, 1)], [(2, 2)]], RuntimeError("quota"), [[(3, 3)]]])

    with pytest.raises(RuntimeError, match="quota"):
        isolines.fill_missing(path, "area", fetch, batch_size=2)
    isolines.fill_missing(path, "area", fetch, batch_size=2)

    result = pd.read_csv(path, dtype=str)
    assert result["area"].tolist() == ["done", "[(1, 1)]", "[(2, 2)]", "[(3, 3)]"]
    assert result["Lat"].tolist() == ["51.10", "51.2", "51.3", "51.4"]
    assert [call.args[0] for call in fetch.call_args_list] == [
        [(51.2, 4.0), (51.3, 4.0)],
        [(51.4, 4.0)],
        [(51.4, 4.0)],
    ]


def test_walking_areas_are_matched_to_locations_as_lat_lon(monkeypatch):
    monkeypatch.setenv("ORS_API_KEY", "secret")
    features = [
        {"properties": {"group_index": 1}, "geometry": {"coordinates": [[[4.2, 51.2]]]}},
        {"properties": {"group_index": 0}, "geometry": {"coordinates": [[[4.1, 51.1]]]}},
    ]
    post = Mock(return_value=Mock(ok=True, json=lambda: {"features": features}))
    monkeypatch.setattr(isolines.requests, "post", post)

    assert isolines.fetch_walking_areas([(51.1, 4.1), (51.2, 4.2)]) == [
        [(51.1, 4.1)],
        [(51.2, 4.2)],
    ]
    assert post.call_args.kwargs["json"]["locations"] == [[4.1, 51.1], [4.2, 51.2]]


def test_driving_area_and_error_without_api_key(monkeypatch):
    monkeypatch.setenv("HERE_API_KEY", "secret")
    outline = [(51.0, 4.0), (51.1, 4.0), (51.1, 4.1)]
    body = {"isolines": [{"polygons": [{"outer": flexpolyline.encode(outline)}]}]}
    success = Mock(ok=True, json=lambda: body)
    failure = Mock(ok=False, status_code=429, text="Too many requests")
    monkeypatch.setattr(isolines.requests, "get", Mock(side_effect=[success, failure]))

    assert isolines.fetch_driving_areas([(51.0, 4.0)], minutes=3) == [outline]
    with pytest.raises(RuntimeError) as error:
        isolines.fetch_driving_areas([(51.0, 4.0)], minutes=3)
    assert "429" in str(error.value) and "secret" not in str(error.value)
