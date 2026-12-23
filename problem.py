"""A gene is the start period of one weekly meeting. Slots are zero-based."""

from collections import Counter, defaultdict
from dataclasses import dataclass


def integer(x, low, high, label):
    if type(x) is not int or not low <= x <= high:
        raise ValueError(f"{label} must be an integer from {low} to {high}.")
    return x


def name(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 60:
        raise ValueError("Fill in all names using 1–60 characters.")
    return value.strip()


@dataclass(frozen=True)
class Course:
    group: str
    title: str
    teacher: str
    kind: str
    sessions: int
    preference: str

    @property
    def length(self):
        return 2 if self.kind == "Lab" else 1

    @property
    def key(self):
        return self.group, self.title, self.kind


class Problem:
    def __init__(self, data):
        self.days = integer(data.get("days"), 1, 6, "Days")
        self.periods = integer(data.get("periods"), 2, 8, "Periods per day")
        rooms = data.get("rooms")
        self.rooms = {}
        for kind in ("Lecture", "Lab"):
            if not isinstance(rooms, dict) or not isinstance(rooms.get(kind), list):
                raise TypeError("Supply lists of lecture rooms and labs.")
            self.rooms[kind] = [name(r) for r in rooms[kind]]
        names = self.rooms["Lecture"] + self.rooms["Lab"]
        if len(names) != len(set(names)) or len(names) > 60:
            raise ValueError("Use up to 60 unique room names across both lists.")

        rows = data.get("courses")
        if not isinstance(rows, list) or not 1 <= len(rows) <= 80:
            raise ValueError("Add 1–80 course rows.")
        self.courses, self.events, self.indices = [], [], []
        keys = set()
        for row in rows:
            if not isinstance(row, dict):
                raise TypeError("Invalid course row.")
            c = Course(
                *(name(row.get(k)) for k in ("group", "title", "teacher", "kind")),
                integer(
                    row.get("sessions"), 1, self.days, "Weekly sessions per course"
                ),
                name(row.get("preference", "Any")),
            )
            if c.kind not in self.rooms or c.preference not in ("Any", "Early", "Late"):
                raise ValueError(
                    "Choose Lecture or Lab and an Any, Early or Late preference."
                )
            if not self.rooms[c.kind]:
                raise ValueError(f"Add a room for {c.kind} sessions.")
            if c.key in keys:
                raise ValueError(
                    f"Combine duplicate rows for {c.group} / {c.title} / {c.kind}."
                )
            keys.add(c.key)
            self.indices.append(range(len(self.events), len(self.events) + c.sessions))
            self.courses.append(c)
            self.events.extend([c] * c.sessions)
        if len(self.events) > 160:
            raise ValueError("This planner supports up to 160 weekly sessions.")

        self.slots = range(self.days * self.periods)
        self.teachers = {c.teacher for c in self.courses}
        self.groups = {c.group for c in self.courses}
        self.blocked = set()
        blocks = data.get("blocked", [])
        if not isinstance(blocks, list):
            raise TypeError("Expected a list of unavailable periods.")
        for entry in blocks:
            if (
                not isinstance(entry, dict)
                or not isinstance(entry.get("teacher"), str)
                or entry.get("teacher") not in self.teachers
            ):
                raise ValueError("Check the teacher in each unavailable period.")
            self.blocked.add(
                (
                    entry["teacher"],
                    integer(entry.get("slot"), 0, len(self.slots) - 1, "Slot"),
                )
            )
        self.domains = {}
        self.loads = Counter()
        demand = Counter()
        for c in self.courses:
            self.domains[c] = tuple(
                s
                for s in self.slots
                if (
                    c.length == 1
                    or (
                        s % self.periods % 2 == 0
                        and s % self.periods + 1 < self.periods
                    )
                )
                and all(
                    (c.teacher, t) not in self.blocked for t in range(s, s + c.length)
                )
            )
            if len({s // self.periods for s in self.domains[c]}) < c.sessions:
                raise ValueError(
                    f"{c.teacher} has too few available days for {c.group} / {c.title}."
                )
            self.loads[c.group] += c.length * c.sessions
            demand[c.kind] += c.sessions
        for group, hours in self.loads.items():
            if hours > len(self.slots):
                raise ValueError(
                    f"{group} needs {hours} periods but only {len(self.slots)} fit."
                )
        for kind, count in demand.items():
            capacity = (
                len(self.rooms[kind])
                * self.days
                * (self.periods // (2 if kind == "Lab" else 1))
            )
            if count > capacity:
                raise ValueError(
                    f"{kind} demand is {count} sessions but room capacity is {capacity}."
                )

        self.previous = defaultdict(set)
        previous = data.get("previous", [])
        if not isinstance(previous, list) or len(previous) > 160:
            raise ValueError("Invalid previous schedule.")
        for entry in previous:
            if not isinstance(entry, dict):
                raise TypeError("Invalid previous session.")
            key = tuple(name(entry.get(k)) for k in ("group", "title", "kind"))
            if key in keys:
                self.previous[key].add(
                    integer(entry.get("slot"), 0, len(self.slots) - 1, "Previous slot")
                )

    def cost_at(self, c, slot):
        late = slot % self.periods >= (self.periods + 1) // 2
        wrong = c.preference != "Any" and (c.preference == "Late") != late
        changed = c.key in self.previous and slot not in self.previous[c.key]
        return 2 * wrong, 15 * changed

    def breakdown(self, plan):
        occupied = defaultdict(list)
        preference = disruption = 0
        for c, s in zip(self.events, plan):
            a, b = self.cost_at(c, s)
            preference += a
            disruption += b
            d, p = divmod(s, self.periods)
            occupied[c.group, d].extend(range(p, p + c.length))
        gaps = sum(max(ps) - min(ps) + 1 - len(ps) for ps in occupied.values())
        balance = sum(
            abs(len(occupied[g, d]) * self.days - total)
            for g, total in self.loads.items()
            for d in range(self.days)
        )
        return {
            "gaps": 4 * gaps,
            "balance": balance,
            "preferences": preference,
            "changes": disruption,
        }

    def score(self, plan):
        return sum(self.breakdown(plan).values())

    def materialize(self, plan):
        """Independently verify the entire solution and assign interchangeable rooms."""
        if len(plan) != len(self.events):
            raise RuntimeError("Incomplete timetable")
        result, groups, teachers, days = [], set(), set(), set()
        usage = Counter()
        for c, s in zip(self.events, plan):
            day, period = divmod(s, self.periods)
            if s not in self.slots or (
                c.length == 2 and (period % 2 or period + 1 >= self.periods)
            ):
                raise RuntimeError("Invalid start")
            if (c.key, day) in days:
                raise RuntimeError("Duplicate session day")
            days.add((c.key, day))
            number = usage[c.kind, s]
            for t in range(s, s + c.length):
                if (
                    (c.teacher, t) in self.blocked
                    or (c.teacher, t) in teachers
                    or (c.group, t) in groups
                ):
                    raise RuntimeError("Resource conflict")
                groups.add((c.group, t))
                teachers.add((c.teacher, t))
                if usage[c.kind, t] != number or number >= len(self.rooms[c.kind]):
                    raise RuntimeError("Room capacity exceeded")
                usage[c.kind, t] += 1
            result.append(
                {
                    "group": c.group,
                    "title": c.title,
                    "teacher": c.teacher,
                    "kind": c.kind,
                    "slot": s,
                    "length": c.length,
                    "room": self.rooms[c.kind][number],
                }
            )
        return sorted(result, key=lambda e: (e["slot"], e["group"]))


class Board:
    """Mutable resource reservations shared by CSP search and local moves."""

    def __init__(self, problem):
        self.problem = problem
        self.starts = [None] * len(problem.events)
        self.days, self.groups, self.teachers = set(), set(), set()
        self.rooms = Counter()

    def fits(self, i, s):
        # Callers draw starts from the prefiltered teacher and duration domains.
        c = self.problem.events[i]
        return (c.key, s // self.problem.periods) not in self.days and all(
            (c.group, t) not in self.groups
            and (c.teacher, t) not in self.teachers
            and self.rooms[c.kind, t] < len(self.problem.rooms[c.kind])
            for t in range(s, s + c.length)
        )

    def reserve(self, i, s):
        c = self.problem.events[i]
        self.starts[i] = s
        self.days.add((c.key, s // self.problem.periods))
        for t in range(s, s + c.length):
            self.groups.add((c.group, t))
            self.teachers.add((c.teacher, t))
            self.rooms[c.kind, t] += 1

    def release(self, i):
        c, s = self.problem.events[i], self.starts[i]
        self.starts[i] = None
        self.days.remove((c.key, s // self.problem.periods))
        for t in range(s, s + c.length):
            self.groups.remove((c.group, t))
            self.teachers.remove((c.teacher, t))
            self.rooms[c.kind, t] -= 1
