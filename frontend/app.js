/* SAPP frontend: Presentation layer. Talks to the FastAPI backend over /api. */
"use strict";

const IDLE_LIMIT_MS = 15 * 60 * 1000;   // NFR-5: 15 minutes of inactivity
const REFRESH_EVERY_MS = 5 * 60 * 1000;

let token = sessionStorage.getItem("sapp_token");
let user = JSON.parse(sessionStorage.getItem("sapp_user") || "null");
let lastActivity = Date.now();
let lastRefresh = Date.now();
let activeTab = null;

const $ = (sel) => document.querySelector(sel);
const content = () => $("#content");

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function today() { return new Date().toISOString().slice(0, 10); }

/* ---------- API helper ---------- */
async function api(path, { method = "GET", body, raw = false } = {}) {
  const headers = {};
  if (token) headers["Authorization"] = "Bearer " + token;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch("/api" + path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  if (res.status === 401 && token) { logout("Your session has ended. Please log in again."); throw new Error("session"); }
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const data = await res.json();
      msg = typeof data.detail === "string" ? data.detail : (data.detail || []).map((d) => d.msg).join("; ");
    } catch (_) { /* keep statusText */ }
    throw new Error(msg);
  }
  return raw ? res : res.json();
}

function toast(msg, bad = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast" + (bad ? " bad" : "");
  t.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (t.hidden = true), 3500);
}
const fail = (e) => { if (e.message !== "session") toast(e.message, true); };

async function download(path, filename) {
  try {
    const res = await api(path, { raw: true });
    const url = URL.createObjectURL(await res.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: filename });
    a.click();
    URL.revokeObjectURL(url);
  } catch (e) { fail(e); }
}

/* ---------- small UI helpers ---------- */
function table(headers, rows, numCols = []) {
  if (!rows.length) return '<p class="muted">No records found.</p>';
  const th = headers.map((h, i) => `<th class="${numCols.includes(i) ? "num" : ""}">${esc(h)}</th>`).join("");
  const body = rows.map((r) => "<tr>" + r.map((c, i) =>
    `<td class="${numCols.includes(i) ? "num" : ""}">${c}</td>`).join("") + "</tr>").join("");
  return `<div class="table-wrap"><table><thead><tr>${th}</tr></thead><tbody>${body}</tbody></table></div>`;
}
const badge = (ok, yes, no) => `<span class="badge ${ok ? "ok" : "bad"}">${ok ? yes : no}</span>`;
function pctBar(p, low) {
  return `<div class="bar ${low ? "low" : ""}"><span style="width:${Math.min(100, p)}%"></span></div>`;
}

function openDialog(title, fieldsHtml, onSubmit, submitLabel = "Save") {
  const d = $("#dialog");
  d.innerHTML = `<form method="dialog"><h3>${esc(title)}</h3>${fieldsHtml}
    <div class="error" id="dlg-error"></div>
    <div class="actions"><button type="button" id="dlg-cancel">Cancel</button>
    <button class="primary" type="submit">${esc(submitLabel)}</button></div></form>`;
  d.querySelector("#dlg-cancel").onclick = () => d.close();
  d.querySelector("form").onsubmit = async (ev) => {
    ev.preventDefault();
    const data = Object.fromEntries(new FormData(ev.target).entries());
    try { await onSubmit(data); d.close(); } catch (e) { d.querySelector("#dlg-error").textContent = e.message; }
  };
  d.showModal();
}

/* ---------- login / logout / session ---------- */
$("#login-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  $("#login-error").textContent = "";
  try {
    const data = await api("/auth/login", { method: "POST",
      body: { username: $("#login-user").value, password: $("#login-pass").value } });
    token = data.token; user = data.user;
    sessionStorage.setItem("sapp_token", token);
    sessionStorage.setItem("sapp_user", JSON.stringify(user));
    lastActivity = lastRefresh = Date.now();
    $("#login-pass").value = "";
    showApp();
  } catch (e) { $("#login-error").textContent = e.message; }   // LG-02, LG-04
});

function logout(message) {
  if (token) fetch("/api/auth/logout", { method: "POST", headers: { Authorization: "Bearer " + token } }).catch(() => {});
  token = null; user = null;
  sessionStorage.clear();                       // FR-2: the session is destroyed
  $("#app-view").hidden = true;
  $("#login-view").hidden = false;
  $("#login-error").textContent = message || "";
}
$("#logout-btn").onclick = () => logout();

["click", "keydown", "mousemove", "touchstart"].forEach((ev) =>
  document.addEventListener(ev, () => { lastActivity = Date.now(); }, { passive: true }));

setInterval(async () => {
  if (!token) return;
  if (Date.now() - lastActivity > IDLE_LIMIT_MS) return logout("You were logged out after 15 minutes of inactivity.");
  if (Date.now() - lastRefresh > REFRESH_EVERY_MS && Date.now() - lastActivity < REFRESH_EVERY_MS) {
    try {
      const data = await api("/auth/refresh", { method: "POST" });
      token = data.token; sessionStorage.setItem("sapp_token", token); lastRefresh = Date.now();
    } catch (_) { /* api() already handled a 401 */ }
  }
}, 30 * 1000);

$("#pwd-btn").onclick = () => openDialog("Change password",
  `<label>Old password <input type="password" name="old_password" required></label>
   <label>New password (min 6 characters) <input type="password" name="new_password" minlength="6" required></label>`,
  async (d) => { await api("/auth/change-password", { method: "POST", body: d }); toast("Password changed"); });

/* ---------- app shell ---------- */
const TABS = {
  student: [["overview", "My attendance & marks", studentOverview]],
  teacher: [["attendance", "Mark attendance", teacherAttendance], ["marks", "Enter marks", teacherMarks],
            ["report", "Class report", teacherReport]],
  admin: [["dash", "Dashboard", adminDashboard], ["users", "Users", adminUsers],
          ["courses", "Courses", adminCourses], ["reports", "Reports", adminReports]],
};

function showApp() {
  $("#login-view").hidden = true;
  $("#app-view").hidden = false;
  $("#user-label").textContent = `${user.name} (${user.role})`;
  const tabs = TABS[user.role];
  $("#nav").innerHTML = tabs.map(([id, label]) => `<button data-tab="${id}">${esc(label)}</button>`).join("");
  $("#nav").querySelectorAll("button").forEach((b) => (b.onclick = () => openTab(b.dataset.tab)));
  openTab(tabs[0][0]);
}
function openTab(id) {
  activeTab = id;
  document.querySelectorAll("#nav button").forEach((b) => b.classList.toggle("active", b.dataset.tab === id));
  const fn = TABS[user.role].find((t) => t[0] === id)[2];
  content().innerHTML = '<p class="muted">Loading...</p>';
  Promise.resolve(fn()).catch(fail);
}

/* ====================== STUDENT ====================== */
async function studentOverview() {
  const data = await api("/student/me/overview");
  const alerts = data.alerts.map((a) => `<p>&#9888; ${esc(a)}</p>`).join("");
  const rows = data.courses.map((c) => [
    `<b>${esc(c.code)}</b> ${esc(c.name)}`,
    `${c.attendance.attended} / ${c.attendance.held}`,
    `${c.attendance.percentage}% ${pctBar(c.attendance.percentage, c.attendance.defaulter)}`,
    badge(!c.attendance.defaulter, "OK", "Defaulter"),
    `${c.marks.obtained} / ${c.marks.out_of}`,
    `${c.marks.percentage}%`,
    esc(c.marks.grade),
    `<button data-course="${c.course_id}">View log</button>`]);
  content().innerHTML = `
    ${alerts ? `<div class="alert"><b>Attendance alert</b>${alerts}</div>` : ""}
    <div class="card"><h2>My courses</h2>
    ${table(["Course", "Attended / Held", "Attendance", "Status", "Marks", "Marks %", "Grade", ""], rows)}</div>
    <div id="log"></div>`;
  content().querySelectorAll("button[data-course]").forEach((b) => (b.onclick = async () => {
    try {
      const d = await api(`/student/${user.id}/courses/${b.dataset.course}/attendance`);
      $("#log").innerHTML = `<div class="card"><h3>Attendance log</h3>` +
        table(["Date", "Status"], d.log.map((l) => [esc(l.date), badge(l.status === "P", "Present", "Absent")])) + "</div>";
    } catch (e) { fail(e); }
  }));
}

/* ====================== TEACHER ====================== */
async function courseSelect(id = "course") {
  const courses = await api("/teacher/courses");
  if (!courses.length) { content().innerHTML = '<div class="card">No courses are assigned to you yet.</div>'; return null; }
  return { courses, html: `<label>Course <select id="${id}">${courses.map((c) =>
    `<option value="${c.id}">${esc(c.code)} - ${esc(c.name)} (${c.students} students)</option>`).join("")}</select></label>` };
}

async function teacherAttendance() {
  const sel = await courseSelect(); if (!sel) return;
  content().innerHTML = `<div class="card"><h2>Mark attendance</h2>
    <div class="row">${sel.html}<label>Class date <input type="date" id="adate" value="${today()}" max="${today()}"></label>
    <button class="primary" id="load">Load student list</button></div><div id="sheet"></div></div>`;
  $("#load").onclick = async () => {
    try {
      const d = await api(`/teacher/courses/${$("#course").value}/attendance?class_date=${$("#adate").value}`);
      if (!d.students.length) { $("#sheet").innerHTML = '<p class="muted">No students enrolled in this course.</p>'; return; }   // AT-07
      const rows = d.students.map((s) => [esc(s.roll_no), esc(s.name),
        `<div class="pa" data-id="${s.id}" data-status="${s.status}"><button data-v="P">P</button><button data-v="A">A</button></div>`]);
      $("#sheet").innerHTML = (d.already_marked ? '<p class="muted">Attendance already exists for this date. Saving will update it.</p>' : "") +
        (d.editable ? "" : '<p class="error">This date is outside the 7-day edit window.</p>') +
        table(["Roll no", "Name", "Present / Absent"], rows) +
        `<p><button id="allp">All present</button> <button class="primary" id="save" ${d.editable ? "" : "disabled"}>Save attendance</button></p>`;
      const paint = (el) => el.querySelectorAll("button").forEach((b) =>
        (b.className = b.dataset.v === el.dataset.status ? "on-" + b.dataset.v.toLowerCase() : ""));
      $("#sheet").querySelectorAll(".pa").forEach((el) => {
        paint(el);
        el.querySelectorAll("button").forEach((b) => (b.onclick = () => { el.dataset.status = b.dataset.v; paint(el); }));
      });
      $("#allp").onclick = () => $("#sheet").querySelectorAll(".pa").forEach((el) => { el.dataset.status = "P"; paint(el); });
      $("#save").onclick = async () => {
        const entries = {};
        $("#sheet").querySelectorAll(".pa").forEach((el) => (entries[el.dataset.id] = el.dataset.status));
        try {
          await api(`/teacher/courses/${$("#course").value}/attendance`, { method: "POST",
            body: { class_date: $("#adate").value, entries } });
          toast("Attendance saved");
        } catch (e) { fail(e); }
      };
    } catch (e) { fail(e); }
  };
}

async function teacherMarks() {
  const sel = await courseSelect(); if (!sel) return;
  content().innerHTML = `<div class="card"><h2>Enter marks</h2>
    <div class="row">${sel.html}<button id="newa">New assessment</button></div>
    <div class="row"><label>Assessment <select id="assess"></select></label>
    <button class="primary" id="loadm">Load marks sheet</button></div><div id="msheet"></div></div>`;
  const loadAssessments = async () => {
    const list = await api(`/teacher/courses/${$("#course").value}/assessments`);
    $("#assess").innerHTML = list.length ? list.map((a) =>
      `<option value="${a.id}">${esc(a.name)} (max ${a.max_marks})</option>`).join("") : '<option value="">No assessments yet</option>';
    $("#msheet").innerHTML = "";
  };
  $("#course").onchange = () => loadAssessments().catch(fail);
  await loadAssessments();
  $("#newa").onclick = () => openDialog("New assessment",
    `<label>Name <input name="name" placeholder="Quiz 2" required></label>
     <label>Type <select name="type"><option>quiz</option><option>mid-term</option><option>assignment</option><option>end-term</option></select></label>
     <label>Maximum marks <input name="max_marks" type="number" min="1" step="any" required></label>
     <label>Weightage % <input name="weightage" type="number" min="0" max="100" value="0"></label>`,
    async (d) => {
      await api(`/teacher/courses/${$("#course").value}/assessments`, { method: "POST",
        body: { ...d, max_marks: Number(d.max_marks), weightage: Number(d.weightage || 0) } });
      await loadAssessments(); toast("Assessment created");
    }, "Create");
  $("#loadm").onclick = async () => {
    if (!$("#assess").value) return toast("Create an assessment first", true);
    try {
      const d = await api(`/teacher/assessments/${$("#assess").value}/marks`);
      const rows = d.students.map((s) => [esc(s.roll_no), esc(s.name),
        `<input data-id="${s.id}" type="number" step="any" value="${s.marks ?? ""}" style="width:90px"> / ${d.max_marks}`]);
      $("#msheet").innerHTML = table(["Roll no", "Name", "Marks"], rows) +
        '<p><button class="primary" id="savem">Save marks</button></p>';
      $("#savem").onclick = async () => {
        const entries = {};
        $("#msheet").querySelectorAll("input").forEach((i) => { if (i.value !== "") entries[i.dataset.id] = Number(i.value); });
        try {
          await api(`/teacher/assessments/${$("#assess").value}/marks`, { method: "POST", body: { entries } });
          toast("Marks saved");
        } catch (e) { fail(e); }   // BR-3: marks above the maximum are rejected
      };
    } catch (e) { fail(e); }
  };
}

function reportTable(rows) {
  return table(["Roll no", "Name", "Attended", "Held", "Attendance %", "Status", "Marks %", "Grade"],
    rows.map((r) => [esc(r.roll_no), esc(r.name), r.attended, r.held, r.attendance_pct + "%",
      badge(!r.defaulter, "OK", "Defaulter"), r.marks_pct + "%", esc(r.grade)]), [2, 3, 4, 6]);
}

async function teacherReport() {
  const sel = await courseSelect(); if (!sel) return;
  content().innerHTML = `<div class="card"><h2>Class report</h2>
    <div class="row">${sel.html}<button class="primary" id="show">Show report</button>
    <button id="csv">Export CSV</button><button id="pdf">Export PDF</button></div><div id="rep"></div></div>`;
  const show = async () => {
    const d = await api(`/teacher/courses/${$("#course").value}/report`);
    $("#rep").innerHTML = reportTable(d.rows);
  };
  $("#show").onclick = () => show().catch(fail);
  $("#csv").onclick = () => download(`/reports/export/${$("#course").value}?fmt=csv`, "report.csv");
  $("#pdf").onclick = () => download(`/reports/export/${$("#course").value}?fmt=pdf`, "report.pdf");
  show().catch(fail);
}

/* ====================== ADMIN ====================== */
async function adminDashboard() {
  const s = await api("/admin/stats");
  const box = (n, l) => `<div class="stat"><b>${n}</b>${l}</div>`;
  content().innerHTML = `<div class="stats">${box(s.students, "Active students")}${box(s.teachers, "Active teachers")}
    ${box(s.courses, "Active courses")}${box(s.attendance_records, "Attendance records")}
    ${box(s.defaulters, "Defaulter entries (below 75%)")}</div>
    <div class="card"><h3>Course summary</h3><div id="cw"></div></div>`;
  const cw = await api("/reports/course-wise");
  $("#cw").innerHTML = table(["Course", "Teacher", "Students", "Classes held", "Avg attendance", "Avg marks", "Defaulters"],
    cw.map((c) => [`<b>${esc(c.code)}</b> ${esc(c.name)}`, esc(c.teacher || "-"), c.students, c.classes_held,
      c.avg_attendance + "%", c.avg_marks + "%", c.defaulters]), [2, 3, 4, 5, 6]);
}

async function adminUsers() {
  const users = await api("/admin/users");
  const rows = users.map((u) => [esc(u.username), esc(u.name), esc(u.role),
    esc(u.roll_no || u.employee_id || "-"), badge(u.active, "Active", "Inactive"),
    u.active ? `<button class="danger" data-off="${u.id}">Deactivate</button>` : `<button data-on="${u.id}">Activate</button>`]);
  content().innerHTML = `<div class="card"><div class="row"><h2 style="margin:0;flex:1">Users</h2>
    <button class="primary" id="adduser">Add user</button></div>
    ${table(["Username", "Name", "Role", "Roll / Emp. ID", "Status", ""], rows)}</div>`;
  content().querySelectorAll("[data-off]").forEach((b) => (b.onclick = async () => {
    try { await api(`/admin/users/${b.dataset.off}`, { method: "DELETE" }); adminUsers().catch(fail); } catch (e) { fail(e); }
  }));
  content().querySelectorAll("[data-on]").forEach((b) => (b.onclick = async () => {
    try { await api(`/admin/users/${b.dataset.on}`, { method: "PUT", body: { active: true } }); adminUsers().catch(fail); } catch (e) { fail(e); }
  }));
  $("#adduser").onclick = () => openDialog("Add user",
    `<label>Role <select name="role"><option>student</option><option>teacher</option><option>admin</option></select></label>
     <label>Username <input name="username" minlength="3" required></label>
     <label>Full name <input name="name" required></label>
     <label>Email <input name="email" type="email"></label>
     <label>Password (min 6) <input name="password" type="password" minlength="6" required></label>
     <label>Roll no (students) <input name="roll_no"></label>
     <label>Semester (students) <input name="semester" type="number" min="1" max="12"></label>
     <label>Employee ID (teachers) <input name="employee_id"></label>
     <label>Department (teachers) <input name="department"></label>`,
    async (d) => {
      const body = {};
      for (const [k, v] of Object.entries(d)) if (v !== "") body[k] = k === "semester" ? Number(v) : v;
      await api("/admin/users", { method: "POST", body }); toast("User created"); adminUsers().catch(fail);
    }, "Create");
}

async function adminCourses() {
  const [courses, teachers] = await Promise.all([api("/admin/courses"), api("/admin/users?role=teacher")]);
  const rows = courses.map((c) => [`<b>${esc(c.code)}</b>`, esc(c.name), c.credits, esc(c.teacher_name || "Not assigned"),
    c.students, badge(c.active, "Active", "Inactive"),
    `<button data-assign="${c.id}">Assign teacher</button> <button data-enroll="${c.id}">Enroll students</button>`]);
  content().innerHTML = `<div class="card"><div class="row"><h2 style="margin:0;flex:1">Courses</h2>
    <button class="primary" id="addcourse">Add course</button></div>
    ${table(["Code", "Name", "Credits", "Teacher", "Students", "Status", ""], rows, [2, 4])}</div>`;
  const tOptions = teachers.filter((t) => t.active).map((t) => `<option value="${t.id}">${esc(t.name)}</option>`).join("");
  $("#addcourse").onclick = () => openDialog("Add course",
    `<label>Code <input name="code" required></label><label>Name <input name="name" required></label>
     <label>Credits <input name="credits" type="number" min="1" max="10" value="3"></label>
     <label>Semester <input name="semester" type="number" min="1" max="12"></label>
     <label>Teacher <select name="teacher_id"><option value="">Not assigned</option>${tOptions}</select></label>`,
    async (d) => {
      const body = { code: d.code, name: d.name, credits: Number(d.credits || 3) };
      if (d.semester) body.semester = Number(d.semester);
      if (d.teacher_id) body.teacher_id = Number(d.teacher_id);
      await api("/admin/courses", { method: "POST", body }); adminCourses().catch(fail);
    }, "Create");
  content().querySelectorAll("[data-assign]").forEach((b) => (b.onclick = () => openDialog("Assign teacher",
    `<label>Teacher <select name="teacher_id" required>${tOptions}</select></label>`,
    async (d) => { await api(`/admin/courses/${b.dataset.assign}`, { method: "PUT", body: { teacher_id: Number(d.teacher_id) } });
      adminCourses().catch(fail); })));
  content().querySelectorAll("[data-enroll]").forEach((b) => (b.onclick = async () => {
    const cid = b.dataset.enroll;
    const [all, current] = await Promise.all([api("/admin/users?role=student"), api(`/admin/courses/${cid}/students`)]);
    const have = new Set(current.map((s) => s.id));
    const options = all.filter((s) => s.active && !have.has(s.id))
      .map((s) => `<option value="${s.id}">${esc(s.roll_no || "")} ${esc(s.name)}</option>`).join("");
    openDialog("Enroll students (hold Ctrl to pick several)",
      `<p class="muted">Already enrolled: ${current.length}</p>
       <select name="students" multiple size="8" style="width:100%">${options}</select>`,
      async () => {
        const ids = [...$("#dialog select").selectedOptions].map((o) => Number(o.value));
        if (!ids.length) throw new Error("Select at least one student");
        await api(`/admin/courses/${cid}/students`, { method: "POST", body: { student_ids: ids } });
        toast("Students enrolled"); adminCourses().catch(fail);
      }, "Enroll");
  }));
}

async function adminReports() {
  const courses = await api("/admin/courses");
  content().innerHTML = `<div class="card"><h2>Reports</h2>
    <div class="row"><button class="primary" data-r="course-wise">Course-wise</button>
    <button data-r="class-wise">Class-wise (by semester)</button>
    <button data-r="defaulters">Defaulter list</button></div>
    <div class="row"><label>Export a course<select id="xc">${courses.map((c) =>
      `<option value="${c.id}">${esc(c.code)} - ${esc(c.name)}</option>`).join("")}</select></label>
    <button id="xcsv">CSV</button><button id="xpdf">PDF</button></div><div id="rep"></div></div>`;
  $("#xcsv").onclick = () => download(`/reports/export/${$("#xc").value}?fmt=csv`, "report.csv");
  $("#xpdf").onclick = () => download(`/reports/export/${$("#xc").value}?fmt=pdf`, "report.pdf");
  const show = async (kind) => {
    const d = await api("/reports/" + kind);
    if (kind === "course-wise") $("#rep").innerHTML = table(["Course", "Teacher", "Students", "Classes", "Avg attendance", "Avg marks", "Defaulters"],
      d.map((c) => [esc(c.code), esc(c.teacher || "-"), c.students, c.classes_held, c.avg_attendance + "%", c.avg_marks + "%", c.defaulters]), [2, 3, 4, 5, 6]);
    else if (kind === "class-wise") $("#rep").innerHTML = table(["Semester", "Records", "Avg attendance", "Avg marks", "Defaulters"],
      d.map((c) => [esc(c.semester ?? "-"), c.records, c.avg_attendance + "%", c.avg_marks + "%", c.defaulters]), [1, 2, 3, 4]);
    else $("#rep").innerHTML = table(["Course", "Roll no", "Name", "Attended", "Held", "Attendance %"],
      d.map((r) => [esc(r.course), esc(r.roll_no), esc(r.name), r.attended, r.held, `<span class="badge bad">${r.attendance_pct}%</span>`]), [3, 4]);
  };
  content().querySelectorAll("[data-r]").forEach((b) => (b.onclick = () => show(b.dataset.r).catch(fail)));
  show("course-wise").catch(fail);
}

/* ---------- start ---------- */
if (token && user) {
  api("/auth/me").then(() => showApp()).catch(() => logout());   // resume only if the token is still valid
} else {
  $("#login-view").hidden = false;
}
