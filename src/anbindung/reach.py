"""Schritt 3: Wie lange braucht man von Tür zu Tür?

Eine Reise besteht aus Fußweg zum Halt, Warten, Fahren (mit Umsteigen) und Fußweg zum Ziel;
wenn es zu Fuß schneller geht, läuft man ganz. Start und Ziel sind bewohnte Zellen. Weil die
Reisezeit davon abhängt, wann man losgeht, wird im Zeitfenster alle config.START_STEP_MIN
Minuten gestartet. Die "übliche" Reisezeit ist der Median über diese Starts: Ein Ziel gilt als
in 30 Minuten erreichbar, wenn das bei mindestens der Hälfte der Startzeiten klappt.

    python -m anbindung.reach             # Reichweite je Ortsteil: Tabelle, Karten, Rangliste
    python -m anbindung.reach tagesgang   # dasselbe für jede Stunde von drei Tagen
"""

import sys
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from scipy import sparse
from scipy.spatial import cKDTree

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
    links = walk.links(cells[["x", "y"]].to_numpy(), xy)
    step = config.WALK_STEP_S / 60
    links["minutes"] = np.ceil(links["minutes"] / step) * step
    return Network(cells, stops, links, router.footpaths(xy))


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


# --- Alle Startpunkte auf einmal ----------------------------------------------------------------
#
# door_to_door() rechnet jede Reisezeit einzeln aus und ist für 8.351 x 8.351 Paare zu langsam.
# Für die Frage "in 30 Minuten erreichbar, ja oder nein?" geht es schneller: Ein Ziel ist
# erreichbar, wenn an einem Halt in seiner Gehweite noch genug Zeit für den Fußweg übrig ist.
# Die Fußwege sind auf 15 Sekunden gerundet, also gibt es nur 60 verschiedene Längen. Für jede
# Länge sagt eine Tabelle "Ziel liegt so weit von Halt", und eine Matrizenmultiplikation zählt
# für alle Starts und Ziele zugleich, ob es einen passenden Halt gibt.


def egress_rings(net: Network) -> list[tuple[int, sparse.csr_matrix]]:
    """Je Fußweg-Länge in Sekunden: die Tabelle [Ziel, Halt] der Paare mit genau dieser Länge."""
    seconds = np.rint(net.links["minutes"] * 60).astype(int)
    shape = (len(net.cells), len(net.stops))
    return [(int(length), sparse.csc_matrix(
        (np.ones(len(part), np.float32), (part["origin"], part["stop"])), shape=shape))
        for length, part in net.links.groupby(seconds)]


def walkable(net: Network, budget_min: float = config.TRAVEL_BUDGET_MIN) -> sparse.csr_matrix:
    """Tabelle [Ziel, Start]: Paare, die man ganz zu Fuß im Zeitbudget schafft (auch Start = Ziel)."""
    tree = cKDTree(net.cells[["x", "y"]].to_numpy())
    pairs = tree.sparse_distance_matrix(tree, walk.metres(budget_min), output_type="coo_matrix")
    return sparse.csr_matrix((np.ones(pairs.nnz, bool), (pairs.row, pairs.col)), shape=pairs.shape)


def reached_by_ride(net: Network, table: router.Timetable, rings: list, start: int,
                    budget_min: float = config.TRAVEL_BUDGET_MIN) -> np.ndarray:
    """Tabelle [Ziel, Start] (wahr/falsch): mit Bus und Bahn im Budget erreichbar bei Start um
    `start`, für alle Zellen als Start und Ziel."""
    n = len(net.cells)
    end = start + int(budget_min * 60)
    ready = router.start_table(len(net.stops), net.links, start, n)
    arrival = router.scan(table.between(start, end), ready, net.paths,
                          deadline=np.full(n, end, np.int32))
    left = end - arrival  # Sekunden, die am Halt noch übrig sind (negativ: nie angekommen)
    used = np.flatnonzero(left.max(axis=1) >= rings[0][0])  # Halte, an denen jemand ankommt
    left = left[used]
    hits = np.zeros((n, n), np.float32)
    for seconds, near in rings:
        enough = left >= seconds
        if enough.any():
            hits += near[:, used] @ enough.astype(np.float32)
    return hits > 0


def usually_reached(feed: Path, net: Network, window: str) -> np.ndarray:
    """Tabelle [Ziel, Start]: bei mehr als der Hälfte der Startzeiten erreichbar (das ist
    dasselbe wie "Median der Reisezeit höchstens 30 Minuten" in usual_minutes)."""
    table, rings, starts = window_timetable(feed, net, window), egress_rings(net), start_times(window)
    count = np.zeros((len(net.cells), len(net.cells)), np.uint8)
    for start in starts:
        count += reached_by_ride(net, table, rings, start)
    reached = count > len(starts) // 2
    rows, columns = walkable(net).nonzero()
    reached[rows, columns] = True
    return reached


def reachable_residents(feed: Path, net: Network) -> pd.DataFrame:
    """Je Zelle und Zeitfenster: Wie viele Leipziger wohnen in 30 Minuten Reichweite?
    Eine Spalte je Zeitfenster, Zeilen wie net.cells."""
    residents = net.cells["residents"].to_numpy(np.float64)
    return pd.DataFrame({window: residents @ usually_reached(feed, net, window)
                         for window in config.TIME_WINDOWS}, index=net.cells.index).round().astype(int)


def hourly_reach(feed: Path, net: Network, day) -> pd.DataFrame:
    """Der Tagesgang: erreichbare Einwohner in 30 Minuten je Zelle und Stunde eines Tages.

    Zwei Spalten je Stunde:
    - "<Stunde>_spontan": man geht los, wann man will. Ein Ziel zählt, wenn es bei mehr als der
      Hälfte der Starts der Stunde klappt.
    - "<Stunde>_geplant": man richtet sich nach dem Fahrplan. Ein Ziel zählt, wenn es bei
      mindestens einem Start der Stunde klappt.
    """
    budget = config.TRAVEL_BUDGET_MIN * 60
    table = router.timetable(gtfs.connections(feed, day, 0, 86400 + budget), net.stops["stop_id"])
    rings = egress_rings(net)
    on_foot = walkable(net).toarray()
    residents = net.cells["residents"].to_numpy(np.float64)
    minutes = range(0, 60, config.START_STEP_MIN)
    columns = {}
    for hour in range(24):
        count = np.zeros(on_foot.shape, np.uint8)
        for minute in minutes:
            count += reached_by_ride(net, table, rings, hour * 3600 + minute * 60)
        columns[f"{hour:02d}_spontan"] = residents @ ((count > len(minutes) // 2) | on_foot)
        columns[f"{hour:02d}_geplant"] = residents @ ((count > 0) | on_foot)
    return pd.DataFrame(columns, index=net.cells.index).round().astype(int)


def profile_results(feed: Path, net: Network, name: str) -> pd.DataFrame:
    """hourly_reach() für einen Tag aus config.PROFILE_DAYS, nur einmal je Fahrplanstand gerechnet."""
    path = config.PROCESSED_DIR / (f"tagesgang_{feed.parent.name}_{name.lower()}"
                                   f"_{config.START_STEP_MIN}min.parquet")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        hourly_reach(feed, net, config.PROFILE_DAYS[name]).to_parquet(path, compression="zstd")
    return pd.read_parquet(path)


def profile_tables(feed: Path, net: Network) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Der Tagesgang als zwei Tabellen: stadtweit (tag, stunde, spontan, geplant, zu_fuss) und
    je Ortsteil (dazu ortsteil_nr und ortsteil). Werte: erreichbare Einwohner in 30 Minuten im
    Durchschnitt über die Einwohner; zu_fuss ist die Reichweite ganz ohne Bus und Bahn."""
    residents = net.cells["residents"].to_numpy(np.float64)
    on_foot = pd.Series(walkable(net).T @ residents, index=net.cells.index)
    parts = []
    for name in config.PROFILE_DAYS:
        cells = profile_results(feed, net, name)
        for hour in range(24):
            parts.append(pd.DataFrame({
                "ortsteil_nr": net.cells["district_code"], "ortsteil": net.cells["district"],
                "tag": name, "stunde": hour, "residents": residents,
                "spontan": cells[f"{hour:02d}_spontan"], "geplant": cells[f"{hour:02d}_geplant"],
                "zu_fuss": on_foot}))
    long = pd.concat(parts, ignore_index=True)
    values = ["spontan", "geplant", "zu_fuss"]
    long[values] = long[values].mul(long["residents"], axis=0)

    def mean(keys: list[str]) -> pd.DataFrame:
        sums = long.groupby(keys, sort=False)[values + ["residents"]].sum()
        return sums[values].div(sums["residents"], axis=0).round().astype(int).reset_index()

    return mean(["tag", "stunde"]), mean(["ortsteil_nr", "ortsteil", "tag", "stunde"])


def nearest_cell(net: Network, stop_name: str) -> int:
    """Die bewohnte Zelle, die einem Halt mit diesem Namen am nächsten liegt."""
    stop = net.stops[net.stops["stop_name"] == stop_name].iloc[0]
    return int(np.hypot(net.cells["x"] - stop["x"], net.cells["y"] - stop["y"]).argmin())


def cell_results(feed: Path, net: Network) -> pd.DataFrame:
    """reachable_residents(), aber nur einmal je Fahrplanstand gerechnet (dauert einige Minuten)
    und danach aus data/processed gelesen."""
    path = config.PROCESSED_DIR / f"reichweite_{feed.parent.name}_{config.START_STEP_MIN}min.parquet"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        reachable_residents(feed, net).to_parquet(path, compression="zstd")
    return pd.read_parquet(path)


def by_district(cells: pd.DataFrame, reached: pd.DataFrame) -> pd.DataFrame:
    """Je Ortsteil eine Zeile: Wie viele Leipziger erreicht ein Einwohner im Schnitt in
    30 Minuten? Gewichtet mit den Einwohnern der Zellen, deutsch beschriftet, mit Rang."""
    windows = list(reached.columns)
    weighted = reached.mul(cells["residents"], axis=0)
    groups = [cells["district_code"], cells["district"]]
    table = weighted.groupby(groups).sum().div(cells.groupby(groups)["residents"].sum(), axis=0)
    table = table.round().astype(int).reset_index()
    table.insert(2, "einwohner", cells.groupby(groups)["residents"].sum().to_numpy())
    table = table.rename(columns={"district_code": "ortsteil_nr", "district": "ortsteil",
                                  **{w: f"erreichbar_{w.lower()}" for w in windows}})
    day, night = (table[f"erreichbar_{w}"] for w in ("tagsüber", "nachts"))
    table["nachts_in_prozent_vom_tag"] = (100 * night / day).round(1)
    table["rang_tagsüber"] = day.rank(ascending=False, method="min").astype(int)
    table["rang_nachts"] = night.rank(ascending=False, method="min").astype(int)
    return table.sort_values("rang_tagsüber").reset_index(drop=True)


def main() -> None:
    from anbindung import plots

    feed = gtfs.latest_feed()
    net = network(feed)
    districts = places.districts()

    reached = cell_results(feed, net)
    table = by_district(net.cells, reached)
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(config.TABLES_DIR / "reichweite.csv", index=False)
    print(plots.reach_maps(net.cells, districts, reached))
    print(plots.reach_ranking(table))
    city = reached.mul(net.cells["residents"], axis=0).sum() / net.cells["residents"].sum()
    print("Stadtweit im Schnitt erreichbar:", city.round().astype(int).to_dict())

    stop_name, label = config.EXAMPLE_START
    origin = nearest_cell(net, stop_name)
    minutes = {window: usual_minutes(feed, net, np.array([origin]), window)[0]
               for window in config.TIME_WINDOWS}
    print(plots.reach_example(net.cells, districts, origin, label, minutes))
    for window, values in minutes.items():
        count = net.cells.loc[np.isfinite(values), "residents"].sum()
        print(f"{label}, {window}: {plots.de(count)} Einwohner")


def main_profile() -> None:
    """Der Tagesgang (dauert beim ersten Mal rund eine Stunde)."""
    from anbindung import plots

    feed = gtfs.latest_feed()
    city, per_district = profile_tables(feed, network(feed))
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    city.to_csv(config.TABLES_DIR / "tagesgang_stadt.csv", index=False)
    per_district.to_csv(config.TABLES_DIR / "tagesgang_ortsteile.csv", index=False)
    print(plots.day_profile(city))


if __name__ == "__main__":
    main_profile() if "tagesgang" in sys.argv else main()
