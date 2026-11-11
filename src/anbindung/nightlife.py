"""Ausgehviertel und junge Leute: Wo sind die Bars, und wo wohnen die 18- bis 29-Jährigen?

- Lokale (Bars, Kneipen, Clubs) kommen aus OpenStreetMap und werden zu Ausgehvierteln
  gebündelt: Ketten von Lokalen, die dicht beieinander liegen.
- Die Zahl der 18- bis 29-Jährigen je 100-m-Zelle kommt aus dem Zensus 2022. Kleine Werte hält
  die Statistik geheim; für diese Zellen wird der Anteil des Ortsteils angesetzt.
"""

import json
import tempfile
import zipfile
from datetime import date
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
from scipy import sparse
from scipy.spatial import cKDTree

from anbindung import config

AGE_FILE = config.POPULATION_DIR / "zensus2022_alter_100m.parquet"
AGE_COLUMNS = {"GITTER_ID_100m": "cell", "x_mp_100m": "x", "y_mp_100m": "y",
               "Insgesamt_Bevoelkerung": "residents", "a18bis29": "young"}


# --- Lokale -------------------------------------------------------------------------------------


def download_venues() -> Path:
    """Alle Bars, Kneipen und Clubs im Rechteck um Leipzig bei OpenStreetMap abfragen. Eine
    schon vorhandene Abfrage wird wiederverwendet (das Datum steht im Dateinamen)."""
    found = sorted(config.OSM_DIR.glob("ausgehen_*.json"))
    if found:
        return found[-1]
    west, south, east, north = config.LEIPZIG_BBOX
    kinds = "|".join(config.VENUE_KINDS)
    query = (f'[out:json][timeout:60];nwr["amenity"~"^({kinds})$"]'
             f"({south},{west},{north},{east});out center tags;")
    response = requests.post(config.OVERPASS_URL, data={"data": query}, timeout=120,
                             headers={"User-Agent": config.USER_AGENT})
    response.raise_for_status()
    path = config.OSM_DIR / f"ausgehen_{date.today().isoformat()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(response.json(), ensure_ascii=False))
    return path


def parse_venues(elements: list[dict]) -> gpd.GeoDataFrame:
    """Die Antwort von OpenStreetMap als Tabelle: Name, Art, Straße und Lage in Metern."""
    rows = []
    for element in elements:
        where = element.get("center", element)  # Gebäude haben einen Mittelpunkt, Punkte nicht
        tags = element.get("tags", {})
        rows.append({"name": tags.get("name", ""), "kind": config.VENUE_KINDS[tags["amenity"]],
                     "street": tags.get("addr:street", ""), "lon": where["lon"], "lat": where["lat"]})
    table = pd.DataFrame(rows)
    venues = gpd.GeoDataFrame(table, geometry=gpd.points_from_xy(table["lon"], table["lat"]),
                              crs="EPSG:4326").to_crs(config.CRS)
    venues["x"], venues["y"] = venues.geometry.x, venues.geometry.y
    return venues


def venues(areas: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Die Lokale innerhalb der Stadtgrenze, mit Ortsteil und Ausgehviertel (Spalte quarter)."""
    found = parse_venues(json.loads(download_venues().read_text())["elements"])
    found = found.sjoin(areas[["name", "geometry"]].rename(columns={"name": "district"}),
                        how="inner", predicate="within").drop(columns="index_right")
    found = found.reset_index(drop=True)
    found["quarter"] = group_quarters(found[["x", "y"]].to_numpy())
    return found


def group_quarters(xy: np.ndarray, link_m: float = config.QUARTER_LINK_M,
                   min_venues: int = config.QUARTER_MIN_VENUES) -> np.ndarray:
    """Jedem Lokal die Nummer seines Ausgehviertels geben (-1: gehört zu keinem).

    Zwei Lokale gehören zusammen, wenn sie höchstens link_m auseinander liegen, auch über
    Zwischenstationen. Die Viertel sind nach Größe nummeriert, das größte ist 0.
    """
    pairs = cKDTree(xy).query_pairs(link_m, output_type="ndarray")
    graph = sparse.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])),
                              shape=(len(xy), len(xy)))
    _, label = sparse.csgraph.connected_components(graph, directed=False)
    sizes = pd.Series(label).value_counts()
    big = sizes[sizes >= min_venues].index
    return pd.Series(label).map({old: new for new, old in enumerate(big)}).fillna(-1).astype(int).to_numpy()


def quarters(found: gpd.GeoDataFrame) -> pd.DataFrame:
    """Je Ausgehviertel eine Zeile: Name, Zahl der Lokale und Mittelpunkt.

    Der Name ist die Straße mit den meisten Lokalen, dahinter der Ortsteil mit den meisten.
    """
    rows = []
    for number, group in found[found["quarter"] >= 0].groupby("quarter"):
        streets = group.loc[group["street"] != "", "street"]
        street = streets.mode().iloc[0] if len(streets) else ""
        district = group["district"].mode().iloc[0]
        rows.append({"quarter": number, "name": f"{street} ({district})" if street else district,
                     "venues": len(group), "clubs": int((group["kind"] == "Club").sum()),
                     "x": group["x"].median(), "y": group["y"].median()})
    return pd.DataFrame(rows)


# --- Junge Leute --------------------------------------------------------------------------------


def download_ages() -> Path:
    """Die Altersklassen für ganz Deutschland einmal laden und auf den Ausschnitt des
    Einwohnerrasters zuschneiden (data/raw/population/source.json nennt das Rechteck)."""
    if AGE_FILE.exists():
        return AGE_FILE
    source = config.AGE_SOURCE
    xmin, ymin, xmax, ymax = json.loads((config.POPULATION_DIR / "source.json").read_text())["bounds"]
    with tempfile.TemporaryFile() as archive:
        with requests.get(source["url"], stream=True, timeout=300,
                          headers={"User-Agent": config.USER_AGENT}) as response:
            response.raise_for_status()
            for chunk in response.iter_content(chunk_size=1 << 20):
                archive.write(chunk)
        with zipfile.ZipFile(archive) as zipped, zipped.open(source["file"]) as csv:
            parts = []
            for chunk in pd.read_csv(csv, sep=";", chunksize=500_000, dtype=str,
                                     usecols=list(AGE_COLUMNS)):
                chunk = chunk.rename(columns=AGE_COLUMNS)
                x, y = chunk["x"].astype(int), chunk["y"].astype(int)
                parts.append(chunk[x.between(xmin, xmax) & y.between(ymin, ymax)])
    cells = pd.concat(parts, ignore_index=True)[["cell", "young"]]
    # "–" steht für geheim gehaltene Werte
    cells["young"] = pd.to_numeric(cells["young"], errors="coerce").astype("float32")
    cells.to_parquet(AGE_FILE, compression="zstd", index=False)
    return AGE_FILE


def fill_young(cells: pd.DataFrame, known: pd.Series) -> pd.Series:
    """Die Zahl der 18- bis 29-Jährigen je Zelle. Wo der Zensus sie geheim hält (known ist
    leer), wird der Anteil des Ortsteils aus den bekannten Zellen mal Einwohner angesetzt."""
    has = known.notna()
    by_district = (known[has].groupby(cells.loc[has, "district"]).sum()
                   / cells.loc[has].groupby("district")["residents"].sum())
    share = cells["district"].map(by_district).fillna(known[has].sum() / cells.loc[has, "residents"].sum())
    return known.where(has, share * cells["residents"])


def young(cells: pd.DataFrame) -> pd.Series:
    """18- bis 29-Jährige je Zelle, in der Reihenfolge von `cells` (places.cells)."""
    ages = pd.read_parquet(download_ages()).set_index("cell")["young"]
    return fill_young(cells, cells["cell"].map(ages).astype("float64")).rename("young")
