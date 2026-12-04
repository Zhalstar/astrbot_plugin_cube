import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from cube_rs import CubeCore  # type: ignore

from data.plugins.astrbot_plugin_cube.core.algorithms import ALGORITHMS, load_solver
from data.plugins.astrbot_plugin_cube.core.model import CubeAction
from data.plugins.astrbot_plugin_cube.core.service import CubeService
from data.plugins.astrbot_plugin_cube.core.solver_utils import fixed_face_turns


def test_algorithm_metadata_matches_config():
    plugin_dir = Path(__file__).resolve().parents[1]
    schema = json.loads((plugin_dir / "_conf_schema.json").read_text(encoding="utf-8"))
    options = schema["solve_algorithm"]
    enabled = schema["enabled_algorithms"]
    metadata = [load_solver(name).algorithm for name in ALGORITHMS]

    assert list(ALGORITHMS) == options["options"]
    assert [item.name for item in metadata] == options["options"]
    assert [item.display_name for item in metadata] == options["labels"]
    assert enabled["type"] == "list"
    assert enabled["render_type"] == "checkbox"
    assert enabled["options"] == options["options"]
    assert enabled["labels"] == options["labels"]
    assert enabled["default"] == [name for name in ALGORITHMS if name != "ida_star"]


@pytest.mark.asyncio
async def test_game_counts_outer_turns_and_undo_in_obtm():
    service = CubeService(SimpleNamespace(formulas={"example": "U2 F'"}))
    scope = ("dashboard", "test")

    assert service.play(scope, CubeAction.TURN, "R2").move_count == 1
    after_formula = service.play(scope, CubeAction.FORMULA, "example")
    assert (after_formula.moves, after_formula.move_count) == ("UUf", 3)

    undone = service.play(scope, CubeAction.UNDO)
    assert (undone.moves, undone.move_count) == ("UUf", 1)

    result = await service.solve(service.to_facelets(undone.faces), "ida_star")
    assert result.notation and result.turns == 1
    solved = service.play(scope, CubeAction.TURN, result.notation, solver_output=True)
    assert solved.is_solved and solved.move_count == 2


@pytest.mark.parametrize(
    "algorithm", [name for name in ALGORITHMS if not load_solver(name).proves_optimal]
)
@pytest.mark.parametrize(
    "scramble",
    [
        "F",
        "R",
        "U",
        "R2 D2 F2 U2 R2 B2",
        "F U' D2 R B2 L2 U2 D' R2 B U' L F2 R2 U2 B' U2 D L2 F2",
    ],
)
@pytest.mark.asyncio
async def test_complete_solution_replays_on_actual_cube(algorithm: str, scramble: str):
    cube = CubeCore()
    cube.rotate(CubeService.parse_moves(scramble))
    facelets = CubeService.to_facelets(cube.get_cube())

    result = await CubeService(None).solve(facelets, algorithm)

    assert result.algorithm == algorithm
    assert result.notation
    assert result.turns == len(result.notation.split())
    assert result.elapsed_ms is not None and result.elapsed_ms >= 0
    cube.rotate(CubeService.parse_moves(result.notation))
    assert cube.is_solved()


@pytest.mark.asyncio
async def test_comparison_keeps_other_results_when_one_solution_is_invalid(monkeypatch):
    cube = CubeCore()
    cube.rotate("R")
    facelets = CubeService.to_facelets(cube.get_cube())
    monkeypatch.setattr(load_solver("kociemba"), "solve", lambda self, facelets: "R")

    results = {
        result.algorithm: result for result in await CubeService(None).compare(facelets)
    }

    invalid = results.pop("kociemba")
    assert invalid.notation is invalid.turns is invalid.elapsed_ms is None
    assert results.keys() == ALGORITHMS.keys() - {"kociemba"}
    assert all(result.notation for result in results.values())


@pytest.mark.parametrize(
    ("notation", "expected"),
    [
        ("y R", "B"),
        ("r U", "L F"),
        ("M2", "R2 L2"),
        ("Rw2 r'", "L"),
        ("X R2 R", "R'"),
    ],
)
def test_solver_notation_uses_fixed_faces(notation: str, expected: str):
    assert fixed_face_turns(notation.split()) == expected


@pytest.mark.asyncio
async def test_long_verified_solution_can_be_played(monkeypatch):
    service = CubeService(None)
    scope = ("dashboard", "test")
    state = service.play(scope, CubeAction.TURN, "R")
    notation = "R U R' U' " * 60 + "R'"
    monkeypatch.setattr(
        load_solver("layer_by_layer"), "solve", lambda self, facelets: notation
    )

    with pytest.raises(ValueError, match="invalid_moves"):
        service.play(scope, CubeAction.TURN, notation)
    result = await service.solve(service.to_facelets(state.faces), "layer_by_layer")
    assert result.turns == 241
    assert service.play(
        scope, CubeAction.TURN, result.notation, solver_output=True
    ).is_solved


@pytest.mark.parametrize(
    ("scramble", "turns"), [("F2", 1), ("R L", 2), ("R U R' U'", 4)]
)
@pytest.mark.asyncio
async def test_ida_star_returns_a_proven_shortest_solution(scramble: str, turns: int):
    cube = CubeCore()
    cube.rotate(CubeService.parse_moves(scramble))

    service = CubeService(None)
    result = await service.solve(service.to_facelets(cube.get_cube()), "ida_star")

    assert result.optimal and not result.timed_out
    assert result.turns == turns and result.notation
    cube.rotate(CubeService.parse_moves(result.notation))
    assert cube.is_solved()


@pytest.mark.parametrize("algorithm", ["roux", "ida_star"])
@pytest.mark.asyncio
async def test_complete_solver_worker_can_time_out_and_run_again(algorithm: str):
    service = CubeService(None)
    cube = CubeCore()
    cube.rotate("R")
    facelets = service.to_facelets(cube.get_cube())

    try:
        result = await service.solve(facelets, algorithm, solve_timeout=10)
        worker = service._worker
        assert worker is not None
        repeated = await service.solve(facelets, algorithm, solve_timeout=10)
        assert repeated.notation == result.notation
        assert service._worker is worker

        hard = CubeCore()
        hard.rotate(
            service.parse_moves("F U' D2 R B2 L2 U2 D' R2 B U' L F2 R2 U2 B' U2")
        )
        timed_out = await service.solve(
            service.to_facelets(hard.get_cube()), "ida_star", solve_timeout=0.05
        )
        assert worker.returncode is not None
        restarted = await service.solve(facelets, algorithm, solve_timeout=10)
        assert restarted.notation == result.notation
        new_worker = service._worker
        assert new_worker is not None and new_worker is not worker
    finally:
        await service.close()

    assert new_worker.returncode is not None
    assert timed_out.timed_out and not timed_out.optimal
    assert timed_out.elapsed_ms is not None
    assert timed_out.notation is timed_out.turns is None
    assert result.optimal == load_solver(algorithm).proves_optimal
    assert result.notation
    cube.rotate(CubeService.parse_moves(result.notation))
    assert cube.is_solved()
