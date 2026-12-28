import pandas as pd
import pytest
from shapely import Polygon, box

from aed_placement.dashboard import holes_trace, merge_polygons, outline_trace, update_map

FAR_SQUARE = str([(5, 5), (5, 6), (6, 6), (6, 5)])
SQUARE = str([(0, 0), (0, 1), (1, 1), (1, 0)])


@pytest.mark.parametrize(
    "polygons, outlines", [([None], 0), ([SQUARE], 1), ([SQUARE, None, FAR_SQUARE], 2)]
)
def test_outlines_are_separated_by_gaps(polygons, outlines):
    trace = outline_trace(merge_polygons(pd.Series(polygons, dtype=object)), "area", "black")
    assert trace.lat.count(None) == outlines


def test_holes_are_drawn_separately_from_the_outline():
    area = Polygon(box(0, 0, 3, 3).exterior, [box(1, 1, 2, 2).exterior])
    assert set(holes_trace(area, "hole", "blue").lat) == {1, 2, None}
    assert set(outline_trace(area, "area", "black").lat) == {0, 3, None}


def test_map_with_no_layers_and_with_all_layers():
    assert len(update_map(None, "No", None, "No", "No", "No", "No").data) == 1
    figure = update_map(["MUG", "AMB", "PIT"], "Yes", "AMB", "Yes", "Yes", "Yes", "Yes")
    assert len(figure.data) == 11
