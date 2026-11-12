"""Abbildungen im hellen Stil: Überschrift mit Kernaussage, Kennzahl-Kacheln, Schrift Inter."""

import re
import textwrap
from pathlib import Path

import geopandas as gpd
import numpy as np
import matplotlib

matplotlib.use("Agg")  # nur Dateien schreiben, kein Fenster öffnen
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib import colors, font_manager, patheffects
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch
from matplotlib.text import Text

from anbindung import config
from anbindung.access import share

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, SECONDARY, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS, SURFACE = "#e8e7e1", "#c3c2b7", "#ffffff"
PANEL, CITY_FILL, TILE = "#f4f3ef", "#f9f8f5", "#f6f5f2"

# Schrift aller Abbildungen: Inter (SIL Open Font License, fonts/OFL.txt)
FONT_DIR = Path(__file__).parent / "fonts"

STYLE = {
    "font.family": ["Inter", "DejaVu Sans"],
    "text.color": INK,
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "font.size": 9.5,
    "legend.frameon": False,
    "figure.dpi": 100,
    "savefig.dpi": 170,
    "savefig.pad_inches": 0.25,
    "savefig.bbox": "tight",
}

CREDIT = (
    "Fahrplan: Mitteldeutscher Verkehrsverbund (CC BY 4.0 DE). Einwohner: Zensus 2022, "
    "Statistische Ämter des Bundes und der Länder (dl-de/by-2-0). "
    "Ortsteile: Stadt Leipzig (dl-de/by-2-0)"
)

# Gehminuten zur nächsten Abfahrt: Obergrenze der Klasse, Farbe, Beschriftung
WALK_CLASSES = [
    (5, "#184f95", "bis 5 Gehminuten"),
    (10, "#6da7ec", "5 bis 10"),
    (15, "#c2dbf8", "10 bis 15"),
    (float("inf"), ORANGE, "über 15: keine Abfahrt in Gehweite"),
]


# Übliche Reisezeit von Tür zu Tür: Obergrenze der Klasse in Minuten, Farbe, Beschriftung
RIDE_CLASSES = [
    (10, "#0d366b", "bis 10 Minuten"),
    (20, "#3987e5", "10 bis 20"),
    (30, "#9ec5f4", "20 bis 30"),
    (float("inf"), "#dcdad2", "nicht in 30 Minuten"),
]
WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def de(value: float, digits: int = 0) -> str:
    """Eine Zahl in deutscher Schreibweise: 1.872 und 2,3."""
    return f"{value:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def use_style() -> None:
    for path in sorted(FONT_DIR.glob("*.ttf")):
        font_manager.fontManager.addfont(str(path))
    plt.rcParams.update(STYLE)


# Für den gedruckten Bericht (anbindung.report) entstehen die Abbildungen ein zweites Mal: ohne
# Kopf, Kacheln und Quellenzeile, weil die Seite sie selbst setzt, und mit größerer Schrift, weil
# eine A4-Seite schmaler ist als der Bildschirm. Ist REPORT ein dict, sammelt es je Abbildung,
# was weggelassen wurde; die Bilder gehen dann nach results/report/ (nicht im Repo).
REPORT: dict | None = None
REPORT_DIR = config.RESULTS_DIR / "report"
REPORT_FONT_SCALE = {"breit": 1.3, "schmal": 1.45,  # breit: Abbildungen ab 12 Zoll Breite
                     # dicht beschriftete Abbildungen vertragen weniger
                     "heimweg_rangliste": 1.3, "tagesgang": 1.15, "heimweg_nachts": 1.15}
CREDIT_BELOW = 0.02  # Quellenzeilen stehen ganz unten in der Abbildung (y unter diesem Anteil)
# Abbildungen mit 3D-Achsen lassen innen breite weiße Streifen; die werden nach dem Speichern
# auf TRIM_KEEP_PX Pixel zusammengeschoben
TRIM_BANDS = {"skyline_alter", "skyline_nutzen"}
TRIM_KEEP_PX = 30


def trim_bands(path: Path, keep: int = TRIM_KEEP_PX) -> None:
    """Weiße Zeilenstreifen im Bild, die höher als `keep` Pixel sind, auf `keep` kürzen."""
    from PIL import Image
    image = Image.open(path).convert("RGB")
    pixels = np.asarray(image)
    blank = (pixels.min(axis=(1, 2)) >= 250)
    rows, run = [], 0
    for k, empty in enumerate(blank):
        run = run + 1 if empty else 0
        if run <= keep:
            rows.append(k)
    Image.fromarray(pixels[rows]).save(path, optimize=True)


def report_head(fig: plt.Figure) -> dict:
    if not hasattr(fig, "report_head"):
        fig.report_head = {"kacheln": []}
    return fig.report_head


def save(fig: plt.Figure, name: str) -> Path:
    """Eine Abbildung nach results/figures/<name>.png schreiben (für den Bericht: siehe REPORT)."""
    if REPORT is not None:
        head = report_head(fig)
        for text in list(fig.texts):
            if text.get_position()[1] < CREDIT_BELOW and text.get_transform() == fig.transFigure:
                head["quellen"] = " ".join(text.get_text().split())
                text.remove()
        width = "breit" if fig.get_size_inches()[0] >= 12 else "schmal"
        scale = REPORT_FONT_SCALE.get(name, REPORT_FONT_SCALE[width])
        for text in fig.findobj(Text):
            text.set_fontsize(text.get_fontsize() * scale)
        REPORT[name] = head
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        path = REPORT_DIR / f"{name}.png"
        fig.savefig(path, pad_inches=0.05)
        plt.close(fig)
        if name in TRIM_BANDS:
            trim_bands(path)
        return path
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = config.FIGURES_DIR / f"{name}.png"
    fig.savefig(path)
    plt.close(fig)
    if name in TRIM_BANDS:
        trim_bands(path, keep=60)
    return path


def title_block(fig: plt.Figure, kicker: str, title: str, subtitle: str, x: float = 0.03,
                top: float = 0.975, width: int = 80) -> float:
    """Der Kopf jeder Abbildung: kleine Dachzeile (was ist das?), Überschrift (was kommt
    heraus?), Erklärzeile (wie liest man es?). Zurück kommt der untere Rand des Kopfes als
    Anteil der Abbildungshöhe, damit sich alles darunter danach richten kann."""
    line = 1 / 72 / fig.get_size_inches()[1]  # ein Punkt Schrifthöhe als Anteil der Abbildung
    head, body = textwrap.fill(title, width), textwrap.fill(subtitle, int(width * 1.5))
    draw = REPORT is None  # im Bericht bleibt der Platz frei und wird beim Speichern abgeschnitten
    if not draw:
        report_head(fig).update(dachzeile=kicker, titel=title, lesehilfe=subtitle)
    fig.text(x, top, kicker.upper(), fontsize=8.5, fontweight=600, color=BLUE, va="top", visible=draw)
    y = top - 19 * line
    fig.text(x, y, head, fontsize=17, fontweight="bold", va="top", linespacing=1.15, visible=draw)
    y -= (17 * 1.34 * (head.count("\n") + 1) + 6) * line
    fig.text(x, y, body, fontsize=10, color=SECONDARY, va="top", linespacing=1.45, visible=draw)
    return y - 10 * 1.45 * (body.count("\n") + 1) * line


def _tiles(fig: plt.Figure, items: list[tuple[str, str]], x0: float, y: float, width: float,
           height: float = 0.085, gap: float = 0.014) -> None:
    """Eine Reihe Kacheln, jede eine große Zahl über einer kurzen Beschriftung."""
    if REPORT is not None:
        report_head(fig)["kacheln"] += [list(item) for item in items]
        return
    each = (width - gap * (len(items) - 1)) / len(items)
    for k, (value, label) in enumerate(items):
        x = x0 + k * (each + gap)
        fig.add_artist(FancyBboxPatch((x, y - height), each, height, transform=fig.transFigure,
                                      boxstyle="round,pad=0,rounding_size=0.012", fc=TILE,
                                      ec="none"))
        fig.text(x + 0.018, y - 0.35 * height, value, fontsize=15, fontweight=600, va="center")
        fig.text(x + 0.018, y - 0.74 * height, label, fontsize=8, color=SECONDARY, va="center")


def stop_access(cells: pd.DataFrame, districts: gpd.GeoDataFrame) -> Path:
    """Drei Karten nebeneinander: Wie weit ist es zu Fuß zur nächsten Abfahrt?

    `cells` sind die bewohnten Zellen je Zeitfenster (access.all_windows).
    """
    use_style()
    windows = list(config.TIME_WINDOWS)
    near = {w: share(cells[cells["window"] == w], config.NEAR_STOP_MIN) for w in windows}
    far = {w: 100 - share(cells[cells["window"] == w], config.MAX_WALK_MIN) for w in windows}
    residents = cells.loc[cells["window"] == windows[0], "residents"].sum()

    fig, axes = plt.subplots(1, 3, figsize=(13, 7.5))
    below = title_block(
        fig, "Weg zur Haltestelle · zu Fuß zur nächsten Abfahrt",
        f"Abfahrt in fünf Gehminuten: tagsüber für {de(near['tagsüber'])} % der Leipziger, "
        f"nachts für {de(near['nachts'])} %",
        "So liest man das Bild: Jeder Punkt ist eine bewohnte 100-m-Zelle. Die Farbe zeigt den "
        "Fußweg zum nächsten Halt, an dem im Zeitfenster mindestens ein Bus oder eine Bahn abfährt "
        "(Gehzeit aus der Luftlinie geschätzt).")
    _tiles(fig, [
        (f"{de(near['tagsüber'], 1)} %", "tagsüber in 5 Gehminuten"),
        (f"{de(near['Wochenende'], 1)} %", "sonntags in 5 Gehminuten"),
        (f"{de(near['nachts'], 1)} %", "nachts in 5 Gehminuten"),
        (de(residents * far["nachts"] / 100), "Menschen nachts ohne Abfahrt in Gehweite"),
    ], 0.03, below - 0.03, 0.94)
    fig.subplots_adjust(left=0.03, right=0.97, top=below - 0.18, bottom=0.085, wspace=0.04)

    outline = districts.dissolve()
    for ax, window in zip(axes, windows):
        part = cells[cells["window"] == window]
        outline.plot(ax=ax, color=CITY_FILL, edgecolor="none", zorder=0)
        lower = -1.0
        for upper, colour, _ in WALK_CLASSES:
            group = part[(part["walk_min"] > lower) & (part["walk_min"] <= upper)]
            ax.scatter(group["x"], group["y"], s=1.6, marker="s", color=colour, linewidths=0,
                       zorder=2)
            lower = upper
        districts.boundary.plot(ax=ax, color=AXIS, lw=0.35, zorder=3)
        outline.boundary.plot(ax=ax, color=MUTED, lw=0.7, zorder=4)
        ax.set_title(_window_title(window), loc="left", fontsize=10.5, fontweight="bold", pad=6)
        ax.set_axis_off()
        ax.set_aspect("equal")

    fig.legend(handles=[Line2D([], [], marker="s", ls="", color=colour, markersize=7, label=label)
                        for _, colour, label in WALK_CLASSES],
               loc="lower left", bbox_to_anchor=(0.03, 0.035), ncol=4, fontsize=9,
               handletextpad=0.3, columnspacing=1.6)
    fig.text(0.03, 0.012, CREDIT, fontsize=7, color=MUTED)
    return save(fig, "weg_zur_haltestelle")


def _window_title(window: str) -> str:
    day, start, end = config.TIME_WINDOWS[window]
    return (f"{window[0].upper()}{window[1:]}: {WEEKDAYS[day.weekday()]}, "
            f"{int(start[:2])} bis {int(end[:2])} Uhr")


def home_example(cells: gpd.GeoDataFrame, districts: gpd.GeoDataFrame, origin: int, label: str,
                 minutes: dict[str, np.ndarray]) -> Path:
    """Drei Karten: Wer wäre von einem Ausgehviertel aus in 30 Minuten zu Hause, am
    Samstagnachmittag, nachts spontan und nachts nach Fahrplan?

    `minutes[titel]` ist der Heimweg von der Zelle `origin` zu jeder Zelle in Minuten
    (heimweg.day_and_night).
    """
    use_style()
    total = cells["residents"].sum()
    reached = {k: cells.loc[m <= 30, "residents"].sum() for k, m in minutes.items()}
    day, spont, _ = reached.values()

    fig, axes = plt.subplots(1, 3, figsize=(13, 7.5))
    below = title_block(
        fig, f"Beispiel · Heimweg ab {label}",
        f"Nachts sind von der {label} spontan {de(spont)} Leipziger in 30 Minuten zu Hause, "
        f"am Nachmittag {de(day)}",
        "So liest man das Bild: Start ist das Ausgehviertel (oranger Punkt). Die Farbe zeigt, wie "
        "lange der Weg von dort bis zur Haustür dauert (Fußweg, Warten, Fahren mit Umsteigen, "
        "Fußweg). Spontan: Median über Starts alle "
        f"{config.START_STEP_MIN} Minuten; nach Fahrplan: je Stunde der beste Start.")
    when = lambda k: k[0].lower() + k[1:] if k.startswith("Nachts") else f"am {k}"  # noqa: E731
    _tiles(fig, [(de(reached[k]), f"Einwohner in 30 Minuten, {when(k)} ({de(100 * reached[k] / total)} %)")
                 for k in minutes], 0.03, below - 0.03, 0.94)
    fig.subplots_adjust(left=0.03, right=0.97, top=below - 0.18, bottom=0.085, wspace=0.04)

    outline = districts.dissolve()
    for ax, (title, values) in zip(axes, minutes.items()):
        outline.plot(ax=ax, color=CITY_FILL, edgecolor="none", zorder=0)
        for upper, colour, _ in reversed(RIDE_CLASSES):  # Graues zuerst, Erreichbares obenauf
            lower = max([u for u, _, _ in RIDE_CLASSES if u < upper], default=-1.0)
            group = cells[(values > lower) & (values <= upper)]
            ax.scatter(group["x"], group["y"], s=1.6, marker="s", color=colour, linewidths=0,
                       zorder=2)
        districts.boundary.plot(ax=ax, color=AXIS, lw=0.35, zorder=3)
        outline.boundary.plot(ax=ax, color=MUTED, lw=0.7, zorder=4)
        ax.scatter(cells["x"].iloc[origin], cells["y"].iloc[origin], s=46, color=ORANGE,
                   edgecolors=SURFACE, linewidths=1.2, zorder=6)
        ax.set_title(title, loc="left", fontsize=10.5, fontweight="bold", pad=6)
        ax.set_axis_off()
        ax.set_aspect("equal")

    handles = [Line2D([], [], marker="o", ls="", color=ORANGE, markersize=7, label="Start")]
    handles += [Line2D([], [], marker="s", ls="", color=colour, markersize=7, label=text)
                for _, colour, text in RIDE_CLASSES]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.03, 0.035), ncol=5,
               fontsize=9, handletextpad=0.3, columnspacing=1.6)
    fig.text(0.03, 0.012, CREDIT, fontsize=7, color=MUTED)
    return save(fig, "heimweg_beispiel")


# Erreichbare Einwohner in 30 Minuten: Obergrenze der Klasse, Farbe, Beschriftung
REACH_CLASSES = [
    (10_000, "#f2a65a", "unter 10.000"),
    (25_000, "#cde2fb", "10.000 bis 25.000"),
    (50_000, "#9ec5f4", "bis 50.000"),
    (100_000, "#5c9be8", "bis 100.000"),
    (200_000, "#256abf", "bis 200.000"),
    (float("inf"), "#0d366b", "über 200.000"),
]


def _city_mean(cells: pd.DataFrame, reached: pd.DataFrame) -> pd.Series:
    """Wie viele Leipziger erreicht ein Einwohner im Schnitt? (je Zeitfenster)"""
    return reached.mul(cells["residents"], axis=0).sum() / cells["residents"].sum()


def reach_maps(cells: gpd.GeoDataFrame, districts: gpd.GeoDataFrame, reached: pd.DataFrame) -> Path:
    """Drei Karten: Wie viele Leipziger erreicht man von jeder bewohnten Zelle in 30 Minuten?"""
    use_style()
    mean = _city_mean(cells, reached)
    fig, axes = plt.subplots(1, 3, figsize=(13, 7.5))
    below = title_block(
        fig, "Reichweite · 30 Minuten von Tür zu Tür",
        f"In 30 Minuten erreicht man tagsüber {de(round(mean['tagsüber'], -3))} Leipziger, "
        f"nachts {de(round(mean['nachts'], -3))}",
        "So liest man das Bild: Je dunkler ein Ort, desto mehr Leipziger wohnen von dort aus in "
        "30 Minuten Reichweite. Orange Orte erreichen weniger als 10.000. Ein Ziel zählt, wenn es "
        "bei mehr als der Hälfte der Startzeiten im Zeitfenster klappt.")
    total = cells["residents"].sum()
    _tiles(fig, [(de(round(mean[w], -2)), f"im Schnitt erreichbar, {w} ({de(100 * mean[w] / total)} % der Stadt)")
                 for w in ("tagsüber", "Wochenende", "nachts")], 0.03, below - 0.03, 0.94)
    fig.subplots_adjust(left=0.03, right=0.97, top=below - 0.18, bottom=0.085, wspace=0.04)

    outline = districts.dissolve()
    for ax, window in zip(axes, reached.columns):
        outline.plot(ax=ax, color=CITY_FILL, edgecolor="none", zorder=0)
        lower = -1.0
        for upper, colour, _ in REACH_CLASSES:
            group = cells[(reached[window] > lower) & (reached[window] <= upper)]
            ax.scatter(group["x"], group["y"], s=1.6, marker="s", color=colour, linewidths=0,
                       zorder=2)
            lower = upper
        districts.boundary.plot(ax=ax, color=AXIS, lw=0.35, zorder=3)
        outline.boundary.plot(ax=ax, color=MUTED, lw=0.7, zorder=4)
        ax.set_title(_window_title(window), loc="left", fontsize=10.5, fontweight="bold", pad=6)
        ax.set_axis_off()
        ax.set_aspect("equal")

    fig.legend(handles=[Line2D([], [], marker="s", ls="", color=colour, markersize=7, label=text)
                        for _, colour, text in REACH_CLASSES],
               title="Erreichbare Einwohner", alignment="left", title_fontsize=9,
               loc="lower left", bbox_to_anchor=(0.03, 0.03), ncol=6, fontsize=9,
               handletextpad=0.3, columnspacing=1.6)
    fig.text(0.03, 0.012, CREDIT, fontsize=7, color=MUTED)
    return save(fig, "reichweite_karten")


def reach_ranking(table: pd.DataFrame) -> Path:
    """Alle Ortsteile untereinander, nach der Reichweite tagsüber sortiert, mit Sonntag und Nacht."""
    use_style()
    table = table.sort_values("erreichbar_tagsüber").reset_index(drop=True)
    best, worst = table.iloc[-1], table.iloc[0]
    series = [("erreichbar_tagsüber", BLUE, "tagsüber (Dienstag, 7 bis 9 Uhr)"),
              ("erreichbar_wochenende", AQUA, "Wochenende (Sonntag, 10 bis 12 Uhr)"),
              ("erreichbar_nachts", ORANGE, "nachts (Dienstag, 1 bis 3 Uhr)")]

    fig, ax = plt.subplots(figsize=(8.6, 14.4))
    factor = best["erreichbar_tagsüber"] / worst["erreichbar_tagsüber"]
    below = title_block(
        fig, "Rangliste · alle 63 Ortsteile",
        f"Im Ortsteil {best['ortsteil']} erreicht man {de(factor)}-mal so viele Menschen wie "
        f"in {worst['ortsteil']}",
        "So liest man das Bild: Jede Zeile ist ein Ortsteil, jeder Punkt die Zahl der Leipziger in "
        "30 Minuten Reichweite von Tür zu Tür (Durchschnitt über die Einwohner des Ortsteils). "
        "Sortiert nach dem Wert tagsüber.", x=0.04, width=54)
    fig.subplots_adjust(left=0.30, right=0.95, top=below - 0.032, bottom=0.075)

    rows = np.arange(len(table))
    ax.hlines(rows, table["erreichbar_nachts"] / 1000, table["erreichbar_tagsüber"] / 1000,
              color=GRID, lw=2.2, zorder=1)
    for column, colour, label in series:
        ax.scatter(table[column] / 1000, rows, s=26, color=colour, zorder=3, label=label,
                   edgecolors=SURFACE, linewidths=0.6)
    ax.set_yticks(rows, table["ortsteil"], fontsize=8.5)
    ax.set_ylim(-0.8, len(table) - 0.2)
    ax.set_xlim(0, None)
    ax.set_xlabel("Erreichbare Einwohner in 30 Minuten (in Tausend)", color=SECONDARY)
    ax.xaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelcolor=SECONDARY)
    ax.tick_params(axis="y", labelcolor=INK)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    fig.legend(loc="upper left", bbox_to_anchor=(0.03, below - 0.002), ncol=3, fontsize=8.5,
               handletextpad=0.2, columnspacing=1.2)
    fig.text(0.04, 0.012, textwrap.fill(CREDIT, 120), fontsize=7, color=MUTED, linespacing=1.4)
    return save(fig, "reichweite_rangliste")


# --- Ausgehviertel und Heimweg ------------------------------------------------------------------

HALO = [patheffects.withStroke(linewidth=2.6, foreground=SURFACE)]  # Schrift bleibt auf der Karte lesbar
OSM_CREDIT = "Lokale: © OpenStreetMap-Mitwirkende (ODbL). "

# 18- bis 29-Jährige je 100-m-Zelle: Obergrenze, Farbe, Beschriftung
YOUNG_CLASSES = [
    (5, "#e4e2da", "bis 5"),
    (15, "#cde2fb", "5 bis 15"),
    (30, "#8dbbf2", "15 bis 30"),
    (60, "#3987e5", "30 bis 60"),
    (float("inf"), "#0d366b", "über 60"),
]
# Aufschlag der Nacht gegenüber dem Tag in Minuten: Obergrenze, Farbe, Beschriftung
EXTRA_CLASSES = [
    (5, "#dcdad2", "bis 5 Minuten länger"),
    (10, "#f6d3a8", "5 bis 10"),
    (20, "#f09a4e", "10 bis 20"),
    (float("inf"), "#b8431a", "über 20"),
]


def short(name: str) -> str:
    """ "Eisenbahnstraße (Volkmarsdorf)" -> "Eisenbahnstraße" """
    return name.split(" (")[0]


def _classes(ax: plt.Axes, cells: pd.DataFrame, values, classes, size: float = 1.6) -> None:
    lower = -np.inf
    for upper, colour, _ in classes:
        group = cells[(values > lower) & (values <= upper)]
        ax.scatter(group["x"], group["y"], s=size, marker="s", color=colour, linewidths=0, zorder=2)
        lower = upper


def _base_map(ax: plt.Axes, districts: gpd.GeoDataFrame, lines: bool = True) -> None:
    outline = districts.dissolve()
    outline.plot(ax=ax, color=CITY_FILL, edgecolor="none", zorder=0)
    if lines:
        districts.boundary.plot(ax=ax, color=AXIS, lw=0.35, zorder=3)
    outline.boundary.plot(ax=ax, color=MUTED, lw=0.7, zorder=4)
    ax.set_axis_off()
    ax.set_aspect("equal")


def _class_legend(fig: plt.Figure, classes, title: str, extra=(), **where) -> None:
    handles = list(extra) + [Line2D([], [], marker="s", ls="", color=colour, markersize=7, label=text)
                             for _, colour, text in classes]
    fig.legend(handles=handles, title=title, alignment="left", title_fontsize=9, fontsize=9,
               handletextpad=0.3, columnspacing=1.6, ncol=len(handles), loc="lower left", **where)


def young_and_venues(cells: gpd.GeoDataFrame, districts: gpd.GeoDataFrame, young: pd.Series,
                     venues: pd.DataFrame, quarters: pd.DataFrame) -> Path:
    """Eine Karte: wo die 18- bis 29-Jährigen wohnen, wo die Lokale sind, und die Ausgehviertel."""
    use_style()
    in_quarters = int((venues["quarter"] >= 0).sum())
    fig, ax = plt.subplots(figsize=(9.6, 10.9))
    below = title_block(
        fig, "Ausgehviertel · junge Leute und Lokale",
        f"Wo junge Leipziger wohnen und wo die Stadt ausgeht: {len(quarters)} Ausgehviertel mit "
        f"{in_quarters} von {len(venues)} Lokalen",
        "So liest man das Bild: Blau zeigt, wo die 18- bis 29-Jährigen wohnen (je 100-m-Zelle). "
        "Orange Punkte sind Bars, Kneipen und Clubs. Ein Ausgehviertel ist eine Kette von "
        f"mindestens {config.QUARTER_MIN_VENUES} Lokalen mit höchstens {config.QUARTER_LINK_M} m "
        "Abstand; in Klammern Lokale, davon nachts offen.", x=0.04, width=62)
    _tiles(fig, [(f"{de(100 * young.sum() / cells['residents'].sum())} %", "der Leipziger sind 18 bis 29"),
                 (de(len(venues)), "Bars, Kneipen und Clubs"),
                 (de(len(quarters)), "Ausgehviertel"),
                 (f"{de(100 * in_quarters / len(venues))} %", "der Lokale liegen darin")],
           0.04, below - 0.015, 0.92, height=0.058)
    fig.subplots_adjust(left=0.03, right=0.97, top=below - 0.082, bottom=0.07)
    _base_map(ax, districts)
    _classes(ax, cells, young, YOUNG_CLASSES, size=3.2)
    ax.scatter(venues["x"], venues["y"], s=9, color=ORANGE, edgecolors=SURFACE, linewidths=0.3,
               zorder=5)
    # Beschriftung links und rechts neben der Stadtmitte, untereinander ohne Überlappung
    middle = quarters["x"].median()
    for side in (-1, 1):
        group = quarters[(quarters["x"] > middle) == (side > 0)].sort_values("y")
        heights = np.linspace(group["y"].mean() - 1100 * (len(group) - 1),
                              group["y"].mean() + 1100 * (len(group) - 1), len(group))
        for quarter, height in zip(group.itertuples(), heights):
            ax.annotate(f"{short(quarter.name)} ({quarter.venues}, {de(quarter.night_venues)})",
                        (quarter.x, quarter.y),
                        xytext=(middle + side * 7200, height), textcoords="data",
                        ha="left" if side > 0 else "right", va="center", fontsize=8.5,
                        fontweight="bold", path_effects=HALO, zorder=7,
                        arrowprops={"arrowstyle": "-", "color": INK, "lw": 0.7})
    _class_legend(fig, YOUNG_CLASSES, "Einwohner von 18 bis 29 je Zelle",
                  extra=[Line2D([], [], marker="o", ls="", color=ORANGE, markersize=6, label="Lokal")],
                  bbox_to_anchor=(0.03, 0.028))
    fig.text(0.04, 0.012, textwrap.fill(OSM_CREDIT + CREDIT, 150), fontsize=7, color=MUTED,
             linespacing=1.4)
    return save(fig, "junge_leute_und_lokale")


def night_way_home(cells: gpd.GeoDataFrame, districts: gpd.GeoDataFrame, table: pd.DataFrame,
                   quarters: pd.DataFrame) -> Path:
    """Je Ausgehviertel eine kleine Karte: Wie viel länger dauert der Heimweg in der Nacht?"""
    use_style()
    from anbindung import nightlife
    table = table.assign(potential=nightlife.potential(table))
    extra = {}
    for quarter in quarters.itertuples():
        part = table[table["quarter"] == quarter.quarter]
        extra[quarter.quarter] = float(np.average(part["night"] - part["day"],
                                                  weights=part["potential"]))
    fig, axes = plt.subplots(2, 4, figsize=(13, 9.7))
    below = title_block(
        fig, "Heimweg · Nacht gegen Tag",
        f"Nachts dauert der Heimweg {de(min(extra.values()))} bis {de(max(extra.values()))} "
        "Minuten länger als am Tag",
        "So liest man das Bild: Je Ausgehviertel (blauer Punkt) eine Karte. Die Farbe zeigt, wie "
        "viel länger der Heimweg zu jedem Ort in den Nächten am Wochenende dauert als am "
        "Samstagnachmittag, wenn man spontan aufbricht. Zahl über jeder Karte: Durchschnitt über "
        "die Stadt, gewichtet mit dem Ausgehpotenzial.")
    fig.subplots_adjust(left=0.02, right=0.98, top=below - 0.07, bottom=0.085, wspace=0.02,
                        hspace=0.12)
    for ax, quarter in zip(axes.flat, quarters.itertuples()):
        part = table[table["quarter"] == quarter.quarter]
        _base_map(ax, districts, lines=False)
        _classes(ax, cells, (part["night"] - part["day"]).to_numpy(), EXTRA_CLASSES, size=0.9)
        ax.scatter(quarter.x, quarter.y, s=40, color=BLUE, edgecolors=SURFACE, linewidths=1.1, zorder=6)
        ax.set_title(f"{short(quarter.name)}: +{de(extra[quarter.quarter])} Min.", loc="left",
                     fontsize=10, fontweight="bold", pad=4)
    _class_legend(fig, EXTRA_CLASSES, "Heimweg nachts gegenüber dem Tag",
                  extra=[Line2D([], [], marker="o", ls="", color=BLUE, markersize=7,
                                label="Ausgehviertel")], bbox_to_anchor=(0.03, 0.022))
    fig.text(0.03, 0.008, OSM_CREDIT + CREDIT, fontsize=7, color=MUTED)
    return save(fig, "heimweg_nachts")


def home_ranking(relations: pd.DataFrame, top: int = 15) -> Path:
    """Die Verbindungen mit dem größten Nachholbedarf: Tag, Nacht, Rad und Fußweg im Vergleich."""
    use_style()
    table = relations.head(top).iloc[::-1].reset_index(drop=True)
    first = relations.iloc[0]
    fig, ax = plt.subplots(figsize=(9.6, 9.0))
    below = title_block(
        fig, f"Nachholbedarf · die {top} größten Lücken der Nacht",
        f"Größter Nachholbedarf: {short(first['ausgehviertel'])} nach {first['ortsteil']}, nachts "
        f"{de(first['nacht_spontan_min'])} statt {de(first['tag_min'])} Minuten",
        "So liest man das Bild: Jede Zeile ist ein Heimweg vom Ausgehviertel in einen Ortsteil, die "
        "Punkte zeigen seine Dauer. Sortiert nach verlorenen Stunden: Aufschlag der Nacht mal "
        "Ausgehpotenzial am Ziel mal Nachtlokale im Viertel. Gezählt wird niemand; das Maß zeigt, "
        "wo viele fahren könnten und lange brauchen.",
        x=0.04, width=62)
    fig.subplots_adjust(left=0.40, right=0.96, top=below - 0.065, bottom=0.11)
    rows = np.arange(len(table))
    ax.hlines(rows, table["tag_min"], table["nacht_spontan_min"], color=GRID, lw=2.4, zorder=1)
    marks = [("rad_min", AQUA, "D", 22, "Fahrrad"), ("tag_min", BLUE, "o", 34, "Samstagnachmittag"),
             ("nacht_geplant_min", "#f6c08a", "o", 34, "nachts nach Fahrplan"),
             ("nacht_spontan_min", ORANGE, "o", 34, "nachts spontan"),
             ("zu_fuss_min", MUTED, "|", 90, "zu Fuß")]
    for column, colour, marker, size, label in marks:
        style = {"linewidths": 1.6} if marker == "|" else {"edgecolors": SURFACE, "linewidths": 0.6}
        ax.scatter(table[column], rows, s=size, color=colour, marker=marker, zorder=3, label=label,
                   **style)
    # im Bericht einzeilig, damit die größere Schrift Platz hat (das Potenzial steht in der Tabelle)
    second = "\nAusgehpotenzial {}" if REPORT is None else ""
    ax.set_yticks(rows, [f"{short(r.ausgehviertel)} → {r.ortsteil}" + second.format(de(r.ausgehpotenzial))
                         for r in table.itertuples()], fontsize=8.5, linespacing=1.25)
    ax.set_xlim(0, 90)
    ax.set_ylim(-0.7, len(table) - 0.3)
    ax.set_xlabel("Minuten von Tür zu Tür", color=SECONDARY)
    ax.xaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelcolor=SECONDARY)
    ax.tick_params(axis="y", labelcolor=INK)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    fig.legend(loc="upper left", bbox_to_anchor=(0.03, below - 0.014), ncol=5, fontsize=8.5,
               handletextpad=0.2, columnspacing=1.2)
    fig.text(0.04, 0.012, textwrap.fill(OSM_CREDIT + CREDIT, 150), fontsize=7, color=MUTED,
             linespacing=1.4)
    return save(fig, "heimweg_rangliste")


def day_profile(city: pd.DataFrame) -> Path:
    """Der Tagesgang: erreichbare Einwohner in 30 Minuten für jede Stunde, je Tag ein Feld."""
    use_style()
    days = list(config.PROFILE_DAYS)
    weekday = city[city["tag"] == days[0]].set_index("stunde")
    best, worst = weekday["spontan"].idxmax(), weekday["spontan"].idxmin()
    on_foot = city["zu_fuss"].iloc[0]
    fig, axes = plt.subplots(1, len(days), figsize=(13, 6.6), sharey=True)
    below = title_block(
        fig, "Tagesgang · jede Stunde von drei Tagen",
        f"Am {days[0]} erreicht man um {best} Uhr {de(round(weekday['spontan'][best], -3))} "
        f"Leipziger, um {worst} Uhr nachts nur {de(round(weekday['spontan'][worst], -3))}",
        "So liest man das Bild: Die Kurven zeigen für jede Stunde, wie viele Leipziger man im "
        "Schnitt in 30 Minuten von Tür zu Tür erreicht. Dunkelblau: Man geht los, wann man will. "
        "Hellblau: Man richtet sich nach der Abfahrt. Gestrichelt: ganz ohne Bus und Bahn.")
    fig.subplots_adjust(left=0.06, right=0.98, top=below - 0.075, bottom=0.14, wspace=0.06)
    for ax, day in zip(axes, days):
        part = city[city["tag"] == day]
        ax.axhline(on_foot / 1000, color=MUTED, lw=1.1, ls=(0, (4, 3)), label="nur zu Fuß")
        ax.plot(part["stunde"] + 0.5, part["geplant"] / 1000, color="#9ec5f4", lw=2,
                label="nach Fahrplan losgehen")
        ax.plot(part["stunde"] + 0.5, part["spontan"] / 1000, color=BLUE, lw=2.4,
                label="spontan losgehen")
        ax.set_title(day, loc="left", fontsize=10.5, fontweight="bold", pad=6)
        ax.set_xlim(0, 24)
        ax.set_xticks(range(0, 24, 3), [f"{h} Uhr" for h in range(0, 24, 3)], fontsize=8)
        ax.set_ylim(0, None)
        ax.yaxis.grid(True, color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, labelcolor=SECONDARY)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(AXIS)
    axes[0].set_ylabel("Erreichbare Einwohner (in Tausend)", color=SECONDARY)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles[::-1], labels[::-1], loc="lower left", bbox_to_anchor=(0.03, 0.035), ncol=3,
               fontsize=9)
    fig.text(0.03, 0.012, CREDIT, fontsize=7, color=MUTED)
    return save(fig, "tagesgang")


# Aufschlag der Nacht auf den Weg zu Freunden in Minuten: Obergrenze, Farbe, Beschriftung
FRIEND_CLASSES = [
    (15, "#f6d3a8", "bis 15 Minuten länger"),
    (20, "#f3b77a", "15 bis 20"),
    (25, "#f09a4e", "20 bis 25"),
    (30, "#d4692c", "25 bis 30"),
    (float("inf"), "#a33a14", "über 30"),
]
FRIEND_DAY_LIMIT = 90  # Ortsteile, von denen man schon am Tag so lange braucht, sind grau


def friends_map(districts: gpd.GeoDataFrame, table: pd.DataFrame, kinds: pd.DataFrame,
                pairs: pd.DataFrame, labels: int = 6) -> Path:
    """Je Ortsteil: Wie viel länger dauert nachts der Weg zu Freunden in anderen Ortsteilen?"""
    use_style()
    ok = pairs[~pairs["gedeckelt"]]
    mean = lambda column: float(np.average(ok[column], weights=ok["freundespaare"]))
    kind = kinds.set_index("art")
    data = districts.merge(table, left_on="name", right_on="ortsteil", how="left")
    remote = data["tag_min"] >= FRIEND_DAY_LIMIT
    fig = plt.figure(figsize=(10, 10.6))
    below = title_block(
        fig, "Viertel zu Viertel · Freunde besuchen",
        f"Nachts dauert der Weg zu Freunden im Schnitt {de(mean('aufschlag_nachts'))} Minuten "
        "länger, am Stadtrand im Südosten und Norden über eine halbe Stunde",
        "So liest man das Bild: Von jedem Ortsteil aus wird der Weg in alle anderen gerechnet, "
        "nachts am Wochenende (spontan losgegangen) und am Samstagnachmittag. Die Farbe zeigt den "
        "Unterschied im Schnitt, gewichtet danach, wie viele junge Leute an beiden Enden wohnen. "
        "Ortsteile in Gehweite zählen nicht mit.", width=70)
    _tiles(fig, [(f"+{de(mean('aufschlag_nachts'))} Min.",
                  f"im Schnitt nachts: {de(mean('nacht_spontan_min'))} statt {de(mean('tag_min'))}"),
                 (f"{de(kind.at['gleiche Seite', 'anteil_wie_zu_fuss'])} %",
                  "auf derselben Stadtseite: nachts wie zu Fuß"),
                 (f"+{de(kind.at['quer', 'aufschlag_nachts'])} Min.",
                  f"quer durch die Stadt, +{de(kind.at['Mitte', 'aufschlag_nachts'])} durch die Mitte")],
           0.03, below - 0.012, 0.94)
    ax = fig.add_axes((0.02, 0.07, 0.96, below - 0.012 - 0.085 - 0.085))
    _base_map(ax, districts, lines=False)
    lower = -np.inf
    for upper, colour, _ in FRIEND_CLASSES:
        part = data[~remote & (data["aufschlag_nachts"] > lower) & (data["aufschlag_nachts"] <= upper)]
        part.plot(ax=ax, color=colour, edgecolor=SURFACE, lw=0.6, zorder=2)
        lower = upper
    data[remote].plot(ax=ax, color=PANEL, edgecolor=SURFACE, hatch="////", lw=0.6, zorder=2)
    for row in data[~remote].nlargest(labels, "aufschlag_nachts").itertuples():
        point = row.geometry.representative_point()
        ax.annotate(f"{row.name}\n+{de(row.aufschlag_nachts)} Min.", (point.x, point.y), ha="center",
                    va="center", fontsize=8, fontweight=600, path_effects=HALO, zorder=6)
    centre = data[data["name"] == "Zentrum"].iloc[0]
    point = centre.geometry.representative_point()
    ax.annotate(f"Zentrum\n+{de(centre.aufschlag_nachts)} Min.", (point.x, point.y), ha="center",
                va="center", fontsize=8, fontweight=600, path_effects=HALO, zorder=6)
    _class_legend(fig, FRIEND_CLASSES, "Weg zu Freunden nachts gegenüber dem Tag",
                  extra=[FancyBboxPatch((0, 0), 1, 1, fc=PANEL, ec=AXIS, hatch="////",
                                        label=f"schon am Tag über {FRIEND_DAY_LIMIT} Minuten")],
                  bbox_to_anchor=(0.03, 0.025))
    fig.text(0.03, 0.008, CREDIT, fontsize=7, color=MUTED)
    return save(fig, "viertel_freunde")


def closing_curve(hours: pd.DataFrame, group: str = "Freunde") -> Path:
    """Über den Abend: Welcher Anteil der Wege ist noch so schnell wie am Samstagnachmittag?"""
    use_style()
    data = hours[hours["gruppe"] == group]
    weekend = data[data["nacht"] == "Samstag auf Sonntag"].set_index("stunde")
    weekday = data[data["nacht"] == "Dienstag auf Mittwoch"].set_index("stunde")
    half = int(weekend.index[weekend["anteil_noch_gut"] < 60].min())
    worst = int(weekend["anteil_noch_gut"].idxmin())
    walk_hour = int(weekday["anteil_wie_zu_fuss"].idxmax())
    fig, ax = plt.subplots(figsize=(10, 7.0))
    below = title_block(
        fig, "Wann ist Schluss? · Freunde besuchen",
        f"Ab {half % 24} Uhr wird es zäh: Um Mitternacht ist am Wochenende nur noch jeder "
        f"{de(100 / weekend.at[24, 'anteil_noch_gut'])}. Weg zu Freunden so schnell wie am Tag",
        "So liest man das Bild: Anteil der Wege von Ortsteil zu Ortsteil, die in dieser Stunde "
        "höchstens 10 Minuten länger dauern als am Samstagnachmittag (spontan losgegangen). "
        "Die Nacht auf Samstag verläuft fast genau wie die auf Sonntag.", width=70)
    _tiles(fig, [(f"{half % 24} Uhr", "am Wochenende: Schluss für die Hälfte der Wege"),
                 (f"{de(weekend.at[worst, 'anteil_noch_gut'])} %",
                  f"der Wege noch gut um {worst % 24} Uhr, der schlimmsten Stunde"),
                 (f"{de(weekday.at[walk_hour, 'anteil_wie_zu_fuss'])} %",
                  f"unter der Woche um {walk_hour % 24} Uhr: zu Fuß genauso schnell")],
           0.03, below - 0.03, 0.94)
    fig.subplots_adjust(left=0.08, right=0.97, top=below - 0.16, bottom=0.12)
    ax.axvspan(23.5, weekend.index.max() + 0.5, color="#e8eef8", lw=0, zorder=0)
    for table, colour, label in [(weekday, BLUE, "Nacht auf Mittwoch"),
                                 (weekend, ORANGE, "Nacht auf Sonntag")]:
        ax.plot(table.index, table["anteil_noch_gut"], color=colour, lw=2.6, marker="o",
                markersize=5, markeredgecolor=SURFACE, label=label, zorder=3)
    ax.set_xticks(weekend.index, [str(h % 24) for h in weekend.index])
    ax.set_xlim(weekend.index.min() - 0.5, weekend.index.max() + 0.5)
    ax.set_ylim(0, 104)
    ax.set_yticks([0, 25, 50, 75, 100], ["0 %", "25 %", "50 %", "75 %", "100 %"])
    ax.set_xlabel("Uhrzeit (Start in dieser Stunde)", color=SECONDARY)
    ax.yaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelcolor=SECONDARY)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.legend(loc="lower left", fontsize=9)
    fig.text(0.03, 0.012, CREDIT, fontsize=7, color=MUTED)
    return save(fig, "schluss_kurve")


def line_label(measure: str) -> str:
    """'Linie 60 fährt nachts stündlich weiter' -> 'Bus 60' (in Leipzig tragen Straßenbahnen
    Nummern unter 20, Busse höhere)."""
    found = re.match(r"Linie (\d+)", measure)
    if not found:
        return "Nachtbusse alle 30 Minuten" if "Nachtbus" in measure else measure
    return f'{"Tram" if int(found.group(1)) < 20 else "Bus"} {found.group(1)}'


def measures_chart(table: pd.DataFrame, top: int = 10) -> Path:
    """Die Maßnahmen im Nachtnetz: Wirkung (gesparte Minuten je Weg) und Wirkung je Aufwand."""
    use_style()
    data = table[table["freunde_gespart_min"] >= 0.1].head(top).iloc[::-1].reset_index(drop=True)
    label = lambda name: name.replace(" fährt nachts stündlich weiter", " fährt nachts weiter")
    net = table[table["art"] == "Netz"].iloc[0]
    lines = table[table["art"] == "Linie"]
    best = lines.loc[lines["minuten_je_10_fahrzeugstunden"].idxmax()]
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 8.2), sharey=True,
                                      gridspec_kw={"width_ratios": [1.15, 1]})
    below = title_block(
        fig, "Was wäre, wenn · Maßnahmen im Nachtnetz",
        f"Nachtbusse alle 30 Minuten sparen am meisten Zeit, {line_label(best['massnahme'])} "
        "bringt am meisten je Fahrzeugstunde",
        "So liest man das Bild: Jede Zeile ist eine Änderung am Fahrplan der Nacht auf Sonntag, "
        "durchgerechnet für alle Wege zu Freunden (0 bis 4 Uhr, spontan losgegangen). Links: "
        "wie viele Minuten jeder Weg im Schnitt kürzer wird. Rechts: dasselbe je 10 zusätzliche "
        "Fahrzeugstunden, also im Verhältnis zum Aufwand. Gezählt wird niemand.", width=80)
    _tiles(fig, [(f"−{de(net['freunde_gespart_min'], 1)} Min.",
                  "je Weg mit Nachtbussen alle 30 Minuten"),
                 (f"{de(net['freunde_gut_nachher'])} % statt {de(net['freunde_gut_vorher'])} %",
                  "der Wege dann so schnell wie am Tag"),
                 (f"{de(best['fahrzeugstunden'], 1)} Std.",
                  f"Aufwand für {line_label(best['massnahme'])}, die beste Einzellinie")],
           0.03, below - 0.03, 0.94)
    fig.subplots_adjust(left=0.27, right=0.97, top=below - 0.16, bottom=0.1, wspace=0.08)
    rows = np.arange(len(data))
    colours = [ORANGE if kind == "Netz" else BLUE for kind in data["art"]]
    for ax, column, title, unit in [
            (left, "freunde_gespart_min", "Minuten kürzer je Weg", "{} min"),
            (right, "minuten_je_10_fahrzeugstunden", "… je 10 Fahrzeugstunden", "{}")]:
        ax.barh(rows, data[column], color=colours, height=0.62, zorder=2)
        for y, value in zip(rows, data[column]):
            ax.text(value, y, "  " + unit.format(de(value, 2)), va="center", fontsize=8.5,
                    color=SECONDARY)
        ax.set_title(title, loc="left", fontsize=10, fontweight="bold", pad=8)
        ax.set_xlim(0, data[column].max() * 1.3)
        ax.xaxis.set_major_formatter(lambda value, _: de(value, 1 if value % 1 else 0))
        ax.xaxis.grid(True, color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, labelcolor=SECONDARY)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(AXIS)
    left.set_yticks(rows, [f"{label(r.massnahme)}\n{de(r.fahrzeugstunden, 1)} Fahrzeugstunden"
                           for r in data.itertuples()], fontsize=8.5, linespacing=1.3)
    left.tick_params(axis="y", labelcolor=INK)
    fig.text(0.03, 0.012, CREDIT, fontsize=7, color=MUTED)
    return save(fig, "massnahmen")


# --- Wer ist betroffen? 3D-Säulen ----------------------------------------------------------------

# Durchschnittsalter einer Säule (Jahre): jung kräftig blau, alt hell und warm
AGE_CLASSES = [
    (37, "#0d366b", "unter 37 Jahre"),
    (41, "#2a78d6", "37 bis 41"),
    (45, "#7fb0ee", "41 bis 45"),
    (49, "#c9dcf3", "45 bis 49"),
    (float("inf"), "#e6dccb", "49 und älter"),
]
NO_VALUE = "#d8d6cf"  # Säulen, für die der Zensus keinen Wert nennt
# Gesparte Minuten je Weg mit Nachtbussen alle 30 Minuten
GAIN_CLASSES = [
    (2, "#e6e2d8", "unter 2 Min."),
    (3.5, "#f9d3b4", "2 bis 3,5"),
    (5, "#f2a65a", "3,5 bis 5"),
    (6.5, "#eb6834", "5 bis 6,5"),
    (float("inf"), "#a8401a", "über 6,5 Min."),
]


def _classify(values: np.ndarray, classes) -> list[str]:
    bounds = [upper for upper, _, _ in classes]
    return [NO_VALUE if not np.isfinite(v) else classes[int(np.searchsorted(bounds, v, side="left"))][1]
            for v in values]


def _skyline(fig: plt.Figure, rect: list[float], columns: pd.DataFrame, colours: list[str],
             districts: gpd.GeoDataFrame, labels: dict[str, str]) -> None:
    """Leipzig als feine Säulen auf hellem Grund: je Säule (menschen.GRID_M Meter) so hoch wie
    ihre Einwohner; darunter Ortsteile und Stadtgrenze, darüber Namen mit Zahl (`labels`)."""
    from matplotlib.colors import LightSource
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    from anbindung.menschen import GRID_M
    ax = fig.add_axes(rect, projection="3d", computed_zorder=False)  # Grund unten, Säulen oben
    x, y, z = columns["x"].to_numpy(), columns["y"].to_numpy(), columns["einwohner"].to_numpy()
    outline = districts.dissolve().geometry.iloc[0]
    rings = [geom.exterior for geom in getattr(outline, "geoms", [outline])]
    ax.add_collection3d(Poly3DCollection([[(px, py, 0) for px, py in ring.coords] for ring in rings],
                                         facecolor=PANEL, edgecolor="none", zorder=0))
    for geom in districts.geometry.boundary:
        for part in getattr(geom, "geoms", [geom]):
            bx, by = part.xy
            ax.plot(bx, by, 0, color=AXIS, lw=0.55, zorder=1)
    for ring in rings:
        bx, by = ring.xy
        ax.plot(bx, by, 0, color=SECONDARY, lw=1.4, zorder=2)
    size = GRID_M * 0.78
    ax.bar3d(x + (GRID_M - size) / 2, y + (GRID_M - size) / 2, 0, size, size, z, color=colours,
             shade=True, lightsource=LightSource(azdeg=300, altdeg=50), linewidth=0, zorder=3)
    ax.set_box_aspect((1, np.ptp(y) / np.ptp(x), 0.28), zoom=1.0)
    ax.set_xlim(x.min(), x.max() + GRID_M)
    ax.set_ylim(y.min(), y.max() + GRID_M)
    ax.set_zlim(0, z.max() * 1.02)
    ax.set_facecolor("none")
    ax.view_init(elev=32, azim=-62)
    ax.set_axis_off()
    _pin_labels(fig, ax, columns, districts, labels)


def _pin_labels(fig: plt.Figure, ax, columns: pd.DataFrame, districts: gpd.GeoDataFrame,
                labels: dict[str, str]) -> None:
    """Namen flach über der 3D-Stadt, je mit einer Linie zur höchsten Säule im Ortsteil. Die
    Namen stehen in Reihen über der Stadt; wer sich mit einem Nachbarn überschneiden würde,
    rückt eine Reihe höher."""
    from mpl_toolkits.mplot3d import proj3d
    from anbindung.menschen import GRID_M
    fig.canvas.draw()
    x, y, z = columns["x"].to_numpy(), columns["y"].to_numpy(), columns["einwohner"].to_numpy()
    to_fig = fig.transFigure.inverted()
    flat = lambda px, py, pz: to_fig.transform(ax.transData.transform(  # noqa: E731
        proj3d.proj_transform(px, py, pz, ax.get_proj())[:2]))
    points = []
    for name, text in labels.items():
        point = districts.loc[districts["name"] == name].geometry.iloc[0].representative_point()
        near = np.flatnonzero(np.hypot(x - point.x, y - point.y) < 600)
        if len(near):  # an die höchste Säule in der Nähe, sonst auf den Boden
            k = near[z[near].argmax()]
            points.append((text, *flat(x[k] + GRID_M / 2, y[k] + GRID_M / 2, z[k])))
        else:
            points.append((text, *flat(point.x, point.y, 0.0)))
    sky = max(flat(px, py, pz)[1] for px, py, pz in zip(x, y, z) if pz > 0.5 * z.max())
    rows: list[list[tuple[float, float]]] = []
    for text, fx, fy in sorted(points, key=lambda item: item[1]):
        half = 0.0042 * len(text) + 0.008  # halbe Breite als Anteil der Abbildung, grob
        row = next((k for k, used in enumerate(rows)
                    if all(fx + half < lo or fx - half > hi for lo, hi in used)), len(rows))
        if row == len(rows):
            rows.append([])
        rows[row].append((fx - half, fx + half))
        ty = sky + 0.012 + 0.03 * row
        fig.add_artist(Line2D([fx, fx], [fy, ty - 0.004], transform=fig.transFigure, color=INK,
                              lw=0.6, alpha=0.8))
        fig.add_artist(Line2D([fx], [fy], transform=fig.transFigure, marker="o", markersize=2.6,
                              color=INK))
        fig.text(fx, ty, text, fontsize=9, fontweight=600, ha="center", va="bottom", color=INK,
                 path_effects=[patheffects.withStroke(linewidth=2.5, foreground=SURFACE)])


def age_skyline(columns: pd.DataFrame, districts: gpd.GeoDataFrame, table: pd.DataFrame) -> Path:
    """3D: Wo Leipzig wohnt (Höhe) und wie alt die Menschen dort im Schnitt sind (Farbe)."""
    use_style()
    age = (columns["alter_summe"] / columns["alter_n"].replace(0, np.nan)).to_numpy()
    city = columns["alter_summe"].sum() / columns["alter_n"].sum()
    big = table[table["einwohner"] >= 3000].sort_values("durchschnittsalter")
    young, old = big.head(3), big.tail(3)
    years = lambda value: f"{de(value, 1)} Jahre"  # noqa: E731
    first, last = young.iloc[0], old.iloc[-1]
    young_share = 100 * columns["jung"].sum() / columns["einwohner"].sum()
    fig = plt.figure(figsize=(13, 10.5))
    below = title_block(
        fig, "Wer ist betroffen · Wohnort und Alter",
        f"Jung ist Leipzig um die Mitte: In {first['ortsteil']} sind die Menschen im Schnitt "
        f"{years(first['durchschnittsalter'])} alt, in {last['ortsteil']} {years(last['durchschnittsalter'])}",
        "So liest man das Bild: Jede Säule ist ein Feld von 200 mal 200 Metern. Je höher, desto "
        "mehr Menschen wohnen dort; die Farbe zeigt ihr Durchschnittsalter (Zensus 2022). Über "
        "der Stadt: die drei jüngsten und die drei ältesten Ortsteile mit mindestens 3.000 Einwohnern.")
    _tiles(fig, [(years(city), "Durchschnittsalter in Leipzig"),
                 (years(first["durchschnittsalter"]), f"in {first['ortsteil']}, dem jüngsten Ortsteil"),
                 (years(last["durchschnittsalter"]), f"in {last['ortsteil']}, dem ältesten"),
                 (f"{de(young_share)} %", "der Leipziger sind 18 bis 29")],
           0.03, below - 0.03, 0.94)
    labels = {r.ortsteil: f"{r.ortsteil} · {de(r.durchschnittsalter, 1)}" for r in pd.concat([young, old]).itertuples()}
    _skyline(fig, [0, -0.05, 1, below - 0.02], columns, _classify(age, AGE_CLASSES), districts, labels)
    _class_legend(fig, AGE_CLASSES, "Durchschnittsalter", bbox_to_anchor=(0.03, 0.03))
    fig.text(0.03, 0.008, CREDIT, fontsize=7, color=MUTED)
    return save(fig, "skyline_alter")


def benefit_skyline(columns: pd.DataFrame, districts: gpd.GeoDataFrame, gain: pd.DataFrame) -> Path:
    """3D: Wo die meisten Menschen von Nachtbussen alle 30 Minuten profitieren."""
    use_style()
    minutes = (columns["minuten"] / columns["einwohner"]).to_numpy()
    top = gain.sort_values("nutzen_anteil", ascending=False)
    per_trip = ((gain["freunde_min"] + gain["heimweg_min"]) / 2).sort_values(ascending=False)
    five = top.head(5)
    fig = plt.figure(figsize=(13, 10.5))
    below = title_block(
        fig, "Wer ist betroffen · Nachtbusse alle 30 Minuten",
        f"Den größten Nutzen haben {five.index[0]}, {five.index[1]} und {five.index[2]}, "
        f"den größten Gewinn je Weg {per_trip.index[0]}",
        "So liest man das Bild: Jede Säule ist ein Feld von 200 mal 200 Metern, so hoch, wie dort "
        "Menschen wohnen. Die Farbe zeigt, wie viele Minuten Wege zu Freunden und nach Hause aus "
        "diesem Ortsteil im Schnitt kürzer würden, wenn die Nachtbusse alle 30 statt alle 60 "
        "Minuten führen. Über der Stadt: Anteil am gesamten Nutzen.")
    lived = columns.assign(gain=minutes)
    broad = 100 * lived.loc[lived["gain"] >= 4, "einwohner"].sum() / lived["einwohner"].sum()
    _tiles(fig, [(f"{de(broad)} %", "der Leipziger gewinnen mindestens 4 Minuten je Weg"),
                 (f"{de(per_trip.iloc[0], 1)} Min.", f"je Weg in {per_trip.index[0]}, dem größten Gewinn je Weg"),
                 (f"{de(top.iloc[0]['nutzen_anteil'], 1)} %", f"Anteil am Nutzen: {top.index[0]}, Platz 1")],
           0.03, below - 0.03, 0.94)
    labels = {name: f"{name} · {de(gain.at[name, 'nutzen_anteil'], 1)} %" for name in five.index}
    labels[per_trip.index[0]] = f"{per_trip.index[0]} · {de(per_trip.iloc[0], 1)} Min. je Weg"
    _skyline(fig, [0, -0.05, 1, below - 0.02], columns, _classify(minutes, GAIN_CLASSES), districts, labels)
    _class_legend(fig, GAIN_CLASSES, "Minuten kürzer je Weg", bbox_to_anchor=(0.03, 0.03))
    fig.text(0.03, 0.008, CREDIT, fontsize=7, color=MUTED)
    return save(fig, "skyline_nutzen")
