import json
import unittest
from collections import Counter
from itertools import product
from pathlib import Path
from unittest.mock import patch

from app import app
from planner import METHODS, generate
from problem import Problem


def course(
    group="A", title="Math", teacher="Ada", kind="Lecture", sessions=1, preference="Any"
):
    return {
        "group": group,
        "title": title,
        "teacher": teacher,
        "kind": kind,
        "sessions": sessions,
        "preference": preference,
    }


def week(*courses, days=2, periods=4, method="exact"):
    return {
        "days": days,
        "periods": periods,
        "rooms": {"Lecture": ["101", "102"], "Lab": ["L1"]},
        "courses": list(courses),
        "method": method,
    }


class PlannerTests(unittest.TestCase):
    def test_all_modes(self):
        data = week(
            course(sessions=2),
            course("B", sessions=2),
            course("A", "Robotics", "Kim", "Lab"),
            course("B", "Robotics", "Lou", "Lab"),
        )
        data["blocked"] = [{"teacher": "Ada", "slot": 0}]
        for method in METHODS:
            with self.subTest(mode=method):
                result = generate({**data, "method": method})
                rows = result["schedule"]
                self.assertEqual(len(rows), 6)
                self.assertEqual(Counter(r["group"] for r in rows), {"A": 3, "B": 3})
                bookings, seen = set(), set()
                for r in rows:
                    key = (r["group"], r["title"], r["slot"] // 4)
                    self.assertNotIn(key, seen)
                    seen.add(key)
                    if r["kind"] == "Lab":
                        self.assertEqual(r["length"], 2)
                        self.assertEqual(r["slot"] % 2, 0)
                        self.assertEqual(r["room"], "L1")
                    for t in range(r["slot"], r["slot"] + r["length"]):
                        self.assertNotEqual((r["teacher"], t), ("Ada", 0))
                        for k in ("group", "teacher", "room"):
                            booking = (k, r[k], t)
                            self.assertNotIn(booking, bookings)
                            bookings.add(booking)
                self.assertEqual(sum(result["breakdown"].values()), result["cost"])
                if method == "hybrid":
                    self.assertEqual(len(result["stages"]), 5)
                    costs = [s["cost"] for s in result["stages"]]
                    self.assertEqual(costs, sorted(costs, reverse=True))
                    self.assertIn("360 Q-updates", result["stages"][3]["note"])

    def test_previous_times_and_disruption(self):
        data = week(course(), course("B", "Science", "Bea"))
        data["previous"] = [
            dict(course(), slot=3),
            dict(course("B", "Science", "Bea"), slot=5),
        ]
        stable = generate(data)
        self.assertEqual(stable["breakdown"]["changes"], 0)
        data["blocked"] = [{"teacher": "Ada", "slot": 3}]
        changed = generate(data)
        self.assertEqual(changed["breakdown"]["changes"], 15)
        self.assertIn(5, [r["slot"] for r in changed["schedule"] if r["group"] == "B"])

    def test_exhaustive_optimum(self):
        data = week(
            course(preference="Early"),
            course("A", "DB", "Bea", "Lab", preference="Late"),
            course("B", "Math", "Ada", preference="Early"),
            periods=3,
        )
        data["previous"] = [dict(course(), slot=2)]
        p = Problem(data)
        costs = []
        for plan in product(*(p.domains[c] for c in p.events)):
            try:
                p.materialize(plan)
            except RuntimeError:
                continue
            costs.append(p.score(plan))
        self.assertEqual(generate(data)["cost"], min(costs))

    def test_infeasible_shared_teacher(self):
        for m in ("csp", "exact", "hybrid"):
            data = week(course(), course("B"), course("C"), days=1, periods=2, method=m)
            with self.assertRaisesRegex(ValueError, "No feasible"):
                generate(data)

    def test_no_silent_dropped_sessions(self):
        with self.assertRaisesRegex(ValueError, "Weekly sessions"):
            generate(week(course(sessions=3)))

    def test_lab_cannot_cross_break_or_unavailability(self):
        data = week(course(kind="Lab"), days=1)
        data["blocked"] = [{"teacher": "Ada", "slot": s} for s in (0, 3)]
        with self.assertRaisesRegex(ValueError, "too few available"):
            generate(data)

    def test_room_exhaustion(self):
        with self.assertRaisesRegex(ValueError, "room capacity"):
            generate(
                week(
                    course(kind="Lab"), course("B", "X", "T", "Lab"), days=1, periods=2
                )
            )

    def test_validation(self):
        client = app.test_client()
        with client.get("/") as response:
            self.assertEqual(response.status_code, 200)
        for data in [
            week(course(), course()),
            week(course(kind="Unknown")),
            week(course(), method="fiction"),
            {**week(course()), "blocked": [{"teacher": []}]},
            week(course(teacher="  ")),
            week(course(sessions=True)),
            week(),
        ]:
            res = client.post("/api/generate", json=data)
            self.assertEqual(res.status_code, 422)
            self.assertIn("error", res.json)

    def test_csp_timeout(self):
        with patch("planner.csp", return_value=(None, "Search limit")):
            with self.assertRaises(TimeoutError):
                generate(week(course(), method="csp"))
            self.assertEqual(
                generate(week(course(), method="hybrid"))["stages"][1]["name"],
                METHODS["exact"],
            )

    def test_sample_end_to_end(self):
        data = json.loads(
            (
                Path(__file__).resolve().parents[1] / "static" / "example.json"
            ).read_text()
        )
        res = app.test_client().post("/api/generate", json=data)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json["schedule"]), 46)
        self.assertEqual(sum(r["length"] for r in res.json["schedule"]), 50)


if __name__ == "__main__":
    unittest.main()
