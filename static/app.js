"use strict";
const $ = (id) => document.getElementById(id);
const esc = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const paths = {
  calendar: "M4 5h16v16H4z M8 3v4m8-4v4M4 10h16M9 14h1m4 0h1m-6 3h1",
  settings: "M3 7h4m4 0h10M3 17h10m4 0h4M7 5h4v4H7zm6 10h4v4h-4z",
  chart: "M4 20V9m7 11V4m7 16v-7",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  play: "M5 3l15 9-15 9z",
  plus: "M12 5v14M5 12h14",
  delete: "M5 6h14M9 6V3h6v3M7 7l1 14h8l1-14M10 10v7m4-7v7",
  check: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M7 12l3 3 7-7",
};
const icon = (n) =>
  `<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[n]}"/></svg>`;
document
  .querySelectorAll("[data-icon]")
  .forEach((b) => b.insertAdjacentHTML("afterbegin", icon(b.dataset.icon)));
const days = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
];
const times = [
  ["9:30", "10:20"],
  ["10:20", "11:10"],
  ["11:30", "12:20"],
  ["12:20", "13:10"],
  ["14:00", "14:50"],
  ["14:50", "15:40"],
  ["15:40", "16:30"],
  ["16:30", "17:20"],
];
const colors = [
  ["#e4efef", "#185959", "#54a59b"],
  ["#eae8fb", "#48388b", "#9283da"],
  ["#ffebdd", "#864316", "#e49553"],
  ["#e4efff", "#234f92", "#729ee0"],
  ["#f9e6ef", "#843956", "#d882a4"],
  ["#f9f2d5", "#755611", "#c9ad41"],
  ["#def2e3", "#245d3a", "#66b481"],
  ["#ede7f4", "#664281", "#a480be"],
];
const options = (list, selected) =>
  list
    .map(
      (v) => `<option ${v === selected ? "selected" : ""}>${esc(v)}</option>`,
    )
    .join("");
const range = (n) => Array.from({ length: n }, (_, i) => i);
const unique = (a) => [...new Set(a)];
let draft,
  last,
  example,
  view = "group",
  running = false;
const storageKey = "slotwise.v1";
function persist() {
  try {
    localStorage.setItem(
      storageKey,
      JSON.stringify({
        draft,
        last,
        method: $("method").value,
        stable: $("stable").checked,
      }),
    );
    $("saved").textContent = "Saved in this browser";
  } catch {
    $("saved").textContent = "Browser storage unavailable";
  }
}
function page(name) {
  const titles = {
    week: "Weekly timetable",
    setup: "Planner setup",
    report: "Solver report",
  };
  for (const k of Object.keys(titles)) $(k).hidden = k !== name;
  document
    .querySelectorAll("[data-page]")
    .forEach((b) => b.classList.toggle("active", b.dataset.page === name));
  $("heading").textContent = titles[name];
}
document
  .querySelectorAll("[data-page]")
  .forEach((b) => (b.onclick = () => page(b.dataset.page)));
function status() {
  if (running)
    $("status").textContent =
      "Searching for a complete, conflict-free timetable…";
  else if (last)
    $("status").innerHTML =
      `<span class="success">${icon("check")} No conflicts</span> ${last.result.schedule.length} sessions across ${unique(last.input.courses.map((c) => c.group)).length} classes · ${esc(last.label)} · ${last.result.elapsed}s`;
  else $("status").textContent = "Set up your courses and generate a week.";
  const stale = last && JSON.stringify(last.input) !== JSON.stringify(draft);
  $("notice").hidden = !stale;
  $("notice").textContent =
    "You have changed the setup. The timetable, report and export still show the last successful run.";
  $("export").disabled = !last;
}
function changed() {
  persist();
  status();
}
function renderSetup() {
  $("days").innerHTML = options([1, 2, 3, 4, 5, 6], draft.days);
  $("periods").innerHTML = options([2, 3, 4, 5, 6, 7, 8], draft.periods);
  $("lecture").value = draft.rooms.Lecture.join(", ");
  $("lab").value = draft.rooms.Lab.join(", ");
  renderRows();
  renderPeople();
}
for (const key of ["days", "periods"]) {
  $(key).onchange = () => {
    const old = draft.periods;
    draft[key] = Number($(key).value);
    draft.blocked = draft.blocked.flatMap(({ teacher, slot }) => {
      const d = Math.floor(slot / old),
        p = slot % old;
      return d < draft.days && p < draft.periods
        ? [{ teacher, slot: d * draft.periods + p }]
        : [];
    });
    renderBlocks();
    changed();
  };
}
for (const [id, kind] of [
  ["lecture", "Lecture"],
  ["lab", "Lab"],
]) {
  $(id).oninput = () => {
    draft.rooms[kind] = $(id)
      .value.split(",")
      .map((v) => v.trim())
      .filter(Boolean);
    changed();
  };
}
function renderRows() {
  $("courses").innerHTML = draft.courses
    .map((c, i) => {
      const field = (key, label, choices) => {
        const attrs = `aria-label="${label} ${i + 1}" data-key="${key}"`;
        if (choices)
          return `<td><select ${attrs}>${options(choices, c[key])}</select></td>`;
        return `<td><input ${attrs} ${key === "sessions" ? 'type="number" min="1" max="6"' : 'maxlength="60"'} value="${esc(c[key])}"></td>`;
      };
      return `<tr data-i="${i}">${field("group", "Class")}${field("title", "Subject")}${field("teacher", "Teacher")}${field("kind", "Type", ["Lecture", "Lab"])}${field("sessions", "Sessions")}${field("preference", "Preference", ["Any", "Early", "Late"])}<td><button class="remove" aria-label="Delete course ${i + 1}">${icon("delete")}</button></td></tr>`;
    })
    .join("");
}
$("courses").oninput = (e) => {
  const k = e.target.dataset.key,
    i = e.target.closest("tr").dataset.i;
  draft.courses[i][k] =
    k === "sessions" ? Number(e.target.value) : e.target.value;
  if (k === "teacher") renderPeople();
  changed();
};
$("courses").onclick = (e) => {
  if (!e.target.closest(".remove")) return;
  draft.courses.splice(Number(e.target.closest("tr").dataset.i), 1);
  renderRows();
  renderPeople();
  changed();
};
$("add").onclick = $("append").onclick = () => {
  draft.courses.push({
    group: draft.courses.at(-1)?.group || "",
    title: "",
    teacher: "",
    kind: "Lecture",
    sessions: 1,
    preference: "Any",
  });
  renderRows();
  changed();
  $("courses").lastElementChild.querySelector("input").focus();
};
$("reset").onclick = () => {
  if (!confirm("Clear courses, rooms, blocked times and the last timetable?"))
    return;
  draft = {
    days: 5,
    periods: 6,
    rooms: { Lecture: [], Lab: [] },
    courses: [],
    blocked: [],
  };
  last = null;
  $("stable").checked = false;
  $("error").hidden = true;
  renderSetup();
  render();
  changed();
  $("lecture").focus();
};
$("sample").onclick = () => {
  if (
    !confirm("Replace your current setup with the example courses and rooms?")
  )
    return;
  draft = structuredClone(example);
  $("stable").checked = false;
  renderSetup();
  changed();
};
$("person").onchange = renderBlocks;
function people() {
  return unique(draft.courses.map((c) => c.teacher.trim()).filter(Boolean));
}
function renderPeople() {
  $("person").innerHTML = options(people(), $("person").value);
  renderBlocks();
}
function renderBlocks() {
  const who = $("person").value;
  $("blocks").innerHTML = !who
    ? "Add a teacher to a course first."
    : `<table class="availability"><thead><tr><th>Day</th>${times
        .slice(0, draft.periods)
        .map((t) => `<th>${t[0]}</th>`)
        .join("")}</tr></thead><tbody>${range(draft.days)
        .map(
          (d) =>
            `<tr><th>${days[d]}</th>${range(draft.periods)
              .map((j) => {
                const s = d * draft.periods + j;
                const busy = draft.blocked.some(
                  (b) => b.teacher === who && b.slot === s,
                );
                return `<td><button data-slot="${s}" aria-label="${days[d]} ${times[j][0]} unavailable" aria-pressed="${busy}">${busy ? "Blocked" : "Free"}</button></td>`;
              })
              .join("")}</tr>`,
        )
        .join("")}</tbody></table>`;
}
$("blocks").onclick = (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const teacher = $("person").value,
    slot = Number(b.dataset.slot);
  if (b.getAttribute("aria-pressed") === "true")
    draft.blocked = draft.blocked.filter(
      (v) => v.slot !== slot || v.teacher !== teacher,
    );
  else draft.blocked.push({ teacher, slot });
  renderBlocks();
  changed();
};
function render() {
  $("board").hidden = !last;
  $("empty").hidden = !!last;
  $("report").innerHTML =
    '<div class="panel empty">Generate a timetable to compare solver stages.</div>';
  if (!last) return;
  const { schedule, stages, cost, breakdown } = last.result;
  $("resource").innerHTML = options(
    unique(schedule.map((row) => row[view])).sort(),
    $("resource").value,
  );
  renderGrid();
  const names = {
    gaps: "Class gaps",
    balance: "Daily imbalance",
    preferences: "Time preferences",
    changes: "Time changes",
  };
  $("report").innerHTML =
    `<div class="panel section"><h2>${esc(last.label)}</h2>
  <p>Each row shows the best timetable retained at that stage. Lower penalty is better. All returned schedules pass the same conflict checks.</p>
  ${stages.map((s) => `<div class="stage"><strong>${esc(s.name)}</strong><span>${esc(s.note)}</span><b>${s.cost ?? "—"}</b></div>`).join("")}</div>
  <div class="panel section"><h2>Final penalty · ${cost}</h2><div class="fields metrics">${Object.entries(
    breakdown,
  )
    .map(
      ([k, v]) => `<div class="metric">${names[k]}<strong>${v}</strong></div>`,
    )
    .join("")}</div>
  <p>Each gap costs 4 points per empty period between classes. Daily imbalance measures how far each class is from an even teaching load, scaled by the number of days. A missed preference costs 2 points. With rescheduling enabled, each new start time for an existing course costs 15 points.</p></div>`;
}
function renderGrid() {
  const { days: n, periods, courses, blocked } = last.input;
  const selected = $("resource").value;
  const entries = last.result.schedule.filter((r) => r[view] === selected);
  const total = entries.reduce((sum, r) => sum + r.length, 0);
  $("summary").innerHTML =
    `<span><b>${entries.length}</b> sessions</span><i></i><span><b>${total}</b> periods</span><i></i><span><b>${entries.filter((r) => r.kind === "Lab").length}</b> labs</span>`;
  const titles = unique(courses.map((c) => c.title.trim()));
  function cell(s) {
    const r = entries.find((r) => r.slot <= s && r.slot + r.length > s);
    if (!r) {
      const busy =
        view === "teacher" &&
        blocked.some((v) => v.teacher === selected && v.slot === s);
      return `<td class="free">${busy ? "Unavailable" : "Free"}</td>`;
    }
    if (r.slot !== s) return "";
    const info = ["group", "teacher", "room"]
      .filter((k) => k !== view)
      .map((k) => esc(r[k]));
    const [bg, fg, bar] = colors[titles.indexOf(r.title) % colors.length];
    return `<td rowspan="${r.length}"><div class="lesson" style="--bg:${bg};--fg:${fg};--bar:${bar}"><strong>${esc(r.title)}</strong><small>${info.join(" · ")}</small>${r.length === 2 ? "<small>Lab · 2 periods</small>" : ""}</div></td>`;
  }
  $("grid").innerHTML =
    `<table style="min-width:${115 + n * 144}px"><thead><tr><th>Time</th>${days
      .slice(0, n)
      .map((d) => `<th>${d}</th>`)
      .join("")}</tr></thead><tbody>${range(periods)
      .map((j) => {
        const pause =
          j === 2
            ? "Tea break · 11:10 – 11:30"
            : j === 4
              ? "Lunch · 13:10 – 14:00"
              : "";
        return (
          (pause
            ? `<tr><td class="break" colspan="${n + 1}"><span>${pause}</span></td></tr>`
            : "") +
          `<tr><th>${times[j][0]}<span>${times[j][1]}</span></th>${range(n)
            .map((d) => cell(d * periods + j))
            .join("")}</tr>`
        );
      })
      .join("")}</tbody></table>`;
}
$("resource").onchange = renderGrid;
document.querySelectorAll("[data-view]").forEach(
  (b) =>
    (b.onclick = () => {
      view = b.dataset.view;
      document
        .querySelectorAll("[data-view]")
        .forEach((btn) => btn.classList.toggle("active", btn === b));
      render();
    }),
);
$("method").onchange = $("stable").onchange = persist;
async function generate() {
  if (running || !draft) return;
  running = true;
  $("generate").disabled = true;
  $("error").hidden = true;
  status();
  try {
    const input = structuredClone(draft);
    const payload = {
      ...input,
      blocked: input.blocked.filter((b) => people().includes(b.teacher)),
      method: $("method").value,
    };
    const label = $("method").selectedOptions[0].textContent;
    if ($("stable").checked && last) {
      if (
        last.input.days !== input.days ||
        last.input.periods !== input.periods
      )
        throw Error(
          "Turn off the previous-time preference before changing the week dimensions.",
        );
      payload.previous = last.result.schedule;
    }
    const res = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.headers.get("content-type")?.includes("application/json"))
      throw Error("The planner could not run. Check the local server.");
    const result = await res.json();
    if (!res.ok) throw Error(result.error);
    last = { input, label, result };
    persist();
    render();
    page("week");
    window.scrollTo(0, 0);
  } catch (e) {
    $("error").hidden = false;
    $("error").textContent = e.message;
    window.scrollTo(0, 0);
  } finally {
    running = false;
    $("generate").disabled = false;
    status();
  }
}
$("generate").onclick = generate;
$("export").onclick = () => {
  if (!last) return;
  const p = last.input.periods;
  const rows = [
    ["Class", "Subject", "Teacher", "Type", "Room", "Day", "Start", "End"],
    ...last.result.schedule.map((r) => [
      r.group,
      r.title,
      r.teacher,
      r.kind,
      r.room,
      days[Math.floor(r.slot / p)],
      times[r.slot % p][0],
      times[(r.slot % p) + r.length - 1][1],
    ]),
  ];
  const csv = rows
    .map((row) =>
      row
        .map(
          (v) =>
            '"' +
            (/^[=+@\-\t\r]/.test(v) ? "'" : "") +
            v.replaceAll('"', '""') +
            '"',
        )
        .join(","),
    )
    .join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8" }),
  );
  a.download = "weekly-timetable.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
async function init() {
  example = await (await fetch("/static/example.json")).json();
  let saved;
  try {
    saved = JSON.parse(localStorage.getItem(storageKey));
  } catch {}
  draft = saved?.draft || structuredClone(example);
  last = saved?.last;
  $("method").value = saved?.method || "hybrid";
  $("stable").checked = saved?.stable || false;
  renderSetup();
  render();
  status();
  if (!saved) await generate();
}
init().catch((e) => {
  $("error").hidden = false;
  $("error").textContent = "Unable to load workspace. " + e.message;
});
