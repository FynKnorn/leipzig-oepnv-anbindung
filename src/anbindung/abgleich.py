"""Schritt 5: Stimmt der Reisezeit-Rechner mit der offiziellen Fahrplanauskunft überein?

Für 15 Stichproben (Tag, Sonntag, zwei Nächte; Zentrum, Rand, quer durch die Stadt, S-Bahn,
Ersatzverkehr, Nachtbus) rechnet das Modell die früheste Ankunft. Dieselben Fragen wurden in
der Fahrplanauskunft des MDV gestellt (mdv.de, Verbindung suchen; betrieben von INSA, Stand
der Auskunft 9.11.2026) und die Antworten in references/abgleich.csv eingetragen.

Zwei Vergleiche:
- Halt zu Halt: Einsteigen an der Starthaltestelle, Aussteigen an der Zielhaltestelle. Das
  prüft Fahrplan, Umsteigen und Rechner. Aus der Auskunft zählt die schnellste Verbindung ohne
  Fußweg am Anfang oder Ende.
- Mit Fußwegen: Das Modell darf wie in der Tür-zu-Tür-Rechnung zu anderen Halten in der Nähe
  laufen (Luftlinie, config.MAX_WALK_MIN). Aus der Auskunft zählt die schnellste Verbindung
  überhaupt. Das prüft zusätzlich die geschätzten Fußwege.

    python -m anbindung.abgleich vorlage   # leere Liste zum Nachschlagen (überschreibt nichts)
    python -m anbindung.abgleich           # Auskunft gegen Modell, Tabelle in results/tables
"""

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from anbindung import config, gtfs, router, walk

HAND_FILE = config.PROJECT_ROOT / "references" / "abgleich.csv"
RESULT_FILE = config.TABLES_DIR / "abgleich.csv"

TUESDAY, SUNDAY = date(2026, 11, 24), date(2026, 11, 29)  # die Nacht Sa/So liegt am Sonntag

# Fenster, Tag, ab, von, nach (Namen genau wie im Fahrplan des MDV)
SAMPLES = [
    ("tagsüber", TUESDAY, "08:00", "Leipzig, Hauptbahnhof (Tram/Bus)", "Leipzig, Südplatz"),
    ("tagsüber", TUESDAY, "08:00", "Leipzig, Lausen", "Leipzig, Hauptbahnhof (Tram/Bus)"),
    ("tagsüber", TUESDAY, "08:00", "Leipzig, Grünau, Süd", "Leipzig, Paunsdorf Center"),
    ("tagsüber", TUESDAY, "08:00", "Leipzig, Engelsdorf, Kirche", "Leipzig, Augustusplatz"),
    ("tagsüber", TUESDAY, "08:00", "Leipzig, Wahren (Rathaus)", "Leipzig, S-Bahnhof Connewitz (Tram/Bus)"),
    ("tagsüber", TUESDAY, "08:00", "Leipzig, Knautkleeberg", "Leipzig, Probstheida"),
    ("tagsüber", TUESDAY, "08:00", "Leipzig Hbf", "Leipzig-Stötteritz"),
    ("Wochenende", SUNDAY, "11:00", "Leipzig, Lausen", "Leipzig, Hauptbahnhof (Tram/Bus)"),
    ("Wochenende", SUNDAY, "11:00", "Leipzig, Mockau, Post", "Leipzig, Lindenauer Markt"),
    ("Wochenende", SUNDAY, "11:00", "Leipzig, Holzhausen, Sächsisches Haus", "Leipzig, Augustusplatz"),
    ("nachts", TUESDAY, "01:30", "Leipzig, Hauptbahnhof (Tram/Bus)", "Leipzig, Grünau, Süd"),
    ("nachts", TUESDAY, "01:30", "Leipzig, Augustusplatz", "Leipzig, Paunsdorf Center"),
    ("Nacht Sa/So", SUNDAY, "01:30", "Leipzig, Hermann-Liebmann-/Eisenbahnstr.", "Leipzig, Südplatz"),
    ("Nacht Sa/So", SUNDAY, "01:30", "Leipzig, Karl-Heine-/Merseburger Str.", "Leipzig, Mockau, Post"),
    ("Nacht Sa/So", SUNDAY, "01:30", "Leipzig, Südplatz", "Leipzig, Lausen"),
]
HAND_COLUMNS = ["auskunft_abfahrt", "auskunft_ankunft", "auskunft_umstiege", "auskunft_linien",
                "auskunft_fuss_abfahrt", "auskunft_fuss_ankunft", "auskunft_fuss_linien",
                "bemerkung"]
# Für die Abfahrtszeit startet das Modell zusätzlich jede Minute bis zu 3 Stunden später und
# nimmt den spätesten Start, der noch genauso früh ankommt (so zeigt es auch die Auskunft).
LATER_STARTS = 180
MAX_RIDE_MIN = 150  # länger sucht das Modell nicht


def _hhmm(seconds: int) -> str:
    return f"{seconds // 3600 % 24:02d}:{seconds // 60 % 60:02d}"


def walk_seconds(xy: np.ndarray, station: np.ndarray, on_foot: bool) -> np.ndarray:
    """Je Mast: Sekunden zu Fuß zum nächsten Mast der Haltestelle `station` (Wahrheitswerte);
    ohne Fußwege nur die Masten der Haltestelle selbst (0), alle anderen unerreichbar."""
    if not on_foot:
        return np.where(station, 0, router.NEVER).astype(np.int64)
    distance, _ = cKDTree(xy[station]).query(xy)
    minutes = walk.minutes(distance)
    return np.where(minutes <= config.MAX_WALK_MIN, np.ceil(minutes * 60), router.NEVER).astype(np.int64)


def best_trip(table: router.Timetable, xy: np.ndarray, paths: list, t0: int,
              origin: np.ndarray, target: np.ndarray, on_foot: bool) -> tuple[str, str]:
    """Schnellste Fahrt ab t0: (Abfahrt, Ankunft) als "hh:mm", leer, wenn es keine gibt.

    Damit es nur einen Durchgang braucht, startet je eine Spalte eine Minute später.
    """
    starts = t0 + 60 * np.arange(LATER_STARTS + 1, dtype=np.int64)
    access = walk_seconds(xy, origin, on_foot)
    ready = np.minimum(access[:, None] + starts[None, :], router.NEVER).astype(np.int32)
    arrival = router.scan(table, ready, paths).astype(np.int64)
    egress = walk_seconds(xy, target, on_foot)
    best = (arrival + egress[:, None]).min(axis=0)
    if best[0] >= router.NEVER:
        return "", ""
    return _hhmm(starts[best == best[0]].max()), _hhmm(best[0])


def model_table(feed: Path | None = None) -> pd.DataFrame:
    """Die Stichproben mit den Zeiten des Modells, Halt zu Halt und mit Fußwegen."""
    feed = feed or gtfs.latest_feed()
    stops = gtfs.masts(feed)
    xy = stops[["x", "y"]].to_numpy()
    paths = router.footpaths(xy)
    rows = []
    for nr, (window, day, start, origin, target) in enumerate(SAMPLES, 1):
        masks = [(stops["stop_name"] == name).to_numpy() for name in (origin, target)]
        for name, mask in zip((origin, target), masks):
            if not mask.any():
                raise ValueError(f"Halt nicht im Fahrplan: {name}")
        t0 = gtfs.clock(start)
        hi = t0 + (LATER_STARTS + MAX_RIDE_MIN) * 60
        table = router.timetable(gtfs.connections(feed, day, t0, hi), stops["stop_id"])
        row = {"nr": nr, "fenster": window, "tag": day.strftime("%d.%m.%Y"), "ab": start,
               "von": origin, "nach": target}
        for suffix, on_foot in (("", False), ("_fuss", True)):
            depart, arrive = best_trip(table, xy, paths, t0, *masks, on_foot)
            row[f"modell{suffix}_abfahrt"], row[f"modell{suffix}_ankunft"] = depart, arrive
        rows.append(row)
    return pd.DataFrame(rows)


def template(model: pd.DataFrame) -> pd.DataFrame:
    """Leere Liste zum Nachschlagen: was man in die Auskunft eingibt, Platz für die Antwort."""
    return model[["nr", "fenster", "tag", "ab", "von", "nach"]].assign(
        **{column: "" for column in HAND_COLUMNS})


def _minutes(text: pd.Series) -> pd.Series:
    """'08:12' -> 492; leere Felder bleiben leer."""
    parts = text.fillna("").astype(str).str.extract(r"(\d{1,2}):(\d{2})").astype(float)
    return parts[0] * 60 + parts[1]


def _gap(model: pd.Series, info: pd.Series) -> pd.Series:
    """Minuten, die das Modell später ankommt als die Auskunft (über Mitternacht gerechnet)."""
    return (_minutes(model) - _minutes(info) + 12 * 60) % (24 * 60) - 12 * 60


def _verdict(gap: pd.Series) -> np.ndarray:
    """gleich (höchstens 1 Minute daneben), knapp (höchstens 5), sonst abweichend."""
    return np.select([gap.isna(), gap.abs() <= 1, gap.abs() <= 5],
                     ["offen", "gleich", "knapp"], "abweichend")


def compare(model: pd.DataFrame, hand: pd.DataFrame) -> pd.DataFrame:
    """Modell neben Auskunft, für beide Vergleiche. Gibt es in der Auskunft keine schnellere
    Verbindung mit Fußweg, ist die schnellste insgesamt die von Halt zu Halt."""
    both = model.merge(hand[["nr", *HAND_COLUMNS]].astype({"nr": int}), on="nr")
    with_walk = both["auskunft_fuss_ankunft"].fillna("").astype(str).str.len() > 0
    both["auskunft_beste_ankunft"] = both["auskunft_fuss_ankunft"].where(
        with_walk, both["auskunft_ankunft"])
    both["abweichung_min"] = _gap(both["modell_ankunft"], both["auskunft_ankunft"])
    both["abweichung_fuss_min"] = _gap(both["modell_fuss_ankunft"], both["auskunft_beste_ankunft"])
    both["urteil"] = _verdict(both["abweichung_min"])
    both["urteil_fuss"] = _verdict(both["abweichung_fuss_min"])
    return both


def main() -> None:
    model = model_table()
    if sys.argv[1:] == ["vorlage"]:
        if HAND_FILE.exists():
            sys.exit(f"{HAND_FILE} gibt es schon; nicht überschrieben.")
        HAND_FILE.parent.mkdir(exist_ok=True)
        template(model).to_csv(HAND_FILE, index=False)
        print(f"Vorlage geschrieben: {HAND_FILE}")
        return
    result = compare(model, pd.read_csv(HAND_FILE, dtype=str))
    result.to_csv(RESULT_FILE, index=False)
    columns = ["nr", "fenster", "modell_abfahrt", "modell_ankunft", "auskunft_abfahrt",
               "auskunft_ankunft", "urteil", "modell_fuss_ankunft", "auskunft_beste_ankunft",
               "abweichung_fuss_min", "urteil_fuss"]
    print(result[columns].to_string(index=False))
    for column in ("urteil", "urteil_fuss"):
        print(column, result[column].value_counts().to_dict())
    print(f"Tabelle: {RESULT_FILE}")


if __name__ == "__main__":
    main()
