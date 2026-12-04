from functools import cache
from itertools import permutations
from typing import ClassVar

from rubik_solver import Cube

from ..model import Algorithm
from ..solver_utils import FACE_ORDER, bidirectional, move_effects
from .base import BaseSolver


class ThistlethwaiteSolver(BaseSolver):
    algorithm: ClassVar[Algorithm] = Algorithm(
        name="thistlethwaite", display_name="Thistlethwaite 四阶段"
    )

    @staticmethod
    @cache
    def _tables() -> tuple[dict[str, Cube], dict[bytes, int]]:
        """Precompute move effects and the corner cosets of the half-turn group.

        Returns:
            The cubie effect of each move and a coset ID for each corner permutation.
        """
        moves = move_effects(FACE_ORDER)

        # Enumerate the corner permutations reachable using only half turns.
        generators = [moves[face + "2"].cp for face in FACE_ORDER]
        corners = [bytes(range(8))]
        seen = set(corners)
        for perm in corners:
            for generator in generators:
                next_perm = bytes(perm[index] for index in generator)
                if next_perm not in seen:
                    corners.append(next_perm)
                    seen.add(next_perm)

        # Left multiplication relabels pieces. Equal coset IDs remain equal
        # after applying any move on the right, which makes the search reversible.
        cosets: dict[bytes, int] = {}
        for coset_id, perm in enumerate(permutations(range(8))):
            if bytes(perm) not in cosets:
                for member in corners:
                    cosets[bytes(member[index] for index in perm)] = coset_id
        return moves, cosets

    def prepare(self) -> None:
        """Build the tables before timing a solve."""
        self._tables()

    def solve(self, facelets: str) -> str:
        """Solve a cube using four nested groups of allowed face turns.

        Args:
            facelets: Sticker colors in URFDLB face order.

        Returns:
            Standard turn notation for all four phases.

        Raises:
            ValueError: A phase could not be solved.
        """
        moves, corner_cosets = self._tables()
        cube = Cube.from_string(facelets)
        if cube.verify() is not True:
            raise ValueError("solve_failed")

        phases = (
            # Orient edges before restricting F and B to half turns.
            ("URFDLB", lambda state: bytes(state.eo)),
            # Orient corners and place the four equator edges in their slice.
            (
                "URDL",
                lambda state: (bytes(state.co), bytes(edge >= 8 for edge in state.ep)),
            ),
            # Half turns preserve three edge tetrads and generate 96 corner
            # permutations. Legal cubes already have matching edge and corner parity.
            (
                "UD",
                lambda state: (
                    corner_cosets[bytes(state.cp)],
                    bytes(edge % 2 for edge in state.ep[:8]),
                ),
            ),
            ("", lambda state: (bytes(state.cp), bytes(state.ep))),
        )
        solution = []
        for quarter_turn_faces, coordinate in phases:
            allowed = {
                turn: effect
                for turn, effect in moves.items()
                if turn.endswith("2") or turn[0] in quarter_turn_faces
            }
            for turn in bidirectional(cube, coordinate, allowed):
                cube.multiply(moves[turn])
                solution.append(turn)
        return " ".join(solution)
