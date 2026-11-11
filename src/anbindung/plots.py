"""Abbildungen im hellen Stil: Überschrift mit Kernaussage, Kennzahl-Kacheln, Schrift Inter."""

import textwrap
from pathlib import Path

import geopandas as gpd
import numpy as np
import matplotlib

matplotlib.use("Agg")  # nur Dateien schreiben, kein Fenster öffnen
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch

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


def save(fig: plt.Figure, name: str) -> Path:
    """Eine Abbildung nach results/figures/<name>.png schreiben."""
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = config.FIGURES_DIR / f"{name}.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def _heading(fig: plt.Figure, title: str, subtitle: str, x: float, y: float, width: int) -> None:
    fig.text(x, y, textwrap.fill(title, width), fontsize=16, fontweight="bold", va="top",
             linespacing=1.15)
    fig.text(x, y - 0.075, textwrap.fill(subtitle, int(width * 1.55)), fontsize=10,
             color=SECONDARY, va="top", linespacing=1.4)


def _tiles(fig: plt.Figure, items: list[tuple[str, str]], x0: float, y: float, width: float,
           height: float = 0.085, gap: float = 0.014) -> None:
    """Eine Reihe Kacheln, jede eine große Zahl über einer kurzen Beschriftung."""
    each = (width - gap * (len(items) - 1)) / len(items)
    for k, (value, label) in enumerate(items):
        x = x0 + k * (each + gap)
        fig.add_artist(FancyBboxPatch((x, y - height), each, height, transform=fig.transFigure,
                                      boxstyle="round,pad=0,rounding_size=0.012", fc=TILE,
                                      ec="none"))
        fig.text(x + 0.018, y - 0.03, value, fontsize=15, fontweight=600, va="center")
        fig.text(x + 0.018, y - 0.063, label, fontsize=8, color=SECONDARY, va="center")


def stop_access(cells: pd.DataFrame, districts: gpd.GeoDataFrame) -> Path:
    """Drei Karten nebeneinander: Wie weit ist es zu Fuß zur nächsten Abfahrt?

    `cells` sind die bewohnten Zellen je Zeitfenster (access.all_windows).
    """
    use_style()
    windows = list(config.TIME_WINDOWS)
    near = {w: share(cells[cells["window"] == w], config.NEAR_STOP_MIN) for w in windows}
    far = {w: 100 - share(cells[cells["window"] == w], config.MAX_WALK_MIN) for w in windows}
    residents = cells.loc[cells["window"] == windows[0], "residents"].sum()

    fig, axes = plt.subplots(1, 3, figsize=(13, 7.0))
    fig.subplots_adjust(left=0.03, right=0.97, top=0.63, bottom=0.085, wspace=0.04)
    _heading(
        fig,
        f"Tagsüber haben {de(near['tagsüber'])} % der Leipziger eine Abfahrt vor der Tür, "
        f"nachts {de(near['nachts'])} %",
        "Fußweg von jeder bewohnten 100-m-Zelle zum nächsten Halt, an dem im Zeitfenster "
        "mindestens ein Bus oder eine Bahn abfährt. Gehzeit geschätzt aus der Luftlinie "
        f"({de(config.WALK_SPEED_M_PER_MIN * 60 / 1000, 1)} km/h, Umwegfaktor "
        f"{de(config.WALK_DETOUR, 1)}).",
        0.03, 0.97, 78)
    _tiles(fig, [
        (f"{de(near['tagsüber'], 1)} %", "tagsüber in 5 Gehminuten"),
        (f"{de(near['Wochenende'], 1)} %", "sonntags in 5 Gehminuten"),
        (f"{de(near['nachts'], 1)} %", "nachts in 5 Gehminuten"),
        (de(residents * far["nachts"] / 100), "Menschen nachts ohne Abfahrt in Gehweite"),
    ], 0.03, 0.80, 0.94)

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


def reach_example(cells: gpd.GeoDataFrame, districts: gpd.GeoDataFrame, origin: int, label: str,
                  minutes: dict[str, np.ndarray]) -> Path:
    """Drei Karten: Wie weit kommt man von einem Startpunkt in 30 Minuten?

    `minutes[fenster]` ist die übliche Reisezeit von der Zelle `origin` zu jeder Zelle
    (reach.usual_minutes), unendlich für Ziele außerhalb der 30 Minuten.
    """
    use_style()
    total = cells["residents"].sum()
    reached = {w: cells.loc[np.isfinite(m), "residents"].sum() for w, m in minutes.items()}

    fig, axes = plt.subplots(1, 3, figsize=(13, 7.0))
    fig.subplots_adjust(left=0.03, right=0.97, top=0.63, bottom=0.085, wspace=0.04)
    _heading(
        fig,
        f"Von {label.split(' (')[0]} erreicht man tagsüber in 30 Minuten "
        f"{de(reached['tagsüber'])} Leipziger, nachts {de(reached['nachts'])}",
        f"Start: {label}. Reisezeit von Tür zu Tür zu jeder bewohnten 100-m-Zelle: Fußweg, "
        "Warten, Fahren mit Umsteigen, Fußweg. Gezeigt ist die übliche Zeit, der Median über "
        f"Starts alle {config.START_STEP_MIN} Minuten im Zeitfenster.",
        0.03, 0.97, 78)
    _tiles(fig, [(de(reached[w]), f"Einwohner erreichbar, {w} ({de(100 * reached[w] / total)} %)")
                 for w in ("tagsüber", "Wochenende", "nachts")], 0.03, 0.80, 0.94)

    outline = districts.dissolve()
    for ax, (window, values) in zip(axes, minutes.items()):
        outline.plot(ax=ax, color=CITY_FILL, edgecolor="none", zorder=0)
        lower = -1.0
        for upper, colour, _ in reversed(RIDE_CLASSES):  # Graues zuerst, Erreichbares obenauf
            lower = max([u for u, _, _ in RIDE_CLASSES if u < upper], default=-1.0)
            group = cells[(values > lower) & (values <= upper)]
            ax.scatter(group["x"], group["y"], s=1.6, marker="s", color=colour, linewidths=0,
                       zorder=2)
        districts.boundary.plot(ax=ax, color=AXIS, lw=0.35, zorder=3)
        outline.boundary.plot(ax=ax, color=MUTED, lw=0.7, zorder=4)
        ax.scatter(cells["x"].iloc[origin], cells["y"].iloc[origin], s=46, color=ORANGE,
                   edgecolors=SURFACE, linewidths=1.2, zorder=6)
        ax.set_title(_window_title(window), loc="left", fontsize=10.5, fontweight="bold", pad=6)
        ax.set_axis_off()
        ax.set_aspect("equal")

    handles = [Line2D([], [], marker="o", ls="", color=ORANGE, markersize=7, label="Start")]
    handles += [Line2D([], [], marker="s", ls="", color=colour, markersize=7, label=text)
                for _, colour, text in RIDE_CLASSES]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.03, 0.035), ncol=5,
               fontsize=9, handletextpad=0.3, columnspacing=1.6)
    fig.text(0.03, 0.012, CREDIT, fontsize=7, color=MUTED)
    return save(fig, "reichweite_beispiel")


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
    fig, axes = plt.subplots(1, 3, figsize=(13, 7.0))
    fig.subplots_adjust(left=0.03, right=0.97, top=0.63, bottom=0.085, wspace=0.04)
    _heading(
        fig,
        f"In 30 Minuten erreicht man tagsüber {de(round(mean['tagsüber'], -3))} "
        f"Leipziger, nachts {de(round(mean['nachts'], -3))}",
        "Für jede bewohnte 100-m-Zelle: Wie viele Einwohner wohnen in 30 Minuten Reichweite von "
        "Tür zu Tür? Ein Ziel zählt, wenn es bei mehr als der Hälfte der Starts im Zeitfenster "
        f"klappt (Start alle {config.START_STEP_MIN} Minuten).",
        0.03, 0.97, 78)
    total = cells["residents"].sum()
    _tiles(fig, [(de(round(mean[w], -2)), f"im Schnitt erreichbar, {w} ({de(100 * mean[w] / total)} % der Stadt)")
                 for w in ("tagsüber", "Wochenende", "nachts")], 0.03, 0.80, 0.94)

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

    fig, ax = plt.subplots(figsize=(8.6, 14.2))
    fig.subplots_adjust(left=0.30, right=0.95, top=0.885, bottom=0.075)
    factor = best["erreichbar_tagsüber"] / worst["erreichbar_tagsüber"]
    fig.text(0.04, 0.985, textwrap.fill(
        f"Im Ortsteil {best['ortsteil']} erreicht man {de(factor)}-mal so viele Menschen wie "
        f"in {worst['ortsteil']}", 52), fontsize=16, fontweight="bold", va="top", linespacing=1.15)
    fig.text(0.04, 0.94, textwrap.fill(
        "Einwohner Leipzigs in 30 Minuten Reichweite von Tür zu Tür, Durchschnitt über die "
        "Einwohner des Ortsteils. Sortiert nach dem Wert tagsüber.", 88),
        fontsize=10, color=SECONDARY, va="top", linespacing=1.4)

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
    fig.legend(loc="upper left", bbox_to_anchor=(0.03, 0.915), ncol=3, fontsize=8.5,
               handletextpad=0.2, columnspacing=1.2)
    fig.text(0.04, 0.012, textwrap.fill(CREDIT, 120), fontsize=7, color=MUTED, linespacing=1.4)
    return save(fig, "reichweite_rangliste")
