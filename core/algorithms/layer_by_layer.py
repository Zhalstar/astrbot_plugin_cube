from typing import ClassVar

from magiccube import Cube
from magiccube.solver.basic.basic_solver import BasicSolver

from ..model import Algorithm
from ..solver_utils import FACE_ORDER, fixed_face_turns
from .base import BaseSolver


class LayerByLayerSolver(BaseSolver):
    algorithm: ClassVar[Algorithm] = Algorithm(
        name="layer_by_layer", display_name="层先法"
    )
    _MAGICCUBE_ORDER = "ULFRBD"
    _COLORS = str.maketrans(FACE_ORDER, "YOGWRB")

    def solve(self, facelets: str) -> str:
        """Use the beginner method to solve one layer at a time.

        Args:
            facelets: Sticker colors in URFDLB face order.

        Returns:
            A complete layer-by-layer solution in fixed-frame outer face turns.
        """
        faces = dict(
            zip(FACE_ORDER, (facelets[i : i + 9] for i in range(0, 54, 9)), strict=True)
        )
        colors = "".join(faces[face] for face in self._MAGICCUBE_ORDER).translate(
            self._COLORS
        )
        cube = Cube(3, colors, hist=False)
        return fixed_face_turns(map(str, BasicSolver(cube).solve(optimize=False)))
