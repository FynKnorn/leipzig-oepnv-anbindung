"""Schritt 6: Die Ergebnisse als gedruckter Bericht für Leser ohne den Code: A4-Seiten in HTML
und CSS, von Chrome auf der Windows-Seite als PDF gedruckt.

Die Abbildungen entstehen dafür ein zweites Mal ohne Kopf und mit größerer Schrift
(plots.REPORT, Ablage results/report/, nicht im Repo; --abbildungen zeichnet sie neu, rund
zehn Minuten). Überschrift, Lesehilfe und Kacheln setzt die Seite selbst, darunter steht, was
das Bild zeigt und was daraus folgt. Alle Zahlen im Text kommen aus den Tabellen in
results/tables, bis auf die wenigen in STAND. Nach dem Drucken meldet eine
Prüfung jede Seite, deren Text in die Fußzeile läuft.

    python -m anbindung.report "/mnt/c/Users/PC/Desktop/Projekte/OEPNV-Anbindung/Bericht.pdf"
"""

import argparse
import base64
import html
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

from anbindung import access, config, gtfs, heimweg, plots, reach, schaubilder
from anbindung.plots import de

CHROME = "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"
CHROME_PROFILE = r"C:\Users\PC\AppData\Local\Temp\anbindung-report-chrome"  # getrennt vom offenen Chrome
TITLE = "Wie weit kommt man in Leipzig mit Bus und Bahn?"
REPO = "github.com/FynKnorn/leipzig-oepnv-anbindung"
HEADS_FILE = plots.REPORT_DIR / "koepfe.json"  # was die Abbildungen ohne Kopf weglassen
ABGLEICH_FILE = config.TABLES_DIR / "abgleich.csv"  # entsteht in Schritt 5 (anbindung.abgleich)

# Zahlen, die in keiner Tabelle stehen: aus der Ausgabe von anbindung.heimweg und anbindung.reach
STAND = {"lokale": 288, "lokale_mit_zeiten": 166, "nachtlokale": 109, "zellen_alter_geheim": 38,
         "zellen": 8351, "nachtbus": "N1 bis N10, N17 und N60",
         "probe_startabstand": "128.142 (alle 5 Minuten), 143.151 (alle 7), 141.280 (alle 10) "
                               "oder 139.206 (alle 3)"}

OVERFLOW_CHECK = """<script>
addEventListener("load", () => {
  for (const page of document.querySelectorAll(".page")) {
    const end = page.querySelector("footer, .by");
    const foot = end ? end.getBoundingClientRect().top : page.getBoundingClientRect().bottom;
    let bottom = 0;
    for (const el of page.children)
      if (el !== end) bottom = Math.max(bottom, el.getBoundingClientRect().bottom);
    if (bottom > foot - 4) page.dataset.overflow = Math.round((bottom - foot + 4) / 3.78);
  }
});
</script>"""

CSS = """
@font-face { font-family: Inter; font-weight: 400; src: url(data:font/ttf;base64,{400}); }
@font-face { font-family: Inter; font-weight: 500; src: url(data:font/ttf;base64,{500}); }
@font-face { font-family: Inter; font-weight: 600; src: url(data:font/ttf;base64,{600}); }
@font-face { font-family: Inter; font-weight: 700; src: url(data:font/ttf;base64,{700}); }
:root { --ink: #0b0b0b; --secondary: #52514e; --muted: #898781; --line: #e8e7e1;
        --tile: #f6f5f2; --blue: #2a78d6; --orange: #eb6834; --night: #33405a; }
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; }
body { font: 400 9pt/1.5 Inter, sans-serif; color: var(--ink); background: #dcdad3;
       -webkit-print-color-adjust: exact; print-color-adjust: exact;
       font-feature-settings: "tnum" 0, "cv11" 1; }
@media screen { .page { margin: 6mm auto; box-shadow: 0 1mm 4mm rgba(0,0,0,.12); } }
.page { width: 210mm; height: 297mm; padding: 13mm 16mm 0; position: relative;
        overflow: hidden; background: #fff; break-after: page; }
.kicker { display: flex; gap: 2.2mm; font: 600 7.5pt Inter; letter-spacing: .07em;
          text-transform: uppercase; color: var(--blue); }
.kicker .right { margin-left: auto; color: var(--muted); }
h1 { font: 700 23pt/1.12 Inter; letter-spacing: -.02em; margin: 4.5mm 0 3mm; }
h2 { font: 600 11pt/1.3 Inter; margin: 0 0 2mm; }
h3 { font: 600 8pt/1.3 Inter; letter-spacing: .06em; text-transform: uppercase;
     color: var(--secondary); margin: 0 0 1.8mm; }
p { margin: 0 0 2.5mm; }
p, li, td, .terms div, .tile span { text-wrap: pretty; }
h1, h2, .lead { text-wrap: balance; }
.lead { font-size: 10pt; line-height: 1.5; color: var(--secondary); margin: 0 0 4mm; }
.tiles { display: grid; gap: 3mm; margin: 5mm 0; }
.tile { background: var(--tile); border-radius: 2.5mm; padding: 2.8mm 4mm 2.6mm; }
.tile b { display: block; font: 600 16pt/1.15 Inter; letter-spacing: -.01em; }
.tile span { display: block; font-size: 7.5pt; line-height: 1.35; color: var(--secondary);
             margin-top: 1mm; }
.tile.night { background: var(--night); color: #f0efec; }
.tile.night span { color: #c3c2b7; }
figure { margin: 4mm 0 0; }
figure img { display: block; width: 100%; }
figcaption { font-size: 6pt; line-height: 1.4; color: var(--muted); margin-top: 1.5mm; }
h1.fig { font-size: 17pt; line-height: 1.18; margin: 3.5mm 0 2mm; }
h2.fig { font-size: 13pt; line-height: 1.2; margin: 5mm 0 1.5mm; }
.how { font-size: 8.3pt; line-height: 1.45; color: var(--secondary); margin: 0; max-width: 165mm; }
.tiles.fig { margin: 4mm 0 0; }
.tiles.fig .tile { padding: 2.2mm 3.5mm 2mm; }
.tiles.fig .tile b { font-size: 13pt; }
.side { display: grid; gap: 6mm; align-items: start; margin-top: 2mm; }
.side > * { min-width: 0; }
.need td:first-child, .race td:nth-child(-n+3) { white-space: nowrap; }
.side figure { margin: 0; }
.home figure { margin: 4mm 16mm 0; }
.need figure { margin: 4mm 18mm 0; }
.method figure { margin: 4mm 20mm 0; }
.stops figure { margin: 4mm 18mm 0; }
.stops td:first-child { white-space: nowrap; }
.cols h3.next { break-before: column; }
.cols { column-count: 2; column-gap: 8mm; margin-top: 5mm; font-size: 8.5pt; line-height: 1.47; }
.cols > * { break-inside: avoid; }
.cols h3 { break-after: avoid; margin-top: 3.5mm; }
.cols > h3:first-child, .cols h3.next, .text > h3:first-child { margin-top: 0; }
.text h3 { margin-top: 4.5mm; }
.text { font-size: 8.5pt; line-height: 1.47; }
ul { margin: 0 0 2.5mm; padding-left: 4mm; }
li { margin-bottom: 1.8mm; }
table { width: 100%; border-collapse: collapse; margin: 3mm 0 4mm; font-size: 8pt; }
.text table { margin-top: 1mm; }
th { font: 600 6.5pt/1.3 Inter; letter-spacing: .05em; text-transform: uppercase;
     color: var(--muted); text-align: left; padding: 0 1.5mm 1.5mm; vertical-align: bottom; }
td { padding: 1.7mm 1.5mm 1.6mm; border-top: .25mm solid var(--line); vertical-align: top; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
td b { font-weight: 600; }
th.num { white-space: normal; }
.cols > ul { break-inside: auto; }
.cols li { break-inside: avoid; }
.small { font-size: 7.3pt; line-height: 1.5; color: var(--muted); }
.note { background: var(--tile); border-radius: 2.5mm; padding: 3mm 4mm; font-size: 8.3pt;
        margin: 2mm 0 3mm; }
.note b { font-weight: 600; }
.pill { display: inline-block; font: 600 6.8pt/1 Inter; padding: 1.1mm 2mm 1mm;
        border-radius: 5mm; white-space: nowrap; }
.pill.gleich { background: #e2f4ec; color: #0d7a52; }
.pill.knapp { background: #e3eefb; color: #1d5fae; }
.pill.abweichend { background: #fde9e0; color: #b3441a; }
.pill.offen { background: var(--tile); color: var(--secondary); }
.check table { font-size: 7.7pt; }
.check td { padding: 1.3mm 1.2mm 1.2mm; }
.check th { padding: 0 1.2mm 1.5mm; }
.check td:nth-child(-n+3) { white-space: nowrap; }
.check .tiles { margin: 3mm 0; }
.check .tile b { font-size: 14pt; }
footer { position: absolute; left: 16mm; right: 16mm; bottom: 8mm; display: flex;
         justify-content: space-between; font-size: 6.8pt; color: var(--muted);
         border-top: .25mm solid var(--line); padding-top: 2mm; }
code { font: 500 7.6pt "Cascadia Mono", Consolas, monospace; background: var(--tile);
       padding: 0 1mm; border-radius: 1mm; }

.trip { display: flex; gap: 1mm; margin: 3mm 0 2mm; }
.trip div { padding: 2.2mm 2.5mm; border-radius: 1.5mm; font-size: 7.6pt; line-height: 1.35; color: #fff; }
.trip b { display: block; font-size: 8.4pt; font-weight: 600; }
.trip .walk { background: #898781; flex: 2; } .trip .wait { background: #c9c7bf; color: var(--ink); flex: 1.3; }
.trip .ride { background: var(--blue); flex: 3; } .trip .change { background: #9ec5f4; color: var(--ink); flex: 1.5; }
.findings { list-style: none; padding: 0; margin: 2mm 0 0; counter-reset: n; }
.findings li { display: grid; grid-template-columns: 9mm 1fr; gap: 3mm; padding: 2.3mm 0;
               border-top: .25mm solid var(--line); margin: 0; font-size: 8.8pt; }
.findings li::before { counter-increment: n; content: counter(n); width: 7mm; height: 7mm;
                       border-radius: 50%; background: var(--ink); color: #fff;
                       font: 700 8.5pt/7mm Inter; text-align: center; }
.findings b { display: block; font-size: 9.8pt; font-weight: 600; }
.terms { display: grid; grid-template-columns: 1fr 1fr; gap: 0 8mm; margin: 0; font-size: 8.2pt; }
.terms div { padding: 2.4mm 0; border-top: .25mm solid var(--line); }
.terms b { font-weight: 600; }
.block { margin-top: 7mm; }
.block > h2 { padding-bottom: 2mm; border-bottom: .5mm solid var(--ink); margin-bottom: 0; }

.cover { padding-top: 16mm; }
.cover .bar { display: flex; gap: 1.5mm; margin: 8mm 0 7mm; }
.cover .bar span { height: 2.2mm; flex: 1; border-radius: 1mm; }
.cover h1 { font-size: 36pt; line-height: 1.05; margin: 0 0 5mm; max-width: 160mm; }
.cover .subtitle { font-size: 12.5pt; line-height: 1.45; color: var(--secondary);
                   max-width: 165mm; margin: 0 0 7mm; }
.cover .about { column-count: 3; column-gap: 7mm; font-size: 8.4pt; line-height: 1.55; }
.cover .about p { break-inside: avoid; margin: 0; }
.toc { margin-top: 7mm; }
.toc > h2 { padding-bottom: 2.5mm; border-bottom: .5mm solid var(--ink); margin: 0; }
.toc .halves { display: grid; grid-template-columns: 1fr 1fr; gap: 0 10mm; }
.toc h3 { margin: 4.5mm 0 1.8mm; }
.toc .entry { display: grid; grid-template-columns: 9mm 1fr; padding: 1.25mm 0 1.2mm;
              border-top: .25mm solid var(--line); line-height: 1.35; }
.toc .p { font: 600 9pt/1.35 Inter; color: var(--muted); font-variant-numeric: tabular-nums; }
.toc .name { font-size: 9.2pt; font-weight: 500; }
.toc .what { display: block; color: var(--secondary); font-size: 7.7pt; font-weight: 400;
             margin-top: .4mm; }
.by { position: absolute; left: 16mm; right: 16mm; bottom: 12mm; font-size: 8pt;
      line-height: 1.6; color: var(--secondary); border-top: .25mm solid var(--line);
      padding-top: 3mm; }
.by b { color: var(--ink); }
"""

# Schlüssel, Teil, Titel im Inhaltsverzeichnis, worum es geht
CHAPTERS = [
    ("overview", "Grundlagen", "Das Wichtigste auf einer Seite", "sechs Ergebnisse, sechs Begriffe"),
    ("method", "Grundlagen", "So wird gemessen", "eine Reise von Tür zu Tür, am Beispiel Lausen"),
    ("stops", "Die Stadt in 30 Minuten", "Der Weg zur Haltestelle", "wie weit ist die nächste Abfahrt?"),
    ("reach", "Die Stadt in 30 Minuten", "Reichweite auf der Karte", "Tag, Nacht und Sonntag im Vergleich"),
    ("ranking", "Die Stadt in 30 Minuten", "Alle 63 Ortsteile", "die Rangliste vom Zentrum bis zum Rand"),
    ("profile", "Die Stadt in 30 Minuten", "Der Tag in Stunden", "jede Stunde von Dienstag, Samstag, Sonntag"),
    ("network", "Die Stadt in 30 Minuten", "Das Netz bei Tag und Nacht", "was nachts vom Netz übrig bleibt"),
    ("timemap", "Die Stadt in 30 Minuten", "Die Zeitkarte", "Leipzig, verzerrt nach der Reisezeit"),
    ("ranks", "Die Stadt in 30 Minuten", "Wer nachts gewinnt und verliert", "Platz am Tag gegen Platz in der Nacht"),
    ("quarters", "Die Nacht am Wochenende", "Acht Ausgehviertel", "wo die Lokale sind, wo junge Leute wohnen"),
    ("home", "Die Nacht am Wochenende", "Der Heimweg bei Nacht", "wie viele in 30 Minuten zu Hause wären"),
    ("need", "Die Nacht am Wochenende", "Wo der Nachholbedarf liegt", "Rangliste der Verbindungen"),
    ("race", "Die Nacht am Wochenende", "Bus, Rad oder zu Fuß", "vier Heimwege im Rennen, Gegenprobe"),
    ("check", "Einordnung", "Prüfung von Hand", "15 Stichproben gegen die Fahrplanauskunft"),
    ("limits", "Einordnung", "Was der Bericht nicht kann", "Annahmen und Schwachstellen"),
    ("tech", "Einordnung", "Technik und Daten", "Rechenweg, Quellen, Lizenzen"),
]


def _font_css() -> str:
    css = CSS
    for weight in (400, 500, 600, 700):
        data = base64.b64encode((plots.FONT_DIR / f"Inter-{weight}.ttf").read_bytes()).decode()
        css = css.replace("{%d}" % weight, data)
    return css


def draw_figures() -> None:
    """Alle Abbildungen ohne Kopf nach results/report/ zeichnen. Dafür laufen die Auswertungen
    noch einmal (ohne den Tagesgang, der aus seiner Tabelle kommt); was sie weglassen, steht
    danach in koepfe.json."""
    plots.REPORT = {}
    try:
        access.main()
        reach.main()
        heimweg.main()
        schaubilder.main()
        plots.day_profile(pd.read_csv(config.TABLES_DIR / "tagesgang_stadt.csv"))
        HEADS_FILE.write_text(json.dumps(plots.REPORT, ensure_ascii=False, indent=1), encoding="utf-8")
    finally:
        plots.REPORT = None


def _head(f: "Facts", name: str, level: int = 1) -> str:
    """Überschrift, Lesehilfe und Kacheln einer Abbildung, wie die Abbildung selbst sie sonst trägt."""
    head = f.heads[name]
    cells = _tiles([(value, label) for value, label in head["kacheln"]], cls="fig") if head["kacheln"] else ""
    return (f'<h{level} class="fig">{html.escape(head["titel"])}</h{level}>'
            f'<p class="how">{html.escape(head["lesehilfe"])}</p>{cells}')


def _image(f: "Facts", name: str) -> str:
    data = base64.b64encode((plots.REPORT_DIR / f"{name}.png").read_bytes()).decode()
    return (f'<figure><img src="data:image/png;base64,{data}">'
            f'<figcaption>{html.escape(f.heads[name].get("quellen", ""))}</figcaption></figure>')


def _figure(f: "Facts", name: str) -> str:
    return _head(f, name) + _image(f, name)


def _tiles(items: list[tuple[str, str]], night: tuple[int, ...] = (), cls: str = "") -> str:
    cells = "".join(f'<div class="tile{" night" if i in night else ""}"><b>{value}</b>'
                    f"<span>{label}</span></div>" for i, (value, label) in enumerate(items))
    return f'<div class="tiles {cls}" style="grid-template-columns: repeat({len(items)}, 1fr)">{cells}</div>'


def _table(head: list[str], rows: list[list[str]], text_columns: int = 1) -> str:
    """Eine Tabelle; die ersten `text_columns` Spalten stehen links, der Rest als Zahl rechts."""
    def cells(tag: str, row: list[str]) -> str:
        return "".join(f'<{tag}{"" if i < text_columns else " class=num"}>{cell}</{tag}>'
                       for i, cell in enumerate(row))
    body = "".join(f"<tr>{cells('td', row)}</tr>" for row in rows)
    return f"<table><tr>{cells('th', head)}</tr>{body}</table>"


def _short(quarter: str) -> str:
    """'Eisenbahnstraße (Volkmarsdorf)' -> 'Eisenbahnstraße'."""
    return re.sub(r" \(.*\)$", "", quarter)


def _stop(name: str) -> str:
    return html.escape(name.removeprefix("Leipzig, ").removeprefix("Leipzig-").replace(" (Tram/Bus)", ""))


def _date(day) -> str:
    return f"{day.day}.{day.month}.{day.year}"


class Facts:
    """Die Tabellen aus results/tables und die Zahlen, die der Text daraus braucht."""

    def __init__(self) -> None:
        tables = config.TABLES_DIR
        self.reach = pd.read_csv(tables / "reichweite.csv")
        self.stops = pd.read_csv(tables / "haltestellen_naehe.csv")
        self.day = pd.read_csv(tables / "tagesgang_stadt.csv")
        self.per_district = pd.read_csv(tables / "tagesgang_ortsteile.csv")
        self.quarters = pd.read_csv(tables / "heimweg_ausgehviertel.csv")
        self.relations = (pd.read_csv(tables / "heimweg_verbindungen.csv")
                          .sort_values("verlorene_stunden", ascending=False).reset_index(drop=True))
        self.counter = pd.read_csv(tables / "heimweg_gegenprobe.csv")
        self.check = pd.read_csv(ABGLEICH_FILE, dtype=str) if ABGLEICH_FILE.exists() else None
        self.heads = json.loads(HEADS_FILE.read_text(encoding="utf-8"))
        self.population = int(self.reach["einwohner"].sum())
        self.walk = int(self.day["zu_fuss"].iloc[0])
        feed = gtfs.latest_feed()
        self.feed_date = _date(pd.Timestamp(re.search(r"\d{4}-\d{2}-\d{2}", feed.parent.name).group()))
        self.valid = " bis ".join(_date(day) for day in gtfs.validity(feed))

    def city(self, window: str) -> float:
        """Erreichbare Einwohner im Schnitt über alle Leipziger."""
        r = self.reach
        return (r["einwohner"] * r[f"erreichbar_{window}"]).sum() / self.population

    def edge(self, window: str, best: bool) -> tuple[str, int]:
        column = self.reach[f"erreichbar_{window}"]
        row = self.reach.loc[column.idxmax() if best else column.idxmin()]
        return row["ortsteil"], int(row[f"erreichbar_{window}"])

    def near(self, window: str, minutes: int) -> float:
        """Anteil der Einwohner mit einer Abfahrt in so vielen Gehminuten, in Prozent."""
        part = self.stops[self.stops["zeitfenster"] == window]
        return (part["einwohner"] * part[f"anteil_{minutes}_gehminuten"]).sum() / part["einwohner"].sum()

    def hours(self, day: str, hours: range, column: str) -> float:
        part = self.day[(self.day["tag"] == day) & self.day["stunde"].isin(hours)]
        return part[column].mean()

    def peak(self, day: str, best: bool) -> tuple[int, int]:
        part = self.day[self.day["tag"] == day]
        row = part.loc[part["spontan"].idxmax() if best else part["spontan"].idxmin()]
        return int(row["spontan"]), int(row["stunde"])


def _page(f: Facts, key: str, body: str, at: dict) -> str:
    part, title = next((part, title) for k, part, title, _ in CHAPTERS if k == key)
    return (f'<section class="page {key}"><div class="kicker"><span>{title}</span>'
            f'<span class="right">{part}</span></div>{body}'
            f"<footer><span>{TITLE} · Fahrplanstand {f.feed_date}</span>"
            f"<span>{at[key]}</span></footer></section>")


def cover_page(f: Facts, at: dict) -> str:
    parts = list(dict.fromkeys(part for _, part, _, _ in CHAPTERS))
    halves = ""
    for group in (parts[:2], parts[2:]):
        halves += "<div>"
        for part in group:
            halves += f"<h3>{part}</h3>" + "".join(
                f'<div class="entry"><span class="p">{at[key]}</span><span class="name">{title}'
                f'<span class="what">{what}</span></span></div>'
                for key, chapter_part, title, what in CHAPTERS if chapter_part == part)
        halves += "</div>"
    toc = f'<div class="halves">{halves}</div>'
    return f"""<section class="page cover">
  <div class="kicker"><span>Bus und Bahn in Leipzig</span><span class="right">Bericht · Fahrplanstand {f.feed_date}</span></div>
  <div class="bar"><span style="background: var(--blue)"></span><span style="background: #9ec5f4"></span>
    <span style="background: var(--orange)"></span><span style="background: var(--night)"></span></div>
  <h1>{TITLE}</h1>
  <p class="subtitle">Für alle 63 Ortsteile gerechnet: Wie viele Menschen erreicht man in
  30 Minuten von Tür zu Tür, am Tag, in der Nacht und am Wochenende? Und kommt man nachts aus
  den Ausgehvierteln nach Hause?</p>
  <div class="about">
    <p><b>Worum es geht.</b> Ob ein Ortsteil gut angebunden ist, hängt nicht nur davon ab, ob
    dort eine Haltestelle steht, sondern wohin man von ihr in vertretbarer Zeit kommt. Dieser
    Bericht rechnet das aus dem veröffentlichten Fahrplan aus: für jede bewohnte Ecke der Stadt,
    für jede Stunde des Tages und mit einem Maß, das jeder versteht.</p>
    <p><b>Woher die Zahlen kommen.</b> Aus dem Soll-Fahrplan des Mitteldeutschen
    Verkehrsverbunds (Straßenbahn, Bus, S-Bahn und Zug), den Einwohnerzahlen des Zensus 2022 im
    100-Meter-Raster und OpenStreetMap. Alle Daten sind offen, der Rechenweg steht ab Seite
    {at["tech"]}.</p>
    <p><b>Was der Bericht nicht ist.</b> Ein unabhängiges Studienprojekt, nicht im Auftrag der
    Stadt, der LVB oder des MDV. Er zählt keine Fahrgäste und kennt keine Verspätungen: Er
    zeigt, was der Fahrplan verspricht. Was daraus folgt und was nicht, steht auf Seite
    {at["limits"]}.</p>
  </div>
  <div class="toc"><h2>Inhalt</h2>{toc}</div>
  <div class="by"><b>Fyn Knorn</b> · Master Data Science, Universität Leipzig<br>
  Code und alle Tabellen: {REPO} · Fahrplan gültig {f.valid}</div>
</section>"""


def overview_page(f: Facts, at: dict) -> str:
    day, sunday, night = f.city("tagsüber"), f.city("wochenende"), f.city("nachts")
    (best, most), (worst, least) = f.edge("tagsüber", True), f.edge("tagsüber", False)
    share = lambda value: de(100 * value / f.population)  # noqa: E731
    q = f.quarters
    extra = q["mittel_nacht_spontan_min"] - q["mittel_tag_min"]
    plan_night, spont_night = f.hours("Dienstag", range(4), "geplant"), f.hours("Dienstag", range(4), "spontan")
    top = f.relations.iloc[0]
    tiles = _tiles([(de(day), f"Menschen erreicht man im Schnitt an einem Dienstagmorgen ({share(day)} % der Stadt)"),
                    (de(sunday), f"am Sonntagvormittag ({share(sunday)} %)"),
                    (de(night), f"in der Nacht auf Dienstag ({share(night)} %), so viele wie zu Fuß"),
                    (f"× {de(most / least)}", f"liegt zwischen {best} und {worst}")], night=(2,))
    return _page(f, "overview", f"""
  <h1>Das Wichtigste auf einer Seite</h1>
  <p class="lead">Die Kennzahl des Berichts: Wie viele der {de(f.population)} Leipzigerinnen und
  Leipziger wohnen so, dass man sie in 30 Minuten von Tür zu Tür erreicht, mit Fußweg, Warten,
  Fahren und Umsteigen?</p>
  {tiles}
  <ol class="findings">
    <li><div><b>Am Tag erreicht man ein knappes Viertel der Stadt.</b> Dienstags zwischen 7 und
    9 Uhr sind es im Schnitt {de(day)} Menschen, sonntags zwischen 10 und 12 Uhr {de(sunday)}.
    (Seite {at["reach"]})</div></li>
    <li><div><b>Zwischen Zentrum und Rand liegt der Faktor {de(most / least)}.</b> Im Ortsteil
    {best} erreicht man tagsüber {de(most)} Menschen, in {worst} {de(least)}. (Seite
    {at["ranking"]})</div></li>
    <li><div><b>In der Nacht unter der Woche hilft der Nahverkehr nur, wenn man den Fahrplan
    kennt.</b> Wer zwischen 1 und 3 Uhr einfach losgeht, erreicht {de(night)} Menschen; ganz ohne
    Bus und Bahn, nur zu Fuß, wären es {de(f.walk)}. (Seite {at["reach"]})</div></li>
    <li><div><b>Mit Blick auf den Fahrplan verdoppelt sich die Reichweite in der Nacht.</b> Wer
    zwischen 0 und 4 Uhr passend zur Abfahrt geht, erreicht am Dienstag {de(plan_night)} statt
    {de(spont_night)} Menschen. (Seite {at["profile"]})</div></li>
    <li><div><b>Aus den Ausgehvierteln dauert der Heimweg nachts {de(extra.min())} bis
    {de(extra.max())} Minuten länger als am Tag,</b> wenn man spontan geht. Das Fahrrad ist aus
    jedem der acht Viertel schneller. (Seite {at["home"]})</div></li>
    <li><div><b>Am meisten fehlt nachts zwischen den Vierteln, nicht ins Zentrum.</b> An der
    Spitze der Rangliste steht {_short(top["ausgehviertel"])} → {top["ortsteil"]}:
    {de(top["nacht_spontan_min"])} Minuten in der Nacht, {de(top["tag_min"])} am Tag. (Seite
    {at["need"]})</div></li>
  </ol>
  <div class="block"><h2>Sechs Begriffe, die immer wieder vorkommen</h2>
  <div class="terms">
    <div><b>Von Tür zu Tür.</b> Eine Reise beginnt und endet an der Haustür: Fußweg zum Halt,
    Warten, Fahren, Umsteigen, Fußweg zum Ziel.</div>
    <div><b>Erreichbare Einwohner.</b> Alle Menschen, deren Wohnort man so in höchstens
    30 Minuten erreicht. Wo viele wohnen, sind auch Läden, Ärzte und Freunde.</div>
    <div><b>Spontan.</b> Man geht los, wann man will. Ein Ziel zählt, wenn es bei mehr als der
    Hälfte aller Startzeiten in 30 Minuten klappt.</div>
    <div><b>Nach Fahrplan.</b> Man schaut vorher nach und geht passend zur Abfahrt. Ein Ziel
    zählt, wenn es bei mindestens einer Startzeit der Stunde klappt.</div>
    <div><b>Ausgehpotenzial.</b> Die Einwohner eines Ortes, nach Alter gewichtet: Jüngere
    zählen mehr, weil sie öfter nachts unterwegs sind. Eine Annahme, keine Messung.</div>
    <div><b>Verlorene Stunden.</b> Wie viel länger der Heimweg nachts dauert als am Tag, mal
    die Menschen, die ihn fahren könnten. Zeigt, wo der Nachholbedarf am größten ist.</div>
  </div></div>""", at)


def method_page(f: Facts, at: dict) -> str:
    windows = config.TIME_WINDOWS
    when = "; ".join(f"{name}: {plots.WEEKDAYS[day.weekday()]}, {_date(day)}, {int(lo[:2])} bis {int(hi[:2])} Uhr"
                     for name, (day, lo, hi) in windows.items())
    return _page(f, "method", f"""
  {_figure(f, "reichweite_beispiel")}
  <div class="cols">
    <h3>Eine Reise, wie man sie wirklich macht</h3>
    <p>Gerechnet wird von Tür zu Tür: zu Fuß zur Haltestelle, warten, fahren, wenn nötig
    umsteigen, zu Fuß zum Ziel. Ist Laufen schneller als jede Verbindung, läuft man ganz. Das
    Bild zeigt das für einen Start in Lausen, an der Endstelle der Linie 1: Blau sind alle
    bewohnten Orte, die man in 30 Minuten erreicht.</p>
    <h3>Startpunkte und Ziele</h3>
    <p>Die Stadt ist in Felder von 100 mal 100 Metern geteilt. In {de(STAND["zellen"])} davon
    wohnen laut Zensus 2022 Menschen, zusammen {de(f.population)}. Jedes bewohnte Feld ist
    einmal Start und für alle anderen Ziel. Der Wert eines Ortsteils ist der Durchschnitt über
    seine Einwohner.</p>
    <h3>Warum 30 Minuten?</h3>
    <p>Eine halbe Stunde ist ein Weg, den man im Alltag ohne Zögern macht: zur Arbeit, zum
    Arzt, zu Freunden. Länger als das, und man überlegt, ob man fährt.</p>
    <h3>Wann man losgeht, entscheidet mit</h3>
    <p>Wer die Bahn gerade verpasst, braucht länger. Deshalb startet die Rechnung in jedem
    Zeitfenster alle {config.START_STEP_MIN} Minuten neu. „Spontan“ zählt ein Ziel, wenn es bei
    mehr als der Hälfte dieser Starts klappt, „nach Fahrplan“, wenn es bei mindestens einem
    klappt. Am Tag liegen beide nah beieinander, nachts weit auseinander.</p>
    <h3>Drei Zeitfenster, dann jede Stunde</h3>
    <p>Die Karten vergleichen drei Zeitfenster ({when}). Die Woche liegt außerhalb von Ferien
    und Feiertagen. Seite {at["profile"]} rechnet dasselbe für jede einzelne Stunde.</p>
    <h3>Fußwege</h3>
    <p>Gehzeiten sind aus der Luftlinie geschätzt: {de(config.WALK_SPEED_M_PER_MIN * 0.06, 1)} km/h
    und {de(100 * (config.WALK_DETOUR - 1))} % Umweg, weil niemand quer durch Häuser läuft. Zu
    einer Haltestelle läuft in dieser Rechnung niemand länger als {de(config.MAX_WALK_MIN)} Minuten.</p>
  </div>
  <div class="block"><h2>Eine Reise in ihren Teilen</h2></div>
  <div class="trip">
    <div class="walk"><b>Fußweg</b>zur Haltestelle, höchstens {de(config.MAX_WALK_MIN)} Minuten</div>
    <div class="wait"><b>Warten</b>bis zur Abfahrt</div>
    <div class="ride"><b>Fahrt</b>mit Bus, Straßenbahn, S-Bahn oder Zug</div>
    <div class="change"><b>Umsteigen</b>mindestens {config.MIN_CHANGE_S // 60} Minuten</div>
    <div class="ride"><b>Fahrt</b>mit der nächsten Linie</div>
    <div class="walk"><b>Fußweg</b>bis zur Haustür am Ziel</div>
  </div>
  <p class="text">Alle Teile zusammen sind die Reisezeit von Tür zu Tür. Das Warten gehört dazu:
  Es ist der Teil, der sich zwischen Tag und Nacht am stärksten ändert.</p>""", at)


def stops_page(f: Facts, at: dict) -> str:
    names = {"tagsüber": "tagsüber (Dienstag, 7 bis 9 Uhr)", "Wochenende": "Wochenende (Sonntag, 10 bis 12 Uhr)",
             "nachts": "nachts (Dienstag, 1 bis 3 Uhr)"}
    rows = [[label, f"{de(f.near(w, 5), 1)} %", f"{de(f.near(w, 15), 1)} %"] for w, label in names.items()]
    wide = f.stops.pivot(index="ortsteil", columns="zeitfenster")
    worst = wide.sort_values(("anteil_5_gehminuten", "nachts")).head(5)
    far = [[name, de(row[("einwohner", "nachts")]), f'{de(row[("anteil_5_gehminuten", "tagsüber")])} %',
            f'{de(row[("anteil_5_gehminuten", "nachts")])} %', f'{de(row[("anteil_15_gehminuten", "nachts")])} %',
            de(row[("abfahrten_pro_stunde", "nachts")], 1)] for name, row in worst.iterrows()]
    night = f.stops[f.stops["zeitfenster"] == "nachts"]
    cut = night[night["anteil_15_gehminuten"] < 5]
    day = f.stops[f.stops["zeitfenster"] == "tagsüber"]
    most, least = day.loc[day["abfahrten_pro_stunde"].idxmax()], day.loc[day["abfahrten_pro_stunde"].idxmin()]
    return _page(f, "stops", f"""
  {_figure(f, "weg_zur_haltestelle")}
  <div class="cols" style="margin-top: 2mm">
    <h3>Was das Bild zeigt</h3>
    <p>Die einfachste Frage zuerst: Wie weit ist es von der Haustür zur nächsten Haltestelle,
    an der im Zeitfenster überhaupt etwas abfährt? Ein Halt ohne Abfahrt in den zwei Stunden
    zählt nicht.</p>
    <h3 class="next">Was daraus folgt</h3>
    <ul>
      <li><b>Am Tag ist fast jeder versorgt.</b> {de(f.near("tagsüber", 5))} von 100 Leipzigern
      haben eine Abfahrt in fünf Gehminuten. In 15 Gehminuten sind es {rows[0][2]}, am Sonntag
      {rows[1][2]}, nachts {rows[2][2]}.</li>
      <li><b>Nachts sind {len(cut)} Ortsteile ganz abgehängt.</b> In {", ".join(cut["ortsteil"])}
      (zusammen {de(cut["einwohner"].sum())} Einwohner) liegt zwischen 1 und 3 Uhr für so gut
      wie niemanden eine Abfahrt in 15 Gehminuten.</li>
      <li><b>Wie oft etwas fährt, unterscheidet sich um den Faktor
      {de(most["abfahrten_pro_stunde"] / least["abfahrten_pro_stunde"])}.</b> Im Ortsteil
      {most["ortsteil"]} fahren tagsüber in fünf Gehminuten im Schnitt
      {de(most["abfahrten_pro_stunde"])} Fahrten pro Stunde ab (alle Linien und Richtungen), in
      {least["ortsteil"]} {de(least["abfahrten_pro_stunde"], 1)}.</li>
    </ul>
  </div>
  <div class="block"><h2>Die fünf Ortsteile mit dem weitesten Weg zur Abfahrt bei Nacht</h2></div>
  {_table(["Ortsteil", "Einwohner", "tagsüber in 5 Gehminuten", "nachts in 5 Gehminuten",
           "nachts in 15 Gehminuten", "Fahrten je Stunde, nachts"], far)}
  <p class="small">Anteil der Einwohner des Ortsteils. Eine Haltestelle in der Nähe sagt noch
  nicht, wohin man von ihr kommt: Das klärt die nächste Seite.</p>""", at)


def reach_page(f: Facts, at: dict) -> str:
    windows = [("tagsüber", "tagsüber (Di, 7 bis 9 Uhr)"), ("wochenende", "Wochenende (So, 10 bis 12 Uhr)"),
               ("nachts", "nachts (Di, 1 bis 3 Uhr)")]
    rows = []
    for key, label in windows:
        (best, most), (worst, least) = f.edge(key, True), f.edge(key, False)
        rows.append([label, f"{de(f.city(key))} ({de(100 * f.city(key) / f.population)} %)",
                     f"{best}: {de(most)}", f"{worst}: {de(least)}"])
    median = f.reach["nachts_in_prozent_vom_tag"].median()
    centre = f.reach.loc[f.reach["erreichbar_tagsüber"].idxmax()]
    flat = f.reach.loc[f.reach["nachts_in_prozent_vom_tag"].idxmax()]
    return _page(f, "reach", f"""
  {_figure(f, "reichweite_karten")}
  {_table(["Zeitfenster", "Stadtweit im Schnitt erreichbar", "Bester Ortsteil", "Schlechtester Ortsteil"], rows)}
  <div class="cols" style="margin-top: 2mm">
    <ul>
      <li><b>Die Reichweite fällt von innen nach außen.</b> Dunkelblau sind die Innenstadt und
      die dicht bebauten Viertel ringsum. Orange sind Orte am Rand, von denen aus man in
      30 Minuten weniger als 10.000 Menschen erreicht.</li>
      <li><b>Am Sonntag bleibt das Muster, eine Stufe heller.</b> Die Stadt verliert gegenüber
      dem Dienstagmorgen {de(100 - 100 * f.city("wochenende") / f.city("tagsüber"))} % ihrer
      Reichweite.</li>
      <li><b>Dienstagnacht bringt der Nachtverkehr spontan nichts.</b> Im Schnitt sind
      {de(f.city("nachts"))} Menschen erreichbar, rein zu Fuß wären es {de(f.walk)}. Die
      Nachtbusse fahren stündlich: Wer zu einer beliebigen Zeit losgeht, wartet meist zu lange,
      um in 30 Minuten weiter zu kommen als zu Fuß.</li>
      <li><b>Das liegt auch an der Messregel.</b> „Spontan“ verlangt, dass es bei mehr als der
      Hälfte der Starts klappt. Wer sich nach dem Fahrplan richtet, kommt nachts deutlich
      weiter (Seite {at["profile"]}).</li>
      <li><b>Wer am Tag viel hat, verliert nachts am meisten.</b> Der mittlere Ortsteil behält
      nachts {de(median)} % seiner Reichweite vom Tag, {centre["ortsteil"]} nur
      {de(centre["nachts_in_prozent_vom_tag"])} %. In {flat["ortsteil"]} ändert die Nacht fast
      nichts: Auch am Tag kommt man dort in 30 Minuten kaum weiter, als die Füße tragen.</li>
    </ul>
  </div>""", at)


def ranking_page(f: Facts, at: dict) -> str:
    table = f.reach.sort_values("rang_tagsüber")
    row = lambda r: [f'{int(r["rang_tagsüber"])}. {r["ortsteil"]}', de(r["erreichbar_tagsüber"]),  # noqa: E731
                     de(r["erreichbar_nachts"])]
    head = ["Ortsteil", "tagsüber", "nachts"]
    half = table[table["erreichbar_tagsüber"] >= f.city("tagsüber")]
    return _page(f, "ranking", f"""
  {_head(f, "reichweite_rangliste")}
  <div class="side" style="grid-template-columns: 112mm 1fr">
    {_image(f, "reichweite_rangliste")}
    <div class="text">
      <h3>Was das Bild zeigt</h3>
      <p>Alle 63 Ortsteile, sortiert nach der Reichweite am Dienstagmorgen. Jede Zeile zeigt
      drei Werte: Tag, Sonntag und Nacht.</p>
      <h3>Die fünf besten</h3>
      {_table(head, [row(r) for _, r in table.head(5).iterrows()])}
      <h3>Die fünf schwächsten</h3>
      {_table(head, [row(r) for _, r in table.tail(5).iterrows()])}
      <h3>Was daraus folgt</h3>
      <ul>
        <li><b>Die Rangliste fällt steil.</b> Nur {len(half)} der 63 Ortsteile liegen über dem
        Schnitt der Stadt von {de(f.city("tagsüber"))}.</li>
        <li><b>Unten stehen eingemeindete Dörfer.</b> Dort wohnen wenige Menschen, und der nächste größere Ortsteil liegt
        für eine halbe Stunde von Tür zu Tür oft schon zu weit weg.</li>
        <li><b>Nachts rückt alles zusammen.</b> Weil spontan fast nur der Fußweg bleibt,
        entscheidet dann, wie dicht ein Ortsteil bebaut ist, nicht mehr, welche Linie dort
        fährt.</li>
      </ul>
      <p class="small">Alle Werte: <code>results/tables/reichweite.csv</code></p>
    </div>
  </div>""", at)


def profile_page(f: Facts, at: dict) -> str:
    days = ["Dienstag", "Samstag", "Sonntag"]
    def line(label: str, value) -> list[str]:
        return [label, *[value(day) for day in days]]
    peak = lambda best: lambda day: "{} ({} Uhr)".format(de(f.peak(day, best)[0]), f.peak(day, best)[1])  # noqa: E731
    mean = lambda hours, column: lambda day: de(f.hours(day, hours, column))  # noqa: E731
    night, noon = range(0, 4), range(12, 16)
    rows = [line("beste Stunde, spontan", peak(True)), line("schwächste Stunde, spontan", peak(False)),
            line("0 bis 4 Uhr im Mittel, spontan", mean(night, "spontan")),
            line("0 bis 4 Uhr im Mittel, nach Fahrplan", mean(night, "geplant")),
            line("12 bis 16 Uhr im Mittel, spontan", mean(noon, "spontan")),
            line("12 bis 16 Uhr im Mittel, nach Fahrplan", mean(noon, "geplant"))]
    gain = lambda hours: f.hours("Dienstag", hours, "geplant") / f.hours("Dienstag", hours, "spontan")  # noqa: E731
    tue = f.day[f.day["tag"] == "Dienstag"].set_index("stunde")["spontan"]
    top_hours = tue[tue >= 0.95 * tue.max()].index
    full = (int(top_hours.min()), int(top_hours.max()) + 1)
    sat_day = f.day[f.day["tag"] == "Samstag"].set_index("stunde")["spontan"]
    sat = int(sat_day[sat_day >= 0.95 * sat_day.max()].index.min())
    low = f.day[(f.day["tag"] == "Dienstag") & (f.day["spontan"] <= 1.05 * f.walk)]["stunde"]
    return _page(f, "profile", f"""
  {_figure(f, "tagesgang")}
  {_table(["Erreichbare Einwohner im Schnitt", *days], rows)}
  <div class="cols" style="margin-top: 2mm">
    <h3>Was das Bild zeigt</h3>
    <p>Dieselbe Kennzahl für jede Stunde von Dienstag, Samstag und Sonntag, in beiden Lesarten:
    spontan (man geht los, wann man will) und nach Fahrplan (man geht passend zur Abfahrt). Die
    Stunden 0 bis 4 am Samstag sind die Nacht von Freitag auf Samstag.</p>
    <p class="small">Zum Vergleich: Ganz ohne Bus und Bahn erreicht man zu Fuß {de(f.walk)} Menschen.</p>
    <h3 class="next">Was daraus folgt</h3>
    <ul>
      <li><b>Dienstags steht das volle Angebot von {full[0]} bis {full[1]} Uhr.</b> In diesen Stunden
      schwankt die spontane Reichweite um weniger als 5 %; einen Einbruch am Mittag gibt es
      nicht. Am Samstag ist diese Höhe erst um {sat} Uhr erreicht.</li>
      <li><b>Dienstags bringt der Nahverkehr in {len(low)} Nachtstunden spontan höchstens 5 % mehr
      als die eigenen Füße</b> (Stunden ab {" und ".join(str(h) for h in low)} Uhr).</li>
      <li><b>Nachts lohnt der Blick auf den Fahrplan am meisten.</b> Zwischen 0 und 4 Uhr
      erreicht man am Dienstag nach Fahrplan das {de(gain(night), 1)}-Fache der spontanen
      Reichweite, mittags das {de(gain(noon), 1)}-Fache.</li>
      <li><b>Am Wochenende ist die Nacht besser als unter der Woche,</b> jedenfalls für alle,
      die sich nach dem Fahrplan richten: {de(f.hours("Sonntag", night, "geplant"))} erreichbare
      Menschen in der Nacht auf Sonntag gegen {de(f.hours("Dienstag", night, "geplant"))} in der
      Nacht auf Dienstag.</li>
      <li><b>Tagsüber bleibt der Sonntag unter dem Werktag,</b> mittags um
      {de(100 - 100 * f.hours("Sonntag", noon, "spontan") / f.hours("Dienstag", noon, "spontan"))} %.</li>
    </ul>
  </div>""", at)


def network_page(f: Facts, at: dict) -> str:
    trips = f.heads["netz_tag_nacht"]["kacheln"][0][0].split(" → ")
    return _page(f, "network", f"""
  {_figure(f, "netz_tag_nacht")}
  <div class="cols">
    <h3>Was das Bild zeigt</h3>
    <p>Warum die Nacht so anders ist, sieht man am Netz. Jede Strecke ist so dick gezeichnet,
    wie oft dort in einer Stunde gefahren wird, in beiden Karten im selben Maßstab. Links der
    Samstagnachmittag, rechts dieselbe Stadt zwölf Stunden später.</p>
    <p>Am Nachmittag trägt ein dichtes Netz aus Straßenbahn, Bus und S-Bahn die Stadt:
    {trips[0]} Fahrten in einer Stunde. In der Nacht sind es {trips[1]}.</p>
    <h3 class="next">Was daraus folgt</h3>
    <ul>
      <li><b>Nachts bleibt ein Stern.</b> Es fahren die Nachtbusse ({STAND["nachtbus"]}), meist
      im Stundentakt. Bis auf die N60 führen alle über den Hauptbahnhof.</li>
      <li><b>Quer durch die Stadt heißt: über die Mitte.</b> Wer nachts von einem Stadtteil in
      einen anderen will, fährt zum Hauptbahnhof und wartet dort auf den Anschluss.</li>
      <li><b>Dünne Linien erklären die Nachtwerte.</b> Wo am Tag alle zehn Minuten etwas fährt,
      fährt nachts einmal in der Stunde etwas. Deshalb kommt weit, wer die Abfahrt kennt, und
      kaum weiter als zu Fuß, wer einfach losgeht (Seite {at["profile"]}).</li>
    </ul>
  </div>""", at)


def timemap_page(f: Facts, at: dict) -> str:
    return _page(f, "timemap", f"""
  {_figure(f, "zeitkarte")}
  <div class="cols">
    <h3>Was das Bild zeigt</h3>
    <p>Die Zeitkarte übersetzt Minuten in Entfernung. Jeder bewohnte Ort bleibt in seiner
    Himmelsrichtung, liegt aber so weit vom Hauptbahnhof entfernt, wie die Reise von dort bis
    zur Haustür dauert. Der innere Ring steht für 30 Minuten, der mittlere für 60.</p>
    <p>Die Farbe verrät, wie weit ein Ort in Wirklichkeit entfernt ist: Dunkelblau liegt nah am
    Hauptbahnhof, Hellblau weit draußen.</p>
    <h3 class="next">Was daraus folgt</h3>
    <ul>
      <li><b>Mit dem Rad behält die Stadt ihre Form.</b> Die Reisezeit wächst gleichmäßig mit
      der Entfernung; die Karte sieht aus wie ein Stadtplan.</li>
      <li><b>Am Tag rücken die Orte an den Linien nah heran.</b> Wer an einer S-Bahn oder
      Straßenbahn wohnt, ist schneller in der Mitte, als die Entfernung vermuten lässt; die
      Stadt bekommt Zacken.</li>
      <li><b>Nachts rückt die ganze Stadt auseinander.</b> Auch nahe Orte wandern nach außen,
      weil zur kurzen Fahrt das lange Warten kommt. Viele Punkte liegen dann jenseits des
      30-Minuten-Rings.</li>
    </ul>
  </div>""", at)


def ranks_page(f: Facts, at: dict) -> str:
    table = schaubilder.rank_change(f.per_district)
    row = lambda r: [r["ortsteil"], str(r["rang_tag"]), str(r["rang_nacht"]),  # noqa: E731
                     f'{r["wechsel"]:+d}'.replace("-", "−")]
    head = ["Ortsteil", "Tag", "Nacht", "Plätze"]
    up, down = table.nlargest(5, "wechsel"), table.nsmallest(5, "wechsel")
    still = int((table["wechsel"].abs() <= 3).sum())
    worst, first = down.iloc[0], up.iloc[0]
    return _page(f, "ranks", f"""
  {_head(f, "rangwechsel")}
  <div class="side" style="grid-template-columns: 110mm 1fr">
    {_image(f, "rangwechsel")}
    <div class="text">
      <h3>Was das Bild zeigt</h3>
      <p>Links der Platz jedes Ortsteils am Samstagnachmittag (12 bis 16 Uhr), rechts in der
      Nacht auf Sonntag (0 bis 4 Uhr), beide Male nach Fahrplan. Eine Linie nach oben heißt:
      Der Ortsteil steht nachts besser da als am Tag, verglichen mit den anderen.</p>
      <h3>Die größten Aufsteiger</h3>
      {_table(head, [row(r) for _, r in up.iterrows()])}
      <h3>Die größten Absteiger</h3>
      {_table(head, [row(r) for _, r in down.iterrows()])}
      <h3>Was daraus folgt</h3>
      <ul>
        <li><b>Die Hälfte bleibt, wo sie war.</b> {still} der 63 Ortsteile verschieben sich
        um höchstens drei Plätze.</li>
        <li><b>Der größte Verlierer ist {worst["ortsteil"]}:</b> am Tag {de(worst["tag"])}
        erreichbare Menschen, in der Nacht {de(worst["nacht"])}. Der größte Gewinner,
        {first["ortsteil"]}, behält {de(first["nacht"])} von {de(first["tag"])}.</li>
        <li><b>Ein Platz ist kein Urteil über die Menge.</b> Auch der beste Ortsteil erreicht
        nachts weniger Menschen als am Tag; die Rangliste zeigt nur, wer im Vergleich besser
        oder schlechter wegkommt.</li>
      </ul>
    </div>
  </div>""", at)


def quarters_page(f: Facts, at: dict) -> str:
    q = f.quarters
    weights = config.AGE_WEIGHTS
    ages = ", ".join(f"{config.AGE_GROUPS[key]} Jahre mit {de(weight, 2).rstrip('0').rstrip(',')}"
                     for key, weight in weights.items() if key in config.AGE_GROUPS and weight)
    rows = [[_short(row["ausgehviertel"]), str(row["lokale"]), de(row["nachtlokale"], 1)] for _, row in q.iterrows()]
    return _page(f, "quarters", f"""
  {_head(f, "junge_leute_und_lokale")}
  <div class="side" style="grid-template-columns: 98mm 1fr">
    {_image(f, "junge_leute_und_lokale")}
    <div class="text">
      <h3>Die Frage</h3>
      <p>Wer nachts ausgeht, will danach nach Hause. Wo sind viele Lokale, wo wohnen die
      Menschen, die dort hingehen, und wie gut verbindet der Nachtverkehr beides? Fahrgäste
      zählt hier niemand; zwei Größen schätzen den Bedarf.</p>
      <h3>Acht Ausgehviertel</h3>
      <p>OpenStreetMap kennt in Leipzig {STAND["lokale"]} Bars, Kneipen und Clubs. Ein
      Ausgehviertel ist eine Kette von mindestens {config.QUARTER_MIN_VENUES} Lokalen, von denen
      jedes höchstens {config.QUARTER_LINK_M} m vom nächsten entfernt liegt.</p>
      {_table(["Ausgehviertel", "Lokale", "nachts offen"], rows)}
      <h3>Nachtlokale</h3>
      <p>Gezählt werden Lokale, die am Freitag oder Samstag bis mindestens
      {int(config.LATE_UNTIL[:2])} Uhr offen haben. Von {STAND["lokale_mit_zeiten"]} Lokalen
      mit Öffnungszeiten sind das {STAND["nachtlokale"]}. Ohne Angabe zählen Clubs voll, Bars
      und Kneipen mit dem Anteil der Nachtlokale unter den bekannten; daher die Kommazahlen.</p>
    </div>
  </div>
  <div class="note"><b>Ausgehpotenzial: eine Annahme, offen gesagt.</b> Die Einwohner am Ziel
  werden nach Alter gewichtet ({ages}; Zensus 2022). Die Gewichte sind geschätzt, nicht
  gemessen. Seite {at["race"]} zeigt mit zwei anderen Gewichtungen, wie stark das Ergebnis an
  ihnen hängt.</div>""", at)


def home_page(f: Facts, at: dict) -> str:
    q = f.quarters
    pct = lambda value: f"{de(value, 1)} %"  # noqa: E731
    rows = [[row["ausgehviertel"], pct(row["anteil_tag"]), pct(row["anteil_nacht_spontan"]),
             pct(row["anteil_nacht_geplant"]), pct(row["anteil_rad"])] for _, row in q.iterrows()]
    extra = q["mittel_nacht_spontan_min"] - q["mittel_tag_min"]
    gap = q["anteil_tag"] - q["anteil_nacht_geplant"]
    fine, behind = q[gap <= 0], q[gap > 5]
    between = q[(gap > 0) & (gap <= 5)]
    names = lambda part: ", ".join(_short(name) for name in part["ausgehviertel"])  # noqa: E731
    close = q.loc[(q["anteil_rad"] - q["anteil_nacht_geplant"]).idxmin()]
    return _page(f, "home", f"""
  {_figure(f, "heimweg_nachts")}
  <p class="text" style="margin-top: 2mm"><b>Anteil des Ausgehpotenzials der Stadt, der in
  30 Minuten zu Hause wäre.</b> Nächte auf Samstag und auf Sonntag (0 bis 4 Uhr), zum Vergleich
  der Samstagnachmittag (14 bis 16 Uhr).</p>
  {_table(["Ausgehviertel", "Samstagnachmittag", "nachts spontan", "nachts nach Fahrplan", "mit dem Rad"], rows)}
  <div class="cols" style="margin-top: 1mm">
    <ul>
      <li><b>Wer nachts spontan geht, braucht im Schnitt {de(extra.min())} bis {de(extra.max())}
      Minuten länger als am Tag.</b> Am größten ist der Aufschlag aus dem Viertel
      {_short(q.loc[extra.idxmax(), "ausgehviertel"])}, am kleinsten aus dem Viertel
      {_short(q.loc[extra.idxmin(), "ausgehviertel"])}.</li>
      <li><b>Mit Fahrplan kommt man aus {len(fine)} Vierteln mindestens so gut heim wie am
      Tag</b> ({names(fine)}). Aus {len(behind)} Vierteln nicht ({names(behind)}): Dort fehlen
      {de(gap[gap > 5].min())} bis {de(gap.max())} Prozentpunkte. Knapp darunter:
      {names(between)}.</li>
      <li><b>Das Rad ist aus jedem Viertel die schnellste Wahl</b> (15 km/h angenommen). Am
      knappsten ist es im Viertel {_short(close["ausgehviertel"])}: Dort kommt nachts nach
      Fahrplan fast derselbe Anteil in 30 Minuten heim ({de(close["anteil_nacht_geplant"], 1)}
      gegen {de(close["anteil_rad"], 1)} %).</li>
    </ul>
  </div>""", at)


def need_page(f: Facts, at: dict) -> str:
    r = f.relations
    rows = [[f'{i}. {_short(row["ausgehviertel"])} → {row["ortsteil"]}', de(row["tag_min"]),
             de(row["nacht_spontan_min"]), de(row["nacht_geplant_min"]), de(row["rad_min"]),
             de(row["zu_fuss_min"]), de(row["verlorene_stunden"])]
            for i, (_, row) in enumerate(r.head(10).iterrows(), 1)]
    centre = ("Gottschedstraße", "Reichsstraße")
    outside = sum(not row["ausgehviertel"].startswith(centre) for _, row in r.head(10).iterrows())
    return _page(f, "need", f"""
  {_figure(f, "heimweg_rangliste")}
  <div class="cols">
    <h3>So entsteht die Rangliste</h3>
    <p>Für jede Verbindung von einem Ausgehviertel in einen Ortsteil werden „verlorene
    Stunden“ gerechnet: Aufschlag der Nacht gegenüber dem Tag, mal Ausgehpotenzial am Ziel, mal
    Nachtlokale im Viertel. Ortsteile in Laufweite (unter {de(config.HOME_MIN_WALK_MIN)}
    Gehminuten) bleiben außen vor. Übrig sind {len(r)} Verbindungen.</p>
    <h3 class="next">Was daraus folgt</h3>
    <ul>
      <li><b>{outside} der ersten 10 beginnen außerhalb der Innenstadt.</b> Die Nachtbusse
      laufen sternförmig auf den Hauptbahnhof zu; quer von Viertel zu Viertel fährt fast
      nichts.</li>
      <li><b>Die Spitze liegt dicht beieinander.</b> Zwischen Platz 1 und Platz 10 liegen
      {de(r.loc[0, "verlorene_stunden"])} und {de(r.loc[9, "verlorene_stunden"])} verlorene
      Stunden. Belastbar ist, welche Verbindungen vorn liegen, nicht ihr genauer Platz.</li>
    </ul>
  </div>
  <h3 style="margin-top: 4mm">Die ersten fünf Verbindungen, Heimweg in Minuten</h3>
  {_table(["Verbindung", "Samstag­nachmittag", "nachts spontan", "nachts nach Fahrplan", "Rad", "zu Fuß", "verlorene Stunden"], rows[:5])}
  <p class="small">Lesebeispiel Platz 1: Am Samstagnachmittag dauert der Weg {rows[0][1]} Minuten.
  Wer nachts spontan geht, braucht {rows[0][2]}, wer passend zur Abfahrt geht, {rows[0][3]}; mit
  dem Rad sind es {rows[0][4]}. Alle Verbindungen: <code>results/tables/heimweg_verbindungen.csv</code></p>""", at)


def race_page(f: Facts, at: dict) -> str:
    weight = lambda value: de(value, 2).rstrip("0").rstrip(",")  # noqa: E731
    rows = [[row["variante"], " · ".join(weight(w) for w in config.AGE_VARIANTS[row["variante"]].values()),
             _short(row["platz_1"].split(" → ")[0]) + " → " + row["platz_1"].split(" → ")[1],
             de(row["rangkorrelation"], 3), f'{row["gleiche_unter_top_15"]} von 15']
            for _, row in f.counter.iterrows()]
    return _page(f, "race", f"""
  {_head(f, "rennen_nachts")}
  <div class="side" style="grid-template-columns: 116mm 1fr">
    {_image(f, "rennen_nachts")}
    <div class="text">
      <h3>Was das Bild zeigt</h3>
      <p>Vier Heimwege aus den Ausgehvierteln in der Nacht am Wochenende. Auf jedem treten vier
      Arten an, nach Hause zu kommen: Fahrrad, Nachtbus nach Fahrplan, Nachtbus spontan und zu
      Fuß. Je kürzer der Balken, desto früher ist man zu Hause.</p>
      <h3>Was daraus folgt</h3>
      <ul>
        <li><b>Das Rad gewinnt jedes Rennen.</b></li>
        <li><b>Der Nachtbus ist nur mit Fahrplan eine Hilfe.</b> Wer passend zur Abfahrt geht,
        ist ungefähr so schnell wie am Tag. Wer einfach losgeht, ist auf manchen Wegen kaum
        schneller als zu Fuß.</li>
        <li><b>Nicht die Fahrt kostet die Zeit, sondern das Warten.</b> Der Unterschied
        zwischen „spontan“ und „nach Fahrplan“ ist die Wartezeit an der Haltestelle.</li>
      </ul>
    </div>
  </div>
  <div class="block"><h2>Gegenprobe: Hängt die Rangliste an der Altersannahme?</h2></div>
  <p class="text" style="margin-top: 2mm">Dieselbe Rangliste des Nachholbedarfs, mit drei
  Gewichtungen gerechnet. Die Rangkorrelation sagt, wie ähnlich zwei Ranglisten sind: 1 heißt
  gleiche Reihenfolge, 0 heißt kein Zusammenhang.</p>
  {_table(["Gewichtung", "Gewicht je Altersklasse", "Platz 1", "Rangkorrelation zur Hauptrechnung",
           "gleiche unter den ersten 15"], rows, text_columns=3)}
  <p class="small">Altersklassen in dieser Reihenfolge: {" · ".join(config.AGE_GROUPS.values())} Jahre.
  Ein Gewicht von 0,5 heißt: Zwei Menschen dieser Klasse zählen wie einer.</p>
  <p class="text"><b>Ergebnis:</b> Die Reihenfolge im Ganzen bleibt fast gleich, an der Spitze
  wechseln einzelne Plätze. Die Aussage „zwischen den Vierteln fehlt es am meisten“ hängt also
  nicht an den Gewichten, der genaue Platz einer Verbindung schon.</p>""", at)


def check_page(f: Facts, at: dict) -> str:
    done = f.check is not None and "urteil_fuss" in f.check
    if done:
        c = f.check.fillna("")
        pill = lambda verdict: f'<span class="pill {verdict}">{verdict}</span>'  # noqa: E731
        rows = [[row["nr"], f'{row["fenster"]}, {row["ab"]}', f'{_stop(row["von"])} → {_stop(row["nach"])}',
                 row["modell_ankunft"], row["auskunft_ankunft"], pill(row["urteil"]),
                 row["modell_fuss_ankunft"], row["auskunft_beste_ankunft"], pill(row["urteil_fuss"])]
                for _, row in c.iterrows()]
        count = lambda column, verdict: int((c[column] == verdict).sum())  # noqa: E731
        compared = len(c) - count("urteil", "offen")
        off = pd.to_numeric(c.loc[c["urteil_fuss"] == "knapp", "abweichung_fuss_min"]).abs()
        early = de(off.max()) if off.min() == off.max() else f"{de(off.min())} bis {de(off.max())}"
        clock = lambda column: pd.to_timedelta(c[column] + ":00").dt.total_seconds() / 60  # noqa: E731
        example = c.loc[(clock("modell_ankunft") - clock("modell_fuss_ankunft")).idxmax()]
        result = (f"""<p class="lead">Stimmt der Reisezeit-Rechner mit der offiziellen Fahrplanauskunft
  überein? {len(c)} Verbindungen, einmal vom Rechner dieses Berichts gerechnet und einmal von
  Hand in der Auskunft des MDV nachgeschlagen: am Tag, am Sonntag und in zwei Nächten, im
  Zentrum, am Rand und quer durch die Stadt.</p>
  {_tiles([(f"{count('urteil', 'gleich')} von {compared}", f"von Halt zu Halt auf die Minute gleich ({count('urteil', 'offen')} nicht vergleichbar)"),
           (f"{count('urteil_fuss', 'gleich')} von {len(c)}", "mit Fußwegen gleich (höchstens 1 Minute Unterschied)"),
           (f"{count('urteil_fuss', 'knapp')}", f"mit Fußwegen knapp daneben: das Modell ist {early} Minuten zu früh"),
           (f"{count('urteil_fuss', 'abweichend') + count('urteil', 'abweichend')}", "abweichend (mehr als 5 Minuten)")])}"""
                  + _table(["Nr.", "Start", "Verbindung", "Halt zu Halt<br>Modell", "Auskunft", "Urteil",
                            "mit Fußweg<br>Modell", "Auskunft", "Urteil"], rows, text_columns=3)
                  + f"""<p class="small">Ankunftszeiten. gleich: höchstens 1 Minute Unterschied; knapp:
  höchstens 5 Minuten; offen: Die Auskunft zeigt dort nur Verbindungen mit Fußweg, ein Vergleich
  von Halt zu Halt ist nicht möglich. Auskunft: mdv.de, nachgeschlagen im November 2026.</p>
  <div class="cols" style="margin-top: 1mm; column-count: 3; column-gap: 6mm; font-size: 8pt">
    <p><b>Zwei Vergleiche.</b> „Halt zu Halt“ prüft Fahrplan, Umsteigen und Rechner. „Mit
    Fußweg“ erlaubt zusätzlich, ein Stück zu laufen, zum Beispiel zu einer anderen Haltestelle;
    das prüft auch die geschätzten Gehzeiten.</p>
    <p><b>Die Fußwege sind eine Spur zu kurz geschätzt.</b> Wo das Modell abweicht, ist es zu
    früh: Die Auskunft rechnet für dieselben Fußwege {early}
    Minuten mehr.</p>
    <p><b>Warum Fußwege zählen: Verbindung {example["nr"]}.</b> {_stop(example["von"])} →
    {_stop(example["nach"])}, Start {example["ab"]} Uhr: Von Halt zu Halt ist man erst um
    {example["modell_ankunft"]} Uhr da. Wer ein Stück läuft, ist laut Auskunft schon um
    {example["auskunft_beste_ankunft"]} Uhr am Ziel, laut Modell um
    {example["modell_fuss_ankunft"]} Uhr.</p>
  </div>""")
    else:
        result = ("<p class='lead'>Stimmt der Reisezeit-Rechner mit der offiziellen Fahrplanauskunft "
                  "überein? Dafür werden 15 Verbindungen von Hand in der Auskunft des MDV "
                  "nachgeschlagen.</p><div class='note'><b>Stand dieses Entwurfs:</b> Der Abgleich "
                  "läuft noch. Sobald die Tabelle vorliegt, steht sie auf dieser Seite.</div>")
    return _page(f, "check", f"""
  <h1>Prüfung von Hand</h1>
  {result}""", at)


def limits_page(f: Facts, at: dict) -> str:
    items = [
        ("Der Fahrplan ist ein Versprechen", "Gerechnet wird mit dem Soll-Fahrplan. Verspätungen, "
         "Ausfälle und verpasste Anschlüsse fehlen. Die echte Reichweite ist eher kleiner, vor "
         "allem dort, wo man umsteigen muss."),
        ("Fußwege sind geschätzt", "Aus der Luftlinie mit einem festen Umweg. Flüsse, Bahndämme "
         "und fehlende Brücken kennt die Rechnung nicht; an solchen Stellen ist der echte Weg "
         "länger. Das Rad ist genauso geschätzt, mit 15 km/h."),
        ("Die Messregel prägt die Nacht", "„Spontan“ verlangt mehr als die Hälfte der Starts. Bei "
         "einem Bus pro Stunde schafft das kaum ein Ziel, auch wenn die Fahrt selbst kurz ist. "
         "Deshalb stehen überall beide Lesarten nebeneinander."),
        ("30 Minuten sind eine harte Grenze", "Ein Ziel in 29 Minuten zählt ganz, eines in 31 gar "
         "nicht. Ortsteile knapp jenseits der Grenze zu einem großen Nachbarn schneiden "
         "schlechter ab, als es sich anfühlt."),
        ("Einwohner statt Ziele", "Gezählt werden Menschen an ihrem Wohnort, nicht Arbeitsplätze, "
         "Schulen, Läden oder Ärzte. Und nur in Leipzig: Wer am Stadtrand schnell in Markkleeberg "
         "oder Taucha ist, bekommt dafür nichts angerechnet."),
        ("Eine Woche im November", f"Alle Werte gelten für den Fahrplan vom {f.feed_date} und die "
         "Woche vom 23. bis 29.11.2026, ohne Ferien und Feiertage. Baustellen und Umleitungen "
         "dieser Woche stecken mit drin."),
        ("Startzeiten", "Je nach Abstand der Startzeiten schwanken die Tageswerte um einige "
         f"Prozent (Seite {at['tech']}). Unterschiede zwischen Ortsteilen von wenigen Prozent "
         "sind deshalb kein Befund."),
        ("Lokale aus OpenStreetMap", f"Die Karte kennt nicht jedes Lokal und nichts über dessen "
         f"Größe. Für {STAND['lokale'] - STAND['lokale_mit_zeiten']} der {STAND['lokale']} Lokale "
         "fehlen Öffnungszeiten."),
        ("Das Alter ist teils geschätzt", f"Für rund {STAND['zellen_alter_geheim']} % der Felder "
         "hält der Zensus die Altersklassen geheim, weil dort wenige Menschen wohnen. Dort ist "
         "der Anteil des Ortsteils angesetzt. Die Gewichte nach Alter sind eine Annahme."),
        ("Wer nachts arbeitet, fehlt", "Die Heimweg-Rechnung denkt an Gäste. Wer in den Lokalen, "
         "im Krankenhaus oder in der Logistik arbeitet und nachts heim muss, kommt nicht vor."),
        ("Lange Heimwege sind gekappt", f"Heimwege über {config.HOME_BUDGET_MIN} Minuten gehen mit "
         f"{config.HOME_BUDGET_MIN} Minuten ein. Der Nachholbedarf in sehr schlecht angebundenen "
         "Ortsteilen ist dadurch eher unterschätzt."),
        ("Was gar nicht vorkommt", "Fahrpreise, Barrierefreiheit, volle Bahnen, das Gefühl von "
         "Sicherheit an einer Haltestelle bei Nacht. Alles davon entscheidet mit, ob jemand fährt."),
    ]
    cells = "".join(f"<div><b>{head}.</b> {text}</div>" for head, text in items)
    return _page(f, "limits", f"""
  <h1>Was der Bericht nicht kann</h1>
  <p class="lead">Jede Zahl in diesem Bericht ist gerechnet, nicht gezählt. Diese Seite sagt,
  welche Annahmen darin stecken und in welche Richtung sie das Ergebnis verschieben.</p>
  <div class="terms" style="font-size: 8.5pt">{cells}</div>
  <div class="note" style="margin-top: 5mm"><b>Was trotzdem trägt.</b> Die großen Unterschiede:
  Zentrum gegen Rand, Tag gegen Nacht, spontan gegen nach Fahrplan, Bus gegen Rad. Sie sind
  um ein Vielfaches größer als jede der Unschärfen auf dieser Seite.</div>""", at)


def tech_page(f: Facts, at: dict) -> str:
    sources = [
        ["Soll-Fahrplan aller Verkehrsunternehmen im MDV-Gebiet (GTFS, jeder Mast einzeln)",
         f"Mitteldeutscher Verkehrsverbund, mdv.de/service/downloads, Stand {f.feed_date}", "CC BY 4.0 DE"],
        ["Grenzen der 63 Ortsteile", "Stadt Leipzig, Amt für Statistik und Wahlen", "dl-de/by-2-0"],
        ["Einwohner und fünf Altersklassen je 100-m-Feld, Zensus 2022",
         "Statistische Ämter des Bundes und der Länder, zensus2022.de", "dl-de/by-2-0"],
        ["Bars, Kneipen und Clubs mit Öffnungszeiten", "OpenStreetMap über die Overpass-API, 11.11.2026", "ODbL"],
    ]
    return _page(f, "tech", f"""
  <h1>Technik und Daten</h1>
  <div class="cols">
    <h3>Der Reisezeit-Rechner</h3>
    <p>Das Verfahren heißt Connection Scan. Der Fahrplan wird in einzelne Verbindungen zerlegt
    (eine Fahrt von einem Halt zum nächsten), nach Abfahrt sortiert und einmal von vorn nach
    hinten durchgegangen. Dabei merkt sich die Rechnung für jeden Halt, wann man dort frühestens
    sein kann. Alle {de(STAND["zellen"])} Startpunkte werden gleichzeitig gerechnet.</p>
    <h3>Umsteigen</h3>
    <p>Frühestens {config.MIN_CHANGE_S // 60} Minuten nach der Ankunft, auch zu einem anderen
    Mast in bis zu {de(config.TRANSFER_WALK_MIN)} Gehminuten Entfernung (Fußweg plus
    {config.CHANGE_BUFFER_S // 60} Minute).</p>
    <h3>Zahlen zum Nachrechnen</h3>
    <p>Jede Zahl im Text wird beim Drucken des Berichts aus den Tabellen in
    <code>results/tables</code> gelesen. Der Code ist in Python geschrieben und läuft auf einem
    Laptop; alle Ergebnisse lassen sich mit sechs Befehlen neu erzeugen (README im Repo).</p>
    <h3>Tests</h3>
    <p>Der Code hat automatische Tests, die ohne Daten und ohne Internet laufen und bei jeder
    Änderung auf GitHub geprüft werden.</p>
    <h3>Übertragbar</h3>
    <p>Fahrplan, Zensus-Raster und OpenStreetMap gibt es für jede deutsche Stadt in derselben
    Form. Die Rechnung lässt sich auf andere Städte übertragen.</p>
    <h3>Code</h3>
    <p>{REPO}</p>
  </div>
  <div class="block"><h2>Was außerdem geprüft ist</h2></div>
  <div class="cols">
    <p><b>Zwei Rechenwege, ein Ergebnis.</b> Auf 25 zufällig erzeugten Fahrplänen liefert der
    Rechner dieselben Ankunftszeiten wie eine zweite, anders gebaute Rechnung. Die schnelle
    Rechnung für alle Paare aus Start und Ziel liefert exakt dasselbe wie die Einzelrechnung.</p>
    <p><b>Stichproben im echten Fahrplan.</b> Direktfahrten stimmen mit dem Fahrplan überein,
    zum Beispiel Connewitzer Kreuz ab 7:30, Hauptbahnhof an 7:45 mit der Linie 10.</p>
    <p><b>Der Abstand der Startzeiten.</b> Starts alle 5 oder 10 Minuten treffen einen
    10-Minuten-Takt immer im selben Moment und messen Glück oder Pech. Deshalb wird alle
    {config.START_STEP_MIN} Minuten gestartet. Für Dienstag 12 Uhr ergeben sich je nach Abstand
    {STAND["probe_startabstand"]} erreichbare Einwohner: Die Tageswerte sind auf einige Prozent
    genau, nicht auf die letzte Stelle.</p>
    <p><b>Die Altersannahme.</b> Die Rangliste des Nachholbedarfs ist mit zwei anderen
    Gewichtungen nachgerechnet (Seite {at["race"]}).</p>
  </div>
  <div class="block"><h2>Datenquellen</h2></div>
  {_table(["Was", "Quelle", "Lizenz"], sources, text_columns=3)}
  <p class="small">Fahrplan: gültig {f.valid}. Das Open-Data-Portal der Stadt führt eigene
  LVB-Fahrplandaten, aber mit Stand Dezember 2022; deshalb nutzt der Bericht den Datensatz des
  MDV. Schrift: Inter (SIL Open Font License).</p>""", at)


BUILDERS = {"overview": overview_page, "method": method_page, "stops": stops_page, "reach": reach_page,
            "ranking": ranking_page, "profile": profile_page, "network": network_page,
            "timemap": timemap_page,
            "ranks": ranks_page, "quarters": quarters_page, "home": home_page, "need": need_page,
            "race": race_page, "check": check_page, "limits": limits_page, "tech": tech_page}


def _glue(page: str) -> str:
    """Geschützte Leerzeichen, damit keine Zeile mit „%“, „Uhr“ oder einer Seitenzahl beginnt.
    Nur im Text: Was in spitzen Klammern steht (Tags, Stilangaben, Bilder), bleibt, wie es ist."""
    def text(match: re.Match) -> str:
        part = match.group()
        part = re.sub(r"(\d) (%|(Uhr|Minuten|Gehminuten|Min\.|km/h|km|m|Prozentpunkte|Einwohner|Menschen|Fahrten)\b)",
                      "\\1\u00a0\\2", part)
        part = re.sub(r"\b(Seite|Platz|Linie|Verbindung|bis|von|ab|um) (\d)", "\\1\u00a0\\2", part)
        return part.replace(" → ", "\u00a0→ ")
    return re.sub(r">[^<>]+<", text, page)


def document(f: Facts) -> str:
    at = {key: number for number, (key, *_) in enumerate(CHAPTERS, start=2)}
    pages = [_glue(page) for page in (cover_page(f, at), *[BUILDERS[key](f, at) for key, *_ in CHAPTERS])]
    return (f'<!doctype html><html lang="de"><head><meta charset="utf-8"><title>{TITLE}</title>'
            f"<style>{_font_css()}</style>{OVERFLOW_CHECK}</head><body>{''.join(pages)}</body></html>")


def _windows(path: Path) -> str:
    return subprocess.run(["wslpath", "-w", str(path)], capture_output=True, text=True,
                          check=True).stdout.strip()


def print_pdf(page: str, target: Path, screenshot: Path | None = None) -> None:
    """Druckt das HTML mit Chrome (headless). Das HTML liegt neben dem Ziel, wo die Windows-Seite
    es lesen kann; das Ziel sollte deshalb unter /mnt/c liegen. Mit `screenshot` zusätzlich ein
    PNG aller Seiten, um sie schnell anzusehen."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".bericht-") as folder:
        source = Path(folder) / "bericht.html"
        source.write_text(page, encoding="utf-8")
        draft = Path(folder) / "bericht.pdf"
        chrome = [CHROME, "--headless", "--disable-gpu", "--hide-scrollbars",
                  f"--user-data-dir={CHROME_PROFILE}"]
        subprocess.run([*chrome, "--no-pdf-header-footer", f"--print-to-pdf={_windows(draft)}",
                        _windows(source)], check=True, capture_output=True, timeout=180)
        if not draft.exists():
            raise SystemExit("Chrome hat kein PDF geschrieben.")
        shutil.move(draft, target)
        dom = subprocess.run([*chrome, "--dump-dom", "--virtual-time-budget=5000",
                              _windows(source)], capture_output=True, timeout=180).stdout
        sections = dom.decode("utf-8", "replace").split('<section class="page')[1:]
        for number, section in enumerate(sections, start=1):
            over = re.match(r'[^>]*data-overflow="(\d+)"', section)
            if over:
                print(f"Seite {number} läuft {over.group(1)} mm in die Fußzeile.")
        if screenshot is not None:
            shot = Path(folder) / "seiten.png"
            subprocess.run([*chrome, "--force-device-scale-factor=1",
                            f"--window-size=840,{len(sections) * 1168 + 30}",
                            f"--screenshot={_windows(shot)}", _windows(source)],
                           check=True, capture_output=True, timeout=180)
            shutil.move(shot, screenshot)
    print(f"{target} ({len(sections)} Seiten, {target.stat().st_size // 1024} KB)")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Die Ergebnisse als PDF-Bericht drucken")
    parser.add_argument("target", type=Path, help="PDF-Datei, am besten unter /mnt/c")
    parser.add_argument("--screenshot", type=Path, help="zusätzlich ein PNG der Seiten")
    parser.add_argument("--abbildungen", action="store_true", help="die Abbildungen neu zeichnen")
    args = parser.parse_args(argv)
    if args.abbildungen or not HEADS_FILE.exists():
        draw_figures()
    print_pdf(document(Facts()), args.target, args.screenshot)


if __name__ == "__main__":
    main()
