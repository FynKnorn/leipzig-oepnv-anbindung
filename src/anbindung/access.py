"""Schritt 2: Wie weit ist es zu Fuß zur nächsten Abfahrt, und wie viel fährt dort?

Für jede bewohnte Zelle und jedes der drei Zeitfenster (config.TIME_WINDOWS):
- die Gehminuten zum nächsten Halt, an dem im Zeitfenster mindestens eine Fahrt abfährt,
- die Abfahrten pro Stunde an allen Halten in der Nähe (config.NEAR_STOP_MIN Gehminuten),
  alle Linien und beide Richtungen zusammen.
Daraus wird je Ortsteil ein Wert, gewichtet mit den Einwohnern.

    python -m anbindung.access     # Tabelle nach results/tables, Karte nach results/figures
"""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from anbindung import config, gtfs, places, walk


def served_stops(feed: Path, window: str) -> pd.DataFrame:
    """Die Halte um Leipzig mit mindestens einer Abfahrt im Zeitfenster und deren Anzahl."""
    day, start, end = config.TIME_WINDOWS[window]
    counts = gtfs.departures(feed, day, start, end).groupby("stop_id").size()
    stops = gtfs.masts(feed)
    stops["departures"] = stops["stop_id"].map(counts).fillna(0).astype(int)
    return stops[stops["departures"] > 0].reset_index(drop=True)


def window_hours(window: str) -> float:
    _, start, end = config.TIME_WINDOWS[window]
    lo, hi = (int(t[:2]) + int(t[3:]) / 60 for t in (start, end))
    return hi - lo


def cell_access(cells: pd.DataFrame, stops: pd.DataFrame, hours: float) -> pd.DataFrame:
    """Je Zelle: Gehminuten zum nächsten bedienten Halt und Abfahrten pro Stunde in der Nähe."""
    origins, targets = cells[["x", "y"]].to_numpy(), stops[["x", "y"]].to_numpy()
    near = walk.links(origins, targets, config.NEAR_STOP_MIN)
    near["departures"] = stops["departures"].to_numpy()[near["stop"]]
    per_hour = near.groupby("origin")["departures"].sum() / hours
    return pd.DataFrame({
        "walk_min": walk.nearest(origins, targets),
        "departures_per_hour": per_hour.reindex(range(len(cells)), fill_value=0.0).to_numpy(),
    }, index=cells.index)


def all_windows(feed: Path, cells: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Die Zellen, einmal je Zeitfenster untereinander (Spalte `window`)."""
    parts = []
    for window in config.TIME_WINDOWS:
        access = cell_access(cells, served_stops(feed, window), window_hours(window))
        parts.append(cells.join(access).assign(window=window))
    return pd.concat(parts, ignore_index=True)


def share(cells: pd.DataFrame, max_minutes: float) -> float:
    """Anteil der Einwohner (in Prozent), die höchstens so weit zur nächsten Abfahrt laufen."""
    return 100 * cells.loc[cells["walk_min"] <= max_minutes, "residents"].sum() / cells["residents"].sum()


def by_district(cells: pd.DataFrame) -> pd.DataFrame:
    """Je Ortsteil und Zeitfenster eine Zeile, deutsch beschriftet (für Tabelle und Bericht)."""
    rows = []
    for (code, name, window), group in cells.groupby(["district_code", "district", "window"],
                                                     sort=False):
        rows.append({
            "ortsteil_nr": code, "ortsteil": name, "zeitfenster": window,
            "einwohner": int(group["residents"].sum()),
            "anteil_5_gehminuten": round(share(group, config.NEAR_STOP_MIN), 1),
            "anteil_15_gehminuten": round(share(group, config.MAX_WALK_MIN), 1),
            "abfahrten_pro_stunde": round(float(np.average(group["departures_per_hour"],
                                                           weights=group["residents"])), 1),
        })
    return pd.DataFrame(rows).sort_values(["ortsteil_nr", "zeitfenster"]).reset_index(drop=True)


def main() -> None:
    from anbindung import plots  # erst hier, damit Tests ohne matplotlib-Fenster auskommen

    feed = gtfs.latest_feed()
    cells = all_windows(feed, places.cells())
    table = by_district(cells)
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(config.TABLES_DIR / "haltestellen_naehe.csv", index=False)
    print(plots.stop_access(cells, places.districts()))
    for window, group in cells.groupby("window", sort=False):
        print(f"{window}: {share(group, config.NEAR_STOP_MIN):.1f} % in 5 Gehminuten, "
              f"{share(group, config.MAX_WALK_MIN):.1f} % in 15")


if __name__ == "__main__":
    main()
