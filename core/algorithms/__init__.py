from importlib import import_module

from .base import BaseSolver

ALGORITHMS = {
    "kociemba": "KociembaSolver",
    "thistlethwaite": "ThistlethwaiteSolver",
    "cfop": "CFOPSolver",
    "layer_by_layer": "LayerByLayerSolver",
    "petrus": "PetrusSolver",
    "zz": "ZZSolver",
    "roux": "RouxSolver",
    "ida_star": "IDAStarSolver",
}


def load_solver(algorithm: str) -> type[BaseSolver]:
    """Load the requested solver class on demand.

    Args:
        algorithm: Registered solver ID and module name.

    Returns:
        The concrete solver class.

    Raises:
        KeyError: The algorithm ID is not registered.
    """
    class_name = ALGORITHMS[algorithm]
    return getattr(import_module(f".{algorithm}", __name__), class_name)
