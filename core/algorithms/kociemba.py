from threading import Lock
from typing import ClassVar

from rubik_solver import Cube, init_solver
from rubik_solver import solve as two_phase_solve

from ..model import Algorithm
from .base import BaseSolver


class KociembaSolver(BaseSolver):
    algorithm: ClassVar[Algorithm] = Algorithm(
        name="kociemba", display_name="Kociemba 两阶段"
    )
    _init_lock = Lock()

    def prepare(self) -> None:
        """Initialize the library's shared move and pruning tables."""
        with self._init_lock:
            init_solver()

    def solve(self, facelets: str) -> str:
        """Find a solution with the initialized two-phase solver.

        Args:
            facelets: Sticker colors in URFDLB face order.

        Returns:
            Standard turn notation.

        Raises:
            ValueError: The search did not find a solution.
        """
        notation = two_phase_solve(Cube.from_string(facelets), max_depth=30)
        if notation is None:
            raise ValueError("solve_failed")
        return notation
