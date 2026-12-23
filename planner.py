import random
from time import monotonic

from exact import solve_exact
from problem import Problem
from search import anneal, csp, genetic, learn

METHODS = {
    "hybrid": "Hybrid",
    "csp": "Constraint satisfaction",
    "genetic": "Genetic algorithm",
    "anneal": "Simulated annealing",
    "learn": "Reinforcement learning",
    "exact": "OR-Tools CP-SAT",
}


def generate(data):
    if not isinstance(data, dict):
        raise TypeError("Expected a planning object.")
    method = data.get("method", "hybrid")
    if not isinstance(method, str) or method not in METHODS:
        raise ValueError("Unknown solving method.")
    p = Problem(data)
    rng = random.Random(42)
    start = monotonic()
    stages = []

    def record(key, result):
        plan, note = result
        if plan is not None:
            p.materialize(plan)
        stages.append(
            {
                "name": METHODS[key],
                "note": note,
                "cost": None if plan is None else p.score(plan),
            }
        )
        return plan

    if method == "exact":
        plan = record("exact", solve_exact(p, seconds=4))
    else:
        plan = record("csp", csp(p, rng))
        if plan is None:
            if method == "csp":
                raise TimeoutError(
                    "Backtracking reached its limit. Try Hybrid or CP-SAT."
                )
            plan = record("exact", solve_exact(p, seconds=3))
        for key, algorithm in (
            ("genetic", genetic),
            ("anneal", anneal),
            ("learn", learn),
        ):
            if method in ("hybrid", key):
                plan = record(key, algorithm(p, plan, rng))
        if method == "hybrid":
            plan = record("exact", solve_exact(p, plan))
    return {
        "schedule": p.materialize(plan),
        "stages": stages,
        "cost": p.score(plan),
        "breakdown": p.breakdown(plan),
        "elapsed": round(monotonic() - start, 3),
    }
