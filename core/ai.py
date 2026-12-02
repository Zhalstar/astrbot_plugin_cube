import asyncio
import json
import re
from threading import Lock

from rubik_solver import Cube, init_solver, solve  # type: ignore

from astrbot.api import logger
from astrbot.api.star import Context
from astrbot.core.exceptions import ProviderNotFoundError

from .config import PluginConfig
from .model import CubeState

FACE_ORDER = "FBLRUD"
SOLVER_ORDER = "URFDLB"
solver_init_lock = Lock()


def solve_facelets(facelets: str) -> str:
    """Find and verify a solution in the cube's fixed orientation.

    Args:
        facelets: Row-major sticker colors in URFDLB face order.

    Returns:
        A complete turn sequence in standard notation.

    Raises:
        ValueError: A valid solution could not be found.
    """
    # The library builds shared lookup tables on its first call.
    with solver_init_lock:
        init_solver()
    cube = Cube.from_string(facelets)
    notation = solve(cube, max_depth=30)
    if not notation or not cube.move(notation).is_solved():
        raise ValueError("ai_solve_failed")
    return notation


async def plan_ai_turn(
    context: Context,
    config: PluginConfig,
    state: CubeState,
    *,
    restore: bool,
    locale: str,
) -> tuple[str, str]:
    """Plan a turn sequence and generate a short player-facing explanation.

    Args:
        context: AstrBot context used to select and call the chat model.
        config: Plugin settings for the chat provider and response timeout.
        state: Board snapshot from before the request.
        restore: Use the two-phase solver to compute a complete solution.
        locale: Language of the dashboard requesting the turn.

    Returns:
        Standard move notation and the AI explanation, if available.

    Raises:
        ValueError: The solver or the model could not produce a valid turn.
    """
    # Sticker IDs encode their original face. Each face is already row-major
    # when viewed from outside, so only the face order changes.
    facelets = "".join(
        FACE_ORDER[(sticker - 1) // 9]
        for face in SOLVER_ORDER
        for row in state.faces[FACE_ORDER.index(face)]
        for sticker in row
    )
    notation = ""
    if restore:
        try:
            notation = await asyncio.to_thread(solve_facelets, facelets)
        except Exception as exc:
            logger.exception("Cube solver failed")
            raise ValueError("ai_solve_failed") from exc

    language = "English" if locale.startswith("en") else "Simplified Chinese"
    prompt = (
        "You are playing a 3x3 Rubik's Cube with a human. The facelets are "
        "listed in URFDLB order, nine per face, row by row as seen from outside. "
        "Each sticker letter is the face matching its color. Use this fixed orientation. "
        f"Facelets: {facelets}\nWrite the player-facing explanation in {language}. "
    )
    if restore:
        prompt += (
            f"The two-phase solver verified this {len(notation.split())}-turn "
            f"solution: {notation}. In one short plain-text sentence, explain "
            "how this solution uses two phases: first orienting the pieces and "
            "placing the middle-slice edges in that slice, then restoring the "
            "remaining pieces. Do not invent boundaries in the moves."
        )
    else:
        prompt += (
            "Choose one to eight turns toward solving the current board. If it is "
            "already solved, make a short opening sequence for the player. "
            "Return only a JSON object with keys moves and explanation. "
            "Use space-separated Singmaster moves on U R F D L B, with optional "
            "apostrophe or 2. Briefly explain why you chose those moves and avoid "
            "claiming a result you cannot verify."
        )

    try:
        provider_id = config.llm_provider_id
        if not provider_id:
            provider = await context.get_using_provider_async()
            if provider is None:
                raise ProviderNotFoundError("No default chat provider for cube AI")
            provider_id = provider.meta().id
        response = await asyncio.wait_for(
            context.llm_generate(chat_provider_id=provider_id, prompt=prompt),
            timeout=config.ai_timeout,
        )
        reply = response.completion_text.strip()
    except ProviderNotFoundError as exc:
        if restore:
            return notation, ""
        raise ValueError("ai_no_provider") from exc
    except asyncio.TimeoutError as exc:
        if restore:
            return notation, ""
        raise ValueError("ai_timeout") from exc
    except Exception as exc:
        logger.exception("Cube AI request failed")
        if restore:
            return notation, ""
        raise ValueError("ai_request_failed") from exc

    if restore:
        return notation, reply[:360]
    fenced = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```", reply, re.IGNORECASE | re.DOTALL
    )
    try:
        result = json.loads(fenced[1] if fenced else reply)
    except ValueError as exc:
        raise ValueError("ai_invalid_reply") from exc
    if not isinstance(result, dict):
        raise ValueError("ai_invalid_reply")
    moves, explanation = result.get("moves"), result.get("explanation")
    if (
        not isinstance(moves, str)
        or not re.fullmatch(r"[URFDLB]['2]?(?:\s+[URFDLB]['2]?){0,7}", moves.strip())
        or not isinstance(explanation, str)
        or not explanation.strip()
    ):
        raise ValueError("ai_invalid_reply")
    return " ".join(moves.split()), explanation.strip()[:360]
