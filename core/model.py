from dataclasses import dataclass, field

from cube_rs import CubeCore  # type: ignore

CubeFaces = list[list[list[int]]]


@dataclass
class CubeGame:
    cube: CubeCore = field(default_factory=CubeCore)
    history: list[str] = field(default_factory=list)
    move_count: int = 0
    started_at: float | None = None
    elapsed_ms: int = 0
    revision: int = 0


@dataclass(frozen=True)
class CubeState:
    faces: CubeFaces
    move_count: int
    elapsed_ms: int
    status: str
    can_undo: bool
    moves: str
    revision: int
    is_solved: bool
