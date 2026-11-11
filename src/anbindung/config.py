"""Pfade und Einstellungen, die alle Module teilen.

Jedes andere Modul holt sich Ordner und Vorgaben von hier, damit das Projekt läuft, egal aus
welchem Ordner ein Skript oder Notebook gestartet wird.
"""

from datetime import date
from pathlib import Path

# src/anbindung/config.py -> parents[2] ist der Projektordner
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"  # Downloads, wie sie ankamen (mit Datum im Ordnernamen), nie verändert
GTFS_DIR = RAW_DIR / "gtfs"  # ein Ordner pro Fahrplanstand: mdv_<Datum>/
PROCESSED_DIR = DATA_DIR / "processed"  # Tabellen, die sich jederzeit aus raw neu bauen lassen
RESULTS_DIR = PROJECT_ROOT / "results"  # Abbildungen und Tabellen für README und Bericht
FIGURES_DIR = RESULTS_DIR / "figures"

# --- Fahrplandaten ------------------------------------------------------------------------------

# Der MDV veröffentlicht den Soll-Fahrplan aller Verkehrsunternehmen im Verbundgebiet (LVB,
# S-Bahn, Regionalbus ...) im GTFS-Format, wöchentlich aktualisiert, Lizenz CC BY 4.0 DE.
# Der Link zur Datei ändert sich mit jedem Stand, deshalb wird er auf der Seite gesucht.
MDV_DOWNLOAD_PAGE = "https://www.mdv.de/service/downloads"
# "mastscharf": jeder Bahnsteig und jeder Haltestellenmast ist ein eigener Halt mit eigenen
# Koordinaten. Die zweite Fassung ("bereichsscharf") fasst sie zu einem Punkt zusammen.
MDV_GTFS_FILE = "mdv_mastscharf_gtfs.zip"

# Untersuchungsgebiet als Rechteck (Länge West, Breite Süd, Länge Ost, Breite Nord). Großzügig
# um die Stadtgrenze, die genauen Ortsteilgrenzen kommen in Schritt 2 dazu.
LEIPZIG_BBOX = (12.23, 51.23, 12.55, 51.45)

# --- Ortsteile und Einwohner --------------------------------------------------------------------

DISTRICTS_DIR = RAW_DIR / "districts"  # amtliche Grenzen der Ortsteile und Stadtbezirke
POPULATION_DIR = RAW_DIR / "population"  # Zensus-Raster, auf Leipzig zugeschnitten
TABLES_DIR = RESULTS_DIR / "tables"

# Alle Entfernungen werden in diesem Koordinatensystem gerechnet (UTM 33N, Einheit Meter)
CRS = "EPSG:25833"

# Der Dateiserver der Stadt bricht bei Pythons Standard-Kennung die Verbindung ab
USER_AGENT = "leipzig-oepnv-anbindung/0.1 (Studienprojekt)"

_GEODATA = (
    "https://static.leipzig.de/fileadmin/mediendatenbank/leipzig-de/Stadt/"
    "02.1_Dez1_Allgemeine_Verwaltung/12_Statistik_und_Wahlen/Geodaten/"
)
DISTRICT_SOURCES = {  # Ebene -> Datei, Spalte mit der Nummer, Spalte mit dem Namen
    "districts": {"url": _GEODATA + "Ortsteile_Leipzig_UTM33N.json", "code": "OT", "name": "Name"},
    "boroughs": {"url": _GEODATA + "Stadtbezirke_Leipzig_UTM33N.json", "code": "SBZ", "name": "Name"},
}
DISTRICT_LICENSE = "dl-de/by-2-0, Stadt Leipzig, Amt für Statistik und Wahlen"

# Einwohner je 100-m-Rasterzelle aus dem Zensus 2022
POPULATION_SOURCE = {
    "url": "https://www.destatis.de/static/DE/zensus/gitterdaten/Zensus2022_Bevoelkerungszahl.zip",
    "file": "Zensus2022_Bevoelkerungszahl_100m-Gitter.csv",
    "crs": "EPSG:3035",
    "license": "dl-de/by-2-0, Statistische Ämter des Bundes und der Länder, Zensus 2022",
}

# --- Zu Fuß -------------------------------------------------------------------------------------

# Fußwege werden aus der Luftlinie geschätzt: Luftlinie mal Umwegfaktor, geteilt durch das Tempo.
# Flüsse und Bahndämme, die einen Umweg erzwingen, sieht diese Schätzung nicht.
WALK_SPEED_M_PER_MIN = 80.0  # 4,8 km/h
WALK_DETOUR = 1.3
NEAR_STOP_MIN = 5.0  # "in der Nähe": höchstens 5 Gehminuten (rund 300 m Luftlinie)
MAX_WALK_MIN = 15.0  # weiter läuft in diesem Modell niemand zu einer Haltestelle
WALK_STEP_S = 15  # Fußwege von und zu Halten werden auf volle 15 Sekunden aufgerundet

# --- Umsteigen ----------------------------------------------------------------------------------

# Zwischen Ankunft und Weiterfahrt mit einer anderen Fahrt müssen mindestens MIN_CHANGE_S
# vergehen (im Fahrplan des MDV stehen für die meisten Haltestellen 2 bis 3 Minuten). Zu einem
# anderen Mast in der Nähe kommt der Fußweg dazu, plus CHANGE_BUFFER_S zum Orientieren.
MIN_CHANGE_S = 120
CHANGE_BUFFER_S = 60
TRANSFER_WALK_MIN = 5.0  # so weit läuft man beim Umsteigen höchstens zu einem anderen Mast

# --- Die drei Zeitfenster der Leitfrage ---------------------------------------------------------

# Name -> (Tag, Abfahrt von, Abfahrt bis). Ein Fenster statt einer einzelnen Uhrzeit, weil sonst
# der Zufall entscheidet, ob man die Bahn gerade noch erwischt. Die Tage liegen in einer Woche
# ohne Feiertag und ohne Schulferien in Sachsen.
TIME_WINDOWS = {
    "tagsüber": (date(2026, 11, 24), "07:00", "09:00"),  # Dienstag
    "nachts": (date(2026, 11, 24), "01:00", "03:00"),  # Nacht von Montag auf Dienstag
    "Wochenende": (date(2026, 11, 29), "10:00", "12:00"),  # Sonntag
}
TRAVEL_BUDGET_MIN = 30  # "Wie weit kommt man in 30 Minuten?"
# Die Reisezeit hängt davon ab, wann man losgeht. Deshalb wird im Zeitfenster alle START_STEP_MIN
# Minuten gestartet; die "übliche" Reisezeit zu einem Ziel ist der Median über diese Starts.
START_STEP_MIN = 5

# Beispiel für die Karte in der README: Start am Halt mit diesem Namen (genauer: an der
# bewohnten Zelle, die ihm am nächsten liegt)
EXAMPLE_START = ("Leipzig, Lausen", "Lausen (Endstelle der Linie 1)")
