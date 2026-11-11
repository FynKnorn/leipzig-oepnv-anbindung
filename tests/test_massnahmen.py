import pandas as pd

from anbindung import massnahmen


def _rows(trip, start, stops=("A", "B", "C"), step=300):
    return pd.DataFrame({"trip_id": trip, "stop_sequence": range(len(stops) - 1),
                         "from_stop": list(stops[:-1]), "to_stop": list(stops[1:]),
                         "departure": [start + k * step for k in range(len(stops) - 1)],
                         "arrival": [start + (k + 1) * step for k in range(len(stops) - 1)],
                         "can_board": True, "can_alight": True})


def test_vehicle_hours_sum_trip_durations():
    extra = pd.concat([_rows("a", 0), _rows("b", 3600, step=900)])
    assert massnahmen.vehicle_hours(extra) == (600 + 1800) / 3600


def test_denser_night_buses_doubles_only_night_lines_before_closing():
    night = pd.concat([_rows("n1", 3600), _rows("n2", 4 * 3600 + 2400), _rows("t1", 3600)])
    info = pd.DataFrame({"trip_id": ["n1", "n2", "t1"], "line": ["N1", "N1", "11"]})
    extra = massnahmen.denser_night_buses(night, info)
    assert extra["trip_id"].unique().tolist() == ["n1+30"]
    assert extra["departure"].min() == 3600 + 1800


def test_keep_running_repeats_the_usual_trip_after_the_last_real_one():
    # am Abend: zwei Fahrten Richtung 0 um 23:00 und 23:30 (A -> C), eine kürzere um 23:40 (A -> B)
    evening = pd.concat([_rows("e1", 23 * 3600), _rows("e2", 23 * 3600 + 1800),
                         _rows("e3", 23 * 3600 + 2400, stops=("A", "B"))])
    # in der Nacht (Kalendertag danach) fährt die letzte echte Fahrt um 0:10
    night = _rows("r1", 600)
    info = pd.DataFrame({"trip_id": ["e1", "e2", "e3", "r1"], "line": "3", "direction_id": "0"})
    extra = massnahmen.keep_running("3", night, evening, info)
    starts = extra.groupby("trip_id")["departure"].min().sort_values().tolist()
    assert starts == [3600, 2 * 3600, 3 * 3600, 4 * 3600]  # 1, 2, 3 und 4 Uhr, Vorlage e1
