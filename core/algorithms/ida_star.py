from functools import cache
from typing import ClassVar

from rubik_solver import Cube

from ..model import Algorithm
from ..solver_utils import FACE_ORDER, move_effects
from .base import BaseSolver


class IDAStarSolver(BaseSolver):
    algorithm: ClassVar[Algorithm] = Algorithm(
        name="ida_star", display_name="IDA*（最短解）"
    )
    proves_optimal = True

    @staticmethod
    @cache
    def _patterns() -> tuple[dict[bytes, int], ...]:
        """Build exact distance tables for four projections of the solved cube.

        Returns:
            Distance tables for corner permutation, twist, edge flip, and equator edges.
        """
        effects = move_effects(FACE_ORDER)
        tables = []
        solved = Cube()
        for goal, permutation, orientation, modulus in (
            (bytes(solved.cp), "cp", None, 0),
            (bytes(solved.co), "cp", "co", 3),
            (bytes(solved.eo), "ep", "eo", 2),
            (bytes(edge >= 8 for edge in solved.ep), "ep", None, 0),
        ):
            generators = [
                (
                    getattr(effect, permutation),
                    getattr(effect, orientation) if orientation else None,
                )
                for effect in effects.values()
            ]
            distances = {goal: 0}
            frontier = [goal]
            for key in frontier:
                distance = distances[key] + 1
                for positions, offsets in generators:
                    candidate = (
                        bytes(
                            (key[index] + offset) % modulus
                            for index, offset in zip(positions, offsets, strict=True)
                        )
                        if offsets is not None
                        else bytes(key[index] for index in positions)
                    )
                    if candidate not in distances:
                        distances[candidate] = distance
                        frontier.append(candidate)
            tables.append(distances)
        return tuple(tables)

    def prepare(self) -> None:
        """Build pattern databases before starting the benchmark timer."""
        self._patterns()

    def solve(self, facelets: str) -> str:
        """Find a shortest solution in outer face turns.

        Args:
            facelets: Sticker colors in URFDLB face order.

        Returns:
            A shortest solution found by exhausting shallower depth bounds.

        Raises:
            ValueError: The cube is invalid or no solution was found.
        """
        corner_positions, corner_twists, edge_flips, equator_edges = self._patterns()
        effects = move_effects(FACE_ORDER)
        cube = Cube.from_string(facelets)
        if cube.verify() is not True:
            raise ValueError("solve_failed")

        turns: list[str] = []
        solved_edges = bytes(range(12))
        # Consecutive turns on the same face can always be combined, and
        # opposite faces commute, so one of their two orders is enough.
        children = {
            previous: [
                (turn, effect)
                for turn, effect in effects.items()
                if turn[0] != previous
                and not (previous in "DLB" and "URF"["DLB".index(previous)] == turn[0])
            ]
            for previous in ("-", *FACE_ORDER)
        }

        def search(state: Cube, remaining: int, previous: str) -> bool:
            """Check one depth bound using the largest admissible distance.

            Args:
                state: Position reached by the current path.
                remaining: Maximum turns still available in this iteration.
                previous: Last face turned, or a sentinel at the root.

            Returns:
                Whether the path reaches the solved position.
            """
            lower_bound = max(
                corner_positions[bytes(state.cp)],
                corner_twists[bytes(state.co)],
                edge_flips[bytes(state.eo)],
                equator_edges[bytes(edge >= 8 for edge in state.ep)],
            )
            if lower_bound > remaining:
                return False
            if lower_bound == 0 and state.ep == solved_edges:
                return True
            if remaining == 0:
                return False
            for turn, effect in children[previous]:
                candidate = state.clone()
                candidate.multiply(effect)
                turns.append(turn)
                if search(candidate, remaining - 1, turn[0]):
                    return True
                turns.pop()
            return False

        for bound in range(21):
            if search(cube, bound, "-"):
                return " ".join(turns)
        raise ValueError("solve_failed")
