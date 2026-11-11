"""Tests für das Lesen der Fahrplandaten, mit einem winzigen selbst gebauten Fahrplan."""

import zipfile
from datetime import date

import pandas as pd
import pytest

from anbindung import gtfs

TABLES = {
    "stops": "stop_id,stop_name,stop_lat,stop_lon\n"
    "A,Hauptbahnhof,51.345,12.381\n"
    "B,Connewitz Kreuz,51.310,12.373\n"
    "C,Halle Markt,51.482,11.970\n",
    # Montag bis Freitag im ganzen November
    "calendar": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,"
    "start_date,end_date\n"
    "werktag,1,1,1,1,1,0,0,20261101,20261130\n",
    # Buß- und Bettag (Mi 18.11.): Werktagsfahrten fallen aus, Feiertagsfahrten kommen dazu
    "calendar_dates": "service_id,date,exception_type\n"
    "werktag,20261118,2\n"
    "feiertag,20261118,1\n",
}


@pytest.fixture
def feed(tmp_path):
    path = tmp_path / "feed.zip"
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in TABLES.items():
            archive.writestr(f"{name}.txt", text)
    return path


def test_find_download_url_picks_the_right_file():
    html = (
        '<a href="https://example.org/file/1" class="link" download="mdv_gtfs.zip">x</a>'
        '<a href="https://example.org/file/2"\n class="link" download="mdv_mastscharf_gtfs.zip">'
    )
    assert gtfs.find_download_url(html, "mdv_mastscharf_gtfs.zip") == "https://example.org/file/2"
    with pytest.raises(ValueError):
        gtfs.find_download_url(html, "fehlt.zip")


def test_to_seconds_counts_past_midnight():
    assert list(gtfs.to_seconds(pd.Series(["00:00:30", "07:05:00", "25:10:00"]))) == [30, 25500, 90600]


def test_active_services_follow_calendar_and_exceptions(feed):
    assert gtfs.active_services(feed, date(2026, 11, 17)) == {"werktag"}  # Dienstag
    assert gtfs.active_services(feed, date(2026, 11, 18)) == {"feiertag"}  # Buß- und Bettag
    assert gtfs.active_services(feed, date(2026, 11, 22)) == set()  # Sonntag
    assert gtfs.active_services(feed, date(2026, 12, 1)) == set()  # nach dem Zeitraum


def test_validity_spans_calendar_and_exceptions(feed):
    assert gtfs.validity(feed) == (date(2026, 11, 1), date(2026, 11, 30))


def test_stops_in_bbox_keeps_only_leipzig(feed):
    stops = gtfs.stops_in_bbox(feed, (12.23, 51.23, 12.55, 51.45))
    assert list(stops["stop_id"]) == ["A", "B"]


def test_mode_name_handles_basic_and_extended_types():
    assert gtfs.mode_name(0) == gtfs.mode_name(900) == "Straßenbahn"
    assert gtfs.mode_name(3) == gtfs.mode_name(700) == "Bus"
    assert gtfs.mode_name(109) == "S-Bahn"
