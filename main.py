from astrbot.api.event import filter
from astrbot.api.star import Context, Star
from astrbot.core.config.astrbot_config import AstrBotConfig
from astrbot.core.message.components import Image, Plain
from astrbot.core.platform.astr_message_event import AstrMessageEvent

from .core.config import PluginConfig
from .core.model import CubeAction, CubeStatus
from .core.render import CubeRenderer
from .core.service import CubeService
from .core.web_controller import WebController


class CubePlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.cfg = PluginConfig(config)
        self.service = CubeService(self.cfg)
        self.renderer = CubeRenderer(self.cfg)
        self.web = WebController(self.cfg, self.context, self.service)

    async def initialize(self) -> None:
        pass

    async def terminate(self) -> None:
        await self.service.close()

    def _play(self, event: AstrMessageEvent, action: CubeAction, notation: str = ""):
        group = event.get_group_id()
        scope = (
            f"chat:{event.get_platform_id()}:{'group' if group else 'private'}",
            group or event.get_sender_id(),
        )
        try:
            state = self.service.play(scope, action, notation)
        except ValueError:
            return event.plain_result("无效的魔方公式。示例：R U R' U'")

        duration = f"{state.elapsed_ms / 1000:.3f} 秒"
        message = ""
        if action == CubeAction.SCRAMBLE:
            message = "已打乱魔方"
        elif action == CubeAction.RESET:
            message = "已重置魔方"
        elif action == CubeAction.UNDO:
            message = f"已撤销 {state.moves}" if state.moves else "没有可撤销的操作"
        elif state.status == CubeStatus.SOLVED:
            message = f"还原成功！耗时 {duration}"
        elif state.moves:
            message = f"操作：{state.moves}"
        elif state.status == CubeStatus.PLAYING:
            message = f"当前耗时：{duration}"

        chain: list = [Plain(message)] if message else []
        chain.append(Image.fromBytes(self.renderer.draw(state.faces)))
        return event.chain_result(chain)

    @filter.command_group("魔方", alias={"cb"})
    def cube(self, event: AstrMessageEvent):
        """查看魔方玩法和可用命令"""

    @cube.command("状态")
    async def cube_status(self, event: AstrMessageEvent):
        """查看当前魔方状态"""
        yield self._play(event, CubeAction.STATE)

    @cube.command("转动")
    async def start_cube(self, event: AstrMessageEvent, notation: str = ""):
        """输入转动序列（如 R U R' U'）或公式名来转动魔方"""
        if not notation:
            yield event.plain_result("使用格式：魔方 转动 转动序列或公式名")
            return
        notation = event.message_str.split(maxsplit=2)[2].strip()
        action = (
            CubeAction.FORMULA if notation in self.cfg.formulas else CubeAction.TURN
        )
        yield self._play(event, action, notation)

    @cube.command("撤销")
    async def back_cube(self, event: AstrMessageEvent):
        """撤销上一次魔方操作"""
        yield self._play(event, CubeAction.UNDO)

    @cube.command("打乱")
    async def break_cube(self, event: AstrMessageEvent):
        """随机打乱魔方，首次转动时开始计时"""
        yield self._play(event, CubeAction.SCRAMBLE)

    @cube.command("重置")
    async def reset_cube(self, event: AstrMessageEvent):
        """将魔方恢复到初始状态"""
        yield self._play(event, CubeAction.RESET)

    @cube.command("公式")
    async def list_formula(self, event: AstrMessageEvent):
        """列出已保存的公式及其转动序列"""
        formulas = "\n".join(
            f"{name}: {moves}" for name, moves in self.cfg.formulas.items()
        )
        yield event.plain_result(formulas or "暂无公式")
