# leipzig-oepnv-anbindung

*Wie gut ist welcher Leipziger Ortsteil mit Bus und Bahn angebunden?* Aus dem Soll-Fahrplan des
MDV (LVB, S-Bahn, Regionalbus) wird für jeden der 63 Ortsteile berechnet, wie weit man in
30 Minuten kommt: tagsüber, nachts und am Wochenende.

[![tests](https://github.com/FynKnorn/leipzig-oepnv-anbindung/actions/workflows/tests.yml/badge.svg)](https://github.com/FynKnorn/leipzig-oepnv-anbindung/actions/workflows/tests.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-2a78d6)
[![License: MIT](https://img.shields.io/badge/license-MIT-1baf7a)](LICENSE)

> **Stand:** Schritt 1 von 6 (November 2026). Die Fahrplandaten sind geladen und geprüft,
> Ergebnisse gibt es noch keine. Unabhängiges Studienprojekt, nicht im Auftrag der Stadt, der
> LVB oder des MDV.

<details>
<summary>English summary</summary>

How well is each of Leipzig's 63 districts connected by public transport? From the open GTFS
timetable of the regional transport association (MDV) this project computes how far you get
within 30 minutes, by day, at night and at the weekend. Status: step 1 of 6, the timetable is
downloaded and checked, no results yet. The project is written in German because it addresses
the city of Leipzig.

</details>

## Fahrplan

| Schritt | Inhalt | Stand |
|---|---|---|
| 1 | Fahrplandaten laden, lesen und prüfen (`python -m anbindung.gtfs`) | fertig |
| 2 | Ortsteile, Einwohner und Startpunkte; Fußwege zu den Halten | offen |
| 3 | Reisezeit-Rechner: Wohin kommt man von einem Punkt in 30 Minuten, mit Umsteigen? | offen |
| 4 | Kennzahlen je Ortsteil für die drei Zeitfenster, Karten und Rangliste | offen |
| 5 | Prüfung von Hand: Stichproben gegen die Fahrplanauskunft | offen |
| 6 | Bericht als PDF für Laien und interaktive Karte | offen |

## Die Daten in Zahlen

Fahrplanstand vom 11.11.2026, gültig vom 06.11.2026 bis 05.11.2027:

| | |
|---|---|
| Halte im Verbundgebiet (jeder Mast und Bahnsteig einzeln) | 19.635 |
| Linien | 733 |
| Fahrten | 97.157 |
| Zeilen in `stop_times` (eine Fahrt hält an einem Halt) | 2.053.681 |
| Halte im Rechteck um Leipzig | 2.925 |
| Fahrten durch Leipzig an einem Dienstag (17.11.2026) | 8.246 |
| davon Bus / Straßenbahn / S-Bahn / Zug | 4.477 / 3.075 / 442 / 252 |
| Halte dieser Fahrten in Leipzig | 176.817 |

## Einrichtung

```bash
conda env create -f environment.yml
conda activate leipzig-oepnv-anbindung
python -m anbindung.gtfs   # lädt den aktuellen Fahrplan (15 MB) und gibt die Kennzahlen aus
pytest
```

## Daten

| Was | Quelle | Lizenz |
|---|---|---|
| Soll-Fahrplan aller Verkehrsunternehmen im MDV-Gebiet (GTFS, mastscharf), wöchentlich aktualisiert | [Mitteldeutscher Verkehrsverbund](https://www.mdv.de/service/downloads), geladen am 11.11.2026 | CC BY 4.0 DE |

Die Daten liegen in `data/` und kommen nicht ins Repo. Der Fahrplan bleibt als ZIP gepackt, die
Tabellen werden direkt daraus gelesen. Das Open-Data-Portal der Stadt führt zwar eigene
LVB-Fahrplandaten, aber mit Stand Dezember 2022, deshalb nutzt das Projekt den MDV-Datensatz.

## Aufbau

Der Aufbau folgt [Cookiecutter Data Science](https://cookiecutter-data-science.drivendata.org/).

| Ordner | Inhalt |
|---|---|
| `src/anbindung/` | der Code als Python-Paket (`config.py` Pfade und Einstellungen, `gtfs.py` Fahrplandaten) |
| `tests/` | Tests, laufen ohne Daten und ohne Internet |
| `notebooks/` | Jupyter-Notebooks, eins pro Schritt |
| `data/` | Daten (nicht im Repo) |
| `results/` | Abbildungen und Tabellen |
