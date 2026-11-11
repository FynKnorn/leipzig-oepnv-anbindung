"""Fahrplandaten des MDV laden und lesen (GTFS).

GTFS ist ein ZIP mit Texttabellen: `stops` (Halte), `routes` (Linien), `trips` (einzelne
Fahrten), `stop_times` (wann welche Fahrt an welchem Halt ist) und `calendar`/`calendar_dates`
(an welchen Tagen eine Fahrt verkehrt). Das ZIP bleibt gepackt auf der Platte, die Tabellen
werden direkt daraus gelesen.

    python -m anbindung.gtfs            # neuesten Stand laden (falls heute noch nicht geschehen)
                                        # und die Kennzahlen ausgeben
"""

import re
from functools import lru_cache
import urllib.request
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from pyproj import Transformer

from anbindung import config

WEEKDAY_COLUMNS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

# GTFS route_type -> Verkehrsmittel. Typ 1 heißt im Standard "U-Bahn"; der MDV führt darunter
# die S-Bahn Mitteldeutschland (S1 bis S9). Die erweiterten (dreistelligen) Typen sind in
# Hunderter-Gruppen sortiert und kommen hier nur vor, falls der MDV einmal umstellt.
MODES = {0: "Straßenbahn", 1: "S-Bahn", 2: "Zug", 3: "Bus", 4: "Fähre"}
EXTENDED_MODES = {1: "Zug", 2: "Bus", 4: "S-Bahn", 7: "Bus", 9: "Straßenbahn", 10: "Fähre"}


def mode_name(route_type: int) -> str:
    """Verkehrsmittel zu einem GTFS-Typ, z. B. 0 und 900 -> "Straßenbahn"."""
    if route_type < 100:
        return MODES.get(route_type, "Sonstiges")
    if route_type == 109:  # in der Gruppe "Zug" die S-Bahn
        return "S-Bahn"
    return EXTENDED_MODES.get(route_type // 100, "Sonstiges")


# --- Download -----------------------------------------------------------------------------------


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def find_download_url(html: str, filename: str = config.MDV_GTFS_FILE) -> str:
    """Den Link zur GTFS-Datei aus der Downloadseite des MDV heraussuchen."""
    for tag in re.findall(r"<a\b[^>]*>", html):
        if f'download="{filename}"' in tag:
            return re.search(r'href="([^"]+)"', tag).group(1)
    raise ValueError(f"Kein Link zu {filename} auf der Downloadseite gefunden")


def download(today: date | None = None) -> Path:
    """Den aktuellen Fahrplan nach data/raw/gtfs/mdv_<Datum>/ laden, einmal pro Tag."""
    today = today or date.today()
    target = config.GTFS_DIR / f"mdv_{today.isoformat()}" / config.MDV_GTFS_FILE
    if not target.exists():
        url = find_download_url(_fetch(config.MDV_DOWNLOAD_PAGE).decode("utf-8"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(_fetch(url))
    return target


def latest_feed() -> Path:
    """Der neueste geladene Fahrplanstand."""
    feeds = sorted(config.GTFS_DIR.glob(f"mdv_*/{config.MDV_GTFS_FILE}"))
    if not feeds:
        raise FileNotFoundError("Noch kein Fahrplan geladen: python -m anbindung.gtfs")
    return feeds[-1]


# --- Lesen --------------------------------------------------------------------------------------


def read_table(feed: Path, name: str, columns: list[str] | None = None) -> pd.DataFrame:
    """Eine Tabelle aus dem ZIP lesen, alles als Text (IDs wie "007" bleiben, wie sie sind)."""
    with zipfile.ZipFile(feed) as archive, archive.open(f"{name}.txt") as file:
        return pd.read_csv(file, dtype=str, usecols=columns, encoding="utf-8-sig")


def has_table(feed: Path, name: str) -> bool:
    with zipfile.ZipFile(feed) as archive:
        return f"{name}.txt" in archive.namelist()


def to_seconds(times: pd.Series) -> pd.Series:
    """ "25:10:00" -> 90600. GTFS zählt nach Mitternacht weiter, damit eine Nachtfahrt zu dem
    Betriebstag gehört, an dem sie begonnen hat."""
    parts = times.str.split(":", expand=True).astype(int)
    return (parts[0] * 3600 + parts[1] * 60 + parts[2]).astype("int64")


def active_services(feed: Path, day: date) -> set[str]:
    """Die service_ids, die an diesem Tag fahren.

    `calendar` nennt den Regelfall (Wochentage in einem Zeitraum), `calendar_dates` die
    Ausnahmen: 1 = fährt zusätzlich, 2 = fällt aus (Feiertage, Ferien, Baustellen).
    """
    key = day.strftime("%Y%m%d")
    services: set[str] = set()
    if has_table(feed, "calendar"):
        calendar = read_table(feed, "calendar")
        regular = (
            (calendar[WEEKDAY_COLUMNS[day.weekday()]] == "1")
            & (calendar["start_date"] <= key)
            & (calendar["end_date"] >= key)
        )
        services = set(calendar.loc[regular, "service_id"])
    if has_table(feed, "calendar_dates"):
        exceptions = read_table(feed, "calendar_dates")
        exceptions = exceptions[exceptions["date"] == key]
        services |= set(exceptions.loc[exceptions["exception_type"] == "1", "service_id"])
        services -= set(exceptions.loc[exceptions["exception_type"] == "2", "service_id"])
    return services


def validity(feed: Path) -> tuple[date, date]:
    """Erster und letzter Tag, für den der Fahrplan Fahrten enthält."""
    days: list[str] = []
    if has_table(feed, "calendar"):
        calendar = read_table(feed, "calendar")
        days += [calendar["start_date"].min(), calendar["end_date"].max()]
    if has_table(feed, "calendar_dates"):
        dates = read_table(feed, "calendar_dates")["date"]
        days += [dates.min(), dates.max()]
    return tuple(datetime.strptime(d, "%Y%m%d").date() for d in (min(days), max(days)))


def stops_in_bbox(feed: Path, bbox: tuple[float, float, float, float]) -> pd.DataFrame:
    """Die Halte im Rechteck (West, Süd, Ost, Nord), Koordinaten als Zahlen."""
    stops = read_table(feed, "stops")
    stops["stop_lat"] = stops["stop_lat"].astype(float)
    stops["stop_lon"] = stops["stop_lon"].astype(float)
    west, south, east, north = bbox
    inside = stops["stop_lon"].between(west, east) & stops["stop_lat"].between(south, north)
    return stops[inside].reset_index(drop=True)


def masts(feed: Path, bbox: tuple[float, float, float, float] = config.LEIPZIG_BBOX) -> pd.DataFrame:
    """Die Haltepunkte im Rechteck, an denen Fahrzeuge wirklich halten (Masten und Bahnsteige),
    mit Koordinaten in Metern (x, y in config.CRS).

    Die Tabelle `stops` enthält daneben Sammeleinträge für ganze Haltestellen
    (location_type 1), an denen keine Fahrt hält; sie fallen hier weg.
    """
    stops = stops_in_bbox(feed, bbox)
    stops = stops[stops["location_type"].fillna("0") == "0"].reset_index(drop=True)
    to_metres = Transformer.from_crs("EPSG:4326", config.CRS, always_xy=True)
    stops["x"], stops["y"] = to_metres.transform(stops["stop_lon"], stops["stop_lat"])
    return stops


@lru_cache(maxsize=2)
def _stop_times(feed: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Die Tabelle stop_times mit Zeiten in Sekunden (`arrival`, `departure`), sortiert nach
    Fahrt und Reihenfolge, dazu die Fahrten mit ihrer service_id. Wird je Fahrplan nur einmal
    gelesen (2 Mio. Zeilen)."""
    times = read_table(feed, "stop_times", ["trip_id", "stop_id", "stop_sequence", "pickup_type",
                                            "drop_off_type", "arrival_time", "departure_time"])
    times["stop_sequence"] = times["stop_sequence"].astype(int)
    times = times.sort_values(["trip_id", "stop_sequence"], ignore_index=True)
    times["arrival"] = to_seconds(times.pop("arrival_time"))
    times["departure"] = to_seconds(times.pop("departure_time"))
    times["can_board"] = times.pop("pickup_type").fillna("0") != "1"
    times["can_alight"] = times.pop("drop_off_type").fillna("0") != "1"
    return times, read_table(feed, "trips", ["trip_id", "service_id"])


def _on_day(feed: Path, rows: pd.DataFrame, day: date, lo: int, hi: int) -> pd.DataFrame:
    """Die Zeilen, deren Abfahrt am Kalendertag `day` zwischen lo und hi liegt (Sekunden seit
    Mitternacht, hi nicht mehr dabei). Die Zeitspalten werden auf diesen Tag umgerechnet.

    Fahrten nach Mitternacht stehen im Fahrplan des Vortags, als "25:10" statt "01:10": Für die
    Nacht von Montag auf Dienstag zählen also auch Montagsfahrten ab 24:00.
    """
    _, trips = _stop_times(feed)
    found = []
    for days_back in (0, 1):
        services = active_services(feed, day - timedelta(days=days_back))
        running = trips.loc[trips["service_id"].isin(services), "trip_id"]
        shift = days_back * 86400
        part = rows[rows["departure"].between(lo + shift, hi + shift - 1)
                    & rows["trip_id"].isin(running)].copy()
        for column in ("departure", "arrival", "next_arrival"):
            if column in part:
                part[column] -= shift
        found.append(part)
    return pd.concat(found, ignore_index=True)


def clock(text: str) -> int:
    """ "07:30" -> 27000 Sekunden seit Mitternacht."""
    return int(text[:2]) * 3600 + int(text[3:5]) * 60


def departures(feed: Path, day: date, start: str, end: str) -> pd.DataFrame:
    """Alle Abfahrten an einem Kalendertag zwischen zwei Uhrzeiten ("07:00", "09:00").

    Zurück kommen trip_id, stop_id und `time` (Sekunden seit Mitternacht dieses Tages). Der
    letzte Halt einer Fahrt und Halte nur zum Aussteigen sind keine Abfahrten.
    """
    times, _ = _stop_times(feed)
    last = times["trip_id"] != times["trip_id"].shift(-1)
    rows = times.loc[~last & times["can_board"], ["trip_id", "stop_id", "departure"]]
    found = _on_day(feed, rows, day, clock(start), clock(end))
    return found.rename(columns={"departure": "time"})


def connections(feed: Path, day: date, lo: int, hi: int) -> pd.DataFrame:
    """Alle Verbindungen eines Kalendertags, die zwischen lo und hi abfahren (Sekunden).

    Eine Verbindung ist das kleinste Stück Fahrplan: eine Fahrt fährt um `departure` an
    `from_stop` ab und kommt um `arrival` am nächsten Halt `to_stop` an, ohne Zwischenhalt.
    `can_board` und `can_alight` sagen, ob man dort ein- bzw. aussteigen darf. Sortiert nach
    Abfahrt, innerhalb einer Fahrt in Fahrtrichtung.
    """
    times, _ = _stop_times(feed)
    same_trip = (times["trip_id"] == times["trip_id"].shift(-1)).to_numpy()
    rows = pd.DataFrame({
        "trip_id": times["trip_id"], "stop_sequence": times["stop_sequence"],
        "from_stop": times["stop_id"], "to_stop": times["stop_id"].shift(-1),
        "departure": times["departure"], "next_arrival": times["arrival"].shift(-1),
        "can_board": times["can_board"], "can_alight": times["can_alight"].shift(-1),
    })[same_trip]
    found = _on_day(feed, rows, day, lo, hi).rename(columns={"next_arrival": "arrival"})
    found = found.astype({"arrival": int, "can_alight": bool})
    return found.sort_values(["departure", "trip_id", "stop_sequence"], ignore_index=True)


# --- Kennzahlen ---------------------------------------------------------------------------------


def summary(feed: Path, day: date) -> dict:
    """Wie groß ist der Fahrplan, und was davon fährt an einem Tag durch Leipzig?"""
    stops = read_table(feed, "stops", ["stop_id", "location_type"])
    stops = stops[stops["location_type"].fillna("0") == "0"]
    routes = read_table(feed, "routes", ["route_id", "route_type"])
    trips = read_table(feed, "trips", ["route_id", "service_id", "trip_id"])
    stop_times = read_table(feed, "stop_times", ["trip_id", "stop_id"])

    leipzig_stops = masts(feed)
    todays_trips = trips[trips["service_id"].isin(active_services(feed, day))]
    in_leipzig = stop_times[
        stop_times["stop_id"].isin(leipzig_stops["stop_id"])
        & stop_times["trip_id"].isin(todays_trips["trip_id"])
    ]
    leipzig_trips = todays_trips[todays_trips["trip_id"].isin(in_leipzig["trip_id"])]
    modes = leipzig_trips.merge(routes, on="route_id")["route_type"].astype(int).map(mode_name)

    first, last = validity(feed)
    return {
        "Stand": feed.parent.name.removeprefix("mdv_"),
        "gültig": f"{first:%d.%m.%Y} bis {last:%d.%m.%Y}",
        "Halte im Verbund": len(stops),
        "Linien im Verbund": len(routes),
        "Fahrten im Verbund": len(trips),
        "Halte-Zeilen (stop_times)": len(stop_times),
        "Halte in Leipzig": len(leipzig_stops),
        f"Fahrten durch Leipzig am {day:%d.%m.%Y}": len(leipzig_trips),
        f"Abfahrten in Leipzig am {day:%d.%m.%Y}": len(in_leipzig),
        "davon Fahrten je Verkehrsmittel": modes.value_counts().to_dict(),
    }


def main() -> None:
    feed = download()
    first, last = validity(feed)
    # der nächste Dienstag im Gültigkeitszeitraum als Beispiel für einen normalen Werktag
    day = next(d.date() for d in pd.date_range(max(first, date.today()), last) if d.weekday() == 1)
    for name, value in summary(feed, day).items():
        print(f"{name}: {value:,}".replace(",", ".") if isinstance(value, int) else f"{name}: {value}")


if __name__ == "__main__":
    main()
