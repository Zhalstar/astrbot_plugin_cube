from dataclasses import asdict

from astrbot.api import logger
from astrbot.api.star import Context
from astrbot.api.web import error_response, json_response, request

from .config import PluginConfig
from .model import CubeAction, CubeState, SolveResult, StageResult
from .service import CubeService


class WebController:
    def __init__(self, config: PluginConfig, context: Context, service: CubeService):
        self.cfg = config
        self.service = service
        routes = [
            ("/cube/game", self.get_game, ["GET"], "Get cube state"),
            ("/cube/game", self.play, ["POST"], "Play cube"),
            ("/cube/formulas", self.save_formula, ["POST"], "Save cube formula"),
        ]
        for route, handler, methods, description in routes:
            context.register_web_api(
                f"/{self.cfg._plugin_name}{route}", handler, methods, description
            )

    async def get_game(self):
        """Return the board for the signed-in user."""
        if not request.username:
            return error_response("sign_in_required", status_code=401)
        state = self.service.play(("dashboard", request.username))
        return self._game_response(state)

    async def play(self):
        """Apply a game action, including a staged or complete solve."""
        if not request.username:
            return error_response("sign_in_required", status_code=401)
        scope = ("dashboard", request.username)
        body = await request.json()
        if not isinstance(body, dict):
            return error_response("invalid_action")
        raw_action, notation = body.get("action"), body.get("notation", "")
        if not isinstance(raw_action, str) or not isinstance(notation, str):
            return error_response("invalid_action")
        try:
            action = CubeAction(raw_action)
        except ValueError:
            return error_response("invalid_action")
        revision = body.get("revision")
        if revision is not None and (type(revision) is not int or revision < 0):
            return error_response("invalid_action")
        algorithm = body.get("algorithm")
        if algorithm is not None and (
            action != CubeAction.SOLVE or not isinstance(algorithm, str)
        ):
            return error_response("invalid_action")

        try:
            if action.uses_solver:
                if revision is None:
                    return error_response("invalid_action")
                result = await self.service.solve_action(
                    scope, action, revision, algorithm=algorithm
                )
                if isinstance(result, list):
                    return json_response({"results": [asdict(item) for item in result]})
                state, solution = result
                return self._game_response(state, solution=solution)
            state = self.service.play(
                scope, action, notation, expected_revision=revision
            )
        except ValueError as exc:
            message = str(exc)
            status = 409 if message in {"cube_changed", "cube_already_solved"} else 400
            return error_response(message, status_code=status)
        return self._game_response(state)

    async def save_formula(self):
        """Validate and save a new formula in the plugin configuration."""
        if not request.username:
            return error_response("sign_in_required", status_code=401)
        body = await request.json()
        if not isinstance(body, dict):
            return error_response("invalid_action")
        name, notation = body.get("name"), body.get("notation", "")
        if not isinstance(notation, str):
            return error_response("invalid_action")
        if not isinstance(name, str) or not (name := name.strip()):
            return error_response("invalid_formula_name")
        if name in self.cfg.formulas:
            return error_response("formula_exists", status_code=409)
        try:
            self.service.add_formula(name, notation)
        except ValueError as exc:
            return error_response(str(exc))
        except OSError:
            logger.exception("Failed to save cube formulas")
            return error_response("formula_save_failed", status_code=500)
        return json_response({"formulas": self.cfg.formulas})

    def _game_response(
        self, state: CubeState, *, solution: SolveResult | StageResult | None = None
    ):
        """Build the shared game response.

        Args:
            state: Current board snapshot.
            solution: Verified move notation and optional stage progress.

        Returns:
            JSON response containing the board and its display settings.
        """
        data = {
            **asdict(state),
            "colors": self.cfg.colors,
            "formulas": self.cfg.formulas,
            "enabled_algorithms": self.cfg.enabled_algorithms,
        }
        if solution is not None:
            data["solution"] = asdict(solution)
        return json_response(data)
