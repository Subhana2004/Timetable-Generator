"""Feasible schedules, evolutionary crossover, annealing and online Q-learning."""

from collections import Counter, defaultdict
from math import exp
from time import monotonic

from problem import Board


def csp(problem, rng, seconds=0.65):
    """Bounded backtracking with minimum remaining values and forward checking."""
    board = Board(problem)
    deadline = monotonic() + seconds
    remaining = set(range(len(problem.events)))
    nodes = 0

    def visit():
        nonlocal nodes
        nodes += 1
        if not remaining:
            return tuple(board.starts)
        if monotonic() > deadline or nodes > 5000:
            raise TimeoutError
        chosen, domain = None, None
        seen = set()
        for i in remaining:
            c = problem.events[i]
            if c in seen:  # Interchangeable copies of this weekly meeting
                continue
            seen.add(c)
            options = [s for s in problem.domains[c] if board.fits(i, s)]
            if not options:
                return None
            if domain is None or len(options) < len(domain):
                chosen, domain = i, options
        rng.shuffle(domain)
        domain.sort(key=lambda s: sum(problem.cost_at(problem.events[chosen], s)))
        remaining.remove(chosen)
        for s in domain:
            board.reserve(chosen, s)
            result = visit()
            if result is not None:
                return result
            board.release(chosen)
        remaining.add(chosen)
        return None

    try:
        plan = visit()
    except TimeoutError:
        return None, f"Search limit after {nodes} nodes"
    if plan is None:
        raise ValueError(
            "No feasible timetable. Check teacher availability and room capacity."
        )
    return plan, f"{nodes} search nodes"


def move(p, plan, rng, action):
    """Make one legal relocation, swap or gap-filling move."""
    b = Board(p)
    for i, s in enumerate(plan):
        b.reserve(i, s)
    for _ in range(5):
        i = rng.randrange(len(plan))
        c, old = p.events[i], plan[i]
        b.release(i)
        if action == "swap" and len(plan) > 1:
            j = rng.choice([j for j in range(len(plan)) if j != i])
            other = plan[j]
            b.release(j)
            if (
                other != old
                and other in p.domains[c]
                and old in p.domains[p.events[j]]
                and b.fits(i, other)
            ):
                b.reserve(i, other)
                if b.fits(j, old):
                    b.reserve(j, old)
                    return tuple(b.starts)
                b.release(i)
            b.reserve(j, other)
        else:
            options = [s for s in p.domains[c] if s != old and b.fits(i, s)]
            if options:
                if action == "cluster":

                    def adjacent(s, c=c):
                        return sum(
                            (c.group, t) in b.groups
                            and t // p.periods == s // p.periods
                            for t in (s - 1, s + c.length)
                        )

                    best = max(map(adjacent, options))
                    options = [s for s in options if adjacent(s) == best]
                b.reserve(i, rng.choice(options))
                return tuple(b.starts)
        b.reserve(i, old)
    return plan


def crossover(p, left, right, rng):
    """Uniform inheritance, repairing conflicting genes. Fall back to a valid parent."""
    b = Board(p)
    order = list(range(len(left)))
    rng.shuffle(order)
    for i in order:
        c = p.events[i]
        pair = [left[i], right[i]]
        rng.shuffle(pair)
        options = [s for s in pair if b.fits(i, s)]
        if not options:
            options = [s for s in p.domains[c] if b.fits(i, s)]
            if not options:
                return left
            rng.shuffle(options)
        b.reserve(i, options[0])
    return tuple(b.starts)


ACTIONS = ("relocate", "swap", "cluster")


def genetic(p, initial, rng):
    population = [initial]
    while len(population) < 14:
        parent = rng.choice(population)
        population.append(move(p, parent, rng, rng.choice(ACTIONS)))
    for _ in range(18):
        parents = sorted(population, key=p.score)[:7]
        population = parents[:2]
        while len(population) < 14:
            child = crossover(p, *rng.sample(parents, 2), rng)
            if rng.random() < 0.7:
                child = move(p, child, rng, rng.choice(ACTIONS))
            population.append(child)
    return min(population, key=p.score), "18 generations · 14 candidates each"


def anneal(p, initial, rng):
    current = best = initial
    score = low = p.score(initial)
    uphill = 0
    for step in range(400):
        temp = 9 * 0.015 ** (step / 399)
        candidate = move(p, current, rng, rng.choice(ACTIONS))
        cost = p.score(candidate)
        if cost <= score or rng.random() < exp((score - cost) / temp):
            uphill += int(cost > score)
            current, score = candidate, cost
            if cost < low:
                best, low = current, cost
    return best, f"400 moves · {uphill} uphill moves accepted"


def learn(p, initial, rng):
    """Tabular Q-learning over move operators. Reset the environment each episode."""
    q = defaultdict(float)
    counts = Counter()
    best, low = initial, p.score(initial)

    def state(plan, stalled):
        costs = p.breakdown(plan)
        return max(costs, key=costs.get), stalled >= 4

    for episode in range(12):
        current, score, stalled = best, low, 0
        for step in range(30):
            s = state(current, stalled)
            actions = list(ACTIONS)
            rng.shuffle(actions)
            epsilon = 0.45 - 0.035 * episode
            action = (
                actions[0]
                if rng.random() < epsilon
                else max(actions, key=lambda a: q[s, a])
            )
            counts[action] += 1
            candidate = move(p, current, rng, action)
            cost = p.score(candidate)
            reward = score - cost
            stalled = 0 if reward > 0 else stalled + 1
            # Allow small detours, but always return the best complete schedule.
            if cost <= score + 4:
                current, score = candidate, cost
            next_s = state(current, stalled)
            future = 0 if step == 29 else max(q[next_s, a] for a in ACTIONS)
            q[s, action] += 0.22 * (reward + 0.85 * future - q[s, action])
            if score < low:
                best, low = current, score
    return best, "360 Q-updates · " + " / ".join(f"{counts[a]} {a}" for a in ACTIONS)
