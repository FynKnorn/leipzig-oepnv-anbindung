"""Fünf Schaubilder für den Bericht.

- zeitkarte: Leipzig, verzerrt nach Reisezeit ab Hauptbahnhof (Rad, Tag, Nacht)
- netz: was um 14 Uhr fährt und was um 2 Uhr
- rennen: Nachtbus gegen Rad gegen Füße auf vier Heimwegen
- puls: die Reichweite jedes Ortsteils über den Tag, als Pulslinien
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


def _title(fig, kicker: str, title: str, subtitle: str, x: float = 0.03, top: float = 0.975,
           width: int = 80) -> float:
    """Der Kopf eines Schaubilds: kleine Dachzeile (was ist das?), Überschrift (was kommt
    heraus?), Erklärzeile (wie liest man es?). Zurück kommt der untere Rand des Kopfes."""
    line = 1 / 72 / fig.get_size_inches()[1]  # ein Punkt Schrifthöhe als Anteil der Abbildung
    head, body = textwrap.fill(title, width), textwrap.fill(subtitle, int(width * 1.5))
    fig.text(x, top, kicker.upper(), fontsize=8.5, fontweight=600, color=BLUE, va="top")
    y = top - 19 * line
    fig.text(x, y, head, fontsize=17, fontweight="bold", va="top", linespacing=1.15)
    y -= (17 * 1.34 * (head.count("\n") + 1) + 6) * line
    fig.text(x, y, body, fontsize=10, color=SECONDARY, va="top", linespacing=1.45)
    return y - 10 * 1.45 * (body.count("\n") + 1) * line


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
    below = _title(fig, "Zeitkarte · vom Hauptbahnhof nach Hause",
           f"Nachts rückt Leipzig auseinander: {de(mean['night'])} statt {de(mean['day'])} Minuten "
           "bis nach Hause",
           "So liest man das Bild: Jeder Punkt ist ein bewohnter Ort. Er bleibt in seiner "
           "Himmelsrichtung, liegt aber so weit von der Mitte entfernt, wie die Reise vom "
           "Hauptbahnhof bis zur Haustür dauert. Die Minuten oben sind der Durchschnitt über alle "
           "Leipziger.")
    panels = [("bike", "Mit dem Rad", "15 km/h, zum Vergleich", DAY),
              ("day", "Bus und Bahn am Tag", "Dienstag, 7 bis 9 Uhr", DAY),
              ("night", "Bus und Bahn in der Nacht", "Nacht auf Sonntag, 0 bis 4 Uhr", NIGHT)]
    for k, (column, title, when, theme) in enumerate(panels):
        ax = _card(fig, (0.03 + k * 0.318, 0.10, 0.305, below - 0.118), theme)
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
            if theme is NIGHT:  # ein weicher Schein um jeden Punkt
                ax.scatter(x[part], y[part], s=14, color=colour, alpha=0.07, linewidths=0, zorder=2)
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
    below = _title(fig, "Das Netz · Tag gegen Nacht",
           f"Um 2 Uhr nachts fährt nur jede {de(day.attrs['trips'] / night.attrs['trips'])}. Fahrt: "
           f"{de(night.attrs['trips'])} statt {de(day.attrs['trips'])} in der Stunde",
           "So liest man das Bild: Jede Linie ist eine Strecke zwischen zwei Haltestellen. Je "
           "dicker sie ist, desto öfter fährt dort in einer Stunde ein Bus oder eine Bahn (beide "
           "Richtungen zusammen). Beide Karten haben denselben Maßstab.")
    outline = districts.dissolve()
    minx, miny, maxx, maxy = outline.total_bounds
    panels = [(day, "Samstag, 14 bis 15 Uhr", DAY), (night, "Nacht auf Sonntag, 2 bis 3 Uhr", NIGHT)]
    for k, (table, title, theme) in enumerate(panels):
        ax = _card(fig, (0.03 + k * 0.477, 0.085, 0.463, below - 0.10), theme)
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
    fig = plt.figure(figsize=(9.6, 9.4))
    winner = "Das Rad" if (routes[lanes].idxmin(axis=1) == "rad_min").all() else "Meist das Rad"
    below = _title(fig, "Rennen · Heimweg aus den Ausgehvierteln",
           f"{winner} schlägt nachts den Nachtbus: {de(routes['rad_min'].mean())} statt "
           f"{de(routes['nacht_spontan_min'].mean())} Minuten",
           "So liest man das Bild: Vier Heimwege in der Nacht am Wochenende (0 bis 4 Uhr), jeder "
           "mit vier Arten, nach Hause zu kommen. Je kürzer der Strich, desto schneller. Spontan: "
           "Man geht los, wann man will. Nach Fahrplan: Man geht passend zur Abfahrt. Die Minuten "
           "oben sind der Durchschnitt der vier Wege.",
           x=0.04, width=62)
    ax = _card(fig, (0.04, 0.045, 0.92, below - 0.06), theme, pad=0.03)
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


# --- 4. Puls ------------------------------------------------------------------------------------


def pulse_table(per_district: pd.DataFrame) -> pd.DataFrame:
    """Je Ortsteil eine Zeile, je Tag und Stunde eine Spalte: spontane Reichweite. Sortiert nach
    dem Mittagswert des ersten Tages, der am besten angebundene Ortsteil zuerst."""
    wide = per_district.pivot_table(index="ortsteil", columns=["tag", "stunde"], values="spontan")
    first = list(config.PROFILE_DAYS)[0]
    return wide.loc[wide[first].loc[:, 9:15].mean(axis=1).sort_values(ascending=False).index]


def quiet_hours(per_district: pd.DataFrame, day: str, margin: float = 1.1) -> list[int]:
    """Die Stunden eines Tages, in denen man mit Bus und Bahn im Mittel der Ortsteile höchstens
    10 % mehr Menschen erreicht als ganz zu Fuß."""
    part = per_district[per_district["tag"] == day].groupby("stunde")[["spontan", "zu_fuss"]].mean()
    return part.index[part["spontan"] <= margin * part["zu_fuss"]].tolist()


def pulse(per_district: pd.DataFrame) -> Path:
    """Eine Pulslinie je Ortsteil: die Reichweite über die 24 Stunden von drei Tagen."""
    plots.use_style()
    theme, days = NIGHT, list(config.PROFILE_DAYS)
    wide = pulse_table(per_district)
    quiet = quiet_hours(per_district, days[0])
    peak = wide.to_numpy().max()
    flat = int((wide.max(axis=1) < 0.05 * peak).sum())
    fig = plt.figure(figsize=(13, 12.4))
    when = (f"zwischen {quiet[0]} und {quiet[-1] + 1} Uhr schlägt er kaum noch" if quiet
            else "nachts wird er flach")
    below = _title(fig, "Puls der Stadt · jede Stunde, jeder Ortsteil",
           f"Tagsüber hat Leipzig Puls, {when}",
           "So liest man das Bild: Jede Linie ist ein Ortsteil, von links nach rechts läuft der "
           "Tag. Je höher die Linie, desto mehr Leipziger erreicht man von dort in 30 Minuten, wenn "
           f"man spontan losgeht. Oben das Zentrum, unten der Stadtrand: Bei {flat} Ortsteilen "
           "bleibt die Linie den ganzen Tag flach.")
    ax = _card(fig, (0.03, 0.04, 0.94, below - 0.052), theme, pad=0.012)
    height, gap = 6.0, 3.0  # höchster Ausschlag in Zeilenabständen, Lücke zwischen den Tagen
    hours = np.arange(24) + 0.5
    label_y = np.inf
    for row, (name, values) in enumerate(wide.iterrows()):
        base = -row
        for k, day in enumerate(days):
            x = k * (24 + gap) + hours
            y = base + height * values[day].to_numpy() / peak
            ax.fill_between(x, base, y, color=theme["card"], zorder=2 * row + 1, linewidth=0)
            ax.plot(x, y, color=theme["ink"], lw=0.9, zorder=2 * row + 2, solid_joinstyle="round")
        # der Name steht dort, wo die Linie beginnt, mit Mindestabstand zum Namen darüber
        label_y = min(base + height * values[days[0]].iloc[0] / peak, label_y - 0.86)
        ax.text(-0.3, label_y, name, ha="right", va="center", fontsize=7, color=theme["secondary"])
    bottom = -len(wide) - 0.6
    for k, day in enumerate(days):
        left = k * (24 + gap)
        ax.text(left, height + 1.8, day, fontsize=11, fontweight="bold", color=theme["ink"])
        for hour in range(0, 24, 6):
            ax.text(left + hour, bottom - 0.9, f"{hour} Uhr", ha="center", va="top", fontsize=8,
                    color=theme["muted"])
            ax.plot([left + hour] * 2, [bottom, bottom - 0.5], color=theme["grid"], lw=0.8)
    # Maßstab: so hoch ist der größte Ausschlag
    right = len(days) * (24 + gap) - gap + 0.9
    ax.plot([right, right], [0, height], color=theme["muted"], lw=1)
    ax.text(right + 0.5, height, f"{de(round(peak, -3))}\nerreichbare\nEinwohner", fontsize=7.5,
            color=theme["secondary"], va="top", linespacing=1.3)
    ax.text(right + 0.5, 0, "0", fontsize=7.5, color=theme["secondary"], va="center")
    ax.set_xlim(-13.5, right + 7)
    ax.set_ylim(bottom - 2.6, height + 3.4)
    fig.text(0.03, 0.012, plots.CREDIT, fontsize=7, color=MUTED)
    return plots.save(fig, "puls_der_stadt")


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


def _bend(start: float, end: float) -> tuple[np.ndarray, np.ndarray]:
    """Eine weiche S-Kurve von (0, start) nach (1, end) statt einer geraden Linie."""
    t = np.linspace(0, 1, 40)
    return t, start + (end - start) * (3 * t**2 - 2 * t**3)


def rank_slopes(table: pd.DataFrame, highlight: int = 5) -> Path:
    plots.use_style()
    losers = table.nsmallest(highlight, "wechsel")
    winners = table.nlargest(highlight, "wechsel")
    worst, best = losers.iloc[0], winners.iloc[0]
    fig = plt.figure(figsize=(9.6, 11.8))
    bottom = _title(
        fig, "Rangliste · Tag gegen Nacht",
        f"Die Nacht sortiert die Stadt neu: {worst['ortsteil']} verliert "
        f"{abs(int(worst['wechsel']))} Plätze, {best['ortsteil']} gewinnt {int(best['wechsel'])}",
        "So liest man das Bild: Links der Platz eines Ortsteils am Samstagnachmittag, rechts in "
        "der Nacht auf Sonntag, jeweils nach erreichbaren Einwohnern in 30 Minuten (wenn man sich "
        f"nach dem Fahrplan richtet). Farbig: die je {highlight} größten Auf- und Absteiger.",
        x=0.04, width=62)
    fig.legend(handles=[Line2D([], [], color=AQUA, lw=2.2, label="nachts weiter vorn"),
                        Line2D([], [], color=ORANGE, lw=2.2, label="nachts weiter hinten"),
                        Line2D([], [], color="#d9d7cf", lw=1.4, label="alle anderen Ortsteile")],
               loc="upper left", bbox_to_anchor=(0.03, bottom - 0.004), ncol=3, fontsize=9)
    ax = fig.add_axes((0.30, 0.045, 0.40, bottom - 0.105))
    for row in table.itertuples():
        ax.plot(*_bend(row.rang_tag, row.rang_nacht), color="#dedcd3", lw=0.9, zorder=1)
    for group, colour in ((losers, ORANGE), (winners, AQUA)):
        for row in group.itertuples():
            ax.plot(*_bend(row.rang_tag, row.rang_nacht), color=colour, lw=2.4, zorder=3,
                    solid_capstyle="round")
            ax.scatter([0, 1], [row.rang_tag, row.rang_nacht], s=42, color=colour,
                       edgecolors=SURFACE, linewidths=1.2, zorder=4)
            ax.text(-0.045, row.rang_tag, f"{row.ortsteil}  {row.rang_tag}", ha="right", va="center",
                    fontsize=8.5, color=INK)
            ax.text(1.045, row.rang_nacht, f"{row.rang_nacht}  {row.ortsteil}", ha="left", va="center",
                    fontsize=8.5, color=INK)
    shown = set(losers["ortsteil"]) | set(winners["ortsteil"])
    for column, x, side in (("rang_tag", -0.045, "right"), ("rang_nacht", 1.045, "left")):
        ends = table.sort_values(column).iloc[[0, -1]]  # Platz 1 und der letzte Platz zur Orientierung
        for row in ends.itertuples():
            if row.ortsteil not in shown:
                rank = getattr(row, column)
                label = f"{row.ortsteil}  {rank}" if side == "right" else f"{rank}  {row.ortsteil}"
                ax.text(x, rank, label, ha=side, va="center", fontsize=8.5, color=MUTED)
    for x, label in ((0, "Samstagnachmittag"), (1, "Nacht auf Sonntag")):
        ax.text(x, -1.6, label, ha="center", fontsize=10.5, fontweight="bold")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(len(table) + 1, -2.6)
    ax.set_axis_off()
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
    print(pulse(per_district))
    print(rank_slopes(rank_change(per_district)))


if __name__ == "__main__":
    main()
