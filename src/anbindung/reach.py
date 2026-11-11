"""Schritt 3: Wie lange braucht man von Tür zu Tür?

Eine Reise besteht aus Fußweg zum Halt, Warten, Fahren (mit Umsteigen) und Fußweg zum Ziel;
wenn es zu Fuß schneller geht, läuft man ganz. Start und Ziel sind bewohnte Zellen. Weil die
Reisezeit davon abhängt, wann man losgeht, wird im Zeitfenster alle config.START_STEP_MIN
Minuten gestartet. Die "übliche" Reisezeit ist der Median über diese Starts: Ein Ziel gilt als
in 30 Minuten erreichbar, wenn das bei mindestens der Hälfte der Startzeiten klappt.

    python -m anbindung.reach      # Beispielkarte nach results/figures
"""

from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from anbindung import config, gtfs, places, router, walk


@dataclass
class Network:
    """Alles, was sich zwischen den Zeitfenstern nicht ändert."""

    cells: gpd.GeoDataFrame
    stops: pd.DataFrame
    links: pd.DataFrame  # Zelle (origin) <-> Halt (stop) in Gehweite, mit minutes
    paths: list  # Umsteige-Fußwege zwischen Halten


def network(feed: Path, cells: gpd.GeoDataFrame | None = None) -> Network:
    cells = places.cells() if cells is None else cells
    stops = gtfs.masts(feed)
    xy = stops[["x", "y"]].to_numpy()
    return Network(cells, stops, walk.links(cells[["x", "y"]].to_numpy(), xy),
                   router.footpaths(xy))


def start_times(window: str) -> list[int]:
    """Die Startzeiten eines Zeitfensters in Sekunden seit Mitternacht."""
    _, start, end = config.TIME_WINDOWS[window]
    return list(range(gtfs.clock(start), gtfs.clock(end), config.START_STEP_MIN * 60))


def window_timetable(feed: Path, net: Network, window: str) -> router.Timetable:
    """Alle Verbindungen, die für Starts im Zeitfenster in Frage kommen."""
    day, start, end = config.TIME_WINDOWS[window]
    hi = gtfs.clock(end) + config.TRAVEL_BUDGET_MIN * 60
    return router.timetable(gtfs.connections(feed, day, gtfs.clock(start), hi),
                            net.stops["stop_id"])


def door_to_door(net: Network, table: router.Timetable, origins: np.ndarray, start: int,
                 budget_min: float = config.TRAVEL_BUDGET_MIN) -> np.ndarray:
    """Reisezeit in Minuten von den Zellen `origins` (Zeilennummern) zu allen Zellen bei Start
    um `start`; unendlich, wenn es länger als budget_min dauert."""
    xy = net.cells[["x", "y"]].to_numpy()
    position = pd.Series(np.arange(len(origins)), index=origins)
    access = net.links[net.links["origin"].isin(origins)]
    ready = router.start_table(len(net.stops), access.assign(origin=position[access["origin"]].to_numpy()),
                               start, len(origins))
    end = start + int(budget_min * 60)
    arrival = router.scan(table.between(start, end), ready, net.paths,
                          deadline=np.full(len(origins), end, np.int32))

    # zu Fuß direkt, sonst vom Ankunftshalt weiter zu jeder Zelle in dessen Gehweite
    minutes = walk.minutes(np.hypot(xy[origins, None, 0] - xy[None, :, 0],
                                    xy[origins, None, 1] - xy[None, :, 1])).astype(np.float32)
    ride = np.where(arrival < router.NEVER, (arrival - start) / 60.0, np.inf).astype(np.float32)
    stop, cell, last_leg = (net.links[c].to_numpy() for c in ("stop", "origin", "minutes"))
    for k in range(len(origins)):
        np.minimum.at(minutes[k], cell, ride[stop, k] + last_leg)
    minutes[minutes > budget_min] = np.inf
    return minutes


def usual_minutes(feed: Path, net: Network, origins: np.ndarray, window: str) -> np.ndarray:
    """Die übliche Reisezeit [Start, Ziel]: der Median über alle Startzeiten des Zeitfensters."""
    table = window_timetable(feed, net, window)
    runs = np.stack([door_to_door(net, table, origins, start) for start in start_times(window)])
    return np.median(runs, axis=0)


def nearest_cell(net: Network, stop_name: str) -> int:
    """Die bewohnte Zelle, die einem Halt mit diesem Namen am nächsten liegt."""
    stop = net.stops[net.stops["stop_name"] == stop_name].iloc[0]
    return int(np.hypot(net.cells["x"] - stop["x"], net.cells["y"] - stop["y"]).argmin())


def main() -> None:
    from anbindung import plots

    feed = gtfs.latest_feed()
    net = network(feed)
    stop_name, label = config.EXAMPLE_START
    origin = nearest_cell(net, stop_name)
    minutes = {window: usual_minutes(feed, net, np.array([origin]), window)[0]
               for window in config.TIME_WINDOWS}
    print(plots.reach_example(net.cells, places.districts(), origin, label, minutes))
    for window, values in minutes.items():
        reached = net.cells.loc[np.isfinite(values), "residents"].sum()
        print(f"{window}: {reached:,} Einwohner in {config.TRAVEL_BUDGET_MIN} Minuten".replace(",", "."))


if __name__ == "__main__":
    main()
