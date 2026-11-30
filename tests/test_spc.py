import numpy as np
import pandas as pd
import pytest

from src.spc import imr_limits, western_electric


def flagged(values, rule):
    """回傳觸發指定規則的位置。center=0、sigma=1，所以輸入值就是 z 值。"""
    flags = western_electric(pd.Series(values, dtype=float), center=0.0, sigma=1.0)
    return flags.index[flags[rule]].tolist()


# ---------- 管制界限 ----------

def test_imr_limits_known_values():
    lim = imr_limits(pd.Series([10.0, 12, 11, 15, 13]))
    assert np.isclose(lim["center"], 12.2)
    assert np.isclose(lim["mr_bar"], 2.25)
    assert np.isclose(lim["sigma"], 2.25 / 1.128)
    assert np.isclose(lim["ucl"], 12.2 + 3 * 2.25 / 1.128)
    assert np.isclose(lim["mr_ucl"], 3.267 * 2.25)


def test_imr_limits_mr_not_across_missing():
    lim = imr_limits(pd.Series([1.0, np.nan, 5, 6]))
    assert np.isclose(lim["mr_bar"], 1.0)
    assert np.isclose(lim["center"], 4.0)


def test_imr_limits_too_few_points():
    with pytest.raises(ValueError):
        imr_limits(pd.Series([1.0, np.nan, 2.0]))


def test_western_electric_rejects_nonpositive_sigma():
    with pytest.raises(ValueError):
        western_electric(pd.Series([1.0, 2.0]), center=0.0, sigma=0.0)


# ---------- 判異規則 ----------

@pytest.mark.parametrize(
    "values, rule, expected",
    [
        ([0.2, -0.5, 3.4], "rule1", [2]),
        ([0.0] * 5 + [-3.5], "rule1", [5]),
        ([2.4, 0.3, 2.1], "rule2", [2]),
        ([2.4, 0.3, -2.1], "rule2", []),
        ([2.4, 2.1, 0.3], "rule2", [1]),
        ([1.3, 1.5, 0.2, 1.1, 1.8], "rule3", [4]),
        ([1.3, 1.5, 0.2, 0.5, 1.8], "rule3", []),
        ([0.5] * 8, "rule4", [7]),
        ([0.5] * 7, "rule4", []),
        ([2.5, np.nan, 2.5], "rule2", [2]),
        ([0.5] * 4 + [np.nan] + [0.5] * 4, "rule4", []),
    ],
)
def test_rules(values, rule, expected):
    assert flagged(values, rule) == expected


def test_missing_point_never_flagged():
    values = [3.5, np.nan, 3.5, 2.5, np.nan, 2.5]
    flags = western_electric(pd.Series(values), center=0.0, sigma=1.0)
    assert not flags.iloc[[1, 4]].any().any()