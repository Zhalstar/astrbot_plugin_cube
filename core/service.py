from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
import time
import traceback
from contextlib import redirect_stdout, suppress
from dataclasses import asdict
from typing import TYPE_CHECKING

from cube_rs import CubeCore  # type: ignore

from .algorithms import ALGORITHMS, load_solver
from .model import (
    CubeAction,
    CubeFaces,
    CubeGame,
    CubeState,
    CubeStatus,
    SolveResult,
    StageResult,
)

if TYPE_CHECKING:
    from .algorithms.base import BaseSolver
    from .config import PluginConfig


class CubeService:
    _FACE_ORDER = "FBLRUD"
    _SOLVER_ORDER = "URFDLB"

    def __init__(self, config: PluginConfig) -> None:
        self.config = config
        self.games: dict[tuple[str, str], CubeGame] = {}
        self._solver_lock = asyncio.Lock()
        self._worker_lock = asyncio.Lock()
        self._worker: asyncio.subprocess.Process | None = None
        self._closed = False

    async def close(self) -> None:
        """Stop the solver process during plugin shutdown."""
        self._closed = True
        await self._stop_worker()
        async with self._worker_lock:
            await self._stop_worker()

    @staticmethod
    def parse_moves(notation: str, *, solver_output: bool = False) -> str:
        """Expand standard notation into single CubeCore turns.

        Args:
            notation: Standard face turns.
            solver_output: Allow longer sequences from solvers.

        Returns:
            Turn letters with lowercase for inverse turns.
        """
        moves, _ = CubeService._parse_move_sequence(
            notation, solver_output=solver_output
        )
        return moves

    @staticmethod
    def _parse_move_sequence(
        notation: str, *, solver_output: bool = False
    ) -> tuple[str, int]:
        if not solver_output and len(notation) > 512:
            raise ValueError("invalid_moves")
        compact = "".join(notation.split()).replace("’", "'").replace("′", "'")
        if not re.fullmatch(r"(?:[FBLRUD](?:[2']|2')?|[fblrud]2?)+", compact):
            raise ValueError("invalid_moves")
        turns = re.findall(r"([FBLRUDfblrud])(2)?(')?", compact)
        moves = "".join(
            (face.lower() if inverse else face) * (2 if twice else 1)
            for face, twice, inverse in turns
        )
        if not solver_output and len(moves) > 200:
            raise ValueError("invalid_moves")
        return moves, len(turns)

    def play(
        self,
        scope: tuple[str, str],
        action: CubeAction = CubeAction.STATE,
        notation: str = "",
        *,
        expected_revision: int | None = None,
        solver_output: bool = False,
    ) -> CubeState:
        """Apply one game action and return a snapshot.

        Args:
            scope: Game namespace and owner.
            action: Game operation.
            notation: Turns or a formula name.
            expected_revision: Required board revision.
            solver_output: Allow longer sequences from solvers.

        Returns:
            Board snapshot after the action.
        """
        if action not in CubeAction or CubeAction(action).uses_solver:
            raise ValueError("invalid_action")
        game = self.games.get(scope)
        revision = game.revision if game is not None else 0
        if expected_revision is not None and expected_revision != revision:
            raise ValueError("cube_changed")
        moves = ""
        turn_count = 0
        if action == CubeAction.FORMULA:
            moves, turn_count = self._parse_move_sequence(
                self.config.formulas.get(notation, "")
            )
        elif action == CubeAction.TURN:
            moves, turn_count = self._parse_move_sequence(
                notation, solver_output=solver_output
            )

        resets_board = action in {CubeAction.SCRAMBLE, CubeAction.RESET}
        if game is None or resets_board:
            game = self.games[scope] = CubeGame(revision=revision)
        if action == CubeAction.SCRAMBLE:
            while game.cube.is_solved():
                game.cube.scramble(25)
        elif moves:
            self._turn(game, moves, turn_count)
        elif action == CubeAction.UNDO and game.history:
            moves, turn_count = game.history.pop()
            game.cube.rotate(moves[::-1].swapcase())
            game.move_count -= turn_count
            if game.cube.is_solved():
                game.started_at = None
        if moves or resets_board:
            game.revision += 1

        status = CubeStatus.READY
        elapsed = game.elapsed_ms
        if game.started_at is not None:
            elapsed = int((time.monotonic() - game.started_at) * 1000)
            status = CubeStatus.PLAYING
        elif game.elapsed_ms:
            status = CubeStatus.SOLVED

        return CubeState(
            game.cube.get_cube(),
            game.move_count,
            elapsed,
            status,
            bool(game.history),
            moves,
            game.revision,
            game.cube.is_solved(),
        )

    def _turn(self, game: CubeGame, moves: str, turn_count: int) -> None:
        was_solved = game.started_at is None and game.cube.is_solved()
        started_at = (
            game.started_at if game.started_at is not None else time.monotonic()
        )
        game.cube.rotate(moves)
        solved = game.cube.is_solved()
        if game.started_at is None:
            if was_solved and solved:
                return
            game.started_at = started_at
            game.elapsed_ms = 0
            game.move_count = 0
        game.move_count += turn_count
        game.history.append((moves, turn_count))
        if solved:
            game.elapsed_ms = max(1, int((time.monotonic() - started_at) * 1000))
            game.started_at = None
            game.history.clear()

    def add_formula(self, name: str, formula: str) -> None:
        self.parse_moves(formula)
        formulas = self.config.formulas
        formulas[name] = formula
        self.config.save_formulas(formulas)

    def remove_formula(self, name: str) -> str | None:
        formulas = self.config.formulas
        formula = formulas.pop(name, None)
        if formula is not None:
            self.config.save_formulas(formulas)
        return formula

    async def solve_action(
        self,
        scope: tuple[str, str],
        action: CubeAction,
        revision: int,
        *,
        algorithm: str | None = None,
    ) -> tuple[CubeState, SolveResult | StageResult] | list[SolveResult]:
        """Run a solve or comparison against a board revision.

        Args:
            scope: Game namespace and owner.
            action: Solve, staged solve, or comparison.
            revision: Required board revision.
            algorithm: Override the configured algorithm for a complete solve.

        Returns:
            Updated board and solution, or comparison results.
        """
        if action not in CubeAction or not CubeAction(action).uses_solver:
            raise ValueError("invalid_action")
        async with self._solver_lock:
            if self._closed:
                raise ValueError("solve_failed")
            snapshot = self.play(scope, expected_revision=revision)
            if snapshot.is_solved:
                raise ValueError("cube_already_solved")

            if action == CubeAction.COMPARE and not self.config.enabled_algorithms:
                raise ValueError("no_enabled_algorithms")
            selected_algorithm = (
                self.config.solve_algorithm if algorithm is None else algorithm
            )
            if (
                action == CubeAction.SOLVE
                and selected_algorithm not in self.config.enabled_algorithms
            ):
                raise ValueError("solve_algorithm_disabled")

            facelets = self.to_facelets(snapshot.faces)
            timeout = self.config.solve_timeout
            try:
                if action == CubeAction.COMPARE:
                    result = await self.compare(
                        facelets,
                        solve_timeout=timeout,
                        algorithms=self.config.enabled_algorithms,
                    )
                elif action == CubeAction.SOLVE_STEP:
                    step = await self._run_solver(
                        "staged",
                        facelets,
                        timeout,
                        formulas=self.config.formulas,
                    )
                    result = StageResult(
                        step["notation"], step["stage"], tuple(step["pieces"])
                    )
                else:
                    result = await self.solve(
                        facelets,
                        selected_algorithm,
                        solve_timeout=timeout,
                    )
            except TimeoutError:
                self.play(scope, expected_revision=revision)
                raise ValueError("solve_timed_out") from None
            except Exception as exc:
                from astrbot.api import logger

                logger.exception("Cube solver failed")
                raise ValueError("solve_failed") from exc

            # Manual play may have advanced the revision during the search.
            if isinstance(result, list):
                self.play(scope, expected_revision=revision)
                return result
            if isinstance(result, SolveResult) and result.timed_out:
                self.play(scope, expected_revision=revision)
                raise ValueError("solve_timed_out")
            state = self.play(
                scope,
                CubeAction.TURN,
                result.notation or "",
                expected_revision=revision,
                solver_output=True,
            )
            return state, result

    @classmethod
    def to_facelets(cls, faces: CubeFaces) -> str:
        """Convert CubeCore stickers to solver notation.

        Args:
            faces: Sticker IDs grouped by face and row.

        Returns:
            Face letters in URFDLB order.
        """
        return "".join(
            cls._FACE_ORDER[(sticker - 1) // 9]
            for face in cls._SOLVER_ORDER
            for row in faces[cls._FACE_ORDER.index(face)]
            for sticker in row
        )

    async def solve(
        self, facelets: str, algorithm: str, *, solve_timeout: float | None = None
    ) -> SolveResult:
        """Time and verify a solve.

        Args:
            facelets: Face letters in URFDLB order.
            algorithm: Solver ID.
            solve_timeout: Wall-clock limit in seconds, if supplied.

        Returns:
            Verified notation, OBTM count, and search time, or a timeout result.
        """
        started_at = time.perf_counter()
        try:
            if solve_timeout is not None:
                result = await self._run_solver(algorithm, facelets, solve_timeout)
                notation = result["notation"]
                elapsed_ms = result["elapsed_ms"]
                optimal = result["optimal"]
            else:
                solver = load_solver(algorithm)()
                await asyncio.to_thread(solver.prepare)
                search_started_at = time.perf_counter()
                notation = await asyncio.to_thread(solver.solve, facelets)
                elapsed_ms = (time.perf_counter() - search_started_at) * 1000
                optimal = solver.proves_optimal
        except TimeoutError:
            return SolveResult(
                algorithm,
                elapsed_ms=(time.perf_counter() - started_at) * 1000,
                timed_out=True,
            )
        turns = notation.split()
        if notation != " ".join(turns) or any(
            len(turn) > 2
            or turn[0] not in self._SOLVER_ORDER
            or (len(turn) == 2 and turn[1] not in "2'")
            for turn in turns
        ):
            raise ValueError("solve_failed")

        # Replaying the inverse must reproduce the input sticker colors.
        moves, turn_count = self._parse_move_sequence(notation, solver_output=True)
        replay = CubeCore()
        replay.rotate(moves[::-1].swapcase())
        if self.to_facelets(replay.get_cube()) != facelets:
            raise ValueError("solve_failed")
        return SolveResult(algorithm, notation, turn_count, elapsed_ms, optimal=optimal)

    async def compare(
        self,
        facelets: str,
        *,
        solve_timeout: float | None = None,
        algorithms: tuple[str, ...] | None = None,
    ) -> list[SolveResult]:
        """Compare solvers on the same position.

        Args:
            facelets: Face letters in URFDLB order.
            solve_timeout: Time limit per solver in seconds.
            algorithms: Solver IDs to compare, or all registered solvers if omitted.

        Returns:
            One result per solver.
        """
        results = []
        for algorithm in ALGORITHMS if algorithms is None else algorithms:
            if self._closed:
                raise ValueError("solve_failed")
            try:
                results.append(
                    await self.solve(facelets, algorithm, solve_timeout=solve_timeout)
                )
            except Exception:
                from astrbot.api import logger

                logger.exception("Cube solver %s failed", algorithm)
                results.append(SolveResult(algorithm))
        return results

    async def _run_solver(
        self,
        algorithm: str,
        facelets: str,
        timeout: float,
        *,
        formulas: dict[str, str] | None = None,
    ) -> dict:
        async with self._worker_lock:
            if self._closed:
                raise ValueError("solve_failed")
            if timeout <= 0:
                raise TimeoutError

            request = {
                "algorithm": algorithm,
                "facelets": facelets,
                "formulas": formulas,
            }
            try:
                async with asyncio.timeout(timeout):
                    if self._worker is None or self._worker.returncode is not None:
                        env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
                        self._worker = await asyncio.create_subprocess_exec(
                            sys.executable,
                            "-m",
                            __name__,
                            stdin=asyncio.subprocess.PIPE,
                            stdout=asyncio.subprocess.PIPE,
                            env=env,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                        )
                    if self._closed:
                        raise ValueError("solve_failed")
                    worker = self._worker
                    assert worker.stdin is not None and worker.stdout is not None
                    worker.stdin.write(json.dumps(request).encode("utf-8") + b"\n")
                    await worker.stdin.drain()
                    result = json.loads(await worker.stdout.readline())
                    if not isinstance(result, dict):
                        raise ValueError("solve_failed")
            except (Exception, asyncio.CancelledError):
                await self._stop_worker()
                raise
            if "error" in result:
                raise ValueError(result["error"])
            return result

    async def _stop_worker(self) -> None:
        worker = self._worker
        if worker is not None:
            with suppress(ProcessLookupError):
                worker.kill()
            await worker.wait()
            self._worker = None

    @staticmethod
    def _worker_main() -> None:
        solvers: dict[str, BaseSolver] = {}
        for line in sys.stdin:
            try:
                request = json.loads(line)
                algorithm = request["algorithm"]
                facelets = request["facelets"]
                with redirect_stdout(sys.stderr):
                    if algorithm == "staged":
                        from .staged_solver import StagedSolver

                        result = asdict(
                            StagedSolver.solve(facelets, request["formulas"])
                        )
                    else:
                        if algorithm not in solvers:
                            solver = load_solver(algorithm)()
                            solver.prepare()
                            solvers[algorithm] = solver
                        solver = solvers[algorithm]
                        started_at = time.perf_counter()
                        notation = solver.solve(facelets)
                        result = {
                            "notation": notation,
                            "elapsed_ms": (time.perf_counter() - started_at) * 1000,
                            "optimal": solver.proves_optimal,
                        }
            except Exception:
                traceback.print_exc()
                result = {"error": "solve_failed"}
            print(json.dumps(result), flush=True)


if __name__ == "__main__":
    CubeService._worker_main()
