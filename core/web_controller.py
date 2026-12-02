from dataclasses import asdict

from astrbot.api import logger
from astrbot.api.star import Context
from astrbot.api.web import error_response, json_response, request

from .config import PluginConfig
from .service import CubeService


class WebController:
    def __init__(self, config: PluginConfig, context: Context, service: CubeService):
        self.cfg = config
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

        action, notation = "state", ""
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

        try:
            state = self.service.play(("dashboard", request.username), action, notation)
        except ValueError as exc:
            return error_response(str(exc))

        return json_response(
            {
                **asdict(state),
                "colors": self.service.config.colors,
                "formulas": self.service.config.formulas,
            }
        )
