"""Wo wohnen die Leipziger? Ortsteile und Einwohnerraster.

Die Startpunkte aller Rechnungen sind die bewohnten 100-m-Zellen des Zensus 2022. Jede Zelle
gehört zu dem Ortsteil, in dem ihr Mittelpunkt liegt. Ein Ortsteil-Wert ist später der
Durchschnitt über seine Zellen, gewichtet mit den Einwohnern: so zählt, wo Menschen wohnen, und
nicht, wie viel Fläche (Auwald, Felder) ein Ortsteil hat.
"""

import json
import tempfile
import zipfile
from datetime import date
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests

from anbindung import config

CENSUS_COLUMNS = {"GITTER_ID_100m": "cell", "x_mp_100m": "x", "y_mp_100m": "y",
                  "Einwohner": "residents"}
CENSUS_FILE = config.POPULATION_DIR / "zensus2022_100m.parquet"


# --- Ortsteile ----------------------------------------------------------------------------------


def download_districts() -> list[Path]:
    """Die Grenzdateien der Stadt speichern; vorhandene Dateien bleiben."""
    config.DISTRICTS_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for level, source in config.DISTRICT_SOURCES.items():
        path = config.DISTRICTS_DIR / f"{level}.geojson"
        if not path.exists():
            response = requests.get(source["url"], timeout=120,
                                    headers={"User-Agent": config.USER_AGENT})
            response.raise_for_status()
            path.write_bytes(response.content)
        paths.append(path)
    return paths


def _read(level: str) -> gpd.GeoDataFrame:
    source = config.DISTRICT_SOURCES[level]
    gdf = gpd.read_file(config.DISTRICTS_DIR / f"{level}.geojson").to_crs(config.CRS)
    gdf = gdf.rename(columns={source["code"]: "code", source["name"]: "name"})
    return gdf[["code", "name", "geometry"]].sort_values("code").reset_index(drop=True)


def districts() -> gpd.GeoDataFrame:
    """Die 63 Ortsteile mit Nummer, Name, Stadtbezirk und Fläche."""
    download_districts()
    gdf, boroughs = _read("districts"), _read("boroughs")
    inside = gdf.set_geometry(gdf.representative_point()).sjoin(
        boroughs.rename(columns={"code": "borough_code", "name": "borough"}),
        how="left", predicate="within")
    gdf["borough"] = inside["borough"].to_numpy()
    gdf["area_km2"] = gdf.area / 1e6
    return gdf


# --- Einwohner ----------------------------------------------------------------------------------


def crop(table: pd.DataFrame, bounds: tuple[float, float, float, float]) -> pd.DataFrame:
    """Zellen, deren Mittelpunkt im Rechteck (xmin, ymin, xmax, ymax) liegt, mit kurzen Namen."""
    table = table.rename(columns=CENSUS_COLUMNS)[list(CENSUS_COLUMNS.values())]
    xmin, ymin, xmax, ymax = bounds
    inside = table["x"].between(xmin, xmax) & table["y"].between(ymin, ymax)
    return table[inside].reset_index(drop=True)


def download_population(margin_m: float = 1000.0) -> Path:
    """Das Zensus-Raster für ganz Deutschland einmal laden und nur die Zellen um Leipzig
    behalten (aus einigen hundert MB werden unter 100 KB)."""
    if CENSUS_FILE.exists():
        return CENSUS_FILE
    source = config.POPULATION_SOURCE
    bounds = districts().to_crs(source["crs"]).union_all().buffer(margin_m).bounds
    CENSUS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile() as archive:
        with requests.get(source["url"], stream=True, timeout=300,
                          headers={"User-Agent": config.USER_AGENT}) as response:
            response.raise_for_status()
            for chunk in response.iter_content(chunk_size=1 << 20):
                archive.write(chunk)
        with zipfile.ZipFile(archive) as zipped, zipped.open(source["file"]) as csv:
            chunks = pd.read_csv(csv, sep=";", chunksize=500_000)
            cells = pd.concat(crop(chunk, bounds) for chunk in chunks)
    cells.to_parquet(CENSUS_FILE, compression="zstd", index=False)
    info = {**source, "downloaded": f"{date.today():%Y-%m-%d}", "bounds": list(bounds),
            "cells": len(cells), "residents": int(cells["residents"].sum())}
    (CENSUS_FILE.parent / "source.json").write_text(
        json.dumps(info, indent=2, ensure_ascii=False) + "\n")
    return CENSUS_FILE


def assign_districts(cells: gpd.GeoDataFrame, areas: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Jeder Zelle den Ortsteil geben, in dem ihr Mittelpunkt liegt; Zellen außerhalb fallen weg."""
    joined = cells.sjoin(areas[["code", "name", "geometry"]], how="inner", predicate="within")
    joined = joined.rename(columns={"code": "district_code", "name": "district"})
    return joined.drop(columns="index_right").reset_index(drop=True)


def cells() -> gpd.GeoDataFrame:
    """Die bewohnten Zellen in Leipzig als Punkte (Meter, config.CRS) mit Einwohnern und Ortsteil."""
    table = pd.read_parquet(download_population())
    points = gpd.GeoDataFrame(table, geometry=gpd.points_from_xy(table["x"], table["y"]),
                              crs=config.POPULATION_SOURCE["crs"]).to_crs(config.CRS)
    points["x"], points["y"] = points.geometry.x, points.geometry.y
    return assign_districts(points, districts())
