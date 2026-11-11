"""Pfade und Einstellungen, die alle Module teilen.

Jedes andere Modul holt sich Ordner und Vorgaben von hier, damit das Projekt läuft, egal aus
welchem Ordner ein Skript oder Notebook gestartet wird.
"""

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

# --- Die drei Zeitfenster der Leitfrage ---------------------------------------------------------

# Name -> (Wochentag, Abfahrt von, Abfahrt bis). Ein Fenster statt einer einzelnen Uhrzeit, weil
# sonst der Zufall entscheidet, ob man die Bahn gerade noch erwischt.
TIME_WINDOWS = {
    "tagsüber": ("Dienstag", "07:00", "09:00"),
    "nachts": ("Dienstag", "01:00", "03:00"),
    "Wochenende": ("Sonntag", "10:00", "12:00"),
}
TRAVEL_BUDGET_MIN = 30  # "Wie weit kommt man in 30 Minuten?"
