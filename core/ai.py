import asyncio

from astrbot.api import logger
from astrbot.api.star import Context
from astrbot.core.exceptions import ProviderNotFoundError

from .config import PluginConfig
from .model import CubeState
from .solver import CubeSolver


class CubeAI:
    """Plan verified cube turns and explain their results through AstrBot."""

    _STAGE_RESULTS = {
        "cross": (
            "底层十字棱块 {pieces} 已归位。",
            "Bottom cross edges {pieces} are solved.",
        ),
        "bottom_corners": (
            "底层角块 {pieces} 已归位。",
            "Bottom corners {pieces} are solved.",
        ),
        "middle_edges": (
            "中层棱块 {pieces} 已归位。",
            "Middle layer edges {pieces} are solved.",
        ),
        "top_edge_orientation": (
            "顶层 {pieces} 位置的棱块已翻正。",
            "Top edges at {pieces} are now oriented.",
        ),
        "top_corner_orientation": (
            "顶层 {pieces} 位置的角块已翻正。",
            "Top corners at {pieces} are now oriented.",
        ),
        "top_corner_position": (
            "顶层角块 {pieces} 已归位。",
            "Top corners {pieces} are solved.",
        ),
        "top_edge_position": (
            "顶层棱块 {pieces} 已归位。",
            "Top edges {pieces} are solved.",
        ),
    }

    _PROMPT = (
        "You are playing a 3x3 Rubik's Cube with a human. The facelets are "
        "listed in URFDLB order, nine per face, row by row as seen from outside. "
        "Each sticker letter is the face matching its color. Use this fixed orientation. "
        "Facelets: {facelets}\nWrite the player-facing explanation in {language}. "
    )
    _RESTORE_PROMPT = (
        "The two-phase solver verified this {turn_count}-turn "
        "solution: {notation}. In one short plain-text sentence, explain "
        "how this solution uses two phases: first orienting the pieces and "
        "placing the middle-slice edges in that slice, then restoring the "
        "remaining pieces. Do not invent boundaries in the moves."
    )
    _STAGE_PROMPT = (
        "The solver verified these moves: {notation}. "
        "The verified result is: {verified} "
        "In one short plain-text sentence, explain why this goal is useful "
        "for the selected stage. Avoid additional claims about specific "
        "piece movements and do not suggest any more turns."
    )

    def __init__(self, context: Context, config: PluginConfig) -> None:
        self._context = context
        self._config = config

    async def plan_turn(
        self, state: CubeState, *, restore: bool, locale: str
    ) -> tuple[str, str]:
        """Plan a turn sequence and generate a short player-facing explanation.

        Args:
            state: Board snapshot from before the request.
            restore: Use the two-phase solver to compute a complete solution.
            locale: Language of the dashboard requesting the turn.

        Returns:
            Standard move notation and the AI explanation, if available.

        Raises:
            ValueError: The solver could not produce a verified turn.
        """
        try:
            facelets = CubeSolver.to_facelets(state.faces)
            notation, stage, pieces = await asyncio.to_thread(
                CubeSolver.solve_facelets,
                facelets,
                None if restore else self._config.formulas,
            )
        except Exception as exc:
            logger.exception("Cube solver failed")
            raise ValueError("ai_solve_failed") from exc

        english = locale.startswith("en")
        language = "English" if english else "Simplified Chinese"
        prompt = self._PROMPT.format(facelets=facelets, language=language)
        summary = ""
        if restore:
            prompt += self._RESTORE_PROMPT.format(
                turn_count=len(notation.split()), notation=notation
            )
        else:
            summary = self._STAGE_RESULTS[stage][english].format(
                pieces=(", " if english else "、").join(pieces)
            )
            verified = self._STAGE_RESULTS[stage][1].format(pieces=", ".join(pieces))
            prompt += self._STAGE_PROMPT.format(notation=notation, verified=verified)

        try:
            provider_id = self._config.llm_provider_id
            if not provider_id:
                provider = await self._context.get_using_provider_async()
                if provider is None:
                    return notation, summary
                provider_id = provider.meta().id
            response = await asyncio.wait_for(
                self._context.llm_generate(chat_provider_id=provider_id, prompt=prompt),
                timeout=self._config.ai_timeout,
            )
            reply = response.completion_text.strip()
        except (ProviderNotFoundError, asyncio.TimeoutError):
            return notation, summary
        except Exception:
            logger.exception("Cube AI request failed")
            return notation, summary

        return notation, " ".join(part for part in (summary, reply[:240]) if part)
