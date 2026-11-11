"""Tests für das Lesen der Fahrplandaten, mit einem winzigen selbst gebauten Fahrplan."""

from datetime import date

import pandas as pd
import pytest

from anbindung import gtfs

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
    assert list(stops["stop_id"]) == ["A", "A1", "B"]


def test_masts_drop_station_entries_and_get_metres(feed):
    masts = gtfs.masts(feed, (12.23, 51.23, 12.55, 51.45))
    assert list(masts["stop_id"]) == ["A1", "B"]  # A ist nur der Sammeleintrag der Haltestelle
    north = masts["y"].iloc[0] - masts["y"].iloc[1]
    assert north == pytest.approx(3900, abs=100)  # 0,035 Breitengrade sind rund 3,9 km


def test_departures_skip_the_last_stop_of_a_trip(feed):
    found = gtfs.departures(feed, date(2026, 11, 24), "07:00", "09:00")
    assert found[["trip_id", "stop_id", "time"]].values.tolist() == [["frueh", "A1", 7 * 3600]]


def test_departures_after_midnight_belong_to_the_day_before(feed):
    # 1:10 in der Nacht auf Dienstag steht als 25:10 im Montagsfahrplan
    found = gtfs.departures(feed, date(2026, 11, 24), "01:00", "03:00")
    assert found[["trip_id", "stop_id", "time"]].values.tolist() == [["nacht", "B", 4200]]
    # in der Nacht auf Montag fährt nichts: der Sonntag hat keinen Werktagsfahrplan
    assert gtfs.departures(feed, date(2026, 11, 23), "01:00", "03:00").empty


def test_mode_name_handles_basic_and_extended_types():
    assert gtfs.mode_name(0) == gtfs.mode_name(900) == "Straßenbahn"
    assert gtfs.mode_name(3) == gtfs.mode_name(700) == "Bus"
    assert gtfs.mode_name(109) == "S-Bahn"
