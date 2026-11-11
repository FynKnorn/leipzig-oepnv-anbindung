"""Die schnelle Rechnung für alle Startpunkte muss dasselbe sagen wie die Einzelrechnung."""

import numpy as np
import pandas as pd

from anbindung import config, reach, router, walk


def small_network():
    """Sechs Zellen an einer Straße, drei Halte, zwei Linien hintereinander (0 -> 1, 1 -> 2)."""
    cells = pd.DataFrame({"x": [0.0, 400.0, 3000.0, 3300.0, 9000.0, 20000.0], "y": 0.0,
                          "residents": [10, 20, 30, 40, 50, 60]})
    stops = pd.DataFrame({"stop_id": ["s0", "s1", "s2"], "x": [100.0, 3100.0, 9100.0], "y": 0.0})
    links = walk.links(cells[["x", "y"]].to_numpy(), stops[["x", "y"]].to_numpy())
    step = config.WALK_STEP_S / 60
    links["minutes"] = np.ceil(links["minutes"] / step) * step
    net = reach.Network(cells, stops, links, router.footpaths(stops[["x", "y"]].to_numpy()))
    rows = [(f"a{k}", "s0", "s1", 600 * k + 300, 600 * k + 600, 0) for k in range(8)]
    rows += [(f"b{k}", "s1", "s2", 900 * k + 500, 900 * k + 1100, 0) for k in range(6)]
    frame = pd.DataFrame(rows, columns=["trip_id", "from_stop", "to_stop", "departure",
                                        "arrival", "stop_sequence"])
    frame["can_board"], frame["can_alight"] = True, True
    plan = router.timetable(frame.sort_values(["departure", "trip_id"]), stops["stop_id"])
    return net, plan


def test_fast_reach_equals_door_to_door_for_every_start_and_destination():
    net, plan = small_network()
    rings, on_foot = reach.egress_rings(net), reach.walkable(net).toarray()
    everyone = np.arange(len(net.cells))
    for start in (0, 250, 700, 1500):
        slow = np.isfinite(reach.door_to_door(net, plan, everyone, start))  # [Start, Ziel]
        fast = reach.reached_by_ride(net, plan, rings, start) | on_foot  # [Ziel, Start]
        assert np.array_equal(fast.T, slow)
    assert slow[0, 3] and not slow[0, 5]  # mit der Bahn ja, die abgelegene Zelle nie


def test_by_district_weights_with_residents_and_ranks():
    cells = pd.DataFrame({"district_code": ["00", "00", "01"], "district": ["A", "A", "B"],
                          "residents": [300, 100, 50]})
    reached = pd.DataFrame({"tagsüber": [1000, 2000, 5000], "nachts": [100, 500, 0],
                            "Wochenende": [800, 800, 800]})
    table = reach.by_district(cells, reached)
    assert table["ortsteil"].tolist() == ["B", "A"]  # nach dem Wert tagsüber sortiert
    a = table[table["ortsteil"] == "A"].iloc[0]
    assert (a["einwohner"], a["erreichbar_tagsüber"], a["erreichbar_nachts"]) == (400, 1250, 200)
    assert a["nachts_in_prozent_vom_tag"] == 16.0 and a["rang_nachts"] == 1
