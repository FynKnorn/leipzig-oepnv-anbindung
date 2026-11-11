import numpy as np
import pytest

from anbindung import config, walk


def test_minutes_and_metres_are_inverse():
    assert walk.minutes(walk.metres(5.0)) == pytest.approx(5.0)
    # 4,8 km/h und Umwegfaktor 1,3: 5 Gehminuten sind rund 300 m Luftlinie
    assert walk.metres(5.0) == pytest.approx(5 * config.WALK_SPEED_M_PER_MIN / config.WALK_DETOUR)


def test_links_keep_only_pairs_in_walking_range():
    origins = np.array([[0.0, 0.0], [5000.0, 0.0]])
    stops = np.array([[100.0, 0.0], [0.0, 200.0], [0.0, 2000.0]])
    links = walk.links(origins, stops, max_minutes=5.0)
    assert links[["origin", "stop"]].values.tolist() == [[0, 0], [0, 1]]  # der nähere zuerst
    assert links["minutes"].tolist() == pytest.approx([walk.minutes(100), walk.minutes(200)])


def test_links_and_nearest_without_stops():
    origins = np.array([[0.0, 0.0]])
    assert walk.links(origins, np.empty((0, 2))).empty
    assert np.isinf(walk.nearest(origins, np.empty((0, 2)))).all()


def test_nearest_gives_walking_minutes():
    stops = np.array([[0.0, 800.0], [0.0, -400.0]])
    assert walk.nearest(np.array([[0.0, 0.0]]), stops)[0] == pytest.approx(walk.minutes(400))
