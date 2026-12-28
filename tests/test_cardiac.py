import pandas as pd

from aed_placement.cardiac import restore_decimal_point


def test_restore_decimal_point():
    assert restore_decimal_point(pd.Series([5085123.0]), 2).tolist() == [50.85123]
    assert restore_decimal_point(pd.Series([435123.0]), 1).tolist() == [4.35123]
