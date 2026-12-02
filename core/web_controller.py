from dataclasses import asdict

from astrbot.api import logger
from astrbot.api.star import Context
from astrbot.api.web import error_response, json_response, request

from .ai import CubeAI
from .config import PluginConfig
from .model import CubeState
from .service import CubeService


class WebController:
    def __init__(self, config: PluginConfig, context: Context, service: CubeService):
        self.cfg = config
        self.ai = CubeAI(context, config)
        self.service = service
        routes = [
            ("/cube/game", self.get_game, ["GET"], "Get cube state"),
            ("/cube/game", self.play, ["POST"], "Play cube"),
            ("/cube/game/ai", self.play_ai, ["POST"], "Solve cube"),
            ("/cube/formulas", self.save_formula, ["POST"], "Save cube formula"),
        ]
        for route, handler, methods, description in routes:
            context.register_web_api(f"/{self.cfg._plugin_name}{route}", handler, methods, description)

    async def get_game(self):
        """Return the board for the signed-in user."""
        if not request.username:
            return error_response("sign_in_required", status_code=401)
        state = self.service.play(("dashboard", request.username))
        return self._game_response(state)

    async def play(self):
        """Apply a manual game action and return the updated board."""
        if not request.username:
            return error_response("sign_in_required", status_code=401)
        scope = ("dashboard", request.username)
        body = await request.json()
        if not isinstance(body, dict):
            return error_response("invalid_action")
        action, notation = body.get("action"), body.get("notation", "")
        if not isinstance(action, str) or not isinstance(notation, str):
            return error_response("invalid_action")
        revision = body.get("revision")
        if revision is not None and (type(revision) is not int or revision < 0):
            return error_response("invalid_action")

        try:
            state = self.service.play(
                scope, action, notation, expected_revision=revision
            )
        except ValueError as exc:
            if str(exc) == "cube_changed":
                return error_response("cube_changed", status_code=409)
            return error_response(str(exc))
        return self._game_response(state)

    async def play_ai(self):
        """Plan and apply an AI turn against the requested board version."""
        if not request.username:
            return error_response("sign_in_required", status_code=401)
        scope = ("dashboard", request.username)
        body = await request.json()
        if not isinstance(body, dict):
            return error_response("invalid_action")
        action = body.get("action")
        revision = body.get("revision")
        if (
            action not in ("ai_turn", "ai_solve")
            or type(revision) is not int
            or revision < 0
        ):
            return error_response("invalid_action")
        locale = body.get("locale")

        try:
            snapshot = self.service.play(scope, expected_revision=revision)
            if snapshot.is_solved:
                return error_response("cube_already_solved", status_code=409)
            notation, explanation = await self.ai.plan_turn(
                snapshot,
                restore=action == "ai_solve",
                locale=locale if isinstance(locale, str) else "zh-CN",
            )
            state = self.service.play(
                scope, "turn", notation, expected_revision=revision
            )
        except ValueError as exc:
            if str(exc) == "cube_changed":
                return error_response("cube_changed", status_code=409)
            return error_response(str(exc))
        return self._game_response(
            state, ai_notation=notation, ai_explanation=explanation
        )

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

    def _game_response(self, state: CubeState, **extra: str):
        """Build the shared game response.

        Args:
            state: Current board snapshot.
            **extra: Additional fields returned for AI actions.

        Returns:
            JSON response containing the board and its display settings.
        """
        return json_response(
            {
                **asdict(state),
                **extra,
                "colors": self.cfg.colors,
                "formulas": self.cfg.formulas,
            }
        )
