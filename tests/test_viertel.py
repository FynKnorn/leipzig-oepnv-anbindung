import numpy as np
import pandas as pd

from anbindung import viertel


def test_homes_pick_the_cell_nearest_the_weighted_centre():
    cells = pd.DataFrame({"district": ["A", "A", "A", "B"], "x": [0.0, 100.0, 1000.0, 5000.0],
                          "y": 0.0})
    home = viertel.homes(cells, np.array([10.0, 10.0, 1.0, 3.0]))
    assert home["cell"].tolist() == [1, 3]
    assert home["potential"].tolist() == [21.0, 3.0]


def test_kind_sorts_pairs_into_centre_cross_and_same_side():
    # Hauptbahnhof bei (0, 0): einer nah dran, zwei im Osten, einer im Norden
    home = pd.DataFrame({"x": [500.0, 5000.0, 6000.0, 0.0], "y": [0.0, 0.0, 1000.0, 5000.0]})
    kinds = viertel.kind(home, (0.0, 0.0))
    assert kinds[0, 1] == kinds[3, 0] == "Mitte"
    assert kinds[1, 2] == "gleiche Seite"
    assert kinds[1, 3] == kinds[3, 2] == "quer"
