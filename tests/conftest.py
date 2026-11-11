"""Ein winziger selbst gebauter Fahrplan, den alle Tests teilen."""

import zipfile

import pytest

TABLES = {
    # A und B liegen in Leipzig (A1 ist ein Mast der Haltestelle A), C in Halle
    "stops": "stop_id,stop_name,stop_lat,stop_lon,location_type,parent_station\n"
    "A,Hauptbahnhof,51.345,12.381,1,\n"
    "A1,Hauptbahnhof,51.345,12.381,0,A\n"
    "B,Connewitz Kreuz,51.310,12.373,,\n"
    "C,Halle Markt,51.482,11.970,0,\n",
    # Montag bis Freitag im ganzen November
    "calendar": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,"
    "start_date,end_date\n"
    "werktag,1,1,1,1,1,0,0,20261101,20261130\n",
    # Buß- und Bettag (Mi 18.11.): Werktagsfahrten fallen aus, Feiertagsfahrten kommen dazu
    "calendar_dates": "service_id,date,exception_type\n"
    "werktag,20261118,2\n"
    "feiertag,20261118,1\n",
    "trips": "route_id,service_id,trip_id\n"
    "11,werktag,frueh\n"
    "N9,werktag,nacht\n",
    # "frueh" fährt um 7 von A1 nach B, "nacht" um 25:10 (also 1:10 am Folgetag) von B nach A1
    "stop_times": "trip_id,stop_id,stop_sequence,pickup_type,drop_off_type,arrival_time,departure_time\n"
    "frueh,A1,0,0,0,07:00:00,07:00:00\n"
    "frueh,B,1,0,0,07:12:00,07:12:00\n"
    "nacht,B,0,0,0,25:10:00,25:10:00\n"
    "nacht,A1,1,0,0,25:22:00,25:22:00\n",
}


@pytest.fixture
def feed(tmp_path):
    path = tmp_path / "feed.zip"
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in TABLES.items():
            archive.writestr(f"{name}.txt", text)
    return path
