from collections.abc import Callable
from itertools import groupby
from threading import Lock

from rubik_solver import Cube, init_solver, solve

from .model import CubeFaces
from .service import CubeService


class CubeSolver:
    """Compute and verify complete and staged 3x3 cube solutions."""

    # The solver's cubie arrays use these position orders.
    _EDGES = ("UR", "UF", "UL", "UB", "DR", "DF", "DL", "DB", "FR", "FL", "BL", "BR")
    _CORNERS = ("URF", "UFL", "ULB", "UBR", "DFR", "DLF", "DBL", "DRB")
    _STAGES = (
        ("cross", False, 4, True, True),
        ("bottom_corners", True, 4, True, True),
        ("middle_edges", False, 8, True, True),
        ("top_edge_orientation", False, 0, False, True),
        ("top_corner_orientation", True, 0, False, True),
        ("top_corner_position", True, 0, True, True),
        ("top_edge_position", False, 0, True, True),
    )
    _SOLVER_ORDER = "URFDLB"
    _TURNS = tuple(face + suffix for face in _SOLVER_ORDER for suffix in ("", "2", "'"))
    _TOP_TURNS = ("", "U", "U2", "U'")
    _SIDE_ROTATIONS = tuple(
        str.maketrans("FRBL", "FRBL"[offset:] + "FRBL"[:offset]) for offset in range(4)
    )
    _SOLVER_LOCK = Lock()
    _FACE_ORDER = "FBLRUD"

    @classmethod
    def to_facelets(cls, faces: CubeFaces) -> str:
        """Convert CubeCore's sticker IDs to face letters in solver order.

        Args:
            faces: CubeCore's face rows, viewed from outside.

        Returns:
            The 54 sticker colors in URFDLB face order.
        """
        return "".join(
            cls._FACE_ORDER[(sticker - 1) // 9]
            for face in cls._SOLVER_ORDER
            for row in faces[cls._FACE_ORDER.index(face)]
            for sticker in row
        )

    @classmethod
    def solve_facelets(
        cls, facelets: str, formulas: dict[str, str] | None = None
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
        with cls._SOLVER_LOCK:
            init_solver()
        cube = Cube.from_string(facelets)
        if formulas is not None:
            return cls._find_stage(cube, formulas)
        notation = solve(cube, max_depth=30)
        if not notation or not cube.move(notation).is_solved():
            raise ValueError("ai_solve_failed")
        return notation, "", ()

    @classmethod
    def _stage_progress(cls, cube: Cube, stage: int) -> int:
        """Check the four cubie positions belonging to a stage.

        Args:
            cube: Cube in the fixed orientation used by the plugin.
            stage: Index of the stage to check.

        Returns:
            A bit mask of positions that satisfy the stage's goal.
        """
        _, corners, start, check_position, check_orientation = cls._STAGES[stage]
        positions = cube.cp if corners else cube.ep
        orientations = cube.co if corners else cube.eo
        return sum(
            1 << (index - start)
            for index in range(start, start + 4)
            if (not check_position or positions[index] == index)
            and (not check_orientation or orientations[index] == 0)
        )

    @classmethod
    def _find_stage(
        cls, cube: Cube, formulas: dict[str, str]
    ) -> tuple[str, str, tuple[str, ...]]:
        """Find a sequence that improves the first unfinished stage.

        Args:
            cube: Unsolved cube with the move tables initialized.
            formulas: Formulas available to try in the current position.

        Returns:
            Move notation, the stage name, and the newly satisfied positions.

        Raises:
            ValueError: No candidate advances the stage.
        """
        stage = next(
            index
            for index in range(len(cls._STAGES))
            if cls._stage_progress(cube, index) != 15
        )
        before = cls._stage_progress(cube, stage)
        name, corners, start, _, _ = cls._STAGES[stage]
        positions = cls._CORNERS if corners else cls._EDGES

        def improvement(candidate: Cube) -> tuple[str, ...]:
            """Return new positions only when the candidate preserves prior progress.

            Args:
                candidate: The state after simulating a complete move sequence.

            Returns:
                Positions newly satisfied in this stage, or an empty tuple.
            """
            after = cls._stage_progress(candidate, stage)
            if after == before or after & before != before:
                return ()
            if any(
                cls._stage_progress(candidate, earlier) != 15
                for earlier in range(stage)
            ):
                return ()
            return tuple(
                positions[start + bit]
                for bit in range(4)
                if (after ^ before) & (1 << bit)
            )

        result = cls._search_short_turns(cube, stage, improvement)
        if result is None and stage == 1:
            result = cls._search_corner_insertions(cube, improvement)
        if result is None:
            result = cls._match_saved_formulas(cube, formulas, improvement)
        if result is None:
            result = cls._find_solution_prefix(cube, improvement)
        if result is None:
            raise ValueError("ai_solve_failed")
        notation, pieces = result
        return notation, name, pieces

    @classmethod
    def _search_short_turns(
        cls,
        cube: Cube,
        stage: int,
        improvement: Callable[[Cube], tuple[str, ...]],
    ) -> tuple[str, tuple[str, ...]] | None:
        """Search short turn sequences in order of increasing length.

        Args:
            cube: Starting cube.
            stage: Stage index used to select the search depth and deduplication.
            improvement: Check a simulated cube for newly satisfied positions.

        Returns:
            The first improving sequence and its new positions, or None.
        """
        frontier: list[tuple[Cube, tuple[str, ...]]] = [(cube, ())]
        seen_cross = set()
        depth_limit = 5 if stage == 0 else 3
        for depth in range(depth_limit):
            next_frontier = []
            for current, prefix in frontier:
                for turn in cls._TURNS:
                    if prefix and turn[0] == prefix[-1][0]:
                        continue
                    candidate = current.clone().move(turn)
                    sequence = (*prefix, turn)
                    if pieces := improvement(candidate):
                        return " ".join(sequence), pieces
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
        return None

    @classmethod
    def _search_corner_insertions(
        cls,
        cube: Cube,
        improvement: Callable[[Cube], tuple[str, ...]],
    ) -> tuple[str, tuple[str, ...]] | None:
        """Try bottom-corner insertions that preserve the cross.

        Args:
            cube: Starting cube.
            improvement: Check a simulated cube for newly satisfied positions.

        Returns:
            The first improving insertion and its new positions, or None.
        """
        # Extract or reorient a corner before aligning and inserting it.
        insertions = tuple(
            algorithm.translate(rotation)
            for rotation in cls._SIDE_ROTATIONS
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
            for setup in cls._TOP_TURNS:
                aligned = prepared.clone().move(setup)
                for insert in insertions:
                    candidate = aligned.clone().move(insert)
                    if pieces := improvement(candidate):
                        sequence = " ".join(
                            move for move in (prepare, setup, insert) if move
                        )
                        return sequence, pieces
        return None

    @classmethod
    def _match_saved_formulas(
        cls,
        cube: Cube,
        formulas: dict[str, str],
        improvement: Callable[[Cube], tuple[str, ...]],
    ) -> tuple[str, tuple[str, ...]] | None:
        """Match saved formulas with horizontal rotations and top-layer setup.

        Args:
            cube: Starting cube.
            formulas: Saved formulas to try in either direction.
            improvement: Check a simulated cube for newly satisfied positions.

        Returns:
            The shortest improving match and its new positions, or None.
        """
        best: tuple[str, tuple[str, ...]] | None = None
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
            for rotation in cls._SIDE_ROTATIONS:
                rotated = standard.translate(rotation)
                for algorithm in dict.fromkeys((rotated, Cube.inverse(rotated))):
                    effect = Cube().move(algorithm)
                    for setup in cls._TOP_TURNS:
                        aligned = cube.clone().move(setup)
                        aligned.multiply(effect)
                        for finish in cls._TOP_TURNS:
                            length = len(tokens) + bool(setup) + bool(finish)
                            if length >= best_length or length > 30:
                                continue
                            candidate = (
                                aligned.clone().move(finish) if finish else aligned
                            )
                            if pieces := improvement(candidate):
                                sequence = " ".join(
                                    move for move in (setup, algorithm, finish) if move
                                )
                                best = (sequence, pieces)
                                best_length = length
        return best

    @staticmethod
    def _find_solution_prefix(
        cube: Cube,
        improvement: Callable[[Cube], tuple[str, ...]],
    ) -> tuple[str, tuple[str, ...]] | None:
        """Find the first improving prefix of a verified full solution.

        Args:
            cube: Starting cube.
            improvement: Check a simulated cube for newly satisfied positions.

        Returns:
            The improving prefix and its new positions, or None.
        """
        solution = solve(cube, max_depth=30)
        if solution and cube.clone().move(solution).is_solved():
            candidate = cube.clone()
            prefix = []
            for move in solution.split():
                prefix.append(move)
                candidate.move(move)
                if pieces := improvement(candidate):
                    return " ".join(prefix), pieces
        return None
