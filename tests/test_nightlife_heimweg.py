import numpy as np
import pandas as pd
import pytest

from anbindung import config, heimweg, nightlife


def test_group_quarters_chains_venues_and_numbers_by_size():
    # eine Kette aus fünf Lokalen im 100-m-Abstand, ein Paar und ein einzelnes Lokal weit weg
    xy = np.array([[0, 0], [100, 0], [200, 0], [300, 0], [400, 0],
                   [5000, 0], [5100, 0], [9000, 9000]], float)
    assert nightlife.group_quarters(xy, link_m=150, min_venues=2).tolist() == [0] * 5 + [1, 1, -1]
    assert nightlife.group_quarters(xy, link_m=150, min_venues=3).tolist() == [0] * 5 + [-1] * 3
    assert nightlife.group_quarters(xy, link_m=50, min_venues=2).tolist() == [-1] * 8


def test_parse_venues_reads_points_and_buildings():
    elements = [
        {"type": "node", "lat": 51.34, "lon": 12.37,
         "tags": {"amenity": "bar", "name": "Plagiat", "addr:street": "Eisenbahnstraße"}},
        {"type": "way", "center": {"lat": 51.33, "lon": 12.37}, "tags": {"amenity": "nightclub"}},
    ]
    venues = nightlife.parse_venues(elements)
    assert venues["kind"].tolist() == ["Bar", "Club"]
    assert venues["street"].tolist() == ["Eisenbahnstraße", ""]
    assert venues["y"].iloc[0] - venues["y"].iloc[1] == pytest.approx(1112, abs=10)  # 0,01 Grad


def test_quarters_are_named_after_the_main_street():
    found = pd.DataFrame({"quarter": [0, 0, 0, -1], "street": ["Karli", "Karli", "", "Abseits"],
                          "district": ["Südvorstadt"] * 4, "kind": ["Bar", "Club", "Kneipe", "Bar"],
                          "x": [0.0, 10.0, 20.0, 999.0], "y": 0.0})
    row = nightlife.quarters(found).iloc[0]
    assert (row["name"], row["venues"], row["clubs"], row["x"]) == ("Karli (Südvorstadt)", 3, 1, 10.0)


def test_fill_young_uses_the_district_share_where_the_census_is_silent():
    cells = pd.DataFrame({"district": ["A", "A", "B"], "residents": [100, 50, 40]})
    known = pd.Series([30.0, np.nan, np.nan])
    # A: 30 von 100 bekannt, also 30 %; B hat keine bekannte Zelle und bekommt den Stadtwert
    assert nightlife.fill_young(cells, known).tolist() == [30.0, 15.0, 12.0]


def test_spontaneous_and_planned_departures():
    per_hour = 60 // config.START_STEP_MIN
    hour_1 = np.linspace(20, 75, per_hour)  # wer passend geht, braucht 20 Minuten
    hour_2 = np.full(per_hour, 40.0)
    times = np.concatenate([hour_1, hour_2]).reshape(-1, 1, 1)
    assert heimweg.planned(times)[0, 0] == 30.0  # Median aus 20 und 40
    assert heimweg.spontaneous(times)[0, 0] == 40.0


def test_by_district_scores_lost_hours_and_drops_walkable_districts():
    cells = pd.DataFrame({
        "quarter": 0, "district": ["Fern", "Fern", "Nah"], "young": [100.0, 300.0, 50.0],
        "day": [20.0, 20.0, 5.0], "night": [40.0, 60.0, 10.0], "night_planned": [25.0, 25.0, 8.0],
        "walk": [50.0, 70.0, 10.0], "bike": [15.0, 20.0, 5.0]})
    quarters = pd.DataFrame({"quarter": [0], "name": ["Karli (Südvorstadt)"], "venues": [6]})
    table = heimweg.by_district(cells, quarters)
    assert table["ortsteil"].tolist() == ["Fern"]  # "Nah" liegt in Laufweite
    row = table.iloc[0]
    assert (row["junge_einwohner"], row["tag_min"], row["nacht_spontan_min"]) == (400, 20.0, 55.0)
    assert row["verlorene_stunden"] == 35 * 400 * 6 / 60
    assert not row["nachts_wie_zu_fuss"]  # 55 Minuten gegen 65 zu Fuß
