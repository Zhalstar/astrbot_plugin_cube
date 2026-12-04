from abc import ABC, abstractmethod
from typing import ClassVar

from ..model import Algorithm


class BaseSolver(ABC):
    """Common interface for complete cube solvers."""

    algorithm: ClassVar[Algorithm]
    proves_optimal: ClassVar[bool] = False

    def prepare(self) -> None:
        """Initialize any tables needed before timing a solve."""

    @abstractmethod
    def solve(self, facelets: str) -> str:
        """Solve a cube in a fixed orientation.

        Args:
            facelets: Sticker colors in URFDLB face order.

        Returns:
            Standard notation using the six outer faces.
        """
