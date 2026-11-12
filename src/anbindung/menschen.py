"""Wer ist betroffen? Wo die Menschen wohnen, wie alt sie sind und wo sie von den Maßnahmen im
Nachtnetz am meisten haben.

Alter: Zensus 2022 im 100-m-Raster mit vier Altersklassen ab 18 (nightlife.age_groups); unter 18
ist der Rest bis zur Einwohnerzahl. Je Ortsteil kommen dazu der Aufschlag der Nacht auf dem Weg
zu Freunden (viertel.py) und der Anteil am Nutzen der Maßnahmen (massnahmen.districts).

    python -m anbindung.menschen    # Tabelle alter_ortsteile.csv und zwei 3D-Schaubilder
"""

import json
import tempfile
import zipfile

import numpy as np
import pandas as pd
import requests

from anbindung import config, gtfs, nightlife, places, reach

MEAN_AGE_FILE = config.POPULATION_DIR / "zensus2022_durchschnittsalter_100m.parquet"

GROUPS = {"unter18": "unter 18", **config.AGE_GROUPS}
GRID_M = 200  # Kantenlänge der Säulen in den 3D-Schaubildern


def ages(cells: pd.DataFrame) -> pd.DataFrame:
    """Einwohner je Zelle und Altersklasse, mit 'unter18' als Rest bis zur Einwohnerzahl."""
    out = nightlife.age_groups(cells)
    out.insert(0, "unter18", (cells["residents"] - out.sum(axis=1)).clip(lower=0))
    return out


def download_mean_age() -> pd.Series:
    """Durchschnittsalter je 100-m-Zelle (Zensus 2022), einmal für ganz Deutschland geladen und
    auf den Ausschnitt des Einwohnerrasters zugeschnitten. Geheim gehaltene Werte fehlen."""
    if not MEAN_AGE_FILE.exists():
        source = config.MEAN_AGE_SOURCE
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
                                         usecols=["GITTER_ID_100m", "x_mp_100m", "y_mp_100m",
                                                  "Durchschnittsalter"]):
                    x, y = chunk["x_mp_100m"].astype(int), chunk["y_mp_100m"].astype(int)
                    parts.append(chunk[x.between(xmin, xmax) & y.between(ymin, ymax)])
        table = pd.concat(parts, ignore_index=True)
        age = pd.to_numeric(table["Durchschnittsalter"].str.replace(",", "."), errors="coerce")
        pd.DataFrame({"cell": table["GITTER_ID_100m"], "alter": age.astype("float32")}).to_parquet(
            MEAN_AGE_FILE, compression="zstd", index=False)
    return pd.read_parquet(MEAN_AGE_FILE).set_index("cell")["alter"]


def by_district(cells: pd.DataFrame, people: pd.DataFrame, mean_age: pd.Series) -> pd.DataFrame:
    """Je Ortsteil: Einwohner, Durchschnittsalter, Anteil jeder Altersklasse (Prozent), Anteil
    am Ausgehpotenzial der Stadt und der Aufschlag der Nacht auf dem Weg zu Freunden.

    Das Durchschnittsalter ist der Mittelwert der Zellen, gewichtet mit ihren Einwohnern, über
    die Zellen, für die der Zensus es nennt (abgedeckt_prozent: Anteil der Einwohner darin)."""
    sums = people.groupby(cells["district"].to_numpy()).sum()
    out = pd.DataFrame({"einwohner": cells.groupby("district")["residents"].sum()})
    age = cells["cell"].map(mean_age).to_numpy()
    known = pd.DataFrame({"district": cells["district"].to_numpy(), "n": cells["residents"].to_numpy(),
                          "age": age}).dropna()
    weighted = (known["age"] * known["n"]).groupby(known["district"]).sum()
    out["durchschnittsalter"] = weighted / known.groupby("district")["n"].sum()
    out["abgedeckt_prozent"] = 100 * known.groupby("district")["n"].sum() / out["einwohner"]
    for column in GROUPS:
        out[f"anteil_{column}"] = 100 * sums[column] / out["einwohner"]
    potential = nightlife.potential(people).groupby(cells["district"].to_numpy()).sum()
    out["anteil_ausgehpotenzial"] = 100 * potential / potential.sum()
    friends = pd.read_csv(config.TABLES_DIR / "viertel_ortsteile.csv").set_index("ortsteil")
    # schon am Tag über 90 Minuten (Seehausen-Rand, Althen-Kleinpösna ...): kein sinnvoller Aufschlag
    out["aufschlag_nachts_min"] = friends["aufschlag_nachts"].where(friends["tag_min"] < 90)
    return out.rename_axis("ortsteil").reset_index().round(2)


def night_extra_by_age(table: pd.DataFrame) -> pd.Series:
    """Aufschlag der Nacht zu Freunden im Schnitt über die Menschen jeder Altersklasse (Minuten)."""
    ok = table.dropna(subset=["aufschlag_nachts_min"])
    return pd.Series({label: np.average(ok["aufschlag_nachts_min"], weights=ok["einwohner"] * ok[f"anteil_{key}"])
                      for key, label in GROUPS.items()})


def grid(cells: pd.DataFrame, **values: np.ndarray) -> pd.DataFrame:
    """Die Zellen zu Säulen von GRID_M Metern zusammengefasst: Einwohner und die Summen `values`."""
    frame = pd.DataFrame({"gx": (cells["x"] // GRID_M).astype(int), "gy": (cells["y"] // GRID_M).astype(int),
                          "einwohner": cells["residents"].to_numpy(), **values})
    out = frame.groupby(["gx", "gy"], as_index=False).sum()
    out["x"], out["y"] = out["gx"] * GRID_M, out["gy"] * GRID_M
    return out


def main() -> None:
    from anbindung import plots
    cells = reach.network(gtfs.latest_feed()).cells.reset_index(drop=True)
    people = ages(cells)
    mean_age = download_mean_age()
    table = by_district(cells, people, mean_age)
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(config.TABLES_DIR / "alter_ortsteile.csv", index=False)
    print(table.sort_values("durchschnittsalter")[["ortsteil", "einwohner", "durchschnittsalter",
          "abgedeckt_prozent", "anteil_a18bis29", "anteil_a65undaelter", "aufschlag_nachts_min"]].to_string())
    print(night_extra_by_age(table).round(1).to_string())
    districts = places.districts()

    known = cells["cell"].map(mean_age)
    columns = grid(cells, jung=people["a18bis29"].to_numpy(),
                   alter_summe=(known * cells["residents"]).fillna(0).to_numpy(),
                   alter_n=cells["residents"].where(known.notna(), 0).to_numpy())
    print(plots.age_skyline(columns, districts, table))

    gain = pd.read_csv(config.TABLES_DIR / "massnahmen_ortsteile.csv")
    net = gain[gain["massnahme"].str.startswith("Nachtbusse")].set_index("ortsteil")
    per_trip = ((net["freunde_min"] + net["heimweg_min"]) / 2).reindex(cells["district"]).fillna(0).to_numpy()
    columns = grid(cells, minuten=per_trip * cells["residents"].to_numpy())
    print(plots.benefit_skyline(columns, districts, net))


if __name__ == "__main__":
    main()
