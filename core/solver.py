from itertools import groupby
from threading import Lock

from rubik_solver import Cube, init_solver, solve  # type: ignore

from .service import CubeService

# The solver's cubie arrays use these position orders.
EDGES = ("UR", "UF", "UL", "UB", "DR", "DF", "DL", "DB", "FR", "FL", "BL", "BR")
CORNERS = ("URF", "UFL", "ULB", "UBR", "DFR", "DLF", "DBL", "DRB")
STAGES = (
    ("cross", False, 4, True, True),
    ("bottom_corners", True, 4, True, True),
    ("middle_edges", False, 8, True, True),
    ("top_edge_orientation", False, 0, False, True),
    ("top_corner_orientation", True, 0, False, True),
    ("top_corner_position", True, 0, True, True),
    ("top_edge_position", False, 0, True, True),
)
SOLVER_ORDER = "URFDLB"
TURNS = tuple(face + suffix for face in SOLVER_ORDER for suffix in ("", "2", "'"))
TOP_TURNS = ("", "U", "U2", "U'")
SIDE_ROTATIONS = tuple(
    str.maketrans("FRBL", "FRBL"[offset:] + "FRBL"[:offset]) for offset in range(4)
)
SOLVER_LOCK = Lock()


def stage_progress(cube: Cube, stage: int) -> int:
    """Check the four cubie positions belonging to a stage.

    Args:
        cube: Cube in the fixed orientation used by the plugin.
        stage: Index of the stage to check.

    Returns:
        A bit mask of positions that satisfy the stage's goal.
    """
    _, corners, start, check_position, check_orientation = STAGES[stage]
    positions = cube.cp if corners else cube.ep
    orientations = cube.co if corners else cube.eo
    return sum(
        1 << (index - start)
        for index in range(start, start + 4)
        if (not check_position or positions[index] == index)
        and (not check_orientation or orientations[index] == 0)
    )


def find_stage(
    cube: Cube, formulas: dict[str, str]
) -> tuple[str, str, tuple[str, ...]]:
    """Find a sequence that improves the first unfinished stage.

    Args:
        cube: Unsolved cube with the move tables initialized.
        formulas: Formulas available to try in the current position.

    Returns:
        Move notation, the stage name, and the newly satisfied positions.
    """
    stage = next(
        index for index in range(len(STAGES)) if stage_progress(cube, index) != 15
    )
    before = stage_progress(cube, stage)
    name, corners, start, _, _ = STAGES[stage]
    positions = CORNERS if corners else EDGES

    def improvement(candidate: Cube) -> tuple[str, ...]:
        """Return new positions only when the candidate preserves prior progress.

        Args:
            candidate: The state after simulating a complete move sequence.

        Returns:
            Positions newly satisfied in this stage, or an empty tuple.
        """
        after = stage_progress(candidate, stage)
        if after == before or after & before != before:
            return ()
        if any(stage_progress(candidate, earlier) != 15 for earlier in range(stage)):
            return ()
        return tuple(
            positions[start + bit] for bit in range(4) if (after ^ before) & (1 << bit)
        )

    # Small insertions and alignments often need only a few face turns.
    frontier = [(cube, ())]
    seen_cross = set()
    depth_limit = 5 if stage == 0 else 3
    for depth in range(depth_limit):
        next_frontier = []
        for current, prefix in frontier:
            for turn in TURNS:
                if prefix and turn[0] == prefix[-1][0]:
                    continue
                candidate = current.clone().move(turn)
                sequence = (*prefix, turn)
                if pieces := improvement(candidate):
                    return " ".join(sequence), name, pieces
                if depth + 1 < depth_limit:
                    if stage == 0:
                        # The bottom cross depends only on its four edges.
                        signature = tuple(
                            (piece, orientation) if 4 <= piece < 8 else None
                            for piece, orientation in zip(
                                candidate.ep, candidate.eo, strict=True
                            )
                        )
                        if signature in seen_cross:
                            continue
                        seen_cross.add(signature)
                    next_frontier.append((candidate, sequence))
        frontier = next_frontier

    if stage == 1:
        # Extract or reorient a corner, then align and insert it. These
        # sequences affect one bottom corner at a time and preserve the cross.
        insertions = tuple(
            algorithm.translate(rotation)
            for rotation in SIDE_ROTATIONS
            for algorithm in (
                "R U R'",
                "R U2 R'",
                "R U' R'",
                "F' U F",
                "F' U2 F",
                "F' U' F",
            )
        )
        for prepare in ("", *insertions):
            prepared = cube.clone().move(prepare)
            for setup in TOP_TURNS:
                aligned = prepared.clone().move(setup)
                for insert in insertions:
                    candidate = aligned.clone().move(insert)
                    if pieces := improvement(candidate):
                        sequence = " ".join(
                            move for move in (prepare, setup, insert) if move
                        )
                        return sequence, name, pieces

    # Match saved formulas in each horizontal orientation, with top turns
    # before and after to line up the affected pieces.
    best: tuple[str, str, tuple[str, ...]] | None = None
    best_length = 31
    for formula in formulas.values():
        try:
            parsed = CubeService.parse_moves(formula)
        except (TypeError, ValueError):
            continue
        tokens = []
        for face, moves in groupby(parsed, key=str.upper):
            turns = sum(1 if move.isupper() else -1 for move in moves) % 4
            if turns:
                tokens.append(face + ("", "", "2", "'")[turns])
        if not tokens or len(tokens) > 30 or len(tokens) >= best_length:
            continue
        standard = " ".join(tokens)
        for rotation in SIDE_ROTATIONS:
            rotated = standard.translate(rotation)
            for algorithm in dict.fromkeys((rotated, Cube.inverse(rotated))):
                effect = Cube().move(algorithm)
                for setup in TOP_TURNS:
                    aligned = cube.clone().move(setup)
                    aligned.multiply(effect)
                    for finish in TOP_TURNS:
                        length = len(tokens) + bool(setup) + bool(finish)
                        if length >= best_length or length > 30:
                            continue
                        candidate = aligned.clone().move(finish) if finish else aligned
                        if pieces := improvement(candidate):
                            sequence = " ".join(
                                move for move in (setup, algorithm, finish) if move
                            )
                            best = (sequence, name, pieces)
                            best_length = length
    if best is not None:
        return best

    # A verified full solution guarantees a prefix that reaches this goal.
    solution = solve(cube, max_depth=30)
    if solution and cube.clone().move(solution).is_solved():
        prefix = []
        for move in solution.split():
            prefix.append(move)
            cube.move(move)
            if pieces := improvement(cube):
                return " ".join(prefix), name, pieces
    raise ValueError("ai_solve_failed")


def solve_facelets(
    facelets: str, formulas: dict[str, str] | None = None
) -> tuple[str, str, tuple[str, ...]]:
    """Solve a cube completely or reach its next verifiable goal.

    Args:
        facelets: Row-major sticker colors in URFDLB face order.
        formulas: Available formulas for a staged solve. None requests a full solve.

    Returns:
        Move notation and, for a staged solve, the goal and changed positions.

    Raises:
        ValueError: No verified solution could be found.
    """
    # The library builds shared lookup tables on its first call.
    with SOLVER_LOCK:
        init_solver()
    cube = Cube.from_string(facelets)
    if formulas is not None:
        return find_stage(cube, formulas)
    notation = solve(cube, max_depth=30)
    if not notation or not cube.move(notation).is_solved():
        raise ValueError("ai_solve_failed")
    return notation, "", ()
