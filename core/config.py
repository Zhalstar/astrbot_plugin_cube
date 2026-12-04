import json
from pathlib import Path

from astrbot.core.config.astrbot_config import AstrBotConfig
from astrbot.core.utils.astrbot_path import get_astrbot_plugin_path

from .algorithms import ALGORITHMS


class PluginConfig:
    _plugin_name = "astrbot_plugin_cube"
    # Colors are ordered by face: F, B, L, R, U, D.
    _COLOR_SCHEMES = {
        "classic": ("green", "blue", "red", "orange", "yellow", "white"),
        "speedcube": ("#00C853", "#0062DB", "#F0222D", "#FF7100", "#F5ED12", "#FFFFFF"),
        "macaron": ("#61C6A1", "#5EA8E5", "#E87F98", "#F5A86E", "#E5D066", "#F7F7F5"),
    }

    def __init__(self, config: AstrBotConfig):
        self._config = config
        self.colors = self._COLOR_SCHEMES[config["color_scheme"]]
        self.solve_timeout = config["solve_timeout"]
        self.solve_algorithm = config["solve_algorithm"]
        self.enabled_algorithms = tuple(
            name for name in ALGORITHMS if name in config["enabled_algorithms"]
        )
        if not config["formulas"]:
            formulas_file = (
                Path(get_astrbot_plugin_path()) / self._plugin_name / "formulas.json"
            )
            default_formulas: dict[str, str] = json.loads(
                formulas_file.read_text(encoding="utf-8")
            )
            self.save_formulas(default_formulas)

    @property
    def formulas(self) -> dict[str, str]:
        return {
            item["name"]: item["moves"]
            for item in self._config["formulas"]
            if item["name"] and item["moves"]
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
