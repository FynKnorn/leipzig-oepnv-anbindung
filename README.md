# leipzig-oepnv-anbindung

*Wie gut ist welcher Leipziger Ortsteil mit Bus und Bahn angebunden?* Aus dem Soll-Fahrplan des
MDV (LVB, S-Bahn, Regionalbus) wird für jeden der 63 Ortsteile berechnet, wie weit man in
30 Minuten kommt: tagsüber, nachts und am Wochenende.

[![tests](https://github.com/FynKnorn/leipzig-oepnv-anbindung/actions/workflows/tests.yml/badge.svg)](https://github.com/FynKnorn/leipzig-oepnv-anbindung/actions/workflows/tests.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-2a78d6)
[![License: MIT](https://img.shields.io/badge/license-MIT-1baf7a)](LICENSE)

> **Stand:** Schritt 4 von 6 (November 2026). Die 30-Minuten-Reichweite ist für alle
> 63 Ortsteile und drei Zeitfenster gerechnet. Offen sind die Prüfung gegen die
> Fahrplanauskunft und der Bericht; geplant sind außerdem ein Tagesgang über alle Stunden und
> eine Auswertung der Ausgehviertel bei Nacht. Unabhängiges Studienprojekt, nicht im Auftrag der Stadt, der
> LVB oder des MDV.

<details>
<summary>English summary</summary>

How well is each of Leipzig's 63 districts connected by public transport? From the open GTFS
timetable of the regional transport association (MDV) this project computes how far you get
within 30 minutes, by day, at night and at the weekend. Status: step 4 of 6. Within 30 minutes door to
door a resident reaches 133,000 fellow residents on a weekday morning, 114,500 on a Sunday
and 49,900 at night, with a factor of almost 200 between the best and the worst district.
Still open: the check against the official journey planner and the report. The project is written in German because it addresses
the city of Leipzig.

</details>

## Fahrplan

| Schritt | Inhalt | Stand |
|---|---|---|
| 1 | Fahrplandaten laden, lesen und prüfen (`python -m anbindung.gtfs`) | fertig |
| 2 | Ortsteile, Einwohner und Startpunkte; Fußwege zu den Halten (`python -m anbindung.access`) | fertig |
| 3 | Reisezeit-Rechner: Wohin kommt man von einem Punkt in 30 Minuten, mit Umsteigen? (`python -m anbindung.reach`) | fertig |
| 4 | Kennzahlen je Ortsteil für die drei Zeitfenster, Karten und Rangliste (`python -m anbindung.reach`) | fertig |
| 5 | Prüfung von Hand: Stichproben gegen die Fahrplanauskunft | offen |
| 6 | Bericht als PDF für Laien und interaktive Karte | offen |

## Ergebnis: Wie weit kommt man in 30 Minuten?

![Drei Karten von Leipzig: Wie viele Einwohner erreicht man von jeder bewohnten Zelle in 30 Minuten, tagsüber, nachts und am Sonntag](results/figures/reichweite_karten.png)

Die Kennzahl ist die Zahl der Leipziger, die in 30 Minuten Reichweite von Tür zu Tür wohnen.
Je Ortsteil ist sie der Durchschnitt über seine Einwohner.

| | tagsüber (Di, 7 bis 9 Uhr) | Wochenende (So, 10 bis 12 Uhr) | nachts (Di, 1 bis 3 Uhr) |
|---|---|---|---|
| Stadtweit im Schnitt erreichbar | 132.951 (22 %) | 114.467 (19 %) | 49.892 (8 %) |
| Bester Ortsteil | Zentrum: 342.911 | Zentrum: 323.846 | Zentrum-Südost: 92.189 |
| Schlechtester Ortsteil | Althen-Kleinpösna: 1.758 | Althen-Kleinpösna: 1.684 | Seehausen: 1.661 |

- **Zwischen Zentrum und Rand liegt der Faktor 195.** Im Ortsteil Zentrum erreicht man tagsüber
  342.911 Menschen, in Althen-Kleinpösna 1.758.
- **Dienstagnacht bringt der Nachtverkehr in 30 Minuten nichts.** Nachts liegt die Reichweite
  bei 49.892 Menschen, rein zu Fuß wären es 49.872. Die Nachtbusse fahren stündlich: Wer zu
  einer beliebigen Zeit losgeht, wartet meist zu lange, um in 30 Minuten weiter zu kommen als
  zu Fuß. Das liegt auch an der Messregel (ein Ziel zählt, wenn es bei mehr als der Hälfte der
  Starts klappt); wer seinen Aufbruch nach dem Fahrplan richtet, kommt weiter. Der mittlere
  Ortsteil behält nachts 39 % seiner Reichweite vom Tag, das Zentrum 22 %.
- **Am Rand ändert die Nacht nichts mehr.** In Althen-Kleinpösna und
  Hartmannsdorf-Knautnaundorf ist die Reichweite tagsüber kaum größer als nachts: Auch am Tag
  kommt man in 30 Minuten fast nur so weit, wie die Füße tragen.

![Alle 63 Ortsteile nach Reichweite sortiert, mit den Werten für Tag, Sonntag und Nacht](results/figures/reichweite_rangliste.png)

Alle Werte je Ortsteil stehen in [`results/tables/reichweite.csv`](results/tables/reichweite.csv).

## Ausgehviertel: Kommt man nachts nach Hause?

![Karte von Leipzig: wo die 18- bis 29-Jährigen wohnen, wo Bars, Kneipen und Clubs liegen, und die acht Ausgehviertel](results/figures/junge_leute_und_lokale.png)

Die 288 Bars, Kneipen und Clubs aus OpenStreetMap bilden acht Ausgehviertel, Ketten von
mindestens 8 Lokalen mit höchstens 150 m Abstand. Für jedes Viertel wird der Heimweg von Tür zu
Tür zu jeder bewohnten Zelle gerechnet: in den Nächten auf Samstag und auf Sonntag (0 bis
4 Uhr) und zum Vergleich am Samstagnachmittag (14 bis 16 Uhr).

Zwei Größen schätzen den Bedarf, ohne dass jemand Fahrgäste zählt:

- **Nachtlokale:** Lokale, die laut OpenStreetMap am Freitag oder Samstag bis mindestens 1 Uhr
  offen haben. Von 166 Lokalen mit Öffnungszeiten sind das 109. Ohne Angabe zählen Clubs voll
  und Bars und Kneipen mit dem Anteil der Nachtlokale unter den bekannten.
- **Ausgehpotenzial:** die Einwohner am Ziel, nach Alter gewichtet (18 bis 29 voll, 30 bis 49
  halb, 50 bis 64 mit 0,2, ab 65 mit 0,05; Zensus 2022 im 100-m-Raster). Die Gewichte sind eine
  Annahme, keine Messung. Die Gegenprobe unten zeigt, wie wenig das Ergebnis an ihnen hängt.

Anteil des Ausgehpotenzials der Stadt, der in 30 Minuten zu Hause wäre:

| Ausgehviertel | Lokale | davon nachts offen | Samstagnachmittag | nachts spontan | nachts nach Fahrplan | mit dem Rad |
|---|---|---|---|---|---|---|
| Gottschedstraße (Zentrum-West) | 20 | 12,0 | 64,5 % | 23,8 % | 72,9 % | 75,1 % |
| Karl-Liebknecht-Straße (Südvorstadt) | 18 | 14,6 | 45,1 % | 16,3 % | 43,9 % | 69,9 % |
| Eisenbahnstraße (Volkmarsdorf) | 15 | 10,9 | 30,4 % | 18,2 % | 28,7 % | 63,3 % |
| Reichsstraße (Zentrum) | 14 | 12,3 | 67,3 % | 32,6 % | 76,8 % | 74,7 % |
| Karl-Heine-Straße (Plagwitz) | 13 | 9,7 | 30,2 % | 14,4 % | 32,9 % | 60,2 % |
| Wolfgang-Heinze-Straße (Connewitz) | 9 | 7,3 | 30,4 % | 9,7 % | 17,9 % | 55,0 % |
| Georg-Schumann-Straße (Gohlis-Süd) | 9 | 6,9 | 45,6 % | 14,7 % | 29,7 % | 66,4 % |
| Georg-Schwarz-Straße (Altlindenau) | 8 | 5,7 | 28,1 % | 12,9 % | 34,6 % | 58,7 % |

„Spontan“ heißt: Man geht los, wann man will (Median über alle Startzeiten der Nacht). „Nach
Fahrplan“ heißt: Man geht passend zur besten Verbindung der Stunde, das Warten im Lokal zählt
nicht.

- **Wer nachts spontan geht, braucht 9 bis 22 Minuten länger als am Tag.** Am größten
  ist der Aufschlag aus Connewitz (Wolfgang-Heinze-Straße), am kleinsten aus der Innenstadt.
- **Wer den Fahrplan kennt, kommt aus der Innenstadt so gut heim wie am Tag,** aus Connewitz
  und von der Georg-Schumann-Straße nicht: Dort bleibt auch mit Planung ein deutlicher Abstand.
- **Das Rad ist fast überall die schnellste Wahl** (15 km/h angenommen). Nur von der
  Reichsstraße kommt nachts mit Fahrplan ein etwas größerer Teil in 30 Minuten heim als mit dem
  Rad.

![Die 15 Verbindungen mit dem größten Nachholbedarf: Heimweg am Tag, nachts, mit dem Rad und zu Fuß](results/figures/heimweg_rangliste.png)

**Nachholbedarf:** Für jede Verbindung vom Ausgehviertel in einen Ortsteil werden „verlorene
Stunden“ gerechnet: Aufschlag der Nacht gegenüber dem Tag, mal Ausgehpotenzial am Ziel, mal
Nachtlokale im Viertel. Das Maß sagt nicht, wie viele Menschen fahren, sondern wo viele fahren
könnten und lange brauchen. Ortsteile in Laufweite (unter 25 Gehminuten) bleiben außen vor.
Die ersten 8 von 467 Verbindungen, Heimweg in Minuten:

| Platz | Verbindung | Samstagnachmittag | nachts spontan | nachts nach Fahrplan | Rad | zu Fuß |
|---|---|---|---|---|---|---|
| 1 | Eisenbahnstraße → Südvorstadt | 34 | 53 | 37 | 23 | 63 |
| 2 | Karl-Heine-Straße → Südvorstadt | 27 | 46 | 27 | 19 | 51 |
| 3 | Karl-Liebknecht-Straße → Altlindenau | 33 | 50 | 34 | 22 | 59 |
| 4 | Wolfgang-Heinze-Straße → Reudnitz-Thonberg | 29 | 54 | 40 | 21 | 56 |
| 5 | Gottschedstraße → Reudnitz-Thonberg | 24 | 38 | 27 | 17 | 44 |
| 6 | Karl-Liebknecht-Straße → Gohlis-Süd | 29 | 46 | 32 | 25 | 70 |
| 7 | Georg-Schumann-Straße → Reudnitz-Thonberg | 29 | 53 | 36 | 26 | 71 |
| 8 | Wolfgang-Heinze-Straße → Altlindenau | 37 | 67 | 46 | 27 | 75 |

Sieben der ersten acht beginnen nicht in der Innenstadt, sondern verbinden zwei Stadtteile
außerhalb von ihr. Alle Verbindungen stehen in
[`results/tables/heimweg_verbindungen.csv`](results/tables/heimweg_verbindungen.csv).

**Gegenprobe zur Altersannahme:** Dieselbe Rangliste mit anderen Gewichten, verglichen mit der
Hauptrechnung (Rangkorrelation nach Spearman über alle Verbindungen):

| Variante | Rangkorrelation | gleiche Verbindungen unter den ersten 15 | Platz 1 |
|---|---|---|---|
| gewichtet | 1,000 | 15 von 15 | Eisenbahnstraße → Südvorstadt |
| nur 18 bis 29 | 0,985 | 12 von 15 | Wolfgang-Heinze-Straße → Reudnitz-Thonberg |
| alle 18 bis 64 gleich | 0,993 | 14 von 15 | Eisenbahnstraße → Südvorstadt |

![Acht kleine Karten: Wie viel länger dauert der Heimweg nachts aus jedem Ausgehviertel](results/figures/heimweg_nachts.png)

**Einschränkungen:** OpenStreetMap kennt nicht jedes Lokal und nichts über dessen Größe; für
122 der 288 Lokale fehlen Öffnungszeiten. Für rund 38 % der Zellen hält der Zensus die
Altersklassen geheim (kleine Werte); dort ist der Anteil des Ortsteils angesetzt. Wer nachts in
den Lokalen arbeitet, kommt in der Rechnung nicht vor. Heimwege über 90 Minuten gehen mit
90 Minuten ein. Rad und Fußweg sind aus der Luftlinie geschätzt.

## Der Weg zur Haltestelle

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
  wenn es bei mehr als der Hälfte der Starts in 30 Minuten klappt (Median der Reisezeit).
- **Alle auf einmal:** Für alle 8.351 mal 8.351 Paare aus Start und Ziel gibt es eine schnelle
  Rechnung (rund 7 Minuten für alle drei Zeitfenster). Sie liefert in den Tests und für das
  Beispiel Lausen exakt dasselbe wie die Einzelrechnung.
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
| Einwohner nach fünf Altersklassen je 100-m-Zelle, Zensus 2022 | [Statistische Ämter des Bundes und der Länder](https://www.zensus2022.de) | dl-de/by-2-0 |
| Bars, Kneipen und Clubs (`amenity` = bar, pub, nightclub), abgefragt am 11.11.2026 | [OpenStreetMap](https://www.openstreetmap.org/copyright) über die Overpass-API | ODbL |
| Soll-Fahrplan aller Verkehrsunternehmen im MDV-Gebiet (GTFS, mastscharf), wöchentlich aktualisiert | [Mitteldeutscher Verkehrsverbund](https://www.mdv.de/service/downloads), geladen am 11.11.2026 | CC BY 4.0 DE |

Die Daten liegen in `data/` und kommen nicht ins Repo. Der Fahrplan bleibt als ZIP gepackt, die
Tabellen werden direkt daraus gelesen. Das Open-Data-Portal der Stadt führt zwar eigene
LVB-Fahrplandaten, aber mit Stand Dezember 2022, deshalb nutzt das Projekt den MDV-Datensatz.

## Aufbau

Der Aufbau folgt [Cookiecutter Data Science](https://cookiecutter-data-science.drivendata.org/).

| Ordner | Inhalt |
|---|---|
| `src/anbindung/` | der Code als Python-Paket (`config.py` Einstellungen, `gtfs.py` Fahrplan, `places.py` Ortsteile und Einwohner, `walk.py` Fußwege, `access.py` Weg zur Haltestelle, `router.py` Reisezeit-Rechner, `reach.py` Reisezeit von Tür zu Tür und Reichweite, `nightlife.py` Ausgehviertel und junge Einwohner, `heimweg.py` Heimweg bei Nacht, `plots.py` Abbildungen) |
| `tests/` | Tests, laufen ohne Daten und ohne Internet |
| `notebooks/` | Jupyter-Notebooks, eins pro Schritt |
| `data/` | Daten (nicht im Repo) |
| `results/` | Abbildungen und Tabellen |
