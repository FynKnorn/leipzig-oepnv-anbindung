"""Vergleich mit der Fahrplanauskunft: Minuten über Mitternacht, Urteil, Fußwege zum Halt."""

import numpy as np
import pandas as pd

from anbindung import abgleich, config, router, walk


def test_gap_counts_over_midnight():
    model = pd.Series(["00:05", "08:12", "02:50", ""])
    info = pd.Series(["23:58", "08:12", "02:52", "08:00"])
    gap = abgleich._gap(model, info)
    assert gap.iloc[:3].tolist() == [7.0, 0.0, -2.0]
    assert np.isnan(gap.iloc[3])


def test_verdict_bands():
    gap = pd.Series([0.0, -1.0, 3.0, -9.0, np.nan])
    assert abgleich._verdict(gap).tolist() == ["gleich", "gleich", "knapp", "abweichend", "offen"]


def test_walk_seconds_only_station_without_walking():
    xy = np.array([[0.0, 0.0], [100.0, 0.0], [5000.0, 0.0]])
    station = np.array([True, False, False])
    assert abgleich.walk_seconds(xy, station, on_foot=False).tolist() == [0, router.NEVER, router.NEVER]
    on_foot = abgleich.walk_seconds(xy, station, on_foot=True)
    assert on_foot[0] == 0
    assert on_foot[1] == np.ceil(walk.minutes(100.0) * 60)
    assert walk.minutes(5000.0) > config.MAX_WALK_MIN and on_foot[2] == router.NEVER


def test_compare_uses_walk_answer_when_faster():
    model = pd.DataFrame({"nr": [1, 2], "modell_ankunft": ["09:09", "04:16"],
                          "modell_fuss_ankunft": ["09:00", "02:52"]})
    hand = pd.DataFrame({"nr": ["1", "2"], "auskunft_ankunft": ["09:09", None],
                         "auskunft_fuss_ankunft": [None, "02:54"]})
    hand = hand.reindex(columns=["nr", *abgleich.HAND_COLUMNS])
    result = abgleich.compare(model, hand)
    assert result["urteil"].tolist() == ["gleich", "offen"]
    assert result["auskunft_beste_ankunft"].tolist() == ["09:09", "02:54"]
    assert result["abweichung_fuss_min"].tolist() == [-9.0, -2.0]
