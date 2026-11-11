import numpy as np
import pandas as pd
import pytest

from anbindung import schaubilder


def test_polar_position_keeps_the_direction_and_sets_the_distance_in_minutes():
    dx, dy = np.array([3000.0, 0.0, 0.0]), np.array([4000.0, -500.0, 0.0])
    x, y = schaubilder.polar_position(dx, dy, np.array([10.0, 30.0, 0.0]))
    assert (x[0], y[0]) == pytest.approx((6.0, 8.0))  # Richtung 3:4, Länge 10 Minuten
    assert (x[1], y[1]) == pytest.approx((0.0, -30.0))  # genau im Süden
    assert (x[2], y[2]) == (0.0, 0.0)  # der Startpunkt selbst


def test_network_segments_merge_masts_and_directions(feed, monkeypatch):
    from datetime import date

    from anbindung import config
    monkeypatch.setattr(config, "LEIPZIG_BBOX", (12.23, 51.23, 12.55, 51.45))
    # die Frühfahrt A1 -> B und (in der Nacht davor) die Nachtfahrt B -> A1: dieselbe Strecke
    day = schaubilder.network_segments(feed, date(2026, 11, 24), "00:00", "09:00")
    assert day[["a", "b", "trips"]].values.tolist() == [["A", "B", 2]]  # A1 zählt als Haltestelle A
    assert day.attrs == {"trips": 2, "stations": 2}
    assert schaubilder.network_segments(feed, date(2026, 11, 24), "10:00", "11:00").empty


def test_line_width_grows_with_the_root_of_the_trips():
    assert schaubilder.line_width(0) == 0.25
    assert schaubilder.line_width(16) - schaubilder.line_width(4) == pytest.approx(
        2 * (schaubilder.line_width(4) - schaubilder.line_width(1)))


def test_race_routes_take_the_strongest_relation_of_each_quarter():
    relations = pd.DataFrame({"ausgehviertel": ["Karli", "Karli", "Eisi", "Karli", "Conne"],
                              "ortsteil": ["A", "B", "C", "D", "E"]})
    assert schaubilder.race_routes(relations, count=2)["ortsteil"].tolist() == ["A", "C"]


def test_rank_change_compares_saturday_afternoon_with_the_night():
    rows = []
    for name, day, night in [("Zentrum", 300, 100), ("Rand", 50, 5), ("Nachtviertel", 100, 200)]:
        rows += [{"ortsteil": name, "tag": "Samstag", "stunde": 13, "geplant": day},
                 {"ortsteil": name, "tag": "Sonntag", "stunde": 2, "geplant": night},
                 {"ortsteil": name, "tag": "Sonntag", "stunde": 13, "geplant": 999}]  # zählt nicht
    table = schaubilder.rank_change(pd.DataFrame(rows)).set_index("ortsteil")
    assert table["rang_tag"].to_dict() == {"Zentrum": 1, "Nachtviertel": 2, "Rand": 3}
    assert table["wechsel"].to_dict() == {"Zentrum": -1, "Nachtviertel": 1, "Rand": 0}


def profile(rows):
    return pd.DataFrame(rows, columns=["ortsteil", "tag", "stunde", "spontan", "geplant", "zu_fuss"])


def test_pulse_table_sorts_by_the_midday_value_of_the_first_day():
    rows = [(name, "Dienstag", hour, value, value, 10)
            for name, value in [("Rand", 20), ("Zentrum", 300)] for hour in (2, 12)]
    assert schaubilder.pulse_table(profile(rows)).index.tolist() == ["Zentrum", "Rand"]


def test_quiet_hours_are_those_where_transit_adds_little_to_walking():
    rows = [("A", "Dienstag", 2, 104, 0, 100), ("B", "Dienstag", 2, 110, 0, 100),  # im Mittel +7 %
            ("A", "Dienstag", 12, 300, 0, 100), ("B", "Dienstag", 12, 150, 0, 100),
            ("A", "Samstag", 3, 100, 0, 100)]
    assert schaubilder.quiet_hours(profile(rows), "Dienstag") == [2]
