"""Was wäre, wenn? Maßnahmen im Nachtnetz durchgerechnet.

Der Fahrplan der Nacht auf Sonntag (config.MEASURE_NIGHT) wird um zusätzliche Fahrten ergänzt,
dann werden dieselben Wege wie in schluss.py neu gerechnet (Freunde besuchen und Heimweg aus den
Ausgehvierteln, spontan losgegangen, Median über die Starts von 0 bis 4 Uhr). Verglichen wird
mit dem echten Fahrplan, gerechnet auf genau dieselbe Weise.

Maßnahmen:
- "Nachtbusse im 30-Minuten-Takt": jede Fahrt einer N-Linie fährt 30 Minuten später noch einmal.
- "Linie X fährt nachts weiter": für jede LVB-Linie, die vor MEASURE_ALL_NIGHT_HOUR Uhr endet,
  je Richtung die häufigste Fahrt aus der Stunde ab MEASURE_TEMPLATE_HOUR Uhr, stündlich
  wiederholt nach ihrer letzten echten Fahrt bis MEASURE_END_HOUR Uhr.

Aufwand: Fahrzeugstunden, also die Summe der Fahrzeiten aller zusätzlichen Fahrten. Wirkung:
im Schnitt gesparte Minuten je Weg und Anteil der Wege, die nicht mehr zäh sind (höchstens
SCHLUSS_EXTRA_MIN länger als am Samstagnachmittag). Fahrgäste zählt niemand; gewichtet wird wie
in schluss.py.

    python -m anbindung.massnahmen            # rund 20 Minuten, Tabellen nach results/tables
    python -m anbindung.massnahmen ortsteile  # nur: wo profitieren die Menschen? (3 Minuten)
    python -m anbindung.massnahmen schaubild  # nur das Schaubild neu
"""

from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from anbindung import config, gtfs, heimweg, nightlife, places, reach, router, schluss

SORT = ["departure", "trip_id", "stop_sequence"]


def lines(feed: Path) -> pd.DataFrame:
    """Fahrt -> Linie (route), Richtung und Betreiber."""
    trips = gtfs.read_table(feed, "trips", ["route_id", "trip_id", "direction_id"])
    routes = gtfs.read_table(feed, "routes", ["route_id", "route_short_name", "agency_id"])
    return trips.merge(routes, on="route_id").rename(columns={"route_short_name": "line"})


def night_connections(feed: Path) -> pd.DataFrame:
    """Alle Verbindungen, die für Starts in der Nacht in Frage kommen (Kalendertag der Nacht)."""
    day, first, last = config.MEASURE_NIGHT
    return gtfs.connections(feed, day, gtfs.clock(first),
                            gtfs.clock(last) + config.VISIT_BUDGET_MIN * 60)


def vehicle_hours(extra: pd.DataFrame) -> float:
    """Fahrzeugstunden der zusätzlichen Fahrten: je Fahrt letzte Ankunft minus erste Abfahrt."""
    if extra.empty:
        return 0.0
    span = extra.groupby("trip_id").agg(start=("departure", "min"), end=("arrival", "max"))
    return float((span["end"] - span["start"]).sum() / 3600)


def shifted(rows: pd.DataFrame, seconds: int, tag: str) -> pd.DataFrame:
    """Dieselben Fahrten, `seconds` später, mit neuer Fahrt-Nummer."""
    out = rows.copy()
    out[["departure", "arrival"]] += seconds
    out["trip_id"] = out["trip_id"] + tag
    return out


def denser_night_buses(night: pd.DataFrame, info: pd.DataFrame) -> pd.DataFrame:
    """Jede Fahrt einer N-Linie noch einmal 30 Minuten später (nur Abfahrten bis Betriebsende)."""
    night_lines = info.loc[info["line"].str.match(r"^N\d"), "trip_id"]
    rows = night[night["trip_id"].isin(night_lines)]
    first = rows.groupby("trip_id")["departure"].transform("min")
    rows = rows[first + 1800 < config.MEASURE_END_HOUR * 3600]
    return shifted(rows, 1800, "+30")


def candidates(night: pd.DataFrame, evening: pd.DataFrame, info: pd.DataFrame,
               stop_ids: set) -> list[str]:
    """LVB-Linien mit Fahrten in der Vorlage-Stunde, die nach MEASURE_ALL_NIGHT_HOUR Uhr nicht
    mehr fahren (N-Linien und Ersatzverkehr ausgenommen)."""
    lvb = info[(info["agency_id"] == config.MEASURE_AGENCY) & info["line"].str.match(r"^\d")]
    late = night.loc[night["departure"].between(config.MEASURE_ALL_NIGHT_HOUR * 3600, 4 * 3600 - 1),
                     "trip_id"]
    running = set(lvb.loc[lvb["trip_id"].isin(late), "line"])
    inside = evening[evening["from_stop"].isin(stop_ids)]
    start = inside.groupby("trip_id")["departure"].min()
    hour = config.MEASURE_TEMPLATE_HOUR * 3600
    template = start[(start >= hour) & (start < hour + 3600)].index
    present = set(lvb.loc[lvb["trip_id"].isin(template), "line"])
    return sorted(present - running, key=lambda name: (len(name), name))


def keep_running(line: str, night: pd.DataFrame, evening: pd.DataFrame, info: pd.DataFrame
                 ) -> pd.DataFrame:
    """Die Linie fährt nachts stündlich weiter: je Richtung die häufigste Fahrt (nach erstem und
    letztem Halt) aus der Vorlage-Stunde, wiederholt nach ihrer letzten echten Fahrt."""
    trips = info[info["line"] == line]
    rows = evening[evening["trip_id"].isin(trips["trip_id"])]
    ends = rows.sort_values(["trip_id", "stop_sequence"]).groupby("trip_id").agg(
        start=("departure", "min"), first=("from_stop", "first"), last=("to_stop", "last"))
    ends = ends.join(trips.set_index("trip_id")["direction_id"])
    hour = config.MEASURE_TEMPLATE_HOUR * 3600
    ends = ends[(ends["start"] >= hour) & (ends["start"] < hour + 3600)]
    real = night[night["trip_id"].isin(trips["trip_id"])].groupby("trip_id")["departure"].min()
    real = real[real < config.MEASURE_ALL_NIGHT_HOUR * 3600]  # ohne die ersten Morgenfahrten
    last_real = real.groupby(trips.set_index("trip_id")["direction_id"].reindex(real.index)).max()
    parts = []
    for direction, group in ends.groupby("direction_id"):
        pattern = group.groupby(["first", "last"]).size().idxmax()
        trip = group[(group["first"] == pattern[0]) & (group["last"] == pattern[1])].index[0]
        template = rows[rows["trip_id"] == trip]
        start = int(group.at[trip, "start"])
        after = last_real.get(direction, -np.inf)
        for k in range(1, 24):
            new_start = start + k * 3600 - 86400  # in Sekunden des Kalendertags der Nacht
            if new_start >= config.MEASURE_END_HOUR * 3600:
                break
            if new_start > after:
                parts.append(shifted(template, k * 3600 - 86400, f"+{k}h"))
    return pd.concat(parts, ignore_index=True) if parts else night.iloc[:0]


def night_minutes(feed: Path, net: reach.Network, start: np.ndarray, night: pd.DataFrame,
                  extra: pd.DataFrame | None = None) -> np.ndarray:
    """Spontane Reisezeit [Start, Zelle] in der Nacht, mit den zusätzlichen Fahrten `extra`."""
    rows = night if extra is None or extra.empty else \
        pd.concat([night, extra], ignore_index=True).sort_values(SORT, ignore_index=True)
    table = router.timetable(rows, net.stops["stop_id"])
    budget = config.VISIT_BUDGET_MIN
    _, first, last = config.MEASURE_NIGHT
    starts = range(gtfs.clock(first), gtfs.clock(last), config.START_STEP_MIN * 60)
    runs = [reach.door_to_door(net, table, start, s, budget) for s in starts]
    return heimweg.spontaneous(np.minimum(np.stack(runs), budget))


def effect(minutes: np.ndarray, weights: np.ndarray, names: list[str], origins: pd.DataFrame,
           pairs: pd.DataFrame, district_potential: pd.Series) -> pd.DataFrame:
    """Die Nacht-Minuten je Weg als Tabelle wie in schluss.py, gefiltert und gewichtet."""
    frame = pd.DataFrame(minutes @ weights, columns=names)
    frame[["gruppe", "von"]] = origins[["gruppe", "name"]].to_numpy()
    long = frame.melt(id_vars=["gruppe", "von"], var_name="nach", value_name="minuten")
    long = long.merge(pairs, on=["gruppe", "von", "nach"])
    return schluss.with_weights(long, origins, district_potential)


def compare(base: pd.DataFrame, other: pd.DataFrame) -> dict:
    """Gesparte Minuten (gewichtet) und Anteil guter Wege, für Freunde und Heimweg."""
    out = {}
    for group, key in (("Freunde", "freunde"), ("Heimweg", "heimweg")):
        a, b = base[base["gruppe"] == group], other[other["gruppe"] == group]
        weight = a["gewicht"].to_numpy()
        out[f"{key}_gespart_min"] = float(np.average(a["minuten"].to_numpy() - b["minuten"].to_numpy(),
                                                     weights=weight))
        out[f"{key}_gut_vorher"] = 100 * float(np.average(~a["zaeh"], weights=weight))
        out[f"{key}_gut_nachher"] = 100 * float(np.average(~b["zaeh"], weights=weight))
    return out


def winners(base: pd.DataFrame, other: pd.DataFrame, top: int = 3) -> str:
    """Die Ortsteile, von denen aus Freunde-Wege im Schnitt am meisten Zeit sparen."""
    a, b = base[base["gruppe"] == "Freunde"], other[other["gruppe"] == "Freunde"]
    saved = (a["minuten"].to_numpy() - b["minuten"].to_numpy()) * a["gewicht"].to_numpy()
    per = pd.Series(saved).groupby(a["von"].to_numpy()).sum() / a.groupby("von")["gewicht"].sum()
    best = per.sort_values(ascending=False).head(top)
    return ", ".join(f"{name} ({best[name]:.0f} min)" for name in best.index if best[name] >= 0.5)


def chart() -> None:
    """Nur das Schaubild aus der gespeicherten Tabelle neu zeichnen."""
    from anbindung import plots
    print(plots.measures_chart(pd.read_csv(config.TABLES_DIR / "massnahmen.csv")))


def by_district(base: pd.DataFrame, other: pd.DataFrame) -> pd.DataFrame:
    """Wo profitieren die Menschen? Je Ortsteil die gesparten Minuten je Weg (Freunde: von dort
    los, Heimweg: dorthin nach Hause) und sein Anteil am gesamten Nutzen der Maßnahme, also an
    den gesparten Minuten mal Gewicht (Ausgehpotenzial) über alle Wege."""
    rows = {}
    for group, home in (("Freunde", "von"), ("Heimweg", "nach")):
        a, b = base[base["gruppe"] == group], other[other["gruppe"] == group]
        saved = (a["minuten"].to_numpy() - b["minuten"].to_numpy()) * a["gewicht"].to_numpy()
        where = a[home].to_numpy()
        total = pd.Series(saved).groupby(where).sum()
        rows[f"{group.lower()}_min"] = total / a.groupby(home)["gewicht"].sum()
        rows[f"{group.lower()}_anteil"] = 100 * total / saved.sum()
    out = pd.DataFrame(rows).fillna(0.0)
    out["nutzen_anteil"] = (out["freunde_anteil"] + out["heimweg_anteil"]) / 2
    return out.rename_axis("ortsteil").reset_index().sort_values("nutzen_anteil", ascending=False)


class Setup:
    """Was alle Rechnungen brauchen: Netz, Startpunkte, Gewichte, die Nacht und der Abend davor."""

    def __init__(self) -> None:
        self.feed = gtfs.latest_feed()
        self.net = reach.network(self.feed)
        cells = self.net.cells.reset_index(drop=True)
        potential = nightlife.potential(nightlife.age_groups(cells)).to_numpy()
        quarters = nightlife.quarters(nightlife.venues(places.districts()))
        self.origins = schluss.origin_table(cells, potential, quarters)
        self.district_potential = pd.Series(potential).groupby(cells["district"].to_numpy()).sum()
        self.names = sorted(cells["district"].unique())
        self.weights = schluss.district_weights(cells, potential, self.names)
        self.pairs = schluss.cached(self.feed, self.net, cells, potential, self.origins)[
            ["gruppe", "von", "nach", "tag_min", "zu_fuss_min"]].drop_duplicates(["gruppe", "von", "nach"])
        self.start = self.origins["cell"].to_numpy()
        self.info = lines(self.feed)
        self.night = night_connections(self.feed)
        evening_day = config.MEASURE_NIGHT[0] - timedelta(days=1)
        self.evening = gtfs.connections(self.feed, evening_day, config.MEASURE_TEMPLATE_HOUR * 3600,
                                        27 * 3600)

    def extra(self, name: str) -> pd.DataFrame:
        """Die zusätzlichen Fahrten einer Maßnahme, nach ihrem Namen in massnahmen.csv."""
        if name.startswith("Nachtbusse"):
            return denser_night_buses(self.night, self.info)
        return keep_running(name.split()[1], self.night, self.evening, self.info)

    def measure(self, extra: pd.DataFrame | None) -> pd.DataFrame:
        minutes = night_minutes(self.feed, self.net, self.start, self.night, extra)
        return effect(minutes, self.weights, self.names, self.origins, self.pairs, self.district_potential)


def main() -> None:
    run = Setup()
    stop_ids = set(run.net.stops["stop_id"])
    measures = {"Nachtbusse im 30-Minuten-Takt": ("Netz", denser_night_buses(run.night, run.info))}
    for line in candidates(run.night, run.evening, run.info, stop_ids):
        measures[f"Linie {line} fährt nachts stündlich weiter"] = (
            "Linie", keep_running(line, run.night, run.evening, run.info))

    base = run.measure(None)
    rows = []
    for k, (name, (kind, extra)) in enumerate(measures.items()):
        print(f"{k + 1}/{len(measures)} {name}", flush=True)
        if extra.empty:
            continue
        other = run.measure(extra)
        rows.append({"massnahme": name, "art": kind, "fahrten": extra["trip_id"].nunique(),
                     "fahrzeugstunden": round(vehicle_hours(extra), 1), **compare(base, other),
                     "gewinner": winners(base, other)})
    table = pd.DataFrame(rows)
    table["minuten_je_10_fahrzeugstunden"] = 10 * table["freunde_gespart_min"] / table["fahrzeugstunden"]
    table = table.round(2).sort_values("freunde_gespart_min", ascending=False)
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(config.TABLES_DIR / "massnahmen.csv", index=False)
    print(table.to_string())
    from anbindung import plots
    print(plots.measures_chart(table))
    districts()


def districts(top: int = 3) -> None:
    """Wo profitieren die Menschen? Für die Nachtbusse und die `top` besten Einzellinien je
    Ortsteil (rund drei Minuten; braucht massnahmen.csv)."""
    table = pd.read_csv(config.TABLES_DIR / "massnahmen.csv")
    chosen = list(table.loc[table["art"] == "Netz", "massnahme"]) + list(
        table[table["art"] == "Linie"].head(top)["massnahme"])
    run = Setup()
    base = run.measure(None)
    parts = [by_district(base, run.measure(run.extra(name))).assign(massnahme=name) for name in chosen]
    out = pd.concat(parts, ignore_index=True).round(3)
    out.to_csv(config.TABLES_DIR / "massnahmen_ortsteile.csv", index=False)
    print(out.groupby("massnahme").head(5).to_string())


if __name__ == "__main__":
    import sys
    {"schaubild": chart, "ortsteile": districts}.get(sys.argv[1] if sys.argv[1:] else "", main)()
