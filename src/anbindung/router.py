"""Der Reisezeit-Rechner: Wann ist man frühestens an welchem Halt?

Das Verfahren heißt Connection Scan. Der Fahrplan wird in seine kleinsten Stücke zerlegt, die
Verbindungen (eine Fahrt von einem Halt zum nächsten, gtfs.connections), und nach Abfahrtszeit
sortiert. Dann geht man die Liste ein einziges Mal von vorn nach hinten durch. Eine Verbindung
kann man nehmen, wenn man

- schon in dieser Fahrt sitzt (sitzen bleiben), oder
- rechtzeitig am Abfahrtshalt steht (einsteigen).

Wer sie nimmt, kommt am Zielhalt an und kann von dort umsteigen: am selben Mast oder nach einem
kurzen Fußweg an einem Mast in der Nähe. Weil die Liste nach Zeit sortiert ist, reicht ein
Durchgang, und man braucht keinen Graphen und keine Warteschlange.

Gerechnet wird für alle Startpunkte gleichzeitig: Jede Größe ist eine Tabelle mit einer Zeile
je Halt und einer Spalte je Startpunkt. Zeiten sind Sekunden seit Mitternacht.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from anbindung import config, walk

NEVER = np.iinfo(np.int32).max // 2  # "nie erreicht"; halbiert, damit Addieren nicht überläuft


@dataclass
class Timetable:
    """Die Verbindungen eines Zeitraums als Zahlenfelder (Halte und Fahrten durchnummeriert)."""

    from_stop: np.ndarray
    to_stop: np.ndarray
    departure: np.ndarray
    arrival: np.ndarray
    trip: np.ndarray
    can_board: np.ndarray
    can_alight: np.ndarray
    n_trips: int

    def __len__(self) -> int:
        return len(self.departure)

    def between(self, lo: int, hi: int) -> "Timetable":
        """Der Ausschnitt mit Abfahrt ab lo und vor hi (die Felder sind nach Abfahrt sortiert)."""
        a, b = np.searchsorted(self.departure, [lo, hi])
        return Timetable(self.from_stop[a:b], self.to_stop[a:b], self.departure[a:b],
                         self.arrival[a:b], self.trip[a:b], self.can_board[a:b],
                         self.can_alight[a:b], self.n_trips)


def timetable(connections: pd.DataFrame, stop_ids: pd.Series) -> Timetable:
    """Verbindungen (gtfs.connections) in Zahlenfelder übersetzen.

    Nur Verbindungen zwischen zwei Halten aus `stop_ids` bleiben; deren Position in der Liste
    ist die Nummer des Halts. Fährt eine Fahrt aus dem Gebiet hinaus und wieder hinein, bleibt
    man in ihr sitzen.
    """
    number = pd.Series(np.arange(len(stop_ids)), index=stop_ids.to_numpy())
    inside = connections["from_stop"].isin(number.index) & connections["to_stop"].isin(number.index)
    rows = connections[inside]
    trip, trip_ids = pd.factorize(rows["trip_id"])
    return Timetable(
        from_stop=number[rows["from_stop"]].to_numpy(), to_stop=number[rows["to_stop"]].to_numpy(),
        departure=rows["departure"].to_numpy(np.int32), arrival=rows["arrival"].to_numpy(np.int32),
        trip=trip, can_board=rows["can_board"].to_numpy(bool),
        can_alight=rows["can_alight"].to_numpy(bool), n_trips=len(trip_ids))


def footpaths(xy: np.ndarray, max_minutes: float = config.TRANSFER_WALK_MIN
              ) -> list[tuple[np.ndarray, np.ndarray]]:
    """Je Halt: die anderen Halte in Umsteige-Gehweite und die Sekunden, bis man dort wieder
    einsteigen kann (Fußweg plus Puffer, mindestens config.MIN_CHANGE_S)."""
    pairs = cKDTree(xy).query_pairs(walk.metres(max_minutes), output_type="ndarray")
    both = np.vstack([pairs, pairs[:, ::-1]])
    metres = np.hypot(*(xy[both[:, 0]] - xy[both[:, 1]]).T)
    seconds = np.maximum(walk.minutes(metres) * 60 + config.CHANGE_BUFFER_S,
                         config.MIN_CHANGE_S).astype(np.int32)
    order = np.argsort(both[:, 0], kind="stable")
    starts = np.searchsorted(both[order, 0], np.arange(len(xy) + 1))
    return [(both[order[a:b], 1], seconds[order[a:b]]) for a, b in zip(starts[:-1], starts[1:])]


def scan(table: Timetable, ready: np.ndarray, paths: list[tuple[np.ndarray, np.ndarray]],
         deadline: np.ndarray | None = None) -> np.ndarray:
    """Früheste Ankunft mit einem Fahrzeug an jedem Halt, für alle Startpunkte auf einmal.

    `ready[halt, start]` ist die Zeit, ab der ein Startpunkt an einem Halt einsteigen kann (der
    Fußweg dorthin ist schon eingerechnet), NEVER für Halte außer Gehweite. `deadline[start]`
    ist optional die späteste Ankunft, die noch zählt. Zurück kommt `arrival[halt, start]`;
    wer nur hinläuft und nicht fährt, kommt in dieser Tabelle nicht vor.
    """
    ready = ready.astype(np.int32, copy=True)
    arrival = np.full_like(ready, NEVER)
    aboard = np.zeros((table.n_trips, ready.shape[1]), dtype=bool)  # wer sitzt in welcher Fahrt
    limit = np.full(ready.shape[1], NEVER, np.int32) if deadline is None else deadline

    for k in range(len(table)):
        trip = table.trip[k]
        takes = aboard[trip]
        if table.can_board[k]:
            takes = takes | (ready[table.from_stop[k]] <= table.departure[k])
            aboard[trip] = takes
        if not table.can_alight[k]:
            continue
        stop, time = table.to_stop[k], table.arrival[k]
        better = takes & (time < arrival[stop]) & (time <= limit)
        if not better.any():
            continue
        arrival[stop, better] = time
        again = np.where(better, time + config.MIN_CHANGE_S, NEVER)
        np.minimum(ready[stop], again, out=ready[stop])
        near, seconds = paths[stop]
        if len(near):
            on_foot = np.where(better[None, :], time + seconds[:, None], NEVER)
            ready[near] = np.minimum(ready[near], on_foot)
    return arrival


def start_table(n_stops: int, links: pd.DataFrame, start_time: int, n_origins: int) -> np.ndarray:
    """`ready` für scan(): Jeder Startpunkt geht um start_time los und ist nach seinem Fußweg
    (links: origin, stop, minutes aus walk.links) an den Halten in Gehweite."""
    ready = np.full((n_stops, n_origins), NEVER, np.int32)
    ready[links["stop"], links["origin"]] = start_time + np.ceil(links["minutes"] * 60).astype(int)
    return ready
