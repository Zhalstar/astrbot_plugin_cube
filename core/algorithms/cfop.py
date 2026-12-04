from typing import ClassVar

from pycuber import Cube, array_to_cubies
from pycuber.solver.cfop import CrossSolver, F2LSolver, OLLSolver, PLLSolver

from ..model import Algorithm
from ..solver_utils import FACE_ORDER, fixed_face_turns
from .base import BaseSolver


class CFOPSolver(BaseSolver):
    algorithm: ClassVar[Algorithm] = Algorithm(name="cfop", display_name="CFOP")

    def solve(self, facelets: str) -> str:
        """Solve the cross, first two layers, and last-layer orientation and permutation.

        Args:
            facelets: Sticker colors in URFDLB face order.

        Returns:
            A complete CFOP solution in fixed-frame outer face turns.

        Raises:
            ValueError: PyCuber could not insert an F2L pair.
        """
        faces = dict(
            zip(FACE_ORDER, (facelets[i : i + 9] for i in range(0, 54, 9)), strict=True)
        )
        cube = Cube(array_to_cubies("".join(faces[face] for face in "LUFDRB")))

        # Call the public stage solvers to avoid the progress wrapper's global stdout changes.
        solution = list(CrossSolver(cube).solve())
        for _, pair in F2LSolver(cube).solve():
            if pair is None:
                raise ValueError("solve_failed")
            solution.extend(pair)
        solution.extend(OLLSolver(cube).solve())
        solution.extend(PLLSolver(cube).solve())
        return fixed_face_turns(map(str, solution))
