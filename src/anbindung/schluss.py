"""Wann ist Schluss? Ab welcher Uhrzeit wird der Weg mit Bus und Bahn zäh?

Für dieselben Wege wie in viertel.py (Freunde besuchen, von Ortsteil zu Ortsteil) und
heimweg.py (aus den Ausgehvierteln nach Hause) wird jede Stunde eines Abends und einer Nacht
gerechnet, von 18 bis 6 Uhr, in drei Nächten (config.SCHLUSS_NIGHTS). Je Stunde zählt der
Median über die Startzeiten darin, also spontan losgegangen.

Eine Verbindung ist "zäh", wenn sie mehr als SCHLUSS_EXTRA_MIN Minuten länger dauert als am
Samstagnachmittag. "Schluss" ist die erste Stunde ab SCHLUSS_FROM_HOUR Uhr, in der sie zäh ist.
Gewichtet wird wie in viertel.py (Freundespaare) und heimweg.py (Ausgehpotenzial am Ziel).

    python -m anbindung.schluss     # rund 10 Minuten beim ersten Mal, Tabellen nach results/tables
"""

from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from anbindung import config, gtfs, heimweg, nightlife, places, reach, viertel, walk

HOURS = list(range(config.SCHLUSS_FIRST_HOUR, config.SCHLUSS_LAST_HOUR + 1))


def clock_label(hour: int) -> str:
    """26 -> "2 Uhr" """
    return f"{hour % 24} Uhr"


def hourly(feed: Path, net: reach.Network, origins: np.ndarray, evening) -> np.ndarray:
    """Spontane Reisezeit [Stunde, Start, Zelle] in Minuten für jede Stunde aus HOURS."""
    out = []
    for hour in HOURS:
        day, h = evening + timedelta(days=hour // 24), hour % 24
        times, _ = heimweg.travel_times(feed, net, origins, (day, f"{h:02d}:00", f"{h + 1:02d}:00"),
                                        config.VISIT_BUDGET_MIN)
        out.append(heimweg.spontaneous(times))
    return np.stack(out)


def district_weights(cells: pd.DataFrame, potential: np.ndarray, names: list[str]) -> np.ndarray:
    """Matrix [Zelle, Ortsteil]: Anteil jeder Zelle am Ausgehpotenzial ihres Ortsteils."""
    district = cells["district"].to_numpy()
    weights = np.zeros((len(cells), len(names)))
    for k, name in enumerate(names):
        mask = district == name
        weights[mask, k] = potential[mask] / potential[mask].sum()
    return weights


def origin_table(cells: pd.DataFrame, potential: np.ndarray, quarters: pd.DataFrame) -> pd.DataFrame:
    """Die Startpunkte: Wohnschwerpunkte der Ortsteile (gruppe "Freunde") und die Ausgehviertel
    (gruppe "Heimweg"), je mit Zeile der Startzelle und Ausgehpotenzial (bei Vierteln: Nachtlokale)."""
    home = viertel.homes(cells, potential).assign(gruppe="Freunde", name=lambda t: t["district"])
    xy = cells[["x", "y"]].to_numpy()
    spots = pd.DataFrame({
        "gruppe": "Heimweg", "name": quarters["name"].to_numpy(),
        "cell": [int(np.hypot(xy[:, 0] - q.x, xy[:, 1] - q.y).argmin()) for q in quarters.itertuples()],
        "potential": quarters["night_venues"].to_numpy(dtype=float)})
    return pd.concat([home[["gruppe", "name", "cell", "potential"]], spots], ignore_index=True)


def compute(feed: Path, net: reach.Network, cells: pd.DataFrame, potential: np.ndarray,
            origins: pd.DataFrame) -> pd.DataFrame:
    """Lange Tabelle: je Nacht, Stunde, Start und Ziel-Ortsteil die Minuten, dazu Tag und Fußweg."""
    names = sorted(cells["district"].unique())
    weights = district_weights(cells, potential, names)
    start = origins["cell"].to_numpy()
    day, _ = heimweg.travel_times(feed, net, start, config.HOME_DAY, config.VISIT_BUDGET_MIN)
    xy = cells[["x", "y"]].to_numpy()
    metres = np.hypot(xy[start, None, 0] - xy[None, :, 0], xy[start, None, 1] - xy[None, :, 1])
    base = {"tag_min": heimweg.spontaneous(day) @ weights, "zu_fuss_min": walk.minutes(metres) @ weights}
    parts = []
    for night, evening in config.SCHLUSS_NIGHTS.items():
        values = hourly(feed, net, start, evening) @ weights  # [Stunde, Start, Ortsteil]
        for k, hour in enumerate(HOURS):
            frame = pd.DataFrame(values[k], columns=names)
            frame[["gruppe", "von"]] = origins[["gruppe", "name"]].to_numpy()
            long = frame.melt(id_vars=["gruppe", "von"], var_name="nach", value_name="minuten")
            parts.append(long.assign(nacht=night, stunde=hour))
    table = pd.concat(parts, ignore_index=True)
    for column, values in base.items():
        frame = pd.DataFrame(values, columns=names)
        frame[["gruppe", "von"]] = origins[["gruppe", "name"]].to_numpy()
        table = table.merge(frame.melt(id_vars=["gruppe", "von"], var_name="nach", value_name=column),
                            on=["gruppe", "von", "nach"])
    return table


def cached(feed: Path, net: reach.Network, cells: pd.DataFrame, potential: np.ndarray,
           origins: pd.DataFrame) -> pd.DataFrame:
    """compute(), einmal je Fahrplanstand gerechnet und danach aus data/processed gelesen."""
    path = config.PROCESSED_DIR / (f"schluss_{feed.parent.name}_{config.START_STEP_MIN}min_"
                                   f"{config.VISIT_BUDGET_MIN}.parquet")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        compute(feed, net, cells, potential, origins).to_parquet(path, compression="zstd")
    return pd.read_parquet(path)


def with_weights(table: pd.DataFrame, origins: pd.DataFrame, district_potential: pd.Series
                 ) -> pd.DataFrame:
    """Nur die Wege, die zählen (nicht in Gehweite, nicht am selben Ort, am Tag unter 90 Minuten),
    mit Gewicht und der Spalte `zaeh`."""
    table = table[(table["von"] != table["nach"]) & (table["zu_fuss_min"] >= config.HOME_MIN_WALK_MIN)
                  & (table["tag_min"] < 90)].copy()
    own = origins.set_index(["gruppe", "name"])["potential"]
    goal = table["nach"].map(district_potential).to_numpy()
    start = own.reindex(pd.MultiIndex.from_frame(table[["gruppe", "von"]])).to_numpy()
    friends = table["gruppe"].to_numpy() == "Freunde"
    table["gewicht"] = np.where(friends, start * goal / district_potential.sum(), goal * start)
    table["zaeh"] = table["minuten"] > table["tag_min"] + config.SCHLUSS_EXTRA_MIN
    table["wie_zu_fuss"] = table["minuten"] >= 0.9 * table["zu_fuss_min"]
    return table


def by_hour(table: pd.DataFrame) -> pd.DataFrame:
    """Je Gruppe, Nacht und Stunde: Anteil der Wege (gewichtet), die noch nicht zäh sind, und
    Anteil, bei denen man zu Fuß genauso schnell wäre."""
    def summary(part: pd.DataFrame) -> pd.Series:
        share = lambda column: 100 * np.average(part[column], weights=part["gewicht"])
        return pd.Series({"anteil_noch_gut": 100 - share("zaeh"), "anteil_wie_zu_fuss": share("wie_zu_fuss"),
                          "mittel_min": np.average(part["minuten"], weights=part["gewicht"]),
                          "mittel_tag_min": np.average(part["tag_min"], weights=part["gewicht"])})
    out = table.groupby(["gruppe", "nacht", "stunde"]).apply(summary, include_groups=False)
    out = out.round(1).reset_index()
    out.insert(3, "uhrzeit", out["stunde"].map(clock_label))
    return out


def closing(table: pd.DataFrame) -> pd.DataFrame:
    """Je Weg und Nacht die Schluss-Stunde (erste Stunde ab SCHLUSS_FROM_HOUR, in der er zäh ist;
    leer, wenn nie) und die Stunde, ab der er wieder gut ist."""
    late = table[table["stunde"] >= config.SCHLUSS_FROM_HOUR].sort_values("stunde")
    key = ["gruppe", "nacht", "von", "nach"]

    def find(part: pd.DataFrame) -> pd.Series:
        zaeh, hours = part["zaeh"].to_numpy(), part["stunde"].to_numpy()
        first = int(hours[zaeh.argmax()]) if zaeh.any() else np.nan
        after = hours[(hours > first) & ~zaeh] if zaeh.any() else []
        return pd.Series({"schluss": first, "wieder_gut": after[0] if len(after) else np.nan,
                          "gewicht": part["gewicht"].iloc[0]})
    return late.groupby(key).apply(find, include_groups=False).reset_index()


def weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    """Der Wert, bis zu dem die Hälfte des Gewichts reicht (fehlende Werte zählen als "nie")."""
    values = np.where(np.isnan(values), np.inf, values)
    order = np.argsort(values)
    cumulative = np.cumsum(weights[order])
    return float(values[order][np.searchsorted(cumulative, cumulative[-1] / 2)])


def closing_by_origin(ends: pd.DataFrame) -> pd.DataFrame:
    """Je Start und Nacht: Ab wann ist für die Hälfte der Wege Schluss (gewichteter Median)?"""
    rows = []
    for (group, night, origin), part in ends.groupby(["gruppe", "nacht", "von"]):
        hour = weighted_median(part["schluss"].to_numpy(float), part["gewicht"].to_numpy(float))
        rows.append({"gruppe": group, "nacht": night, "von": origin, "schluss_stunde": hour,
                     "schluss": "nie" if np.isinf(hour) else clock_label(int(hour))})
    return pd.DataFrame(rows)


def main() -> None:
    feed = gtfs.latest_feed()
    net = reach.network(feed)
    cells = net.cells.reset_index(drop=True)
    potential = nightlife.potential(nightlife.age_groups(cells)).to_numpy()
    quarters = nightlife.quarters(nightlife.venues(places.districts()))
    origins = origin_table(cells, potential, quarters)
    district_potential = pd.Series(potential).groupby(cells["district"].to_numpy()).sum()
    table = with_weights(cached(feed, net, cells, potential, origins), origins, district_potential)
    hours, ends = by_hour(table), closing(table)
    per_origin = closing_by_origin(ends)
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    hours.to_csv(config.TABLES_DIR / "schluss_stunden.csv", index=False)
    per_origin.to_csv(config.TABLES_DIR / "schluss_startpunkte.csv", index=False)
    print(hours.to_string())
    print(per_origin[per_origin["gruppe"] == "Heimweg"].to_string())
    print(per_origin[per_origin["gruppe"] == "Freunde"].groupby("nacht")["schluss"].value_counts().to_string())
    from anbindung import plots
    print(plots.closing_curve(hours))


if __name__ == "__main__":
    main()
