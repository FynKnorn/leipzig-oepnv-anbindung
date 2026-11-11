import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point, box

from anbindung import access, config, places, walk


def test_crop_keeps_cells_in_the_box_with_short_names():
    table = pd.DataFrame({"GITTER_ID_100m": ["a", "b"], "x_mp_100m": [50, 500],
                          "y_mp_100m": [50, 50], "Einwohner": [7, 9], "extra": [0, 0]})
    assert places.crop(table, (0, 0, 100, 100)).to_dict("records") == [
        {"cell": "a", "x": 50, "y": 50, "residents": 7}]


def test_assign_districts_uses_the_cell_centre_and_drops_cells_outside():
    areas = gpd.GeoDataFrame({"code": ["00", "01"], "name": ["West", "Ost"]},
                             geometry=[box(0, 0, 100, 100), box(100, 0, 200, 100)], crs=config.CRS)
    cells = gpd.GeoDataFrame({"residents": [1, 2, 3]},
                             geometry=[Point(50, 50), Point(150, 50), Point(999, 50)],
                             crs=config.CRS)
    assert places.assign_districts(cells, areas)["district"].tolist() == ["West", "Ost"]


def test_cell_access_counts_departures_near_and_walks_to_the_nearest_stop():
    cells = pd.DataFrame({"x": [0.0, 3000.0], "y": [0.0, 0.0]})
    stops = pd.DataFrame({"x": [100.0, 200.0, 2000.0], "y": [0.0, 0.0, 0.0],
                          "departures": [4, 6, 100]})
    result = access.cell_access(cells, stops, hours=2.0)
    assert result["walk_min"].tolist() == pytest.approx([walk.minutes(100), walk.minutes(1000)])
    assert result["departures_per_hour"].tolist() == [5.0, 0.0]  # (4 + 6) Abfahrten in 2 Stunden


def test_by_district_weights_with_residents():
    cells = pd.DataFrame({
        "district_code": ["00"] * 2, "district": ["Zentrum"] * 2, "window": ["tagsüber"] * 2,
        "residents": [300, 100], "walk_min": [2.0, 20.0], "departures_per_hour": [8.0, 0.0]})
    row = access.by_district(cells).iloc[0]
    assert (row["einwohner"], row["anteil_5_gehminuten"], row["anteil_15_gehminuten"]) == (400, 75.0, 75.0)
    assert row["abfahrten_pro_stunde"] == 6.0


def test_served_stops_need_a_departure_in_the_window(feed, monkeypatch):
    monkeypatch.setattr(config, "LEIPZIG_BBOX", (12.23, 51.23, 12.55, 51.45))
    assert access.served_stops(feed, "tagsüber")["stop_id"].tolist() == ["A1"]
    assert access.served_stops(feed, "nachts")["stop_id"].tolist() == ["B"]
    assert access.served_stops(feed, "Wochenende").empty
