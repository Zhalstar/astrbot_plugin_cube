import re
import time

from .config import PluginConfig
from .model import CubeGame, CubeState


class CubeService:
    def __init__(self, config: PluginConfig) -> None:
        self.config = config
        self.games: dict[tuple[str, str], CubeGame] = {}

    @staticmethod
    def parse_moves(notation: str) -> str:
        """Parse a sequence of standard turns, with lowercase for inverse turns.

        Args:
            notation: Face letters with optional apostrophes or double turns.

        Returns:
            The sequence expanded into single turns for CubeCore.

        Raises:
            ValueError: The notation is empty, invalid, or exceeds the move limit.
        """
        if len(notation) > 512:
            raise ValueError("invalid_moves")
        compact = "".join(notation.split()).replace("’", "'").replace("′", "'")
        if not re.fullmatch(r"(?:[FBLRUD](?:[2']|2')?|[fblrud]2?)+", compact):
            raise ValueError("invalid_moves")
        turns = re.findall(r"([FBLRUDfblrud])(2)?(')?", compact)
        moves = "".join(
            (face.lower() if inverse else face) * (2 if twice else 1)
            for face, twice, inverse in turns
        )
        if len(moves) > 200:
            raise ValueError("invalid_moves")
        return moves

    def play(
        self,
        scope: tuple[str, str],
        action: str = "state",
        notation: str = "",
        *,
        expected_revision: int | None = None,
    ) -> CubeState:
        """Apply one game action and return a snapshot.

        Args:
            scope: Game namespace and owner.
            action: State lookup, turn, formula, scramble, reset, or undo.
            notation: A turn sequence or the name of a configured formula.
            expected_revision: Board revision required before applying the action.

        Returns:
            The cube, counters, and moves applied or undone by this action.

        Raises:
            ValueError: The action or notation is invalid, or the board has changed.
        """
        if action not in {"state", "turn", "formula", "scramble", "reset", "undo"}:
            raise ValueError("invalid_action")
        game = self.games.get(scope)
        revision = game.revision if game is not None else 0
        if expected_revision is not None and expected_revision != revision:
            raise ValueError("cube_changed")
        moves = ""
        if action == "formula":
            moves = self.parse_moves(self.config.formulas.get(notation, ""))
        elif action == "turn":
            moves = self.parse_moves(notation)

        if game is None or action in {"scramble", "reset"}:
            game = self.games[scope] = CubeGame(revision=revision)
        if action == "scramble":
            while game.cube.is_solved():
                game.cube.scramble(25)
        elif moves:
            self._turn(game, moves)
        elif action == "undo" and game.history:
            moves = game.history.pop()
            game.cube.rotate(moves[::-1].swapcase())
            game.move_count -= len(moves)
            if game.cube.is_solved():
                game.started_at = None
        if moves or action in {"scramble", "reset"}:
            game.revision += 1

        status = "ready"
        elapsed = game.elapsed_ms
        if game.started_at is not None:
            elapsed = int((time.monotonic() - game.started_at) * 1000)
            status = "playing"
        elif game.elapsed_ms:
            status = "solved"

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

    def _turn(self, game: CubeGame, moves: str) -> None:
        """Apply an entire turn sequence before checking for a completed solve.

        Args:
            game: Game being changed.
            moves: Validated single-turn letters.
        """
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
        game.move_count += len(moves)
        game.history.append(moves)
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
