# Nachts mit Bus und Bahn: Wie gut ist Leipzig angebunden?

*Wie kommt man in Leipzig nachts mit Bus und Bahn von einem Viertel ins andere?* Aus dem
Soll-Fahrplan des MDV (LVB, S-Bahn, Regionalbus) wird berechnet, wie lange der Heimweg vom
Ausgehen und der Weg zu Freunden in anderen Vierteln nachts dauert, ab wann Bus und Bahn
langsamer werden als Rad oder Fußweg und welche Verbesserung im Nachtnetz am meisten bringt.
Der Tag dient dabei als Vergleich.

[![tests](https://github.com/FynKnorn/leipzig-oepnv-anbindung/actions/workflows/tests.yml/badge.svg)](https://github.com/FynKnorn/leipzig-oepnv-anbindung/actions/workflows/tests.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-2a78d6)
[![License: MIT](https://img.shields.io/badge/license-MIT-1baf7a)](LICENSE)

> **Stand:** fertig (November 2026). Reisezeit-Rechner, seine Prüfung an 15 Stichproben, der
> Heimweg aus den acht Ausgehvierteln, der Weg von Viertel zu Viertel, die Uhrzeit, ab der es zäh
> wird, durchgerechnete Maßnahmen im Nachtnetz, wer davon profitiert (nach Wohnort und Alter)
> und ein Bericht als PDF (20 Seiten, mit Anhang aller 63 Ortsteile) für Laien.
> Unabhängiges Studienprojekt, nicht im Auftrag der Stadt, der LVB oder des MDV.

<details>
<summary>English summary</summary>

How well do you get around Leipzig by bus and tram at night? From the open GTFS timetable of the
regional transport association (MDV) this project computes door-to-door travel times between the
city's districts at night and compares them with the daytime: the way home from the eight
nightlife quarters, visiting friends in another district, the hour after which cycling or walking
beats public transport, and which change to the night network would save the most time. 15 sample
trips match the official journey planner to the minute. The project is written in German because
it addresses the city of Leipzig.

</details>

## Fahrplan

| Schritt | Inhalt | Stand |
|---|---|---|
| 1 | Fahrplandaten laden, lesen und prüfen (`python -m anbindung.gtfs`) | fertig |
| 2 | Ortsteile, Einwohner und Startpunkte; Fußwege zu den Halten (`python -m anbindung.access`) | fertig |
| 3 | Reisezeit-Rechner: Tür zu Tür mit Umsteigen, Tag und Nacht (`python -m anbindung.reach`) | fertig |
| 4 | Prüfung von Hand: Stichproben gegen die Fahrplanauskunft (`python -m anbindung.abgleich`) | fertig |
| 5 | Heimweg vom Ausgehen: acht Ausgehviertel, verlorene Stunden ohne Fahrgastzählung (`python -m anbindung.heimweg`) | fertig |
| 6 | Viertel zu Viertel: Freunde besuchen, Aufschlag der Nacht je Ortsteil-Paar, quer gegen durch die Mitte (`python -m anbindung.viertel`) | fertig |
| 7 | Wann ist Schluss? Je Weg die Uhrzeit, ab der er mehr als 10 Minuten länger dauert als am Tag, drei Nächte stündlich (`python -m anbindung.schluss`) | fertig |
| 8 | Was wäre, wenn: Nachtbusse alle 30 Minuten und 22 Tageslinien einzeln nachts weiter, mit geändertem Fahrplan durchgerechnet (`python -m anbindung.massnahmen`) | fertig |
| 9 | Wer ist betroffen? Wohnort, Durchschnittsalter und Nutzen der Maßnahmen je Ortsteil (`python -m anbindung.menschen`); Bericht als PDF für Laien, 20 Seiten (`python -m anbindung.report <ziel.pdf>`) | fertig |

Nebenergebnis: die 30-Minuten-Reichweite je Ortsteil, tagsüber und nachts (Karten und Tagesgang
unten); sie zeigt, wie weit die Stadt nachts auseinanderrückt.

## Auf einen Blick: vier Schaubilder

Tag steht auf hellen Karten, Nacht auf dunklen. Erzeugt mit `python -m anbindung.schaubilder`.

![Zeitkarte: Leipzig, verzerrt nach der Reisezeit vom Hauptbahnhof, mit dem Rad, mit Bus und Bahn am Tag und in der Nacht](results/figures/zeitkarte.png)

**Zeitkarte.** Jeder bewohnte Ort bleibt in seiner Himmelsrichtung, liegt aber so weit vom
Hauptbahnhof entfernt, wie die Reise bis zur Haustür dauert. Mit dem Rad behält die Stadt ihre
Form, nachts rückt sie mit Bus und Bahn weit auseinander.

![Das Liniennetz am Samstag um 14 Uhr und in der Nacht auf Sonntag um 2 Uhr, Strichstärke nach Fahrten je Stunde](results/figures/netz_tag_nacht.png)

**Das Netz bei Tag und bei Nacht.** Jede Strecke ist so dick gezeichnet, wie oft dort in einer
Stunde gefahren wird, in beiden Karten im selben Maßstab.

![Vier Heimwege aus den Ausgehvierteln bei Nacht: Fahrrad, Nachtbus nach Fahrplan, Nachtbus spontan und zu Fuß im Vergleich](results/figures/rennen_nachts.png)

**Rennen.** Vier Heimwege aus den Ausgehvierteln in der Nacht am Wochenende, jeder mit vier
Arten, nach Hause zu kommen (mehr dazu im Abschnitt zu den Ausgehvierteln).

![Rangliste der 63 Ortsteile am Samstagnachmittag und in der Nacht auf Sonntag, mit den größten Auf- und Absteigern](results/figures/rangwechsel.png)

**Rangwechsel.** Der Platz jedes Ortsteils am Samstagnachmittag und in der Nacht auf Sonntag;
farbig die größten Auf- und Absteiger.

## Ergebnis: Wie weit kommt man in 30 Minuten?

![Drei Karten von Leipzig: Wie viele Einwohner erreicht man von jeder bewohnten Zelle in 30 Minuten, tagsüber, nachts und am Sonntag](results/figures/reichweite_karten.png)

Die Kennzahl ist die Zahl der Leipziger, die in 30 Minuten Reichweite von Tür zu Tür wohnen.
Je Ortsteil ist sie der Durchschnitt über seine Einwohner.

| | tagsüber (Di, 7 bis 9 Uhr) | Wochenende (So, 10 bis 12 Uhr) | nachts (Di, 1 bis 3 Uhr) |
|---|---|---|---|
| Stadtweit im Schnitt erreichbar | 139.527 (23 %) | 114.039 (19 %) | 49.896 (8 %) |
| Bester Ortsteil | Zentrum: 349.236 | Zentrum: 323.506 | Zentrum-Südost: 92.189 |
| Schlechtester Ortsteil | Althen-Kleinpösna: 1.913 | Althen-Kleinpösna: 1.684 | Seehausen: 1.661 |

- **Zwischen Zentrum und Rand liegt der Faktor 183.** Im Ortsteil Zentrum erreicht man
  tagsüber 349.236 Menschen, in Althen-Kleinpösna 1.913.
- **Dienstagnacht bringt der Nachtverkehr in 30 Minuten nichts.** Nachts liegt die Reichweite
  bei 49.896 Menschen, rein zu Fuß wären es 49.872. Die Nachtbusse fahren stündlich: Wer zu
  einer beliebigen Zeit losgeht, wartet meist zu lange, um in 30 Minuten weiter zu kommen als
  zu Fuß. Das liegt auch an der Messregel (ein Ziel zählt, wenn es bei mehr als der Hälfte der
  Starts klappt); wer seinen Aufbruch nach dem Fahrplan richtet, kommt weiter (siehe Tagesgang).
  Der mittlere Ortsteil behält nachts 38 % seiner Reichweite vom Tag, das Zentrum 22 %.
- **Am Rand ändert die Nacht nichts mehr.** In Hartmannsdorf-Knautnaundorf ist die
  Reichweite tagsüber kaum größer als nachts: Auch am Tag kommt man in 30 Minuten fast nur so
  weit, wie die Füße tragen.

![Alle 63 Ortsteile nach Reichweite sortiert, mit den Werten für Tag, Sonntag und Nacht](results/figures/reichweite_rangliste.png)

Alle Werte je Ortsteil stehen in [`results/tables/reichweite.csv`](results/tables/reichweite.csv).

## Tagesgang: jede Stunde von Dienstag, Samstag und Sonntag

![Drei Kurven: erreichbare Einwohner in 30 Minuten für jede Stunde am Dienstag, Samstag und Sonntag, spontan und nach Fahrplan](results/figures/tagesgang.png)

Dieselbe Kennzahl für jede Stunde, in zwei Lesarten. „Spontan“: Man geht los, wann man will;
ein Ziel zählt, wenn es bei mehr als der Hälfte der Starts der Stunde klappt. „Nach Fahrplan“:
Man richtet sich nach der Abfahrt; ein Ziel zählt, wenn es bei mindestens einem Start der Stunde
klappt.

| Erreichbare Einwohner im Schnitt | Dienstag | Samstag | Sonntag |
|---|---|---|---|
| beste Stunde, spontan | 144.622 (17 Uhr) | 141.794 (10 Uhr) | 125.275 (19 Uhr) |
| schwächste Stunde, spontan | 49.872 (2 Uhr) | 54.349 (3 Uhr) | 53.621 (3 Uhr) |
| 0 bis 4 Uhr im Mittel, spontan | 55.054 | 58.800 | 58.603 |
| 0 bis 4 Uhr im Mittel, nach Fahrplan | 121.026 | 140.153 | 140.071 |
| 12 bis 16 Uhr im Mittel, spontan | 142.528 | 141.585 | 123.870 |
| 12 bis 16 Uhr im Mittel, nach Fahrplan | 211.900 | 219.943 | 205.459 |

Zum Vergleich: Ganz ohne Bus und Bahn erreicht man zu Fuß 49.872 Menschen.

- **Dienstags bringt der Nahverkehr in den Stunden ab 1 und 2 Uhr spontan höchstens 5 % mehr als die eigenen Füße.**
- **Nachts lohnt der Blick auf den Fahrplan am meisten.** Zwischen 0 und 4 Uhr erreicht man
  am Dienstag nach Fahrplan das 2,2-Fache der spontanen Reichweite, mittags das 1,5-Fache.
- **Am Wochenende ist die Nacht besser als unter der Woche,** jedenfalls für alle, die sich
  nach dem Fahrplan richten: 140.071 erreichbare Menschen in der Nacht auf Sonntag gegen
  121.026 in der Nacht auf Dienstag.

Die Werte je Stunde stehen in [`results/tables/tagesgang_stadt.csv`](results/tables/tagesgang_stadt.csv),
je Ortsteil in [`results/tables/tagesgang_ortsteile.csv`](results/tables/tagesgang_ortsteile.csv).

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
  Annahme, keine Messung. Die Gegenprobe unten zeigt, wie stark das Ergebnis an ihnen hängt.

Anteil des Ausgehpotenzials der Stadt, der in 30 Minuten zu Hause wäre:

| Ausgehviertel | Lokale | davon nachts offen | Samstagnachmittag | nachts spontan | nachts nach Fahrplan | mit dem Rad |
|---|---|---|---|---|---|---|
| Gottschedstraße (Zentrum-West) | 20 | 12,0 | 63,4 % | 24,5 % | 71,4 % | 75,1 % |
| Karl-Liebknecht-Straße (Südvorstadt) | 18 | 14,6 | 48,7 % | 16,4 % | 41,0 % | 69,9 % |
| Eisenbahnstraße (Volkmarsdorf) | 15 | 10,9 | 31,2 % | 18,3 % | 28,4 % | 63,3 % |
| Reichsstraße (Zentrum) | 14 | 12,3 | 67,6 % | 30,4 % | 74,6 % | 74,7 % |
| Karl-Heine-Straße (Plagwitz) | 13 | 9,7 | 29,3 % | 14,9 % | 31,9 % | 60,2 % |
| Wolfgang-Heinze-Straße (Connewitz) | 9 | 7,3 | 25,5 % | 9,7 % | 18,2 % | 55,0 % |
| Georg-Schumann-Straße (Gohlis-Süd) | 9 | 6,9 | 43,2 % | 15,3 % | 31,5 % | 66,4 % |
| Georg-Schwarz-Straße (Altlindenau) | 8 | 5,7 | 26,4 % | 13,0 % | 30,3 % | 58,7 % |

„Spontan“ heißt: Man geht los, wann man will (Median über alle Startzeiten der Nacht). „Nach
Fahrplan“ heißt: Man geht passend zur besten Verbindung der Stunde, das Warten im Lokal zählt
nicht.

- **Wer nachts spontan geht, braucht im Schnitt 10 bis 20 Minuten länger als am Tag.** Am
  größten ist der Aufschlag aus dem Viertel Wolfgang-Heinze-Straße, am kleinsten aus dem
  Viertel Reichsstraße.
- **Mit Fahrplan kommt man aus manchen Vierteln so gut heim wie am Tag**
  (Gottschedstraße, Reichsstraße, Karl-Heine-Straße, Georg-Schwarz-Straße), aus anderen nicht: An
  Karl-Liebknecht-Straße, Wolfgang-Heinze-Straße und Georg-Schumann-Straße
  fehlen 7 bis 12 Prozentpunkte.
- **Das Rad ist von jedem Ausgehviertel aus die schnellste Wahl** (15 km/h angenommen).
  Am knappsten ist es an der Reichsstraße: Dort kommt nachts nach Fahrplan fast derselbe
  Anteil in 30 Minuten heim (74,6 gegen 74,7 %).

![Die 15 Verbindungen mit dem größten Nachholbedarf: Heimweg am Tag, nachts, mit dem Rad und zu Fuß](results/figures/heimweg_rangliste.png)

**Nachholbedarf:** Für jede Verbindung vom Ausgehviertel in einen Ortsteil werden „verlorene
Stunden“ gerechnet: Aufschlag der Nacht gegenüber dem Tag, mal Ausgehpotenzial am Ziel, mal
Nachtlokale im Viertel. Das Maß sagt nicht, wie viele Menschen fahren, sondern wo viele fahren
könnten und lange brauchen. Ortsteile in Laufweite (unter 25 Gehminuten) bleiben außen vor.
Die ersten 8 von 467 Verbindungen, Heimweg in Minuten:

| Platz | Verbindung | Samstagnachmittag | nachts spontan | nachts nach Fahrplan | Rad | zu Fuß | verlorene Stunden |
|---|---|---|---|---|---|---|---|
| 1 | Karl-Liebknecht-Straße → Altlindenau | 32 | 51 | 33 | 22 | 59 | 35.592 |
| 2 | Eisenbahnstraße → Südvorstadt | 35 | 52 | 38 | 23 | 63 | 33.181 |
| 3 | Karl-Liebknecht-Straße → Reudnitz-Thonberg | 24 | 36 | 21 | 15 | 38 | 30.659 |
| 4 | Wolfgang-Heinze-Straße → Reudnitz-Thonberg | 30 | 53 | 41 | 21 | 56 | 30.528 |
| 5 | Karl-Liebknecht-Straße → Gohlis-Süd | 28 | 46 | 33 | 25 | 70 | 30.289 |
| 6 | Karl-Heine-Straße → Südvorstadt | 28 | 46 | 26 | 19 | 51 | 30.203 |
| 7 | Karl-Liebknecht-Straße → Möckern | 33 | 52 | 38 | 32 | 91 | 29.089 |
| 8 | Karl-Liebknecht-Straße → Stötteritz | 29 | 46 | 32 | 20 | 52 | 28.477 |

- **8 der ersten 8 beginnen außerhalb der Innenstadt.** Bis auf die N60 führen alle
  Nachtbuslinien (N1 bis N10, N17) über den Hauptbahnhof; wer nachts von einem Viertel in ein
  anderes will, fährt meist über die Mitte.
- **Die Spitze liegt dicht beieinander.** Zwischen Platz 1 und Platz 10 liegen 35.592 und
  27.746 verlorene Stunden. Die genaue Reihenfolge dort hängt an Details der Messung, zum
  Beispiel am Abstand der Startzeiten; belastbar ist, welche Verbindungen vorn liegen, nicht ihr Platz.
- **Zwei Beispiele aus dem Alltag:** Eisenbahnstraße nach Südvorstadt (Platz 2) dauert nachts
  52 statt 35 Minuten, mit dem Rad 23. Karl-Heine-Straße nach Südvorstadt (Platz 6)
  dauert 46 statt 28 Minuten, zu Fuß 51.

Alle Verbindungen stehen in
[`results/tables/heimweg_verbindungen.csv`](results/tables/heimweg_verbindungen.csv).

**Gegenprobe zur Altersannahme:** Dieselbe Rangliste mit anderen Gewichten, verglichen mit der
Hauptrechnung (Rangkorrelation nach Spearman über alle Verbindungen):

| Variante | Rangkorrelation | gleiche Verbindungen unter den ersten 15 | Platz 1 |
|---|---|---|---|
| gewichtet | 1,000 | 15 von 15 | Karl-Liebknecht-Straße → Altlindenau |
| nur 18 bis 29 | 0,984 | 13 von 15 | Wolfgang-Heinze-Straße → Reudnitz-Thonberg |
| alle 18 bis 64 gleich | 0,992 | 11 von 15 | Karl-Liebknecht-Straße → Altlindenau |

![Acht kleine Karten: Wie viel länger dauert der Heimweg nachts aus jedem Ausgehviertel](results/figures/heimweg_nachts.png)

**Einschränkungen:** OpenStreetMap kennt nicht jedes Lokal und nichts über dessen Größe; für
122 der 288 Lokale fehlen Öffnungszeiten. Für rund 38 % der Zellen hält der Zensus die
Altersklassen geheim (kleine Werte); dort ist der Anteil des Ortsteils angesetzt. Wer nachts in
den Lokalen arbeitet, kommt in der Rechnung nicht vor. Heimwege über 90 Minuten gehen mit
90 Minuten ein. Rad und Fußweg sind aus der Luftlinie geschätzt.

## Viertel zu Viertel: Kommt man nachts zu Freunden?

![Karte der 63 Ortsteile: Wie viel länger dauert nachts der Weg zu Freunden in anderen Ortsteilen](results/figures/viertel_freunde.png)

Für jedes Paar aus zwei Ortsteilen wird der Weg nachts am Wochenende (0 bis 4 Uhr, spontan
losgegangen) und am Samstagnachmittag gerechnet. Start ist der Wohnschwerpunkt eines
Ortsteils, also die bewohnte Zelle am Mittelpunkt seines Ausgehpotenzials. Ziel sind alle
bewohnten Zellen des anderen Ortsteils, gewichtet nach ihrem Ausgehpotenzial. Paare in Gehweite
(unter 25 Minuten) zählen nicht. Durchschnitte sind gewichtet mit den möglichen Freundespaaren,
also Ausgehpotenzial hier mal Ausgehpotenzial dort. Paare, bei denen nachts mehr als ein
Viertel des Ziels nicht in 150 Minuten ankommt, fehlen in den Durchschnitten (313 von 3.795,
fast alle aus Seehausen, Althen-Kleinpösna und Hartmannsdorf-Knautnaundorf).

| Lage des Paars | Paare | Samstagnachmittag | nachts spontan | Aufschlag | nachts nicht schneller als zu Fuß |
|---|---:|---:|---:|---:|---:|
| ein Ende höchstens 2 km vom Hauptbahnhof („Mitte“) | 856 | 33 min | 50 min | +17 min | 22 % |
| beide auf derselben Stadtseite | 900 | 35 min | 52 min | +17 min | 58 % |
| quer, mindestens 60° auseinander | 1.726 | 48 min | 71 min | +24 min | 7 % |

- **Im Schnitt dauert der Weg zu Freunden nachts 20 Minuten länger:** 61 statt 41 Minuten.
- **Am stärksten trifft es** Seehausen (+45 min), Plaußig-Portitz (+37) und den Südosten mit
  Probstheida (+35), Meusdorf (+34) und Dölitz-Dösen (+31). Vom Zentrum aus sind es +11.
- **Quer durch die Stadt verliert man die meisten Minuten, aber nicht mehr als die anderen im
  Verhältnis.** Alle drei Arten werden nachts etwa 1,5-mal so lang. Die Vermutung, dass vor
  allem Querverbindungen zusammenbrechen, bestätigt sich so nicht.
- **Auf derselben Stadtseite ist man nachts bei 58 % der Paare nicht schneller als zu Fuß.**
  Beispiel: Reudnitz-Thonberg → Connewitz dauert am Nachmittag 30 Minuten, nachts 54, zu Fuß 55.
  Nach Fahrplan losgegangen sind es nachts 39; das meiste ist also Warten.
- **Das Fahrrad ist nachts bei jedem Paar schneller** als Bus und Bahn, wenn man spontan
  losgeht (15 km/h angenommen); wer passend zur Abfahrt geht, ist bei 88 % der Paare mit dem Rad schneller.

Die Paare stehen in [`results/tables/viertel_paare.csv`](results/tables/viertel_paare.csv)
(sortiert nach verlorenen Stunden), die Werte je Ortsteil in
[`results/tables/viertel_ortsteile.csv`](results/tables/viertel_ortsteile.csv).

## Wann ist Schluss? Ab welcher Uhrzeit wird es zäh?

![Kurve über den Abend: Anteil der Wege zu Freunden, die noch so schnell sind wie am Tag](results/figures/schluss_kurve.png)

Dieselben Wege wie oben (Freunde besuchen) und beim Heimweg werden jede Stunde von 18 bis
6 Uhr gerechnet, in den Nächten auf Mittwoch, Samstag und Sonntag, je spontan losgegangen
(Median über die Starts in der Stunde). Ein Weg ist **zäh**, wenn er mehr als 10 Minuten länger
dauert als am Samstagnachmittag. **Schluss** ist die erste Stunde ab 20 Uhr, in der er zäh ist.

- **Am Wochenende ist um 23 Uhr Schluss für die Hälfte der Wege zu Freunden**, um Mitternacht
  ist nur noch jeder vierte so schnell wie am Tag. Unter der Woche hält das Netz etwa eine
  Stunde länger (um 23 Uhr noch 75 % gut).
- **Die schlimmste Stunde** ist am Wochenende 3 Uhr (7 % der Wege noch gut). Unter der Woche
  fährt um 1 und 2 Uhr fast nichts: Bei 51 % der Wege ist man dann zu Fuß genauso schnell.
- **Morgens erholt sich das Netz unter der Woche um 4 Uhr**, am Sonntag erst langsam (5 Uhr: 63 %).
- **Die Nächte auf Samstag und auf Sonntag verlaufen fast gleich.**
- **Heimweg aus den Ausgehvierteln:** Am Wochenende ist für die Hälfte der Ziele um 0 Uhr
  Schluss, an der Georg-Schwarz-Straße schon um 23 Uhr, an Gottschedstraße und Reichsstraße
  (Zentrum) erst um 1 Uhr.

Die Werte je Stunde stehen in [`results/tables/schluss_stunden.csv`](results/tables/schluss_stunden.csv),
die Schluss-Uhrzeit je Ortsteil und Ausgehviertel in
[`results/tables/schluss_startpunkte.csv`](results/tables/schluss_startpunkte.csv).

## Was wäre, wenn? Maßnahmen im Nachtnetz

![Balken: Wie viele Minuten jede Maßnahme im Nachtnetz je Weg spart, absolut und je 10 Fahrzeugstunden](results/figures/massnahmen.png)

Der Fahrplan der Nacht auf Sonntag wird um zusätzliche Fahrten ergänzt und alle Wege zu Freunden
und vom Ausgehen nach Hause werden neu gerechnet (0 bis 4 Uhr, spontan losgegangen). Verglichen
wird mit dem echten Fahrplan, auf genau dieselbe Weise gerechnet.

- **Nachtbusse im 30-Minuten-Takt:** Jede Fahrt einer N-Linie fährt 30 Minuten später noch
  einmal (98 Fahrten, 57 Fahrzeugstunden).
- **Linie X fährt nachts weiter:** Jede der 22 LVB-Linien, die vor 2 Uhr endet, fährt einzeln
  stündlich bis 5 Uhr weiter, je Richtung mit ihrer üblichen Fahrt um 23 Uhr (rund 9 Fahrten,
  1 bis 9 Fahrzeugstunden).

Aufwand sind die Fahrzeugstunden, also die Summe der Fahrzeiten aller zusätzlichen Fahrten.

| Maßnahme | Fahrzeugstunden | Weg zu Freunden kürzer | Wege so schnell wie am Tag | Heimwege so schnell wie am Tag | am meisten gewinnen |
|---|---:|---:|---:|---:|---|
| Nachtbusse alle 30 Minuten | 57,0 | 5,2 min | 23 % statt 9 % | 43 % statt 20 % | Plaußig-Portitz, Burghausen-Rückmarsdorf |
| Bus 60 fährt nachts weiter | 4,4 | 0,7 min | 12 % | 26 % | Südvorstadt, Neulindenau, Reudnitz-Thonberg |
| Tram 15 fährt nachts weiter | 8,6 | 0,6 min | 10 % | 22 % | Probstheida (8 min), Meusdorf (8 min) |
| Bus 70 fährt nachts weiter | 8,5 | 0,5 min | 9 % | 21 % | Thekla, Schönefeld-Ost |

- **Nachtbusse alle 30 Minuten bringen mit Abstand am meisten.** Jeder Weg zu Freunden wird im
  Schnitt 5 Minuten kürzer. Doppelt so viele Heimwege sind dann so schnell wie am Tag. Der
  Grund ist das Warten, nicht die Fahrt (siehe Schritt 6: nach Fahrplan losgegangen ist man
  viel schneller).
- **Je Fahrzeugstunde bringt Bus 60 am meisten**, eine Querlinie von Lindenau über Plagwitz
  (Karl-Heine-Straße) und die Südvorstadt (Karl-Liebknecht-Straße) nach Reudnitz. Sie verbindet
  also zwei Ausgehviertel, ohne durch die Mitte zu fahren. Das passt zum Befund, dass quer durch die Stadt nachts die meisten
  Minuten verloren gehen.
- **Tram 15 hilft genau dem Südosten**, der in Schritt 6 am schlechtesten abschneidet
  (Probstheida und Meusdorf je 8 Minuten schneller).
- Eine einzelne Linie wirkt stadtweit klein (unter 1 Minute je Weg), weil sie nur einen Teil
  der Wege berührt. Für die Ortsteile an ihrer Strecke ist sie deutlich größer.

Grenzen: Gerechnet ist nur die Fahrzeit nach Fahrplan, nicht die Kosten für Personal und
Fahrzeuge, nicht die Nachfrage. Die Zusatzfahrten übernehmen die Fahrzeiten von 23 Uhr. Alle
Maßnahmen stehen in [`results/tables/massnahmen.csv`](results/tables/massnahmen.csv).

## Wer ist betroffen? Wohnort, Alter und Nutzen

![Leipzig in 3D: Säulen so hoch wie die Einwohner je 200-m-Feld, Farbe nach Durchschnittsalter](results/figures/skyline_alter.png)

Das Durchschnittsalter kommt direkt aus dem Zensus 2022 (je 100-m-Feld) und ist je Ortsteil mit
den Einwohnern gewichtet. Leipzig im Ganzen: 41,8 Jahre; am jüngsten Volkmarsdorf (33,8),
Neustadt-Neuschönefeld und Lindenau, am ältesten Grünau-Siedlung (54,0), Heiterblick und
Grünau-Ost. Junge Ortsteile liegen fast alle in einem Ring um die Innenstadt. Die Nacht trifft
Ältere etwas stärker: Je älter ein Ortsteil, desto größer meist der Aufschlag auf dem Weg zu
Freunden (Rangkorrelation 0,51). Alle 63 Ortsteile stehen in
[`results/tables/alter_ortsteile.csv`](results/tables/alter_ortsteile.csv).

![Leipzig in 3D: Säulen so hoch wie die Einwohner, Farbe nach den gesparten Minuten mit Nachtbussen alle 30 Minuten](results/figures/skyline_nutzen.png)

**Wo profitieren die meisten Menschen?** Für die Nachtbusse alle 30 Minuten und die drei besten
Einzellinien wird der Nutzen je Ortsteil gerechnet: gesparte Minuten auf den Wegen zu Freunden
(von dort los) und nach Hause (dorthin), mal Ausgehpotenzial. Je Weg gewinnt Plaußig-Portitz am
meisten (10,2 Minuten), nach Menschen aber Südvorstadt (4,5 % des Nutzens), Reudnitz-Thonberg und
Connewitz. Der Nutzen verteilt sich breit: Die ersten zehn Ortsteile bekommen 31 %, dort wohnen
28 % der Leipziger; 80 % der Leipziger gewinnen mindestens 4 Minuten je Weg.
Werte je Ortsteil: [`results/tables/massnahmen_ortsteile.csv`](results/tables/massnahmen_ortsteile.csv)
(`python -m anbindung.massnahmen ortsteile`, rund vier Minuten).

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

![Drei Karten von Leipzig: Heimweg ab der Karl-Liebknecht-Straße am Samstagnachmittag, nachts spontan und nachts nach Fahrplan](results/figures/heimweg_beispiel.png)

Eine Reise geht von Tür zu Tür: Fußweg zum Halt, Warten, Fahren mit Umsteigen, Fußweg zum
Ziel. Wenn Laufen schneller ist, läuft man ganz. Das Beispiel ist der Heimweg aus dem
Ausgehviertel an der Karl-Liebknecht-Straße: Am Samstagnachmittag wären 258.969 Leipziger in
30 Minuten zu Hause (43 %), nachts spontan losgegangen 87.351, nach Fahrplan 217.837.

So wird gerechnet:

- **Verfahren:** Connection Scan. Der Fahrplan wird in Verbindungen zerlegt (eine Fahrt von
  einem Halt zum nächsten), nach Abfahrt sortiert und einmal von vorn nach hinten durchgegangen.
  Alle 8.351 Startpunkte werden dabei gleichzeitig gerechnet (0,4 Sekunden je Startzeit).
- **Umsteigen:** frühestens 2 Minuten nach der Ankunft, auch zu einem Mast in bis zu
  5 Gehminuten Entfernung (Fußweg plus 1 Minute, mindestens 2 Minuten).
- **Startzeit:** Im Zeitfenster wird alle 7 Minuten gestartet. Ein Ziel gilt als erreichbar,
  wenn es bei mehr als der Hälfte der Starts in 30 Minuten klappt (Median der Reisezeit).
  7 Minuten, weil die Zahl zu keinem üblichen Takt passt: Starts alle 5 oder 10 Minuten treffen
  einen 10-Minuten-Takt immer in derselben Phase. Für Dienstag 12 Uhr ergibt die Messregel je
  nach Abstand 128.142 (5 Minuten), 143.151 (7), 141.280 (10) oder 139.206 (3) erreichbare
  Einwohner; die Tageswerte sind also auf einige Prozent genau, nicht auf die letzte Stelle.
- **Alle auf einmal:** Für alle 8.351 mal 8.351 Paare aus Start und Ziel gibt es eine schnelle
  Rechnung (rund 5 Minuten für alle drei Zeitfenster). Sie liefert in den Tests exakt dasselbe
  wie die Einzelrechnung.
- **Geprüft:** Auf 25 zufälligen Fahrplänen liefert der Rechner dieselben Ankunftszeiten wie
  eine zweite, anders gebaute Rechnung (Dijkstra über Halte). Im echten Fahrplan stimmen
  Stichproben mit den Direktfahrten überein, zum Beispiel Connewitzer Kreuz ab 7:30,
  Hauptbahnhof an 7:45 mit der Linie 10.

## Prüfung gegen die Fahrplanauskunft

Rechnet das Modell dieselben Verbindungen wie die offizielle Auskunft? 15 Stichproben wurden in
der Fahrplanauskunft des MDV nachgeschlagen (mdv.de, betrieben von INSA, Datenstand 9.11.2026):
sieben am Dienstagmorgen, drei am Sonntag, je zwei bis drei in der Nacht auf Dienstag und der
Nacht auf Sonntag; Zentrum und Rand, quer durch die Stadt, S-Bahn, Regionalbahn, Ersatzbus und
Nachtbus. Die Antworten stehen in [`references/abgleich.csv`](references/abgleich.csv), der
Vergleich in `results/tables/abgleich.csv`.

| Vergleich | genau gleich | 2 Minuten daneben | nicht vergleichbar |
|---|---|---|---|
| von Haltestelle zu Haltestelle | 13 | 0 | 2 |
| mit Fußwegen zu Halten in der Nähe | 12 | 3 | 0 |

- **Fahrplan und Rechner stimmen.** Wo die Auskunft eine Verbindung ohne Fußweg zeigt, kommt
  das Modell auf die Minute genauso an, auch mit zwei Umstiegen, Ersatzbus und Nachtbus.
- **Die Fußwege sind leicht optimistisch.** Darf man zu einer anderen Haltestelle laufen, ist
  das Modell dreimal 1 bis 2 Minuten schneller als die Auskunft: Die Schätzung aus der
  Luftlinie (mal 1,3, mit 4,8 km/h) ist etwas kürzer als die Fußwege der Auskunft. Bei einer
  Grenze von 30 Minuten verschiebt das einzelne Ziele am Rand der Reichweite, nicht das Bild.
- **Nachts entscheidet der Fußweg.** Vom Hauptbahnhof nach Grünau-Süd fährt in der Nacht auf
  Dienstag von Halt zu Halt erst die Bahn um 4:05. Mit ein paar Minuten Fußweg vom Nachtbus
  N17 ist man schon um 2:52 da. Die Tür-zu-Tür-Rechnung erlaubt solche Fußwege, die Auskunft
  zeigt sie auch, und beide kommen auf dieselbe Zeit (2:51 und 2:52).
- **Grenzen der Probe:** 15 Fahrten sind eine Stichprobe, keine Vollprüfung. Geprüft ist der
  Soll-Fahrplan; Verspätungen und Ausfälle sieht weder das Modell noch dieser Abgleich.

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
python -m anbindung.access            # Weg zur Haltestelle
python -m anbindung.reach             # Reichweite in 30 Minuten je Ortsteil (rund 5 Minuten)
python -m anbindung.reach tagesgang   # Reichweite für jede Stunde (rund eine Stunde)
python -m anbindung.heimweg           # Ausgehviertel und Heimweg bei Nacht, mit Beispielkarte
python -m anbindung.viertel           # Viertel zu Viertel: Freunde besuchen (rund 2 Minuten)
python -m anbindung.schluss           # Wann ist Schluss? (rund 8 Minuten beim ersten Mal)
python -m anbindung.massnahmen        # Maßnahmen im Nachtnetz (rund 17 Minuten; mit "schaubild" nur das Bild)
python -m anbindung.massnahmen ortsteile   # wo profitieren die Menschen? (rund 4 Minuten)
python -m anbindung.menschen          # Durchschnittsalter je Ortsteil und zwei 3D-Schaubilder (lädt 23 MB Zensus)
python -m anbindung.schaubilder       # vier Schaubilder für den Bericht
python -m anbindung.titelbild        # Titelbild der Reihe „Leipzig in Daten“ laden und zuschneiden (Wikimedia Commons)
python -m anbindung.report "/mnt/c/Users/PC/Desktop/Projekte/OEPNV-Anbindung/Naechtliche-Erreichbarkeit_Leipzig_2026-11.pdf"   # Bericht als PDF (druckt mit Chrome unter Windows)
python -m anbindung.report ziel.pdf --abbildungen viertel schluss   # vorher Abbildungen neu zeichnen (ohne Gruppe: alle)
pytest
```

## Daten

| Was | Quelle | Lizenz |
|---|---|---|
| Grenzen der 63 Ortsteile und 10 Stadtbezirke | [Stadt Leipzig, Amt für Statistik und Wahlen](https://www.leipzig.de/buergerservice-und-verwaltung/unsere-stadt/statistik-und-zahlen) | dl-de/by-2-0 |
| Einwohner je 100-m-Zelle, Zensus 2022 | [Statistische Ämter des Bundes und der Länder](https://www.zensus2022.de) | dl-de/by-2-0 |
| Einwohner nach fünf Altersklassen je 100-m-Zelle, Zensus 2022 | [Statistische Ämter des Bundes und der Länder](https://www.zensus2022.de) | dl-de/by-2-0 |
| Durchschnittsalter je 100-m-Zelle, Zensus 2022 | [Statistische Ämter des Bundes und der Länder](https://www.zensus2022.de) | dl-de/by-2-0 |
| Bars, Kneipen und Clubs (`amenity` = bar, pub, nightclub), abgefragt am 11.11.2026 | [OpenStreetMap](https://www.openstreetmap.org/copyright) über die Overpass-API | ODbL |
| Soll-Fahrplan aller Verkehrsunternehmen im MDV-Gebiet (GTFS, mastscharf), wöchentlich aktualisiert | [Mitteldeutscher Verkehrsverbund](https://www.mdv.de/service/downloads), geladen am 11.11.2026 | CC BY 4.0 DE |

Die Daten liegen in `data/` und kommen nicht ins Repo. Der Fahrplan bleibt als ZIP gepackt, die
Tabellen werden direkt daraus gelesen. Das Open-Data-Portal der Stadt führt zwar eigene
LVB-Fahrplandaten, aber mit Stand Dezember 2022, deshalb nutzt das Projekt den MDV-Datensatz.

## Aufbau

Der Aufbau folgt [Cookiecutter Data Science](https://cookiecutter-data-science.drivendata.org/).

| Ordner | Inhalt |
|---|---|
| `src/anbindung/` | der Code als Python-Paket (`config.py` Einstellungen, `gtfs.py` Fahrplan, `places.py` Ortsteile und Einwohner, `walk.py` Fußwege, `access.py` Weg zur Haltestelle, `router.py` Reisezeit-Rechner, `reach.py` Reisezeit von Tür zu Tür und Reichweite, `nightlife.py` Ausgehviertel und junge Einwohner, `heimweg.py` Heimweg bei Nacht, `viertel.py` Viertel zu Viertel, `schluss.py` Wann ist Schluss, `massnahmen.py` Maßnahmen im Nachtnetz, `menschen.py` Wohnort, Alter und Nutzen, `abgleich.py` Prüfung gegen die Fahrplanauskunft, `schaubilder.py` Schaubilder für den Bericht, `report.py` Bericht als PDF, `plots.py` Abbildungen) |
| `tests/` | Tests, laufen ohne Daten und ohne Internet |
| `notebooks/` | Jupyter-Notebooks, eins pro Schritt |
| `data/` | Daten (nicht im Repo) |
| `results/` | Abbildungen und Tabellen |
