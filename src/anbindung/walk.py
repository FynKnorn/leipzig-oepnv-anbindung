"""Fußwege zwischen Wohnorten und Halten, geschätzt aus der Luftlinie.

Gehzeit = Luftlinie mal Umwegfaktor geteilt durch das Gehtempo (config.WALK_DETOUR,
config.WALK_SPEED_M_PER_MIN). Alle Koordinaten sind in Metern (config.CRS).
"""

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from anbindung import config


def minutes(metres: np.ndarray | float) -> np.ndarray | float:
    """Gehminuten für eine Luftlinie in Metern."""
    return metres * config.WALK_DETOUR / config.WALK_SPEED_M_PER_MIN


def metres(walk_minutes: float) -> float:
    """Die Luftlinie, die man in so vielen Minuten schafft."""
    return walk_minutes * config.WALK_SPEED_M_PER_MIN / config.WALK_DETOUR


def links(origins: np.ndarray, stops: np.ndarray,
          max_minutes: float = config.MAX_WALK_MIN) -> pd.DataFrame:
    """Alle Paare (Startpunkt, Halt), die höchstens max_minutes zu Fuß auseinander liegen.

    origins und stops sind Felder mit den Spalten x und y. Zurück kommt eine Tabelle mit den
    Zeilennummern `origin` und `stop` und der Gehzeit `minutes`.
    """
    if len(origins) == 0 or len(stops) == 0:
        return pd.DataFrame({"origin": [], "stop": [], "minutes": []}).astype(
            {"origin": int, "stop": int})
    pairs = cKDTree(origins).sparse_distance_matrix(
        cKDTree(stops), metres(max_minutes), output_type="coo_matrix")
    return pd.DataFrame({"origin": pairs.row, "stop": pairs.col,
                         "minutes": minutes(pairs.data)}).sort_values(
        ["origin", "minutes"]).reset_index(drop=True)


def nearest(origins: np.ndarray, stops: np.ndarray) -> np.ndarray:
    """Gehminuten von jedem Startpunkt zum nächsten Halt (unendlich, wenn es keinen Halt gibt)."""
    if len(stops) == 0:
        return np.full(len(origins), np.inf)
    distance, _ = cKDTree(stops).query(origins)
    return minutes(distance)
