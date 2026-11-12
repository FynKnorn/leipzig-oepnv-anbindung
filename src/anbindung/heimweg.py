"""Kommt man nachts aus den Ausgehvierteln nach Hause?

Für jedes Ausgehviertel (nightlife.quarters) wird der Heimweg zu jeder bewohnten Zelle
gerechnet, in den Nächten auf Samstag und auf Sonntag und zum Vergleich am Samstagnachmittag.
Fahrgäste zählt hier niemand. Der Bedarf wird stattdessen aus zwei Dingen geschätzt, die man
kennt: wie viele Nachtlokale ein Viertel hat und wie groß das Ausgehpotenzial am Ziel ist
(Einwohner, nach Altersklasse gewichtet, config.AGE_WEIGHTS).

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


def travel_times(feed: Path, net: reach.Network, origins: np.ndarray, when: tuple,
                 budget: float = config.HOME_BUDGET_MIN) -> tuple[np.ndarray, list[int]]:
    """Reisezeiten [Startzeit, Viertel, Ziel] in Minuten und die Startzeiten dazu (Sekunden);
    länger als `budget` zählt als `budget`."""
    day, first, last = when
    starts = _starts(first, last)
    table = router.timetable(
        gtfs.connections(feed, day, gtfs.clock(first), gtfs.clock(last) + budget * 60),
        net.stops["stop_id"])
    runs = [reach.door_to_door(net, table, origins, start, budget) for start in starts]
    return np.minimum(np.stack(runs), budget), starts


def spontaneous(times: np.ndarray) -> np.ndarray:
    """Losgehen, wann man will: der Median über alle Startzeiten."""
    return np.median(times, axis=0)


def planned(times: np.ndarray, hours: np.ndarray) -> np.ndarray:
    """Nach Fahrplan losgehen: je Stunde der beste Start, davon der Median über die Stunden.
    `hours` nennt zu jeder Startzeit ihre Stunde (bei mehreren Nächten: je Nacht eigene Nummern)."""
    best = [times[hours == hour].min(axis=0) for hour in np.unique(hours)]
    return np.median(np.stack(best), axis=0)


def day_and_night(feed: Path, net: reach.Network, origins: np.ndarray,
                  budget: float = config.HOME_BUDGET_MIN) -> dict[str, np.ndarray]:
    """Von den Zellen `origins` zu allen Zellen, je [Start, Ziel] in Minuten: Samstagnachmittag
    (day), nachts spontan (night) und nach Fahrplan (night_planned), zu Fuß (walk), Rad (bike)."""
    xy = net.cells[["x", "y"]].to_numpy()
    nights = [travel_times(feed, net, origins, when, budget) for when in config.HOME_NIGHTS]
    night = np.concatenate([times for times, _ in nights])
    hours = np.concatenate([100 * k + np.array(starts) // 3600 for k, (_, starts) in enumerate(nights)])
    metres = np.hypot(xy[origins, None, 0] - xy[None, :, 0], xy[origins, None, 1] - xy[None, :, 1])
    return {"day": spontaneous(travel_times(feed, net, origins, config.HOME_DAY, budget)[0]),
            "night": spontaneous(night), "night_planned": planned(night, hours),
            "walk": walk.minutes(metres),
            "bike": metres * config.WALK_DETOUR / config.BIKE_SPEED_M_PER_MIN + config.BIKE_EXTRA_MIN}


def cell_table(feed: Path, net: reach.Network, quarters: pd.DataFrame) -> pd.DataFrame:
    """Je Ausgehviertel und Zielzelle: Heimweg am Tag, nachts spontan und geplant, zu Fuß und
    mit dem Rad (alles in Minuten), dazu die Einwohner der Zelle nach Altersklasse."""
    xy = net.cells[["x", "y"]].to_numpy()
    origins = np.array([int(np.hypot(xy[:, 0] - q.x, xy[:, 1] - q.y).argmin())
                        for q in quarters.itertuples()])
    times = day_and_night(feed, net, origins)
    ages = nightlife.age_groups(net.cells).reset_index(drop=True)
    parts = []
    for k, quarter in enumerate(quarters.itertuples()):
        parts.append(pd.DataFrame({
            "quarter": quarter.quarter, "cell": np.arange(len(xy)),
            "district": net.cells["district"].to_numpy(),
            **{name: values[k] for name, values in times.items()},
        }).join(ages))
    return pd.concat(parts, ignore_index=True)


def by_district(cells: pd.DataFrame, quarters: pd.DataFrame,
                weights: dict[str, float] = config.AGE_WEIGHTS) -> pd.DataFrame:
    """Je Verbindung Ausgehviertel -> Ortsteil eine Zeile, gewichtet mit dem Ausgehpotenzial.

    `verlorene_stunden` ist das Maß für den Nachholbedarf: Aufschlag der Nacht gegenüber dem
    Tag in Minuten, mal Ausgehpotenzial am Ziel, mal Nachtlokale im Viertel, geteilt durch 60.
    Es sagt nicht, wie viele Menschen fahren, sondern wo viele fahren könnten und lange brauchen.
    """
    cells = cells.assign(potential=nightlife.potential(cells, weights))
    columns = ["day", "night", "night_planned", "walk", "bike"]
    weighted = cells[columns].mul(cells["potential"], axis=0)
    weighted[["quarter", "district"]] = cells[["quarter", "district"]]
    sums = weighted.groupby(["quarter", "district"]).sum()
    potential = cells.groupby(["quarter", "district"])["potential"].sum()
    table = sums.div(potential, axis=0).round(1)
    table.insert(0, "ausgehpotenzial", potential.round().astype(int))
    table = table.reset_index().merge(quarters[["quarter", "name", "night_venues"]], on="quarter")
    table["aufschlag_nachts"] = (table["night"] - table["day"]).round(1)
    table["nachts_wie_zu_fuss"] = table["night"] >= 0.9 * table["walk"]
    table["verlorene_stunden"] = (table["aufschlag_nachts"].clip(lower=0) * table["ausgehpotenzial"]
                                  * table["night_venues"] / 60).round().astype(int)
    table = table[table["walk"] >= config.HOME_MIN_WALK_MIN]
    table = table.rename(columns={
        "name": "ausgehviertel", "night_venues": "nachtlokale", "district": "ortsteil",
        "day": "tag_min", "night": "nacht_spontan_min", "night_planned": "nacht_geplant_min",
        "walk": "zu_fuss_min", "bike": "rad_min"})
    order = ["ausgehviertel", "nachtlokale", "ortsteil", "ausgehpotenzial", "tag_min",
             "nacht_spontan_min", "nacht_geplant_min", "zu_fuss_min", "rad_min",
             "aufschlag_nachts", "nachts_wie_zu_fuss", "verlorene_stunden"]
    return table[order].sort_values("verlorene_stunden", ascending=False).reset_index(drop=True)


def by_quarter(cells: pd.DataFrame, quarters: pd.DataFrame, limit: float = 30.0) -> pd.DataFrame:
    """Je Ausgehviertel: Welcher Anteil des Ausgehpotenzials der Stadt ist in `limit` Minuten
    zu Hause, und wie lange dauert der Heimweg im Schnitt?"""
    cells = cells.assign(potential=nightlife.potential(cells))
    rows = []
    for quarter in quarters.itertuples():
        part = cells[cells["quarter"] == quarter.quarter]
        total = part["potential"].sum()
        home = lambda column: round(100 * part.loc[part[column] <= limit, "potential"].sum() / total, 1)
        mean = lambda column: round(float(np.average(part[column], weights=part["potential"])), 1)
        rows.append({"ausgehviertel": quarter.name, "lokale": quarter.venues,
                     "nachtlokale": quarter.night_venues,
                     "anteil_tag": home("day"), "anteil_nacht_spontan": home("night"),
                     "anteil_nacht_geplant": home("night_planned"), "anteil_rad": home("bike"),
                     "anteil_zu_fuss": home("walk"), "mittel_tag_min": mean("day"),
                     "mittel_nacht_spontan_min": mean("night"),
                     "mittel_nacht_geplant_min": mean("night_planned"), "mittel_rad_min": mean("bike")})
    return pd.DataFrame(rows)


def robustness(cells: pd.DataFrame, quarters: pd.DataFrame, top: int = 15) -> pd.DataFrame:
    """Die Gegenprobe: Wie stark hängt die Rangliste an der Altersannahme?

    Je Variante aus config.AGE_VARIANTS: die Rangkorrelation (Spearman) ihrer Rangliste mit der
    Hauptrechnung über alle Verbindungen und wie viele der ersten `top` Plätze gleich bleiben.
    """
    key = ["ausgehviertel", "ortsteil"]
    main = by_district(cells, quarters).set_index(key)["verlorene_stunden"]
    rows = []
    for name, weights in config.AGE_VARIANTS.items():
        other = by_district(cells, quarters, weights).set_index(key)["verlorene_stunden"]
        both = pd.concat([main, other], axis=1, keys=["main", "other"]).dropna()
        rows.append({"variante": name,
                     "rangkorrelation": round(both["main"].rank().corr(both["other"].rank()), 3),
                     f"gleiche_unter_top_{top}": len(set(main.index[:top]) & set(other.index[:top])),
                     "platz_1": " → ".join(other.index[0])})
    return pd.DataFrame(rows)


def example(feed: Path, net: reach.Network, quarters: pd.DataFrame) -> Path:
    """Die Beispielkarte für die Methode: Heimweg ab config.EXAMPLE_QUARTER."""
    from anbindung import plots
    quarter = quarters[quarters["name"].str.startswith(config.EXAMPLE_QUARTER)].iloc[0]
    xy = net.cells[["x", "y"]].to_numpy()
    origin = int(np.hypot(xy[:, 0] - quarter.x, xy[:, 1] - quarter.y).argmin())
    times = day_and_night(feed, net, np.array([origin]))
    minutes = {"Samstagnachmittag": times["day"][0], "Nachts spontan": times["night"][0],
               "Nachts nach Fahrplan": times["night_planned"][0]}
    return plots.home_example(net.cells, places.districts(), origin, config.EXAMPLE_QUARTER, minutes)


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
    check = robustness(cells, quarters)
    check.to_csv(config.TABLES_DIR / "heimweg_gegenprobe.csv", index=False)
    print(summary.to_string())
    print(relations.head(15).to_string())
    print(check.to_string())
    print(plots.young_and_venues(net.cells, districts, nightlife.young(net.cells), venues, quarters))
    print(plots.night_way_home(net.cells, districts, cells, quarters))
    print(plots.home_ranking(relations))
    print(example(feed, net, quarters))


if __name__ == "__main__":
    main()
