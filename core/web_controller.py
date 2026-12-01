from dataclasses import asdict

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
