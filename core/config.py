import json
from pathlib import Path

from astrbot.core.config.astrbot_config import AstrBotConfig
from astrbot.core.utils.astrbot_path import get_astrbot_plugin_path

# Colors are ordered by face: F, B, L, R, U, D.
COLOR_SCHEMES = {
    "classic": ("green", "blue", "red", "orange", "yellow", "white"),
    "speedcube": ("#00C853", "#0062DB", "#F0222D", "#FF7100", "#F5ED12", "#FFFFFF"),
    "macaron": ("#61C6A1", "#5EA8E5", "#E87F98", "#F5A86E", "#E5D066", "#F7F7F5"),
}


class PluginConfig:
    _plugin_name = "astrbot_plugin_cube"

    def __init__(self, config: AstrBotConfig):
        self._config = config
        self.plugin_dir = Path(get_astrbot_plugin_path()) / self._plugin_name
        self.default_formulas_file = self.plugin_dir / "formulas.json"
        self.colors = COLOR_SCHEMES.get(
            str(config["color_scheme"]), COLOR_SCHEMES["speedcube"]
        )
        provider_id = config.get("llm_provider_id", "")
        self.llm_provider_id = (
            provider_id.strip() if isinstance(provider_id, str) else ""
        )
        timeout = config.get("ai_timeout")
        self.ai_timeout = timeout if type(timeout) is int and timeout > 0 else 45
        if not config["formulas"]:
            default_formulas: dict[str, str] = json.loads(
                self.default_formulas_file.read_text(encoding="utf-8")
            )
            self.save_formulas(default_formulas)

    @property
    def formulas(self) -> dict[str, str]:
        return {
            item["name"]: item["moves"]
            for item in self._config["formulas"]
            if item.get("name") and item.get("moves")
        }

    def save_formulas(self, formulas: dict[str, str]) -> None:
        previous = self._config["formulas"]
        entries = [
            {"__template_key": "formula", "name": name, "moves": moves}
            for name, moves in formulas.items()
        ]
        try:
            self._config.save_config({"formulas": entries})
        except OSError:
            self._config["formulas"] = previous
            raise
