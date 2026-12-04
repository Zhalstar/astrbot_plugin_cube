from typing import ClassVar

from pycuber import Cube, array_to_cubies
from pycuber.solver.cfop import OLLSolver, PLLSolver

from ..model import Algorithm
from ..solver_utils import FACE_ORDER, SolvePath, fixed_face_turns, move_effects
from .base import BaseSolver


class PetrusSolver(BaseSolver):
    algorithm: ClassVar[Algorithm] = Algorithm(name="petrus", display_name="Petrus")

    def solve(self, facelets: str) -> str:
        """Build Petrus blocks, orient the free edges, then finish the cube.

        Args:
            facelets: Sticker colors in URFDLB order.

        Returns:
            Fixed-frame face turns for a complete Petrus solve.
        """
        path = SolvePath(facelets)
        path.place((5,), (5, 6, 9), move_effects(FACE_ORDER))  # DLF 2x2x2
        path.place((6,), (7, 10), move_effects("URB"))  # Extend the block toward B.
        path.reach(
            lambda cube: bytes(cube.eo),
            move_effects("UR", ("F R F'", "B' R B")),
        )
        path.place((4, 7), (4, 8, 11), move_effects("UR"))
        facelets = path.cube.as_string()
        faces = dict(
            zip(FACE_ORDER, (facelets[i : i + 9] for i in range(0, 54, 9)), strict=True)
        )
        cube = Cube(array_to_cubies("".join(faces[face] for face in "LUFDRB")))
        path.turns.extend(map(str, OLLSolver(cube).solve()))
        path.turns.extend(map(str, PLLSolver(cube).solve()))
        return fixed_face_turns(path.turns)
