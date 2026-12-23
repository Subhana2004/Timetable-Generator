"""CP-SAT uses one boolean per course and legal start, not per duplicate session."""

from collections import defaultdict

from ortools.sat.python import cp_model


def solve_exact(p, hint=None, seconds=2.0):
    m = cp_model.CpModel()
    x, objective = {}, []
    group, teacher, room = defaultdict(list), defaultdict(list), defaultdict(list)
    for c, indices in zip(p.courses, p.indices):
        by_day = defaultdict(list)
        preferred = {hint[i] for i in indices} if hint is not None else set()
        for s in p.domains[c]:
            v = x[c, s] = m.new_bool_var("")
            if hint is not None:
                m.add_hint(v, int(s in preferred))
            by_day[s // p.periods].append(v)
            objective.append(sum(p.cost_at(c, s)) * v)
            for t in range(s, s + c.length):
                group[c.group, t].append(v)
                teacher[c.teacher, t].append(v)
                room[c.kind, t].append(v)
        m.add(sum(x[c, s] for s in p.domains[c]) == c.sessions)
        for choices in by_day.values():
            m.add_at_most_one(choices)

    for choices in teacher.values():
        m.add_at_most_one(choices)
    for (kind, _), choices in room.items():
        m.add(sum(choices) <= len(p.rooms[kind]))
    for g, total in p.loads.items():
        for d in range(p.days):
            busy = []
            for j in range(p.periods):
                v = m.new_bool_var("")
                m.add(v == sum(group[g, d * p.periods + j]))
                busy.append(v)
            imbalance = m.new_int_var(0, len(p.slots), "")
            m.add_abs_equality(imbalance, sum(busy) * p.days - total)
            objective.append(imbalance)
            for j in range(1, p.periods - 1):
                before, after, gap = [m.new_bool_var("") for _ in range(3)]
                m.add_max_equality(before, busy[:j])
                m.add_max_equality(after, busy[j + 1 :])
                m.add(gap >= before + after - busy[j] - 1)
                objective.append(4 * gap)
    m.minimize(sum(objective))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.num_search_workers = 4
    status = solver.solve(m)
    if status == cp_model.INFEASIBLE:
        raise ValueError(
            "No feasible timetable. Check teacher availability and room capacity."
        )
    if status == cp_model.MODEL_INVALID:
        raise RuntimeError("Invalid CP-SAT model")
    if status == cp_model.UNKNOWN:
        if hint is None:
            raise TimeoutError(
                "CP-SAT reached its time limit without finding a schedule. Try Hybrid."
            )
        return hint, "Time limit · retained verified input"
    result = tuple(s for c in p.courses for s in p.domains[c] if solver.value(x[c, s]))
    label = (
        "Optimal" if status == cp_model.OPTIMAL else "Feasible · optimality unproven"
    )
    if hint is not None and p.score(result) > p.score(hint):
        return hint, "Retained lower-cost input"
    return result, label
