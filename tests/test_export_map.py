import pandas as pd

from aed_placement.export_map import group_arrests, join, merge_areas


def test_merge_areas_unions_outlines_as_lon_lat():
    outlines = pd.Series(
        [
            "[(50.0, 4.0), (50.0, 4.2), (50.1, 4.2), (50.1, 4.0)]",
            "[(50.0, 4.1), (50.0, 4.3), (50.1, 4.3), (50.1, 4.1)]",
        ]
    )
    area = merge_areas(outlines)
    assert area.geom_type == "Polygon"
    assert area.bounds == (4.0, 50.0, 4.3, 50.1)


def test_group_arrests_rounds_counts_and_drops_invalid_coordinates():
    arrests = pd.DataFrame(
        {"Lat": [51.20011, 51.20022, 513.262, None], "Lon": [4.40011, 4.40022, 4.4, 4.4]}
    )
    assert group_arrests(arrests).to_dict("records") == [{"Lat": 51.2, "Lon": 4.4, "count": 2}]


def test_join_leaves_out_missing_parts():
    assert join(pd.Series(["A", "A", None]), pd.Series(["B", None, "B"])).tolist() == [
        "A, B",
        "A",
        "B",
    ]
