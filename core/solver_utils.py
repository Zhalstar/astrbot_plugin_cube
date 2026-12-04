from collections.abc import Callable, Iterable
from functools import cache

from rubik_solver import Cube
from rubik_solver.constants import BASE_MOVE_DATA, FACE_NUMS

FACE_ORDER = "URFDLB"

# New face positions mapped to their old positions after each cube rotation.
_ROTATIONS = {"x": "FRDBLU", "y": "UBRDFL", "z": "LUFRDB"}
_EXPANSIONS = {
    "r": ("x", "L"),
    "l": ("x'", "R"),
    "u": ("y", "D"),
    "d": ("y'", "U"),
    "f": ("z", "B"),
    "b": ("z'", "F"),
    "M": ("x'", "R", "L'"),
    "E": ("y'", "U", "D'"),
    "S": ("z", "F'", "B"),
}
_POWERS = {"": 1, "2": 2, "'": 3}


def fixed_face_turns(notation: Iterable[str]) -> str:
    """Convert solver notation into fixed-frame outer face turns.

    Args:
        notation: Standard turns, rotations, two-layer turns, or slice turns.

    Returns:
        A sequence of outer face turns with adjacent same-face turns combined.

    Raises:
        ValueError: The solver returned an unsupported move.
    """
    orientation = dict(zip(FACE_ORDER, FACE_ORDER, strict=True))
    turns: list[tuple[str, int]] = []
    for token in notation:
        face, suffix = token[:1], token[1:]
        if face in FACE_ORDER and suffix.startswith("w"):
            face, suffix = face.lower(), suffix[1:]
        if face in {"X", "Y", "Z"}:
            face = face.lower()
        if (
            suffix not in _POWERS
            or not face
            or (
                face not in FACE_ORDER
                and face not in _ROTATIONS
                and face not in _EXPANSIONS
            )
        ):
            raise ValueError("solve_failed")

        # The rotation and compensating turns share an axis, so their
        # powers can be applied separately.
        for move in _EXPANSIONS.get(face, (face,)):
            power = _POWERS[suffix] * _POWERS[move[1:]] % 4
            if move[0] in _ROTATIONS:
                for _ in range(power):
                    orientation = {
                        target: orientation[source]
                        for target, source in zip(
                            FACE_ORDER, _ROTATIONS[move[0]], strict=True
                        )
                    }
            else:
                target = orientation[move[0]]
                if turns and turns[-1][0] == target:
                    power = (power + turns.pop()[1]) % 4
                if power:
                    turns.append((target, power))
    return " ".join(face + ("", "", "2", "'")[power] for face, power in turns)


@cache
def move_effects(faces: str, macros: tuple[str, ...] = ()) -> dict[str, Cube]:
    """Build reversible generators for a stage search.

    Args:
        faces: Outer faces or slices allowed as individual turns.
        macros: Additional sequences to consider as a single generator.

    Returns:
        Each generator and its effect on the cubie state.
    """
    effects = {}
    for face in faces:
        quarter = Cube().from_raw(BASE_MOVE_DATA[FACE_NUMS[face]])
        state = Cube()
        for suffix in ("", "2", "'"):
            state.multiply(quarter)
            effects[face + suffix] = state.clone()
    for notation in macros:
        for sequence in (notation, Cube.inverse(notation)):
            state = Cube()
            for turn in sequence.split():
                quarter = Cube().from_raw(BASE_MOVE_DATA[FACE_NUMS[turn[0]]])
                for _ in range({"": 1, "2": 2, "'": 3}[turn[1:]]):
                    state.multiply(quarter)
            effects[sequence] = state
    return effects


def bidirectional(
    cube: Cube, coordinate: Callable[[Cube], object], effects: dict[str, Cube]
) -> list[str]:
    """Find a path in a projection that can be updated by each generator.

    Args:
        cube: The current position.
        coordinate: Key whose value determines the projected state after any move.
        effects: Generators with their inverses present.

    Returns:
        Generators moving the current coordinate to its solved value.

    Raises:
        ValueError: The target coordinate is unreachable.
    """
    solved = Cube()
    start, goal = coordinate(cube), coordinate(solved)
    if start == goal:
        return []

    frontiers = [[(cube, start)], [(solved, goal)]]
    paths: list[dict[object, tuple[str, ...]]] = [{start: ()}, {goal: ()}]
    while all(frontiers):
        side = int(len(frontiers[1]) < len(frontiers[0]))
        next_frontier = []
        for current, key in frontiers[side]:
            for turn, effect in effects.items():
                candidate = current.clone()
                candidate.multiply(effect)
                next_key = coordinate(candidate)
                if next_key in paths[side]:
                    continue
                paths[side][next_key] = (*paths[side][key], turn)
                if next_key in paths[1 - side]:
                    return [
                        *paths[0][next_key],
                        *(Cube.inverse(move) for move in reversed(paths[1][next_key])),
                    ]
                next_frontier.append((candidate, next_key))
        frontiers[side] = next_frontier
    raise ValueError("solve_failed")


class SolvePath:
    """Track the current cubie state and the moves chosen in each stage."""

    def __init__(self, facelets: str):
        self.cube = Cube.from_string(facelets)
        self.turns: list[str] = []

    def reach(
        self, coordinate: Callable[[Cube], object], effects: dict[str, Cube]
    ) -> None:
        """Apply a projected search result to the full position.

        Args:
            coordinate: State projection defining the solved goal.
            effects: Allowed generators and their cubie effects.
        """
        for sequence in bidirectional(self.cube, coordinate, effects):
            self.cube.multiply(effects[sequence])
            self.turns.extend(sequence.split())

    def place(
        self, corners: tuple[int, ...], edges: tuple[int, ...], effects: dict[str, Cube]
    ) -> None:
        """Place designated cubies in their home positions and orientations.

        Args:
            corners: Corner IDs to solve.
            edges: Edge IDs to solve.
            effects: Allowed generators and their cubie effects.
        """

        def coordinate(cube: Cube) -> tuple[int, ...]:
            return (
                *(
                    position * 3 + cube.co[position]
                    for position in map(cube.cp.index, corners)
                ),
                *(
                    position * 2 + cube.eo[position]
                    for position in map(cube.ep.index, edges)
                ),
            )

        self.reach(coordinate, effects)
