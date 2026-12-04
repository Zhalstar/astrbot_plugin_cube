from dataclasses import dataclass, field
from enum import StrEnum

from cube_rs import CubeCore  # type: ignore

CubeFaces = list[list[list[int]]]


class CubeAction(StrEnum):
    """Actions accepted by the cube game."""

    STATE = "state"
    TURN = "turn"
    FORMULA = "formula"
    SCRAMBLE = "scramble"
    RESET = "reset"
    UNDO = "undo"
    SOLVE_STEP = "solve_step"
    SOLVE = "solve"
    COMPARE = "compare"

    @property
    def uses_solver(self) -> bool:
        """Return whether the action runs a solver."""
        return self in {self.SOLVE_STEP, self.SOLVE, self.COMPARE}


class CubeStatus(StrEnum):
    """Lifecycle states reported by the cube game."""

    READY = "ready"
    PLAYING = "playing"
    SOLVED = "solved"


@dataclass(frozen=True, slots=True)
class Algorithm:
    name: str
    display_name: str


@dataclass
class CubeGame:
    cube: CubeCore = field(default_factory=CubeCore)
    history: list[tuple[str, int]] = field(default_factory=list)
    move_count: int = 0
    started_at: float | None = None
    elapsed_ms: int = 0
    revision: int = 0


@dataclass(frozen=True)
class CubeState:
    faces: CubeFaces
    move_count: int
    elapsed_ms: int
    status: CubeStatus
    can_undo: bool
    moves: str
    revision: int
    is_solved: bool


@dataclass(frozen=True)
class StageResult:
    notation: str
    stage: str
    pieces: tuple[str, ...]


@dataclass(frozen=True)
class SolveResult:
    algorithm: str
    notation: str | None = None
    turns: int | None = None
    elapsed_ms: float | None = None
    optimal: bool = False
    timed_out: bool = False
