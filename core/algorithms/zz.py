from typing import ClassVar

from pycuber import Cube, array_to_cubies
from pycuber.solver.cfop import OLLSolver, PLLSolver

from ..model import Algorithm
from ..solver_utils import FACE_ORDER, SolvePath, fixed_face_turns, move_effects
from .base import BaseSolver


class ZZSolver(BaseSolver):
    algorithm: ClassVar[Algorithm] = Algorithm(name="zz", display_name="ZZ")

    def solve(self, facelets: str) -> str:
        """Use the ZZ EOLine opening and solve both sides with U, R, and L.

        Args:
            facelets: Sticker colors in URFDLB order.

        Returns:
            Fixed-frame face turns for a complete ZZ solve.
        """
        path = SolvePath(facelets)
        path.reach(lambda cube: bytes(cube.eo), move_effects(FACE_ORDER))
        path.place((), (5, 7), move_effects("URDL", ("F2", "B2")))
        path.place((5, 6), (6, 9, 10), move_effects("URL"))
        path.place((4, 7), (4, 8, 11), move_effects("UR"))
        facelets = path.cube.as_string()
        faces = dict(
            zip(FACE_ORDER, (facelets[i : i + 9] for i in range(0, 54, 9)), strict=True)
        )
        cube = Cube(array_to_cubies("".join(faces[face] for face in "LUFDRB")))
        path.turns.extend(map(str, OLLSolver(cube).solve()))
        path.turns.extend(map(str, PLLSolver(cube).solve()))
        return fixed_face_turns(path.turns)
