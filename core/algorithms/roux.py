from typing import ClassVar

from ..model import Algorithm
from ..solver_utils import FACE_ORDER, SolvePath, fixed_face_turns, move_effects
from .base import BaseSolver


class RouxSolver(BaseSolver):
    algorithm: ClassVar[Algorithm] = Algorithm(name="roux", display_name="Roux（桥式）")

    def solve(self, facelets: str) -> str:
        """Build the Roux blocks, solve the top corners, then use U/M for the edges.

        Args:
            facelets: Sticker colors in URFDLB order.

        Returns:
            Fixed-frame face turns for a complete Roux solve.
        """
        path = SolvePath(facelets)
        path.place((5, 6), (6, 9, 10), move_effects(FACE_ORDER))
        path.place((4, 7), (4, 8, 11), move_effects("URM"))

        # Sune twists corners and T-perm swaps a pair. Both preserve the two blocks.
        path.reach(
            lambda cube: (bytes(cube.cp[:4]), bytes(cube.co[:4])),
            move_effects(
                "U", ("R U R' U R U2 R'", "R U R' U' R' F R2 U' R' U' R U R' F'")
            ),
        )
        path.reach(
            lambda cube: (
                bytes(cube.center),
                cube.cp[0],
                bytes(cube.ep),
                bytes(cube.eo),
            ),
            move_effects("UM"),
        )
        return fixed_face_turns(path.turns)
