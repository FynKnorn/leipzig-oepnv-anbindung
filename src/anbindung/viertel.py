"""Kommt man nachts zu Freunden in einem anderen Viertel?

Für jedes Paar aus zwei Ortsteilen wird der Weg nachts und am Samstagnachmittag gerechnet.
Start ist der Wohnschwerpunkt eines Ortsteils: die bewohnte Zelle, die dem Mittelpunkt seines
Ausgehpotenzials (Einwohner nach Altersklasse gewichtet, config.AGE_WEIGHTS) am nächsten liegt.
Ziel sind alle bewohnten Zellen des anderen Ortsteils, gewichtet mit ihrem Ausgehpotenzial.
Nächte, Startzeiten und die Arten loszugehen (spontan, nach Fahrplan) wie in heimweg.py.
Paare, die im Schnitt weniger als HOME_MIN_WALK_MIN zu Fuß auseinanderliegen, fallen weg.
Länger als VISIT_BUDGET_MIN zählt als VISIT_BUDGET_MIN. Kommt nachts mehr als ein Viertel des
Ausgehpotenzials am Ziel nicht in dieser Zeit an, ist das Paar `gedeckelt`: Seine Minuten sind
nur eine Untergrenze, und es fehlt in den Durchschnitten.

Fährt man quer oder durch die Mitte? Die Wege selbst kennt der Rechner nicht, also ordnet die
Lage die Paare:
- "Mitte": ein Ende liegt höchstens VISIT_CENTRE_RADIUS_M vom Hauptbahnhof,
- "quer": sonst, wenn die Enden vom Hauptbahnhof aus mindestens VISIT_CROSS_ANGLE_DEG
  auseinanderliegen,
- "gleiche Seite": alle übrigen.

Verlorene Stunden je Paar: Aufschlag der Nacht in Stunden mal mögliche Freundespaare, also
Ausgehpotenzial hier mal Ausgehpotenzial dort durch das der ganzen Stadt. Das ist die Zahl der
Paare, wenn jeder einen Freund irgendwo in Leipzig hätte. Gezählt wird niemand.

    python -m anbindung.viertel     # Tabellen nach results/tables
"""

from pathlib import Path

import numpy as np
import pandas as pd

from anbindung import config, gtfs, heimweg, nightlife, reach

CENTRE_STOP = "Leipzig Hbf"


def homes(cells: pd.DataFrame, potential: np.ndarray) -> pd.DataFrame:
    """Je Ortsteil der Wohnschwerpunkt: Zeilennummer der Zelle (cell), Lage und Ausgehpotenzial."""
    cells = cells.reset_index(drop=True)
    rows = []
    for district, part in cells.groupby("district"):
        weight = potential[part.index]
        x, y = np.average(part["x"], weights=weight), np.average(part["y"], weights=weight)
        cell = int(part.index[np.hypot(part["x"] - x, part["y"] - y).to_numpy().argmin()])
        rows.append({"district": district, "cell": cell, "x": cells.at[cell, "x"],
                     "y": cells.at[cell, "y"], "potential": float(weight.sum())})
    return pd.DataFrame(rows)


def kind(home: pd.DataFrame, centre: tuple[float, float]) -> np.ndarray:
    """Je Paar [Start, Ziel]: "Mitte", "quer" oder "gleiche Seite" (siehe oben)."""
    dx, dy = home["x"].to_numpy() - centre[0], home["y"].to_numpy() - centre[1]
    near = np.hypot(dx, dy) <= config.VISIT_CENTRE_RADIUS_M
    angle = np.degrees(np.abs(np.angle(np.exp(1j * (np.arctan2(dy, dx)[:, None]
                                                     - np.arctan2(dy, dx)[None, :])))))
    return np.where(near[:, None] | near[None, :], "Mitte",
                    np.where(angle >= config.VISIT_CROSS_ANGLE_DEG, "quer", "gleiche Seite"))


def pairs(cells: pd.DataFrame, potential: np.ndarray, home: pd.DataFrame,
          times: dict[str, np.ndarray], centre: tuple[float, float]) -> pd.DataFrame:
    """Je Paar (von, nach) eine Zeile: Minuten am Tag, nachts spontan und geplant, zu Fuß und mit
    dem Rad, je gemittelt über die Zellen am Ziel nach ihrem Ausgehpotenzial."""
    district = cells["district"].to_numpy()
    kinds = kind(home, centre)
    total = potential.sum()
    rows = []
    for i, start in enumerate(home.itertuples()):
        for j, goal in enumerate(home.itertuples()):
            if i == j:
                continue
            mask = district == goal.district
            weight = potential[mask]
            row = {"von": start.district, "nach": goal.district, "art": kinds[i, j]}
            for name, values in times.items():
                row[name] = float(np.average(values[i, mask], weights=weight))
            row["freundespaare"] = start.potential * goal.potential / total
            capped = times["night"][i, mask] >= config.VISIT_BUDGET_MIN
            row["gedeckelt"] = bool(np.average(capped, weights=weight) > 0.25)
            rows.append(row)
    table = pd.DataFrame(rows)
    table = table[table["walk"] >= config.HOME_MIN_WALK_MIN]
    table = table.rename(columns={"day": "tag_min", "night": "nacht_spontan_min",
                                  "night_planned": "nacht_geplant_min", "walk": "zu_fuss_min",
                                  "bike": "rad_min"})
    table["aufschlag_nachts"] = table["nacht_spontan_min"] - table["tag_min"]
    table["nachts_wie_zu_fuss"] = table["nacht_spontan_min"] >= 0.9 * table["zu_fuss_min"]
    table["verlorene_stunden"] = table["aufschlag_nachts"].clip(lower=0) * table["freundespaare"] / 60
    columns = [c for c in table.columns if c.endswith("_min") or c in ("aufschlag_nachts",)]
    table[columns] = table[columns].round(1)
    table[["freundespaare", "verlorene_stunden"]] = table[["freundespaare", "verlorene_stunden"]].round()
    return table.sort_values("verlorene_stunden", ascending=False).reset_index(drop=True)


def by_kind(table: pd.DataFrame) -> pd.DataFrame:
    """Mitte, gleiche Seite, quer: Wie stark wächst der Weg nachts, gewichtet mit den Freundespaaren?"""
    def summary(part: pd.DataFrame) -> pd.Series:
        mean = lambda column: np.average(part[column], weights=part["freundespaare"])
        return pd.Series({"paare": len(part), "tag_min": mean("tag_min"),
                          "nacht_spontan_min": mean("nacht_spontan_min"),
                          "rad_min": mean("rad_min"), "aufschlag_nachts": mean("aufschlag_nachts"),
                          "faktor_nacht": mean("nacht_spontan_min") / mean("tag_min"),
                          "anteil_wie_zu_fuss": 100 * np.average(part["nachts_wie_zu_fuss"],
                                                                  weights=part["freundespaare"])})
    table = table[~table["gedeckelt"]]
    return table.groupby("art").apply(summary, include_groups=False).round(1).reset_index()


def by_district(table: pd.DataFrame) -> pd.DataFrame:
    """Je Ortsteil: Wie lange braucht man im Schnitt zu Freunden in anderen Ortsteilen (gewichtet
    mit den Freundespaaren), am Tag und nachts, und wie viele Stunden gehen nachts verloren?"""
    def summary(part: pd.DataFrame) -> pd.Series:
        mean = lambda column: np.average(part[column], weights=part["freundespaare"])
        return pd.Series({"tag_min": mean("tag_min"), "nacht_spontan_min": mean("nacht_spontan_min"),
                          "rad_min": mean("rad_min"), "aufschlag_nachts": mean("aufschlag_nachts"),
                          "verlorene_stunden": part["verlorene_stunden"].sum()})
    table = table[~table["gedeckelt"]]
    out = table.groupby("von").apply(summary, include_groups=False).round(1).reset_index()
    return out.rename(columns={"von": "ortsteil"}).sort_values("aufschlag_nachts", ascending=False)


def cached_times(feed: Path, net: reach.Network, home: pd.DataFrame) -> dict[str, np.ndarray]:
    """heimweg.day_and_night() für alle Wohnschwerpunkte, einmal je Fahrplanstand gerechnet
    und danach aus data/processed gelesen."""
    path = config.PROCESSED_DIR / (f"viertel_{feed.parent.name}_{config.START_STEP_MIN}min_"
                                   f"{config.VISIT_BUDGET_MIN}.npz")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        times = heimweg.day_and_night(feed, net, home["cell"].to_numpy(), config.VISIT_BUDGET_MIN)
        np.savez_compressed(path, **{k: v.astype(np.float32) for k, v in times.items()})
    with np.load(path) as stored:
        return {name: stored[name] for name in stored.files}


def main() -> None:
    feed = gtfs.latest_feed()
    net = reach.network(feed)
    cells = net.cells.reset_index(drop=True)
    potential = nightlife.potential(nightlife.age_groups(cells)).to_numpy()
    home = homes(cells, potential)
    stop = net.stops[net.stops["stop_name"] == CENTRE_STOP].iloc[0]
    table = pairs(cells, potential, home, cached_times(feed, net, home), (stop["x"], stop["y"]))
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(config.TABLES_DIR / "viertel_paare.csv", index=False)
    kinds, districts = by_kind(table), by_district(table)
    districts.to_csv(config.TABLES_DIR / "viertel_ortsteile.csv", index=False)
    print(kinds.to_string())
    print(table.head(15).to_string())
    print(districts.head(10).to_string())
    print(districts.tail(5).to_string())
    from anbindung import places, plots
    print(plots.friends_map(places.districts(), districts, kinds, table))


if __name__ == "__main__":
    main()
