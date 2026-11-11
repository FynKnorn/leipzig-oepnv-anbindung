"""Der Reisezeit-Rechner an einem Fahrplan, den man im Kopf nachrechnen kann.

Vier Halte 0 bis 3. Linie "a" fährt 0 -> 1 -> 2, Linie "b" fährt 1 -> 3. Halt 4 liegt 100 m
neben Halt 2, von dort fährt Linie "c" zu Halt 3.
"""

import numpy as np
import pandas as pd
import pytest

from anbindung import config, router, walk

NEVER = router.NEVER
STOPS = pd.Series(["s0", "s1", "s2", "s3", "s4"])
XY = np.array([[0.0, 0.0], [5000.0, 0.0], [10000.0, 0.0], [5000.0, 5000.0], [10000.0, 100.0]])


def table(rows):
    frame = pd.DataFrame(rows, columns=["trip_id", "from_stop", "to_stop", "departure", "arrival"])
    frame["can_board"], frame["can_alight"] = True, True
    return frame


def arrivals(connections, start_stop=0, start_time=0):
    ready = np.full((len(STOPS), 1), NEVER, np.int32)
    ready[start_stop, 0] = start_time
    plan = router.timetable(connections.sort_values("departure"), STOPS)
    return router.scan(plan, ready, router.footpaths(XY))[:, 0].tolist()


LINE_A = [("a", "s0", "s1", 600, 900), ("a", "s1", "s2", 900, 1200)]


def test_riding_through_without_changing():
    assert arrivals(table(LINE_A)) == [NEVER, 900, 1200, NEVER, NEVER]


def test_too_late_at_the_stop_means_no_ride():
    assert arrivals(table(LINE_A), start_time=601) == [NEVER] * 5


def test_changing_needs_the_minimum_change_time():
    just_missed = table(LINE_A + [("b", "s1", "s3", 900 + config.MIN_CHANGE_S - 1, 2000)])
    assert arrivals(just_missed)[3] == NEVER
    caught = table(LINE_A + [("b", "s1", "s3", 900 + config.MIN_CHANGE_S, 2000)])
    assert arrivals(caught)[3] == 2000


def test_changing_at_a_mast_nearby_costs_the_walk():
    wait = max(walk.minutes(100) * 60 + config.CHANGE_BUFFER_S, config.MIN_CHANGE_S)
    caught = table(LINE_A + [("c", "s4", "s3", 1200 + int(wait), 3000)])
    assert arrivals(caught)[3] == 3000
    missed = table(LINE_A + [("c", "s4", "s3", 1200 + int(wait) - 1, 3000)])
    assert arrivals(missed)[3] == NEVER


def test_no_boarding_and_no_alighting_where_the_timetable_forbids_it():
    no_boarding = table(LINE_A)
    no_boarding.loc[0, "can_board"] = False
    assert arrivals(no_boarding) == [NEVER] * 5
    no_alighting = table(LINE_A)
    no_alighting.loc[0, "can_alight"] = False  # an Halt 1 nur Einstieg: man fährt durch bis 2
    assert arrivals(no_alighting) == [NEVER, NEVER, 1200, NEVER, NEVER]


def test_the_earlier_of_two_ways_wins_and_origins_are_independent():
    both = table(LINE_A + [("x", "s0", "s2", 700, 1000)])
    ready = np.full((len(STOPS), 2), NEVER, np.int32)
    ready[0, 0], ready[1, 1] = 0, 0  # Startpunkt 0 steht an Halt 0, Startpunkt 1 an Halt 1
    plan = router.timetable(both.sort_values("departure"), STOPS)
    result = router.scan(plan, ready, router.footpaths(XY))
    assert result[:, 0].tolist() == [NEVER, 900, 1000, NEVER, NEVER]
    assert result[:, 1].tolist() == [NEVER, NEVER, 1200, NEVER, NEVER]


def test_deadline_cuts_late_arrivals():
    ready = np.full((len(STOPS), 1), NEVER, np.int32)
    ready[0, 0] = 0
    plan = router.timetable(table(LINE_A), STOPS)
    result = router.scan(plan, ready, router.footpaths(XY), deadline=np.array([1000], np.int32))
    assert result[:, 0].tolist() == [NEVER, 900, NEVER, NEVER, NEVER]


def test_connections_leaving_the_area_are_dropped():
    plan = router.timetable(table(LINE_A + [("a", "s2", "weit_weg", 1200, 9000)]), STOPS)
    assert len(plan) == 2


def test_start_table_adds_the_walk_to_the_stop():
    links = pd.DataFrame({"origin": [0, 1], "stop": [2, 0], "minutes": [1.5, 4.0]})
    ready = router.start_table(3, links, start_time=1000, n_origins=2)
    assert ready[2, 0] == 1090 and ready[0, 1] == 1240 and ready[1, 0] == NEVER


def test_connections_from_the_feed(feed):
    from datetime import date

    from anbindung import gtfs
    found = gtfs.connections(feed, date(2026, 11, 24), 0, 86400)
    assert found[["trip_id", "from_stop", "to_stop", "departure", "arrival"]].values.tolist() == [
        ["nacht", "B", "A1", 4200, 4920],  # 25:10 am Montag ist 1:10 am Dienstag
        ["frueh", "A1", "B", 25200, 25920]]


def _reference(trips, start_stop, start_time, paths, n_stops):
    """Eine zweite, anders gebaute Rechnung zum Vergleich (Dijkstra über Halte): immer den Halt
    nehmen, an dem man am frühesten einsteigen kann, und von dort mit jeder Fahrt, die man noch
    erwischt, zu allen späteren Halten dieser Fahrt fahren."""
    import heapq
    ready, arrival = {start_stop: start_time}, {}
    queue, done = [(start_time, start_stop)], set()
    while queue:
        time, stop = heapq.heappop(queue)
        if stop in done:
            continue
        done.add(stop)
        for stops, departs, arrives in trips:
            for i in range(len(stops) - 1):
                if stops[i] != stop or departs[i] < time:
                    continue
                for j in range(i + 1, len(stops)):
                    there, at = stops[j], arrives[j]
                    arrival[there] = min(arrival.get(there, NEVER), at)
                    options = [(there, at + config.MIN_CHANGE_S)]
                    options += [(int(n), at + int(s)) for n, s in zip(*paths[there])]
                    for target, free in options:
                        if free < ready.get(target, NEVER):
                            ready[target] = free
                            heapq.heappush(queue, (free, target))
    return [arrival.get(s, NEVER) for s in range(n_stops)]


@pytest.mark.parametrize("seed", range(25))
def test_scan_agrees_with_a_reference_on_random_timetables(seed):
    rng = np.random.default_rng(seed)
    n_stops = 8
    xy = rng.uniform(0, 1500, size=(n_stops, 2))  # eng beieinander: es gibt Umsteige-Fußwege
    stop_ids = pd.Series([f"s{k}" for k in range(n_stops)])
    paths = router.footpaths(xy)
    trips, rows = [], []
    for t in range(30):
        stops = rng.permutation(n_stops)[: rng.integers(2, 6)]
        times = np.cumsum(rng.integers(30, 400, size=2 * len(stops)))
        arrives, departs = times[0::2], times[1::2]  # an jedem Halt erst an, dann ab
        trips.append((stops.tolist(), departs.tolist(), arrives.tolist()))
        rows += [(f"t{t}", f"s{stops[i]}", f"s{stops[i + 1]}", departs[i], arrives[i + 1], i)
                 for i in range(len(stops) - 1)]
    frame = pd.DataFrame(rows, columns=["trip_id", "from_stop", "to_stop", "departure",
                                        "arrival", "stop_sequence"])
    frame["can_board"], frame["can_alight"] = True, True
    plan = router.timetable(frame.sort_values(["departure", "trip_id", "stop_sequence"]), stop_ids)
    for start_stop in range(n_stops):
        ready = np.full((n_stops, 1), NEVER, np.int32)
        ready[start_stop, 0] = 200
        assert router.scan(plan, ready, paths)[:, 0].tolist() == _reference(
            trips, start_stop, 200, paths, n_stops)
