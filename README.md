# Slotwise · Timetable Generator

**[Open Slotwise on Vercel](https://slotwise-timetable.vercel.app/)**

Plan a teaching week for multiple classes with shared teachers and rooms. Slotwise assigns every requested meeting, checks the result for conflicts and displays the week by class, teacher or room. If a run fails, the last successful timetable stays available.

![Example of a generated week for CSE 5A](docs/timetable.png)

## Run locally

Use Python 3.12. From a terminal in the repository folder, create an environment and install the two direct dependencies.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Open [localhost:5000](http://127.0.0.1:5000). Keep the terminal running. The Flask server listens on the local machine. GitHub Pages alone cannot run the Python solver.

## Try a rescheduling exercise

1. The first visit generates a sample week with two sections, six teachers, two lecture rooms and one shared lab. Pick **Teachers** and find a period when N. Rao is teaching.
2. Open **Planner setup**, enable **Prefer the previous timetable’s times**, select N. Rao under **Teacher availability** and block that period.
3. Click **Generate timetable**. Check the unavailable period in the teacher view. The solver prioritises existing meeting times while respecting the new block.
4. Open **Solver report** to see how the penalty changed. **Export CSV** saves the entire last successful schedule, including all classes and room assignments.

To start your own week, use **Clear setup**. Your draft and most recent result are stored in this browser's local storage. The hosted app sends timetable inputs to the Vercel server for each solve. Run locally if those inputs need to stay on your device. Clearing the browser's site data removes them. The example contains fictional data.

## Five methods

The default **Hybrid** run follows this order. The method menu also lets you run a single optimiser. Genetic, annealing and learning modes start with a feasible timetable from constraint search. If that search hits a limit, CP-SAT attempts to provide the initial timetable. The report identifies each stage that ran.

| Method | Implementation |
| --- | --- |
| Constraint satisfaction | Backtracking with minimum remaining values and forward checking. Tracks occupied periods, distinct meeting days and room pools. |
| Genetic algorithm | Evolves a population of 14 schedules over 18 generations. Inherits start times from two parents, repairs conflicting genes and mutates a subset of children. Keeps two elites. |
| Simulated annealing | Tries 400 moves under geometric cooling. Can accept a higher penalty temporarily and retains the best schedule found. |
| Reinforcement learning | Tabular Q-learning chooses relocation, swap or clustering based on the largest penalty component and search stagnation. Reward is the proposed penalty reduction. Runs 12 episodes of 30 steps with decreasing exploration. The Q-table resets each run. |
| Google OR-Tools CP-SAT | Models legal course starts as Boolean variables. Uses the hybrid result as a hint and minimises the same penalty. Reports whether optimality was proven. |

The solver tracks the best complete plan after each stage. A stage can leave its input unchanged. Every returned stage passes an independent check of session counts, start times, availability and resource conflicts. The heuristic random seed is 42. Parallel CP-SAT search can produce different equally good schedules.

### Rules and limits

- Choose 1–6 days starting Monday and 2–8 fixed teaching periods per day. Up to 80 course rows, 160 meetings and 60 rooms are supported.
- Names identify resources and are case-sensitive. Each class, subject and meeting type combination has one teacher and at most one meeting per day. Use the same spelling for a shared teacher. Check availability again if you rename a teacher.
- A lecture uses one period. A lab uses two periods, aligned to pairs 1–2, 3–4, 5–6 or 7–8. For example, three lab sessions use six periods. The model treats rooms of each type as interchangeable. It does not track seat counts or equipment.
- Hard rules prevent simultaneous bookings of a class, teacher or room. Weekly meeting counts must be met exactly. A time limit without a solution leaves feasibility unknown. Constraint search is limited to 5,000 nodes or 0.65 seconds. CP-SAT has 4 seconds alone, 3 seconds for fallback seeding or 2 seconds for final refinement.
- The penalty adds 4 per internal free class period, 2 per start outside the preferred half-day, and the sum over class-days of `abs(days × daily periods − weekly periods)`. With the previous-time option, each start outside that course's prior set costs 15. Room changes carry no penalty. Keep the week dimensions unchanged when using this option.

## Development

[problem.py](problem.py) defines the data model, resource checks and scoring. [search.py](search.py) contains backtracking and the three improvement methods. [exact.py](exact.py) defines CP-SAT. [planner.py](planner.py) runs the pipeline. [app.py](app.py) serves the interface and accepts JSON at `POST /api/generate`.

See [example.json](static/example.json) for the input format. Period indices start at zero and use `day_index × periods_per_day + period_index`. The optional `method` is one of `hybrid`, `csp`, `genetic`, `anneal`, `learn` or `exact`. Pass a previous response's `schedule` as `previous` to favour its times.

Run the tests with your virtual environment's Python interpreter.

```bash
python -m unittest discover -s tests -v
```

Tests cover all modes, teacher and room conflicts, lab boundaries, rescheduling, time limits, invalid input and a small exhaustive check of the CP-SAT optimum.

[MIT license](LICENSE)
