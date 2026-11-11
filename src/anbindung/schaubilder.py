"""Fünf Schaubilder für den Bericht.

- zeitkarte: Leipzig, verzerrt nach Reisezeit ab Hauptbahnhof (Rad, Tag, Nacht)
- netz: was um 14 Uhr fährt und was um 2 Uhr
- rennen: Nachtbus gegen Rad gegen Füße auf vier Heimwegen
- herzschlag: Reichweite je Ortsteil und Stunde
- rangwechsel: Platz der Ortsteile am Tag und in der Nacht

Tag steht auf hellen Karten, Nacht auf dunklen. Die Farben bleiben dabei dieselben Farbtöne,
nur in der Stufe, die auf dem jeweiligen Grund gut lesbar ist.

    python -m anbindung.schaubilder     # braucht die Tabellen aus reach (auch tagesgang) und heimweg
"""

import textwrap
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from anbindung import config, gtfs, places, plots, reach, router
from anbindung.plots import AQUA, BLUE, INK, MUTED, ORANGE, SECONDARY, SURFACE, de, plt

from matplotlib.collections import LineCollection  # noqa: E402 (nach plots, das Agg einstellt)
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle  # noqa: E402

# Flächen und Schrift einer hellen (Tag) und einer dunklen (Nacht) Karte
DAY = {"card": "#f4f3ef", "city": "#fbfaf8", "ink": INK, "secondary": SECONDARY, "muted": MUTED,
       "grid": "#dedcd3", "blue": "#2a78d6", "orange": "#eb6834", "aqua": "#1baf7a",
       "soft_orange": "#f2a877"}
NIGHT = {"card": "#1a1a19", "city": "#242422", "ink": "#f0efec", "secondary": "#c3c2b7",
         "muted": "#898781", "grid": "#3a3a37", "blue": "#3987e5", "orange": "#d95926",
         "aqua": "#199e70", "soft_orange": "#f6c08a"}

# Luftlinie zum Hauptbahnhof in km: Obergrenze, Farbe (auf hellem und dunklem Grund lesbar)
DISTANCE_CLASSES = [(2.5, "#184f95", "bis 2,5 km"), (5.0, "#2a78d6", "2,5 bis 5"),
                    (7.5, "#5598e7", "5 bis 7,5"), (float("inf"), "#86b6ef", "über 7,5 km")]
LANDMARKS = ["Gohlis-Süd", "Leutzsch", "Grünau-Mitte", "Connewitz", "Liebertwolkwitz", "Paunsdorf",
             "Wiederitzsch"]
CENTRE_STOP = "Leipzig Hbf"
TIME_MAP_MAX = 90  # Minuten am Rand der Zeitkarte


def _card(fig, rect: tuple[float, float, float, float], theme: dict, pad: float = 0.012):
    """Eine abgerundete Karte in der Abbildung und ein Zeichenfeld darin (ohne Achsen)."""
    x, y, w, h = rect
    width, height = fig.get_size_inches()
    fig.add_artist(FancyBboxPatch((x, y), w, h, transform=fig.transFigure, fc=theme["card"],
                                  ec="none", boxstyle="round,pad=0,rounding_size=0.014",
                                  mutation_aspect=width / height, zorder=0))
    ax = fig.add_axes((x + pad, y + pad * width / height, w - 2 * pad, h - 2 * pad * width / height))
    ax.set_facecolor("none")
    ax.set_axis_off()
    return ax


def _halo(theme: dict) -> list:
    return [plots.patheffects.withStroke(linewidth=2.4, foreground=theme["card"])]


# --- 1. Zeitkarte -------------------------------------------------------------------------------


def polar_position(dx: np.ndarray, dy: np.ndarray, minutes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Ein Ort bleibt in seiner Himmelsrichtung, rückt aber so weit weg, wie die Reise dauert.

    dx, dy: Lage zum Startpunkt in Metern. Zurück kommen x und y in Minuten.
    """
    metres = np.hypot(dx, dy)
    scale = np.divide(minutes, metres, out=np.zeros_like(metres, dtype=float), where=metres > 0)
    return dx * scale, dy * scale


def time_map_data(feed: Path, net: reach.Network) -> pd.DataFrame:
    """Je Zelle: Lage zum Hauptbahnhof und Reisezeit von dort mit dem Rad, tagsüber und nachts
    (Median über die Starts; länger als TIME_MAP_MAX zählt als TIME_MAP_MAX)."""
    origin = reach.nearest_cell(net, CENTRE_STOP)
    xy = net.cells[["x", "y"]].to_numpy()
    dx, dy = xy[:, 0] - xy[origin, 0], xy[:, 1] - xy[origin, 1]
    metres = np.hypot(dx, dy)

    def median_minutes(day, first: str, last: str) -> np.ndarray:
        lo, hi = gtfs.clock(first), gtfs.clock(last)
        table = router.timetable(gtfs.connections(feed, day, lo, hi + TIME_MAP_MAX * 60),
                                 net.stops["stop_id"])
        runs = [reach.door_to_door(net, table, np.array([origin]), start, TIME_MAP_MAX)[0]
                for start in range(lo, hi, config.START_STEP_MIN * 60)]
        return np.median(np.minimum(np.stack(runs), TIME_MAP_MAX), axis=0)

    return pd.DataFrame({
        "district": net.cells["district"].to_numpy(), "residents": net.cells["residents"].to_numpy(),
        "dx": dx, "dy": dy, "km": metres / 1000,
        "bike": np.minimum(metres * config.WALK_DETOUR / config.BIKE_SPEED_M_PER_MIN
                           + config.BIKE_EXTRA_MIN, TIME_MAP_MAX),
        "day": median_minutes(*config.TIME_WINDOWS["tagsüber"]),
        "night": median_minutes(*config.HOME_NIGHTS[1]),
    })


def time_map(data: pd.DataFrame) -> Path:
    plots.use_style()
    mean = {c: float(np.average(data[c], weights=data["residents"])) for c in ("bike", "day", "night")}
    within = {c: 100 * data.loc[data[c] <= 30, "residents"].sum() / data["residents"].sum()
              for c in mean}
    fig = plt.figure(figsize=(13, 6.9))
    plots._heading(
        fig,
        f"Vom Hauptbahnhof nach Hause: am Tag im Schnitt {de(mean['day'])} Minuten, nachts "
        f"{de(mean['night'])}",
        "Jede bewohnte 100-m-Zelle bleibt in ihrer Himmelsrichtung, liegt aber so weit vom "
        "Hauptbahnhof entfernt, wie die Reise von Tür zu Tür dauert. Mit dem Rad behält die Stadt "
        "ihre Form; Bus und Bahn verzerren sie.",
        0.03, 0.97, 80)
    panels = [("bike", "Mit dem Rad", "15 km/h, zum Vergleich", DAY),
              ("day", "Bus und Bahn am Tag", "Dienstag, 7 bis 9 Uhr", DAY),
              ("night", "Bus und Bahn in der Nacht", "Nacht auf Sonntag, 0 bis 4 Uhr", NIGHT)]
    for k, (column, title, when, theme) in enumerate(panels):
        ax = _card(fig, (0.03 + k * 0.318, 0.10, 0.305, 0.685), theme)
        limit = TIME_MAP_MAX + 9
        ax.set_xlim(-limit, limit)
        ax.set_ylim(-limit, limit + 30)
        ax.set_aspect("equal")
        for ring in (30, 60, TIME_MAP_MAX):
            ax.add_patch(Circle((0, 0), ring, fill=False, ec=theme["grid"], lw=0.9, zorder=1))
            ax.text(ring * 0.707, ring * 0.707,  # im Nordosten, wo kein Ortsname steht
                    f"{ring} Min." if ring < TIME_MAP_MAX else f"{ring} und mehr",
                    ha="center", va="center", fontsize=7.5, color=theme["muted"], zorder=5,
                    rotation=-45, path_effects=_halo(theme))
        x, y = polar_position(data["dx"].to_numpy(), data["dy"].to_numpy(), data[column].to_numpy())
        lower = -1.0
        for upper, colour, _ in DISTANCE_CLASSES:
            part = (data["km"] > lower) & (data["km"] <= upper)
            ax.scatter(x[part], y[part], s=1.7, color=colour, linewidths=0, zorder=2)
            lower = upper
        for name in LANDMARKS:
            part = data[data["district"] == name]
            weights = part["residents"]
            px, py = polar_position(np.array([np.average(part["dx"], weights=weights)]),
                                    np.array([np.average(part["dy"], weights=weights)]),
                                    np.array([np.average(part[column], weights=weights)]))
            ax.scatter(px, py, s=16, color=theme["ink"], edgecolors=theme["card"], linewidths=0.9,
                       zorder=6)
            ax.annotate(name, (px[0], py[0]), xytext=(0, 6), textcoords="offset points",
                        ha="center", fontsize=7.5, color=theme["ink"], zorder=7,
                        path_effects=_halo(theme))
        ax.scatter(0, 0, s=38, color=theme["orange"], edgecolors=theme["card"], linewidths=1.1, zorder=8)
        ax.text(0.02, 0.985, title, transform=ax.transAxes, fontsize=11, fontweight="bold",
                color=theme["ink"], va="top")
        ax.text(0.02, 0.93, when, transform=ax.transAxes, fontsize=8.5, color=theme["secondary"],
                va="top")
        ax.text(0.98, 0.985, f"{de(within[column])} %", transform=ax.transAxes, fontsize=15,
                fontweight=600, color=theme["ink"], va="top", ha="right")
        ax.text(0.98, 0.92, "der Leipziger in 30 Minuten", transform=ax.transAxes, fontsize=7.5,
                color=theme["secondary"], va="top", ha="right")
    handles = [Line2D([], [], marker="o", ls="", color=ORANGE, markersize=7, label="Hauptbahnhof")]
    handles += [Line2D([], [], marker="s", ls="", color=colour, markersize=7, label=text)
                for _, colour, text in DISTANCE_CLASSES]
    fig.legend(handles=handles, title="Farbe: Luftlinie zum Hauptbahnhof", alignment="left",
               title_fontsize=9, fontsize=9, ncol=5, loc="lower left", bbox_to_anchor=(0.03, 0.022),
               handletextpad=0.3, columnspacing=1.6)
    fig.text(0.03, 0.008, plots.CREDIT, fontsize=7, color=MUTED)
    return plots.save(fig, "zeitkarte")


# --- 2. Netz bei Tag und bei Nacht --------------------------------------------------------------


def network_segments(feed: Path, day, start: str, end: str) -> pd.DataFrame:
    """Die Strecken zwischen benachbarten Haltestellen mit der Zahl der Fahrten im Zeitraum
    (beide Richtungen zusammen). Masten einer Haltestelle zählen als ein Punkt."""
    stops = gtfs.masts(feed)
    stops["station"] = stops["parent_station"].fillna(stops["stop_id"])
    centre = stops.groupby("station")[["x", "y"]].mean()
    station = stops.set_index("stop_id")["station"]
    found = gtfs.connections(feed, day, gtfs.clock(start), gtfs.clock(end))
    found = found[found["from_stop"].isin(station.index) & found["to_stop"].isin(station.index)]
    a, b = station[found["from_stop"]].to_numpy(), station[found["to_stop"]].to_numpy()
    pairs = pd.DataFrame({"a": np.where(a < b, a, b), "b": np.where(a < b, b, a),
                          "trip_id": found["trip_id"].to_numpy()})
    pairs = pairs[pairs["a"] != pairs["b"]]
    counts = pairs.groupby(["a", "b"])["trip_id"].nunique().rename("trips").reset_index()
    counts[["x0", "y0"]] = centre.loc[counts["a"]].to_numpy()
    counts[["x1", "y1"]] = centre.loc[counts["b"]].to_numpy()
    counts.attrs.update(trips=found["trip_id"].nunique(), stations=pd.unique(np.concatenate([a, b])).size)
    return counts


def line_width(trips: pd.Series | float) -> pd.Series | float:
    """Strichstärke einer Strecke: wächst mit der Wurzel der Fahrten, damit auch dünne
    Strecken sichtbar bleiben."""
    return 0.25 + 0.42 * np.sqrt(trips)


def network_day_night(segments: dict[str, pd.DataFrame], districts: gpd.GeoDataFrame) -> Path:
    """`segments`: {"Tag": ..., "Nacht": ...} aus network_segments."""
    plots.use_style()
    day, night = segments["Tag"], segments["Nacht"]
    fig = plt.figure(figsize=(13, 8.2))
    plots._heading(
        fig,
        f"Samstag um 14 Uhr sind {de(day.attrs['trips'])} Fahrten unterwegs, in der Nacht um 2 Uhr "
        f"{de(night.attrs['trips'])}",
        "Jede Strecke zwischen zwei Haltestellen ist so dick gezeichnet, wie oft dort in einer "
        "Stunde gefahren wird (Bus, Straßenbahn, S-Bahn und Zug, beide Richtungen zusammen). "
        "Beide Karten haben denselben Maßstab für die Strichstärke.",
        0.03, 0.97, 80)
    outline = districts.dissolve()
    minx, miny, maxx, maxy = outline.total_bounds
    panels = [(day, "Samstag, 14 bis 15 Uhr", DAY), (night, "Nacht auf Sonntag, 2 bis 3 Uhr", NIGHT)]
    for k, (table, title, theme) in enumerate(panels):
        ax = _card(fig, (0.03 + k * 0.477, 0.085, 0.463, 0.72), theme)
        outline.plot(ax=ax, color=theme["city"], edgecolor=theme["grid"], lw=0.8, zorder=1)
        lines = table[["x0", "y0", "x1", "y1"]].to_numpy().reshape(-1, 2, 2)
        widths = line_width(table["trips"]).to_numpy()
        frame = Rectangle((minx - 500, miny - 500), maxx - minx + 1000, maxy - miny + 1000,
                          transform=ax.transData)  # Linien enden am Kartenausschnitt
        layers = [(widths, 1.0, 3)]
        if theme is NIGHT:  # ein weicher Schein unter den Linien
            layers.append((widths * 3.2, 0.16, 2))
        for width, alpha, order in layers:
            drawn = ax.add_collection(LineCollection(lines, linewidths=width, colors=theme["blue"],
                                                     alpha=alpha, capstyle="round", zorder=order))
            drawn.set_clip_path(frame)
        ax.set_xlim(minx - 600, maxx + 600)
        ax.set_ylim(miny - 600, maxy + 4300)
        ax.set_aspect("equal")
        ax.text(0.03, 0.975, title, transform=ax.transAxes, fontsize=11, fontweight="bold",
                color=theme["ink"], va="top")
        for j, (value, label) in enumerate([(table.attrs["trips"], "Fahrten in der Stunde"),
                                            (table.attrs["stations"], "Haltestellen bedient"),
                                            (int(table["trips"].max()), "Fahrten auf der stärksten Strecke")]):
            ax.text(0.03 + j * 0.27, 0.925, de(value), transform=ax.transAxes, fontsize=15,
                    fontweight=600, color=theme["ink"], va="top")
            ax.text(0.03 + j * 0.27, 0.878, label, transform=ax.transAxes, fontsize=7.5,
                    color=theme["secondary"], va="top")
    handles = [Line2D([], [], color=BLUE, lw=line_width(n), solid_capstyle="round",
                      label=f"{n} Fahrten je Stunde") for n in (2, 10, 30, 60)]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.03, 0.028), ncol=4, fontsize=9,
               handlelength=3, columnspacing=2)
    fig.text(0.03, 0.008, plots.CREDIT, fontsize=7, color=MUTED)
    return plots.save(fig, "netz_tag_nacht")


# --- 3. Rennen ----------------------------------------------------------------------------------

RACE_LANES = [("rad_min", "aqua", "Fahrrad"), ("nacht_geplant_min", "soft_orange", "Nachtbus nach Fahrplan"),
              ("nacht_spontan_min", "orange", "Nachtbus spontan"), ("zu_fuss_min", "muted", "zu Fuß")]


def race_routes(relations: pd.DataFrame, count: int = 4) -> pd.DataFrame:
    """Je Ausgehviertel seine Verbindung mit dem größten Nachholbedarf, davon die ersten `count`."""
    return relations.drop_duplicates("ausgehviertel").head(count).reset_index(drop=True)


def night_race(relations: pd.DataFrame) -> Path:
    plots.use_style()
    routes = race_routes(relations)
    theme = NIGHT
    lanes = [column for column, _, _ in RACE_LANES]
    bike_wins = int((routes[lanes].idxmin(axis=1) == "rad_min").sum())
    first = routes.iloc[0]
    fig = plt.figure(figsize=(9.6, 9.2))
    fig.text(0.04, 0.975, textwrap.fill(
        f"Nachts gewinnt das Rad {bike_wins} von {len(routes)} Rennen: {plots.short(first['ausgehviertel'])} "
        f"nach {first['ortsteil']} in {de(first['rad_min'])} statt {de(first['nacht_spontan_min'])} Minuten", 56),
        fontsize=16, fontweight="bold", va="top", linespacing=1.15)
    fig.text(0.04, 0.895, textwrap.fill(
        "Heimweg von Tür zu Tür in den Nächten auf Samstag und Sonntag, 0 bis 4 Uhr, je "
        "Ausgehviertel die Verbindung mit dem größten Nachholbedarf. Spontan: Man geht los, wann "
        "man will. Nach Fahrplan: Man geht passend zur Abfahrt, das Warten im Lokal zählt nicht.", 104),
        fontsize=10, color=SECONDARY, va="top", linespacing=1.4)
    ax = _card(fig, (0.04, 0.045, 0.92, 0.765), theme, pad=0.03)
    gap = len(RACE_LANES) + 1.9
    for k, route in enumerate(routes.itertuples()):
        top = -k * gap
        ax.text(0, top + 0.95, f"{plots.short(route.ausgehviertel)} → {route.ortsteil}", fontsize=11,
                fontweight="bold", color=theme["ink"], va="center")
        for j, (column, colour, label) in enumerate(RACE_LANES):
            y, minutes = top - j, getattr(route, column)
            ax.plot([0, minutes], [y, y], color=theme[colour], lw=3.2, solid_capstyle="butt", zorder=2)
            ax.scatter(minutes, y, s=70, color=theme[colour], edgecolors=theme["card"],
                       linewidths=1.4, zorder=3)
            ax.text(-1.5, y, label, ha="right", va="center", fontsize=9, color=theme["secondary"])
            ax.text(minutes + 2.2, y, f"{de(minutes)} Min.", va="center", fontsize=9.5,
                    fontweight=600 if column == "rad_min" else 400, color=theme["ink"])
    reach_x = max(75, float(routes[lanes].max().max()) + 12)
    for tick in range(0, int(reach_x), 15):
        ax.axvline(tick, color=theme["grid"], lw=0.7, zorder=1)
        ax.text(tick, -len(routes) * gap + 1.4, f"{tick}", ha="center", fontsize=8, color=theme["muted"])
    ax.text(reach_x, -len(routes) * gap + 1.4, "Minuten", ha="right", fontsize=8, color=theme["muted"])
    ax.set_xlim(-30, reach_x)
    ax.set_ylim(-len(routes) * gap + 0.9, 1.9)
    fig.text(0.04, 0.012, textwrap.fill(plots.OSM_CREDIT + plots.CREDIT, 150), fontsize=7,
             color=MUTED, linespacing=1.4)
    return plots.save(fig, "rennen_nachts")


# --- 4. Herzschlag ------------------------------------------------------------------------------


def heartbeat(per_district: pd.DataFrame) -> Path:
    """Je Ortsteil und Stunde die spontane Reichweite, in den Klassen der Reichweiten-Karten."""
    plots.use_style()
    days = list(config.PROFILE_DAYS)
    wide = per_district.pivot_table(index="ortsteil", columns=["tag", "stunde"], values="spontan")
    order = wide[days[0]].loc[:, 9:15].mean(axis=1).sort_values(ascending=False).index
    wide = wide.loc[order]
    edges = [0] + [upper for upper, _, _ in plots.REACH_CLASSES[:-1]] + [np.inf]
    colours = plots.colors.ListedColormap([colour for _, colour, _ in plots.REACH_CLASSES])
    norm = plots.colors.BoundaryNorm(edges, colours.N)
    low_hours = (wide < plots.REACH_CLASSES[0][0]).to_numpy().mean() * 100

    hourly = wide[days[0]].mean()
    share = 100 * hourly.min() / hourly.max()
    fig = plt.figure(figsize=(13, 12.6))
    fig.text(0.03, 0.985, f"Der Herzschlag der Stadt: Um {int(hourly.idxmin())} Uhr nachts bleiben "
             f"{de(share)} % der Reichweite vom Tag", fontsize=16, fontweight="bold", va="top")
    fig.text(0.03, 0.955, textwrap.fill(
        "Jede Zeile ist ein Ortsteil, jede Spalte eine Stunde. Die Farbe zeigt, wie viele Leipziger "
        "man von dort in 30 Minuten erreicht, wenn man spontan losgeht. Sortiert nach dem Wert am "
        f"{days[0]}mittag. In {de(low_hours)} % aller Stunden liegt ein Ortsteil unter 10.000; die "
        f"Prozentzahl oben ist das Mittel der Ortsteile am {days[0]}.", 150),
        fontsize=10, color=SECONDARY, va="top", linespacing=1.4)
    width = 0.238
    for k, day in enumerate(days):
        ax = fig.add_axes((0.2 + k * (width + 0.012), 0.065, width, 0.815))
        ax.pcolormesh(np.arange(25), np.arange(len(wide) + 1), wide[day].to_numpy(), cmap=colours,
                      norm=norm, edgecolors=SURFACE, linewidth=0.6)
        ax.invert_yaxis()
        ax.set_title(day, loc="left", fontsize=10.5, fontweight="bold", pad=6)
        ax.set_xticks(np.arange(0, 24, 3) + 0.5, [f"{h}" for h in range(0, 24, 3)], fontsize=8)
        ax.set_xlabel("Uhr", fontsize=8, color=SECONDARY, loc="right", labelpad=1)
        ax.set_yticks(np.arange(len(wide)) + 0.5, wide.index if k == 0 else [], fontsize=7.8)
        ax.tick_params(length=0, labelcolor=SECONDARY)
        ax.tick_params(axis="y", labelcolor=INK)
        for side in ax.spines.values():
            side.set_visible(False)
    handles = [Line2D([], [], marker="s", ls="", color=colour, markersize=8, label=text)
               for _, colour, text in plots.REACH_CLASSES]
    fig.legend(handles=handles, title="Erreichbare Einwohner in 30 Minuten", alignment="left",
               title_fontsize=9, fontsize=9, ncol=6, loc="lower left", bbox_to_anchor=(0.03, 0.012),
               handletextpad=0.3, columnspacing=1.6)
    fig.text(0.03, 0.004, plots.CREDIT, fontsize=7, color=MUTED)
    return plots.save(fig, "herzschlag")


# --- 5. Rangwechsel -----------------------------------------------------------------------------


def rank_change(per_district: pd.DataFrame) -> pd.DataFrame:
    """Platz jedes Ortsteils am Samstagnachmittag und in der Nacht auf Sonntag, beides "nach
    Fahrplan" (erreichbare Einwohner, Mittel über 12 bis 16 Uhr bzw. 0 bis 4 Uhr)."""
    def mean(day: str, hours: range) -> pd.Series:
        part = per_district[(per_district["tag"] == day) & per_district["stunde"].isin(hours)]
        return part.groupby("ortsteil")["geplant"].mean()

    table = pd.DataFrame({"tag": mean("Samstag", range(12, 16)), "nacht": mean("Sonntag", range(0, 4))})
    table["rang_tag"] = table["tag"].rank(ascending=False, method="first").astype(int)
    table["rang_nacht"] = table["nacht"].rank(ascending=False, method="first").astype(int)
    table["wechsel"] = table["rang_tag"] - table["rang_nacht"]  # positiv: nachts weiter vorn
    return table.sort_values("rang_tag").reset_index()


def rank_slopes(table: pd.DataFrame, highlight: int = 5) -> Path:
    plots.use_style()
    losers = table.nsmallest(highlight, "wechsel")
    winners = table.nlargest(highlight, "wechsel")
    worst, best = losers.iloc[0], winners.iloc[0]
    fig = plt.figure(figsize=(9.6, 11.6))
    fig.text(0.04, 0.982, textwrap.fill(
        f"{worst['ortsteil']} fällt nachts um {abs(int(worst['wechsel']))} Plätze, "
        f"{best['ortsteil']} steigt um {int(best['wechsel'])}", 58),
        fontsize=16, fontweight="bold", va="top", linespacing=1.15)
    fig.text(0.04, 0.925, textwrap.fill(
        "Platz der 63 Ortsteile nach erreichbaren Einwohnern in 30 Minuten, wenn man sich nach dem "
        "Fahrplan richtet: links Samstag 12 bis 16 Uhr, rechts die Nacht auf Sonntag, 0 bis 4 Uhr. "
        f"Hervorgehoben sind die je {highlight} größten Auf- und Absteiger.", 104),
        fontsize=10, color=SECONDARY, va="top", linespacing=1.4)
    ax = fig.add_axes((0.30, 0.045, 0.40, 0.785))
    for row in table.itertuples():
        ax.plot([0, 1], [row.rang_tag, row.rang_nacht], color="#d9d7cf", lw=0.9, zorder=1)
    for group, colour in ((losers, ORANGE), (winners, AQUA)):
        for row in group.itertuples():
            ax.plot([0, 1], [row.rang_tag, row.rang_nacht], color=colour, lw=2, zorder=3,
                    marker="o", markersize=6, markeredgecolor=SURFACE, markeredgewidth=1)
            ax.text(-0.04, row.rang_tag, f"{row.ortsteil}  {row.rang_tag}", ha="right", va="center",
                    fontsize=8.5, color=INK)
            ax.text(1.04, row.rang_nacht, f"{row.rang_nacht}  {row.ortsteil}", ha="left", va="center",
                    fontsize=8.5, color=INK)
    for x, label in ((0, "Samstagnachmittag"), (1, "Nacht auf Sonntag")):
        ax.text(x, -1.2, label, ha="center", fontsize=10, fontweight="bold")
        ax.text(x, 0.1, "Platz 1", ha="center", fontsize=8, color=MUTED)
        ax.text(x, len(table) + 1.6, f"Platz {len(table)}", ha="center", fontsize=8, color=MUTED)
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(len(table) + 2.2, -2)
    ax.set_axis_off()
    fig.legend(handles=[Line2D([], [], color=AQUA, lw=2, marker="o", label="nachts weiter vorn"),
                        Line2D([], [], color=ORANGE, lw=2, marker="o", label="nachts weiter hinten"),
                        Line2D([], [], color="#d9d7cf", lw=1.2, label="alle anderen Ortsteile")],
               loc="upper left", bbox_to_anchor=(0.03, 0.868), ncol=3, fontsize=9)
    fig.text(0.04, 0.012, plots.CREDIT, fontsize=7, color=MUTED)
    return plots.save(fig, "rangwechsel")


def main() -> None:
    feed = gtfs.latest_feed()
    net = reach.network(feed)
    districts = places.districts()
    tables = config.TABLES_DIR
    print(time_map(time_map_data(feed, net)))
    night_day = config.HOME_NIGHTS[1][0]
    print(network_day_night({"Tag": network_segments(feed, config.HOME_DAY[0], "14:00", "15:00"),
                             "Nacht": network_segments(feed, night_day, "02:00", "03:00")}, districts))
    print(night_race(pd.read_csv(tables / "heimweg_verbindungen.csv")))
    per_district = pd.read_csv(tables / "tagesgang_ortsteile.csv")
    print(heartbeat(per_district))
    print(rank_slopes(rank_change(per_district)))


if __name__ == "__main__":
    main()
