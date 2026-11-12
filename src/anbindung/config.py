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
# Die Reisezeit hängt davon ab, wann man losgeht. Deshalb wird alle START_STEP_MIN Minuten
# gestartet; die "übliche" Reisezeit zu einem Ziel ist der Median über diese Starts.
# 7 Minuten, weil die Zahl zu keinem üblichen Takt passt: Bei Starts alle 5 oder 10 Minuten
# trifft man einen 10-Minuten-Takt immer in derselben Phase und misst Glück oder Pech statt des
# Durchschnitts. Probe für Dienstag 12 Uhr, erreichbare Einwohner (spontan / nach Fahrplan):
# 10 min 141.280 / 165.763, 7 min 143.151 / 212.918, 5 min 128.142 / 194.833,
# 3 min 139.206 / 221.077.
START_STEP_MIN = 7

# --- Tagesgang ----------------------------------------------------------------------------------

# Für jede Stunde dieser Tage wird die 30-Minuten-Reichweite gerechnet, mit Starts alle
# START_STEP_MIN Minuten. Die Stunden 0 bis 4 am Samstag sind die Nacht von Freitag auf Samstag.
PROFILE_DAYS = {
    "Dienstag": date(2026, 11, 24),
    "Samstag": date(2026, 11, 28),
    "Sonntag": date(2026, 11, 29),
}

# --- Ausgehviertel und junge Leute --------------------------------------------------------------

OSM_DIR = RAW_DIR / "osm"  # Abfragen bei OpenStreetMap, mit Datum im Dateinamen
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
VENUE_KINDS = {"bar": "Bar", "pub": "Kneipe", "nightclub": "Club"}  # OSM-Schlüssel amenity

# Ein Ausgehviertel ist eine Kette von Lokalen, in der jedes höchstens QUARTER_LINK_M vom
# nächsten entfernt liegt, mit mindestens QUARTER_MIN_VENUES Lokalen.
QUARTER_LINK_M = 150
QUARTER_MIN_VENUES = 8

# Einwohner nach fünf Altersklassen je 100-m-Zelle, Zensus 2022
AGE_SOURCE = {
    "url": "https://www.destatis.de/static/DE/zensus/gitterdaten/Alter_in_5_Altersklassen.zip",
    "file": "Alter_in_5_Altersklassen/Zensus2022_Alter_in_5_Altersklassen_100m-Gitter.csv",
    "license": "dl-de/by-2-0, Statistische Ämter des Bundes und der Länder, Zensus 2022",
}
# Durchschnittsalter je 100-m-Zelle, Zensus 2022
MEAN_AGE_SOURCE = {
    "url": "https://www.destatis.de/static/DE/zensus/gitterdaten/Durchschnittsalter_in_Gitterzellen.zip",
    "file": "Zensus2022_Durchschnittsalter_100m-Gitter.csv",
    "license": "dl-de/by-2-0, Statistische Ämter des Bundes und der Länder, Zensus 2022",
}
AGE_GROUPS = {"a18bis29": "18 bis 29", "a30bis49": "30 bis 49", "a50bis64": "50 bis 64",
              "a65undaelter": "65 und älter"}  # Spalte im Zensus -> Beschriftung

# Das Ausgehpotenzial einer Zelle: ihre Einwohner, je Altersklasse gewichtet. Die Gewichte sind
# eine ANNAHME (wer ist nachts wie oft unterwegs?), keine Messung: Eine frei zugängliche
# Umfrage nach genau diesen Altersklassen gibt es nicht. Deshalb rechnet heimweg.robustness()
# die Rangliste auch mit den anderen Varianten und zeigt, wie stark sie sich ändert.
AGE_VARIANTS = {
    "gewichtet": {"a18bis29": 1.0, "a30bis49": 0.5, "a50bis64": 0.2, "a65undaelter": 0.05},
    "nur 18 bis 29": {"a18bis29": 1.0, "a30bis49": 0.0, "a50bis64": 0.0, "a65undaelter": 0.0},
    "alle 18 bis 64 gleich": {"a18bis29": 1.0, "a30bis49": 1.0, "a50bis64": 1.0, "a65undaelter": 0.0},
}
AGE_WEIGHTS = AGE_VARIANTS["gewichtet"]

# Ein Nachtlokal hat am Freitag oder Samstag bis mindestens LATE_UNTIL geöffnet
LATE_UNTIL = "01:00"

# --- Heimweg aus den Ausgehvierteln -------------------------------------------------------------

# Verglichen werden die Nächte auf Samstag und auf Sonntag mit dem Samstagnachmittag.
# (Tag, erste Startzeit, letzte Startzeit; Starts alle START_STEP_MIN Minuten)
HOME_NIGHTS = [(date(2026, 11, 28), "00:00", "04:00"), (date(2026, 11, 29), "00:00", "04:00")]
HOME_DAY = (date(2026, 11, 28), "14:00", "16:00")
HOME_BUDGET_MIN = 90  # längere Heimwege zählen als "nicht erreichbar" und gehen mit 90 ein
# Zum Vergleich: Fahrrad mit 15 km/h auf dem Umweg wie zu Fuß, plus Zeit zum Auf- und Abschließen
BIKE_SPEED_M_PER_MIN = 250.0
BIKE_EXTRA_MIN = 3.0
# Ortsteile, die im Schnitt näher als so viele Gehminuten am Ausgehviertel liegen, brauchen
# keinen Nachtverkehr und kommen nicht in die Rangliste
HOME_MIN_WALK_MIN = 25.0

# --- Viertel zu Viertel (Freunde besuchen) ------------------------------------------------------

# Ein Paar führt "durch die Mitte", wenn ein Ende höchstens so weit vom Hauptbahnhof liegt;
# sonst "quer", wenn die Enden vom Hauptbahnhof aus mindestens so weit auseinanderliegen
VISIT_CENTRE_RADIUS_M = 2000.0
VISIT_CROSS_ANGLE_DEG = 60.0
# Obergrenze der Reisezeit für die Paare (länger zählt als so lang und wird markiert)
VISIT_BUDGET_MIN = 150

# --- Wann ist Schluss? --------------------------------------------------------------------------

# Je Nacht: der Abend, an dem sie beginnt; gerechnet wird stündlich von SCHLUSS_FIRST_HOUR bis
# SCHLUSS_LAST_HOUR (Stunden nach Mitternacht des Abends, 29 = 5 Uhr am Morgen)
SCHLUSS_NIGHTS = {
    "Dienstag auf Mittwoch": date(2026, 11, 24),
    "Freitag auf Samstag": date(2026, 11, 27),
    "Samstag auf Sonntag": date(2026, 11, 28),
}
SCHLUSS_FIRST_HOUR, SCHLUSS_LAST_HOUR = 18, 29
# Eine Verbindung ist "zäh", wenn sie so viele Minuten länger dauert als am Samstagnachmittag;
# "Schluss" ist die erste Stunde ab SCHLUSS_FROM_HOUR, in der sie zäh ist
SCHLUSS_EXTRA_MIN = 10.0
SCHLUSS_FROM_HOUR = 20

# --- Was wäre, wenn: Maßnahmen im Nachtnetz -----------------------------------------------------

# Gerechnet wird die Nacht auf Sonntag (Kalendertag, erste und letzte Startzeit)
MEASURE_NIGHT = (date(2026, 11, 29), "00:00", "04:00")
MEASURE_AGENCY = "186"  # Leipziger Verkehrsbetriebe im MDV-Fahrplan
# "Linie fährt nachts weiter": je Richtung die häufigste Fahrt aus der Stunde ab
# MEASURE_TEMPLATE_HOUR (am Abend davor), stündlich wiederholt bis MEASURE_END_HOUR Uhr
MEASURE_TEMPLATE_HOUR = 23
MEASURE_END_HOUR = 5
# Linien, die nach MEASURE_ALL_NIGHT_HOUR Uhr noch fahren, gelten schon als Nachtlinien
MEASURE_ALL_NIGHT_HOUR = 2

# Beispiel für die Methode: Heimweg ab diesem Ausgehviertel (Straße wie in nightlife.quarters)
EXAMPLE_QUARTER = "Karl-Liebknecht-Straße"
