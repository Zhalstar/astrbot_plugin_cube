from dataclasses import asdict

from astrbot.api import logger
from astrbot.api.star import Context
from astrbot.api.web import error_response, json_response, request

from .ai import plan_ai_turn
from .config import PluginConfig
from .service import CubeService


class WebController:
    def __init__(self, config: PluginConfig, context: Context, service: CubeService):
        self.cfg = config
        self.context = context
        self.service = service
        context.register_web_api(
            f"/{self.cfg._plugin_name}/cube/game",
            self.game,
            ["GET", "POST"],
            "Play cube",
        )

    async def game(self):
        if not request.username:
            return error_response("sign_in_required", status_code=401)

        scope = ("dashboard", request.username)
        action, notation = "state", ""
        revision = None
        locale = "zh-CN"
        ai_result = {}
        if request.method == "POST":
            body = await request.json()
            if not isinstance(body, dict):
                return error_response("invalid_action")
            action, notation = body.get("action"), body.get("notation", "")
            if not isinstance(action, str) or not isinstance(notation, str):
                return error_response("invalid_action")
            if action == "save_formula":
                name = body.get("name")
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
            revision = body.get("revision")
            if revision is not None and (type(revision) is not int or revision < 0):
                return error_response("invalid_action")
            requested_locale = body.get("locale")
            if isinstance(requested_locale, str):
                locale = requested_locale

        try:
            if action in {"ai_turn", "ai_solve"}:
                if revision is None:
                    return error_response("invalid_action")
                snapshot = self.service.play(scope, expected_revision=revision)
                restore = action == "ai_solve"
                if snapshot.is_solved:
                    return error_response("cube_already_solved", status_code=409)
                notation, explanation = await plan_ai_turn(
                    self.context,
                    self.cfg,
                    snapshot,
                    restore=restore,
                    locale=locale,
                )
                ai_result = {"ai_notation": notation, "ai_explanation": explanation}
                action = "turn"
            state = self.service.play(
                scope, action, notation, expected_revision=revision
            )
        except ValueError as exc:
            if str(exc) == "cube_changed":
                return error_response("cube_changed", status_code=409)
            return error_response(str(exc))

        return json_response(
            {
                **asdict(state),
                **ai_result,
                "colors": self.service.config.colors,
                "formulas": self.service.config.formulas,
            }
        )
