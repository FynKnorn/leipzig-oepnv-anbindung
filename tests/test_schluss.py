import numpy as np
import pandas as pd

from anbindung import schluss


def test_clock_label_wraps_after_midnight():
    assert schluss.clock_label(18) == "18 Uhr"
    assert schluss.clock_label(26) == "2 Uhr"


def test_weighted_median_treats_missing_as_never():
    values = np.array([22.0, 24.0, np.nan])
    assert schluss.weighted_median(values, np.array([1.0, 1.0, 1.0])) == 24.0
    assert np.isinf(schluss.weighted_median(values, np.array([1.0, 1.0, 5.0])))


def test_closing_finds_first_slow_hour_and_recovery():
    hours = [19, 20, 21, 22, 23, 24, 25]
    zaeh = [True, False, False, True, True, False, True]
    table = pd.DataFrame({"gruppe": "Freunde", "nacht": "Sa", "von": "A", "nach": "B",
                          "stunde": hours, "zaeh": zaeh, "gewicht": 2.0})
    row = schluss.closing(table).iloc[0]
    assert (row["schluss"], row["wieder_gut"], row["gewicht"]) == (22, 24, 2.0)
