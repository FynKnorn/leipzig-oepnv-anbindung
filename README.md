# leipzig-oepnv-anbindung

*Wie gut ist welcher Leipziger Ortsteil mit Bus und Bahn angebunden?* Aus dem Soll-Fahrplan des
MDV (LVB, S-Bahn, Regionalbus) wird für jeden der 63 Ortsteile berechnet, wie weit man in
30 Minuten kommt: tagsüber, nachts und am Wochenende.

[![tests](https://github.com/FynKnorn/leipzig-oepnv-anbindung/actions/workflows/tests.yml/badge.svg)](https://github.com/FynKnorn/leipzig-oepnv-anbindung/actions/workflows/tests.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-2a78d6)
[![License: MIT](https://img.shields.io/badge/license-MIT-1baf7a)](LICENSE)

> **Stand:** Schritt 3 von 6 (November 2026). Der Reisezeit-Rechner steht und ist geprüft,
> bisher gibt es die 30-Minuten-Reichweite für einen Beispiel-Startpunkt. Die Auswertung für
> alle 63 Ortsteile folgt in Schritt 4. Unabhängiges Studienprojekt, nicht im Auftrag der Stadt, der
> LVB oder des MDV.

<details>
<summary>English summary</summary>

How well is each of Leipzig's 63 districts connected by public transport? From the open GTFS
timetable of the regional transport association (MDV) this project computes how far you get
within 30 minutes, by day, at night and at the weekend. Status: step 3 of 6. By day 90 % of residents
live within a five-minute walk of a departure, at night 70 %. The door-to-door router
(connection scan) works and is tested; results for all districts follow in step 4. The project is written in German because it addresses
the city of Leipzig.

</details>

## Fahrplan

| Schritt | Inhalt | Stand |
|---|---|---|
| 1 | Fahrplandaten laden, lesen und prüfen (`python -m anbindung.gtfs`) | fertig |
| 2 | Ortsteile, Einwohner und Startpunkte; Fußwege zu den Halten (`python -m anbindung.access`) | fertig |
| 3 | Reisezeit-Rechner: Wohin kommt man von einem Punkt in 30 Minuten, mit Umsteigen? (`python -m anbindung.reach`) | fertig |
| 4 | Kennzahlen je Ortsteil für die drei Zeitfenster, Karten und Rangliste | offen |
| 5 | Prüfung von Hand: Stichproben gegen die Fahrplanauskunft | offen |
| 6 | Bericht als PDF für Laien und interaktive Karte | offen |

## Erstes Ergebnis: der Weg zur Haltestelle

![Drei Karten von Leipzig: Fußweg von jeder bewohnten Zelle zur nächsten Abfahrt, tagsüber, nachts und am Sonntag](results/figures/weg_zur_haltestelle.png)

Startpunkte sind die 8.351 bewohnten 100-m-Zellen des Zensus 2022 (599.035 Einwohner), jede
gehört zu einem der 63 Ortsteile. Ein Halt zählt in einem Zeitfenster nur, wenn dort in den
zwei Stunden mindestens eine Fahrt abfährt.

| Zeitfenster | Halte mit Abfahrt | Abfahrten | Einwohner in 5 Gehminuten | in 15 Gehminuten |
|---|---|---|---|---|
| tagsüber (Dienstag, 7 bis 9 Uhr) | 1.782 | 19.638 | 89,9 % | 99,9 % |
| Wochenende (Sonntag, 10 bis 12 Uhr) | 1.330 | 10.047 | 84,5 % | 98,3 % |
| nachts (Dienstag, 1 bis 3 Uhr) | 625 | 1.290 | 70,0 % | 97,5 % |

- **Nachts sind drei Ortsteile ganz abgehängt.** In Althen-Kleinpösna, Hartmannsdorf-Knautnaundorf
  und Seehausen (zusammen 5.897 Einwohner) liegt zwischen 1 und 3 Uhr für so gut wie niemanden
  eine Abfahrt in 15 Gehminuten.
- **Zwischen Zentrum und Rand liegt tagsüber der Faktor 50.** Im Ortsteil Zentrum fahren in
  5 Gehminuten im Schnitt 75 Fahrten pro Stunde ab (alle Linien und Richtungen), in
  Hartmannsdorf-Knautnaundorf 1,5.

Die Werte je Ortsteil stehen in [`results/tables/haltestellen_naehe.csv`](results/tables/haltestellen_naehe.csv).

**Einschränkungen:** Die Gehzeit ist aus der Luftlinie geschätzt (4,8 km/h, Umwegfaktor 1,3) und
kennt keine Flüsse und Bahndämme. Der Fahrplan ist der Soll-Fahrplan, Ausfälle und Verspätungen
fehlen. Eine Abfahrt in der Nähe sagt noch nicht, wohin man damit kommt: Das klärt Schritt 3.

## Der Reisezeit-Rechner

![Drei Karten von Leipzig: Welche bewohnten Zellen erreicht man von Lausen in 30 Minuten, tagsüber, nachts und am Sonntag](results/figures/reichweite_beispiel.png)

Eine Reise geht von Tür zu Tür: Fußweg zum Halt, Warten, Fahren mit Umsteigen, Fußweg zum
Ziel. Wenn Laufen schneller ist, läuft man ganz. Das Beispiel startet in Lausen an der
Endstelle der Linie 1: Tagsüber liegen 66.791 Leipziger in 30 Minuten Reichweite (11 %),
sonntags 57.983 und nachts 20.081.

So wird gerechnet:

- **Verfahren:** Connection Scan. Der Fahrplan wird in Verbindungen zerlegt (eine Fahrt von
  einem Halt zum nächsten), nach Abfahrt sortiert und einmal von vorn nach hinten durchgegangen.
  Alle 8.351 Startpunkte werden dabei gleichzeitig gerechnet (0,4 Sekunden je Startzeit).
- **Umsteigen:** frühestens 2 Minuten nach der Ankunft, auch zu einem Mast in bis zu
  5 Gehminuten Entfernung (Fußweg plus 1 Minute, mindestens 2 Minuten).
- **Startzeit:** Im Zeitfenster wird alle 5 Minuten gestartet. Ein Ziel gilt als erreichbar,
  wenn es bei mindestens der Hälfte der Starts in 30 Minuten klappt (Median der Reisezeit).
- **Geprüft:** Auf 25 zufälligen Fahrplänen liefert der Rechner dieselben Ankunftszeiten wie
  eine zweite, anders gebaute Rechnung (Dijkstra über Halte). Im echten Fahrplan stimmen
  Stichproben mit den Direktfahrten überein, zum Beispiel Connewitzer Kreuz ab 7:30,
  Hauptbahnhof an 7:45 mit der Linie 10. Der Abgleich mit der Fahrplanauskunft folgt in Schritt 5.

## Die Daten in Zahlen

Fahrplanstand vom 11.11.2026, gültig vom 06.11.2026 bis 05.11.2027:

| | |
|---|---|
| Halte im Verbundgebiet (jeder Mast und Bahnsteig einzeln) | 13.052 |
| Linien | 733 |
| Fahrten | 97.157 |
| Zeilen in `stop_times` (eine Fahrt hält an einem Halt) | 2.053.681 |
| Halte im Rechteck um Leipzig | 2.073 |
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
| Grenzen der 63 Ortsteile und 10 Stadtbezirke | [Stadt Leipzig, Amt für Statistik und Wahlen](https://www.leipzig.de/buergerservice-und-verwaltung/unsere-stadt/statistik-und-zahlen) | dl-de/by-2-0 |
| Einwohner je 100-m-Zelle, Zensus 2022 | [Statistische Ämter des Bundes und der Länder](https://www.zensus2022.de) | dl-de/by-2-0 |
| Soll-Fahrplan aller Verkehrsunternehmen im MDV-Gebiet (GTFS, mastscharf), wöchentlich aktualisiert | [Mitteldeutscher Verkehrsverbund](https://www.mdv.de/service/downloads), geladen am 11.11.2026 | CC BY 4.0 DE |

Die Daten liegen in `data/` und kommen nicht ins Repo. Der Fahrplan bleibt als ZIP gepackt, die
Tabellen werden direkt daraus gelesen. Das Open-Data-Portal der Stadt führt zwar eigene
LVB-Fahrplandaten, aber mit Stand Dezember 2022, deshalb nutzt das Projekt den MDV-Datensatz.

## Aufbau

Der Aufbau folgt [Cookiecutter Data Science](https://cookiecutter-data-science.drivendata.org/).

| Ordner | Inhalt |
|---|---|
| `src/anbindung/` | der Code als Python-Paket (`config.py` Einstellungen, `gtfs.py` Fahrplan, `places.py` Ortsteile und Einwohner, `walk.py` Fußwege, `access.py` Weg zur Haltestelle, `router.py` Reisezeit-Rechner, `reach.py` Reisezeit von Tür zu Tür, `plots.py` Abbildungen) |
| `tests/` | Tests, laufen ohne Daten und ohne Internet |
| `notebooks/` | Jupyter-Notebooks, eins pro Schritt |
| `data/` | Daten (nicht im Repo) |
| `results/` | Abbildungen und Tabellen |
