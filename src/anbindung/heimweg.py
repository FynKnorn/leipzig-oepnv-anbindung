"""Kommt man nachts aus den Ausgehvierteln nach Hause?

Für jedes Ausgehviertel (nightlife.quarters) wird der Heimweg zu jeder bewohnten Zelle
gerechnet, in der Nacht von Samstag auf Sonntag und zum Vergleich am Samstagnachmittag.
Fahrgäste zählt hier niemand. Der Bedarf wird stattdessen aus zwei Dingen geschätzt, die man
kennt: wie viele Lokale ein Viertel hat und wie viele 18- bis 29-Jährige am Ziel wohnen.

Zwei Arten, nachts loszugehen:
- spontan: man geht, wann man will (Median über alle Startzeiten der Nacht),
- geplant: man schaut auf den Fahrplan und geht passend zur besten Verbindung der Stunde
  (bester Start je Stunde, davon der Median über die Stunden). Das Warten im Lokal zählt nicht.

    python -m anbindung.heimweg     # Tabellen nach results/tables, Abbildungen nach results/figures
"""

from pathlib import Path

import numpy as np
import pandas as pd

from anbindung import config, gtfs, nightlife, places, reach, router, walk


def _starts(first: str, last: str) -> list[int]:
    return list(range(gtfs.clock(first), gtfs.clock(last), config.START_STEP_MIN * 60))


def travel_times(feed: Path, net: reach.Network, origins: np.ndarray, when: tuple) -> np.ndarray:
    """Reisezeiten [Startzeit, Viertel, Ziel] in Minuten; länger als HOME_BUDGET_MIN zählt als
    HOME_BUDGET_MIN."""
    day, first, last = when
    budget = config.HOME_BUDGET_MIN
    table = router.timetable(
        gtfs.connections(feed, day, gtfs.clock(first), gtfs.clock(last) + budget * 60),
        net.stops["stop_id"])
    runs = [reach.door_to_door(net, table, origins, start, budget) for start in _starts(first, last)]
    return np.minimum(np.stack(runs), budget)


def spontaneous(times: np.ndarray) -> np.ndarray:
    """Losgehen, wann man will: der Median über alle Startzeiten."""
    return np.median(times, axis=0)


def planned(times: np.ndarray) -> np.ndarray:
    """Nach Fahrplan losgehen: je Stunde der beste Start, davon der Median über die Stunden."""
    per_hour = 60 // config.START_STEP_MIN
    hours = times.reshape(-1, per_hour, *times.shape[1:])
    return np.median(hours.min(axis=1), axis=0)


def cell_table(feed: Path, net: reach.Network, quarters: pd.DataFrame) -> pd.DataFrame:
    """Je Ausgehviertel und Zielzelle: Heimweg am Tag, nachts spontan und geplant, zu Fuß und
    mit dem Rad (alles in Minuten), dazu Einwohner und junge Einwohner der Zelle."""
    xy = net.cells[["x", "y"]].to_numpy()
    origins = np.array([int(np.hypot(xy[:, 0] - q.x, xy[:, 1] - q.y).argmin())
                        for q in quarters.itertuples()])
    night = travel_times(feed, net, origins, config.HOME_NIGHT)
    day = spontaneous(travel_times(feed, net, origins, config.HOME_DAY))
    metres = np.hypot(xy[origins, None, 0] - xy[None, :, 0], xy[origins, None, 1] - xy[None, :, 1])
    young = nightlife.young(net.cells).to_numpy()
    parts = []
    for k, quarter in enumerate(quarters.itertuples()):
        parts.append(pd.DataFrame({
            "quarter": quarter.quarter, "cell": np.arange(len(xy)),
            "district": net.cells["district"].to_numpy(),
            "residents": net.cells["residents"].to_numpy(), "young": young,
            "day": day[k], "night": spontaneous(night)[k], "night_planned": planned(night)[k],
            "walk": walk.minutes(metres[k]),
            "bike": metres[k] * config.WALK_DETOUR / config.BIKE_SPEED_M_PER_MIN + config.BIKE_EXTRA_MIN,
        }))
    return pd.concat(parts, ignore_index=True)


def by_district(cells: pd.DataFrame, quarters: pd.DataFrame) -> pd.DataFrame:
    """Je Verbindung Ausgehviertel -> Ortsteil eine Zeile, gewichtet mit den jungen Einwohnern.

    `verlorene_stunden` ist das Maß für den Nachholbedarf: Aufschlag der Nacht gegenüber dem
    Tag in Minuten, mal junge Einwohner am Ziel, mal Lokale im Viertel, geteilt durch 60. Es
    sagt nicht, wie viele Menschen fahren, sondern wo viele fahren könnten und lange brauchen.
    """
    columns = ["day", "night", "night_planned", "walk", "bike"]
    weighted = cells[columns].mul(cells["young"], axis=0)
    weighted[["quarter", "district"]] = cells[["quarter", "district"]]
    sums = weighted.groupby(["quarter", "district"]).sum()
    young = cells.groupby(["quarter", "district"])["young"].sum()
    table = sums.div(young, axis=0).round(1)
    table.insert(0, "junge_einwohner", young.round().astype(int))
    table = table.reset_index().merge(quarters[["quarter", "name", "venues"]], on="quarter")
    table["aufschlag_nachts"] = (table["night"] - table["day"]).round(1)
    table["nachts_wie_zu_fuss"] = table["night"] >= 0.9 * table["walk"]
    table["verlorene_stunden"] = (table["aufschlag_nachts"].clip(lower=0) * table["junge_einwohner"]
                                  * table["venues"] / 60).round().astype(int)
    table = table[table["walk"] >= config.HOME_MIN_WALK_MIN]
    table = table.rename(columns={
        "name": "ausgehviertel", "venues": "lokale", "district": "ortsteil", "day": "tag_min",
        "night": "nacht_spontan_min", "night_planned": "nacht_geplant_min", "walk": "zu_fuss_min",
        "bike": "rad_min"})
    order = ["ausgehviertel", "lokale", "ortsteil", "junge_einwohner", "tag_min",
             "nacht_spontan_min", "nacht_geplant_min", "zu_fuss_min", "rad_min",
             "aufschlag_nachts", "nachts_wie_zu_fuss", "verlorene_stunden"]
    return table[order].sort_values("verlorene_stunden", ascending=False).reset_index(drop=True)


def by_quarter(cells: pd.DataFrame, quarters: pd.DataFrame, limit: float = 30.0) -> pd.DataFrame:
    """Je Ausgehviertel: Wie viele der jungen Leipziger sind in `limit` Minuten zu Hause?"""
    rows = []
    for quarter in quarters.itertuples():
        part = cells[cells["quarter"] == quarter.quarter]
        total = part["young"].sum()
        home = lambda column: round(100 * part.loc[part[column] <= limit, "young"].sum() / total, 1)
        mean = lambda column: round(float(np.average(part[column], weights=part["young"])), 1)
        rows.append({"ausgehviertel": quarter.name, "lokale": quarter.venues,
                     "anteil_tag": home("day"), "anteil_nacht_spontan": home("night"),
                     "anteil_nacht_geplant": home("night_planned"), "anteil_rad": home("bike"),
                     "anteil_zu_fuss": home("walk"), "mittel_tag_min": mean("day"),
                     "mittel_nacht_spontan_min": mean("night"),
                     "mittel_nacht_geplant_min": mean("night_planned"), "mittel_rad_min": mean("bike")})
    return pd.DataFrame(rows)


def main() -> None:
    from anbindung import plots

    feed = gtfs.latest_feed()
    net = reach.network(feed)
    districts = places.districts()
    venues = nightlife.venues(districts)
    quarters = nightlife.quarters(venues)
    cells = cell_table(feed, net, quarters)
    relations, summary = by_district(cells, quarters), by_quarter(cells, quarters)
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    relations.to_csv(config.TABLES_DIR / "heimweg_verbindungen.csv", index=False)
    summary.to_csv(config.TABLES_DIR / "heimweg_ausgehviertel.csv", index=False)
    print(summary.to_string())
    print(relations.head(15).to_string())
    print(plots.young_and_venues(net.cells, districts, nightlife.young(net.cells), venues, quarters))
    print(plots.night_way_home(net.cells, districts, cells, quarters))
    print(plots.home_ranking(relations))


if __name__ == "__main__":
    main()
