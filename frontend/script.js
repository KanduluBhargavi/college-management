/* ═══════════════════════════════════════════
   EduNexus — script.js  (API-connected)
   All data comes from FastAPI + PostgreSQL
═══════════════════════════════════════════ */

const API = 'http://localhost:8000';

// ─────────────────────────────────────────
// HTTP HELPER  — wraps fetch with auth header
// ─────────────────────────────────────────
async function apiFetch(path, options = {}) {
  const token = localStorage.getItem('edunexus_token');
  const headers = { 'Content-Type': 'application/json', ...options.headers };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`${API}${path}`, { ...options, headers });

  if (res.status === 401) {
    logoutCleanup();
    showToast('Session expired. Please log in again.', 'error');
    throw new Error('Unauthorized');
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data.detail || `Error ${res.status}`;
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
  }
  return data;
}

// ─────────────────────────────────────────
// STATE
// ─────────────────────────────────────────
let currentUser = null;
let currentView = 'overview';
let currentScheduleDay = 'Mon';
let dashboardData = {};

// ─────────────────────────────────────────
// UTILITY
// ─────────────────────────────────────────
function $(id) { return document.getElementById(id); }

function showToast(message, type = 'info') {
  const icons = { success: '✅', error: '❌', info: 'ℹ️' };
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span class="toast-icon">${icons[type]}</span><span>${message}</span>`;
  $('toast-container').appendChild(toast);
  setTimeout(() => toast.remove(), 3500);
}

function setLoading(btn, loading) {
  const text = btn.querySelector('.btn-text');
  const spinner = btn.querySelector('.spinner');
  btn.disabled = loading;
  text.style.opacity = loading ? '0' : '1';
  spinner.classList.toggle('hidden', !loading);
}

function clearErrors(form) {
  form.querySelectorAll('.field-error').forEach(el => el.textContent = '');
  form.querySelectorAll('input').forEach(el => el.classList.remove('error'));
}

function setError(input, msg) {
  input.classList.add('error');
  const err = input.closest('.field')?.querySelector('.field-error');
  if (err) err.textContent = msg;
}

function getGreeting() {
  const h = new Date().getHours();
  if (h < 12) return 'Good morning';
  if (h < 17) return 'Good afternoon';
  return 'Good evening';
}

function getInitials(name = '') {
  return name.split(' ').map(w => w[0]).join('').slice(0, 2).toUpperCase();
}

function formatDate(isoStr) {
  if (!isoStr) return '—';
  return new Date(isoStr).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

function gradeColor(letter) {
  if (!letter || letter === '—' || letter === 'N/A') return 'C';
  return letter[0];
}

// ─────────────────────────────────────────
// AUTH: TAB SWITCHING
// ─────────────────────────────────────────
document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    const tab = btn.dataset.tab;
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.auth-form').forEach(f => f.classList.remove('active'));
    btn.classList.add('active');
    $(`${tab}-form`).classList.add('active');
    document.querySelector('.tab-indicator').classList.toggle('right', tab === 'register');
  });
});

document.querySelectorAll('.toggle-pw').forEach(btn => {
  btn.addEventListener('click', () => {
    const input = btn.previousElementSibling;
    input.type = input.type === 'password' ? 'text' : 'password';
  });
});

// ─────────────────────────────────────────
// AUTH: LOGIN
// ─────────────────────────────────────────
$('login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const form = e.target;
  clearErrors(form);
  const email    = $('login-email').value.trim();
  const password = $('login-password').value;
  let valid = true;

  if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    setError($('login-email'), 'Enter a valid email address.');
    valid = false;
  }
  if (!password) {
    setError($('login-password'), 'Password is required.');
    valid = false;
  }
  if (!valid) return;

  const btn = form.querySelector('.btn-primary');
  setLoading(btn, true);
  try {
    const data = await apiFetch('/login', {
      method: 'POST',
      body: JSON.stringify({ email, password })
    });
    handleLoginSuccess(data);
  } catch (err) {
    showToast(err.message || 'Login failed', 'error');
  } finally {
    setLoading(btn, false);
  }
});

// ─────────────────────────────────────────
// AUTH: REGISTER
// ─────────────────────────────────────────
$('register-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const form = e.target;
  clearErrors(form);
  const full_name = $('reg-name').value.trim();
  const email     = $('reg-email').value.trim();
  const password  = $('reg-password').value;
  const role      = form.querySelector('input[name="role"]:checked')?.value || 'student';
  let valid = true;

  if (!full_name || full_name.length < 2) { setError($('reg-name'), 'Full name is required.'); valid = false; }
  if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { setError($('reg-email'), 'Enter a valid email.'); valid = false; }
  if (!password || password.length < 8) { setError($('reg-password'), 'Min. 8 characters required.'); valid = false; }
  if (!valid) return;

  const btn = form.querySelector('.btn-primary');
  setLoading(btn, true);
  try {
    const data = await apiFetch('/register', {
      method: 'POST',
      body: JSON.stringify({ full_name, email, password, role })
    });
    showToast(`Welcome, ${full_name}! Account created.`, 'success');
    handleLoginSuccess(data);
  } catch (err) {
    showToast(err.message || 'Registration failed', 'error');
  } finally {
    setLoading(btn, false);
  }
});

// ─────────────────────────────────────────
// AUTH: SUCCESS
// ─────────────────────────────────────────
function handleLoginSuccess(data) {
  localStorage.setItem('edunexus_token', data.access_token);
  localStorage.setItem('edunexus_user', JSON.stringify(data.user));
  currentUser = data.user;
  bootstrapDashboard();
}

// ─────────────────────────────────────────
// LOGOUT
// ─────────────────────────────────────────
function logoutCleanup() {
  localStorage.removeItem('edunexus_token');
  localStorage.removeItem('edunexus_user');
  currentUser = null;
  dashboardData = {};
  $('auth-page').classList.add('active');
  $('dashboard-page').classList.remove('active');
  // Force hide dashboard, force show auth
  $('dashboard-page').style.display = 'none';
  $('auth-page').style.display = '';
}

$('logout-btn').addEventListener('click', () => {
  logoutCleanup();
  showToast('Logged out successfully.', 'info');
});

// ─────────────────────────────────────────
// BOOTSTRAP DASHBOARD
// ─────────────────────────────────────────
async function bootstrapDashboard() {
  // Safety check — never run without a valid token
  if (!localStorage.getItem('edunexus_token') || !localStorage.getItem('edunexus_user')) {
    logoutCleanup();
    return;
  }
  const { full_name, role } = currentUser;
  const initials = getInitials(full_name);

  [$('sidebar-avatar'), $('top-avatar')].forEach(el => el.textContent = initials);
  $('sidebar-name').textContent = full_name;
  $('sidebar-role').textContent = role;
  $('top-name').textContent = full_name;
  $('greeting-text').textContent = `${getGreeting()}, ${full_name.split(' ')[0]} 👋`;

  document.querySelector('.student-nav').style.display = role === 'student' ? '' : 'none';
  document.querySelector('.teacher-nav').style.display = role === 'teacher' ? '' : 'none';
  document.querySelector('.admin-nav').style.display   = role === 'admin'   ? '' : 'none';

  $('auth-page').classList.remove('active');
  $('dashboard-page').classList.add('active');

  navigateTo('overview');
  await fetchAndRenderOverview();
}

// ─────────────────────────────────────────
// FETCH: OVERVIEW
// ─────────────────────────────────────────
async function fetchAndRenderOverview() {
  const role = currentUser.role;
  const endpoints = { student: '/student/dashboard', teacher: '/teacher/dashboard', admin: '/admin/dashboard' };
  try {
    const data = await apiFetch(endpoints[role]);
    dashboardData.overview = data;
    if (role === 'student') renderStudentOverview(data);
    if (role === 'teacher') renderTeacherOverview(data);
    if (role === 'admin')   renderAdminOverview(data);
  } catch (err) {
    showToast('Failed to load dashboard: ' + err.message, 'error');
  }
}

// ── Student Overview ─────────────────────
function renderStudentOverview(data) {
  const profile = data.profile || {};
  const ICONS = {
    attendance: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M9 11l3 3L22 4M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/></svg>`,
    gpa:        `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 2l2.4 7.4H22l-6.2 4.5 2.4 7.4L12 17 5.8 21.3l2.4-7.4L2 9.4h7.6z"/></svg>`,
    credits:    `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 3L2 8l10 5 10-5-10-5zM2 16l10 5 10-5M2 12l10 5 10-5"/></svg>`,
    classes:    `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>`,
  };

  renderStats($('stats-grid'), [
    { label: 'Attendance', value: `${data.attendance_pct}%`, icon: ICONS.attendance, color: '#4f8cff',
      change: data.attendance_pct >= 75 ? '✓ On track' : '⚠ Below 75%', dir: data.attendance_pct >= 75 ? 'up' : 'neutral' },
    { label: 'GPA', value: data.gpa.toFixed(2), icon: ICONS.gpa, color: '#7c5cfc',
      change: data.gpa >= 3.5 ? 'Excellent standing' : 'Keep it up!', dir: 'up' },
    { label: 'Credits', value: data.credits, icon: ICONS.credits, color: '#00e5c0',
      change: profile.semester || 'This semester', dir: 'neutral' },
    { label: 'Classes Today', value: data.classes_today, icon: ICONS.classes, color: '#ffc84a',
      change: 'On your schedule', dir: 'neutral' },
  ]);

  renderInfoCard($('quick-info-card'), [
    { label: 'Student ID', value: profile.student_id || '—' },
    { label: 'Department', value: profile.department || '—' },
    { label: 'Year',       value: profile.year ? `${profile.year}${['st','nd','rd'][profile.year-1]||'th'} Year` : '—' },
    { label: 'Semester',   value: profile.semester || '—' },
    { label: 'Advisor',    value: profile.advisor || '—' },
  ], 'student');

  renderActivity($('activity-list'), [
    { text: 'Navigate to Attendance, Grades or Schedule to view your data.', time: 'Now', color: '#4f8cff' },
  ]);
}

// ── Teacher Overview ─────────────────────
function renderTeacherOverview(data) {
  const profile = data.profile || {};
  const ICONS = {
    students: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2M9 11a4 4 0 100-8 4 4 0 000 8zM23 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75"/></svg>`,
    classes:  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 9h6M9 12h6M9 15h4"/></svg>`,
    pending:  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>`,
  };

  renderStats($('stats-grid'), [
    { label: 'Total Students',  value: data.total_students,  icon: ICONS.students, color: '#4f8cff', change: 'Enrolled in your courses', dir: 'up' },
    { label: 'My Classes',      value: data.total_classes,   icon: ICONS.classes,  color: '#7c5cfc', change: 'Active this semester',      dir: 'neutral' },
    { label: 'Pending Reviews', value: data.pending_reviews, icon: ICONS.pending,  color: '#ffc84a', change: 'Grades not submitted yet',   dir: 'neutral' },
  ]);

  renderInfoCard($('quick-info-card'), [
    { label: 'Employee ID',  value: profile.employee_id || '—' },
    { label: 'Department',   value: profile.department || '—' },
    { label: 'Office',       value: profile.office || '—' },
    { label: 'Office Hours', value: profile.office_hours || '—' },
  ], 'teacher');

  renderActivity($('activity-list'), [
    { text: 'Go to Class List to see your students or Grade Input to submit marks.', time: 'Now', color: '#7c5cfc' },
  ]);
}

// ── Admin Overview ───────────────────────
function renderAdminOverview(data) {
  const ICONS = {
    s: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2M9 11a4 4 0 100-8 4 4 0 000 8zM23 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75"/></svg>`,
    t: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 3L2 8l10 5 10-5-10-5zM2 16l10 5 10-5M2 12l10 5 10-5"/></svg>`,
    c: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>`,
    a: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>`,
  };

  const stats = [
    { label: 'Total Students', value: data.total_students.toLocaleString(), icon: ICONS.s, color: '#4f8cff', change: 'All registered students', dir: 'up' },
    { label: 'Faculty',        value: data.total_teachers,                  icon: ICONS.t, color: '#7c5cfc', change: 'Active teachers',          dir: 'up' },
    { label: 'Courses',        value: data.total_courses,                   icon: ICONS.c, color: '#00e5c0', change: 'All departments',           dir: 'neutral' },
    { label: 'Avg Attendance', value: `${data.avg_attendance}%`,            icon: ICONS.a, color: '#ffc84a', change: 'Institution-wide',          dir: 'neutral' },
  ];

  renderStats($('stats-grid'), stats);
  renderStats($('admin-stats'), stats);

  renderInfoCard($('quick-info-card'), [
    { label: 'Role',   value: 'System Administrator' },
    { label: 'Access', value: 'Full system access' },
  ], 'admin');

  renderActivity($('activity-list'), [
    { text: 'Use the sidebar to manage users and view reports.', time: 'Now', color: '#4f8cff' },
  ]);
}

// ─────────────────────────────────────────
// FETCH: STUDENT ATTENDANCE
// ─────────────────────────────────────────
async function fetchAndRenderAttendance() {
  try {
    const [subjects, calData] = await Promise.all([
      apiFetch('/student/attendance'),
      apiFetch('/student/attendance/calendar')
    ]);
    dashboardData.attendance = subjects;
    renderSubjectAttendance($('subject-attendance'), subjects);
    renderCalendar(calData);
  } catch (err) {
    showToast('Failed to load attendance: ' + err.message, 'error');
  }
}

// ─────────────────────────────────────────
// FETCH: STUDENT GRADES
// ─────────────────────────────────────────
async function fetchAndRenderGrades() {
  try {
    const grades = await apiFetch('/student/grades');
    dashboardData.grades = grades;
    renderGradesTable($('grades-tbody'), grades);
    renderBarChart($('perf-chart'), grades.map(g => ({ label: g.course_code, val: Math.round(g.average || 0) })));
  } catch (err) {
    showToast('Failed to load grades: ' + err.message, 'error');
  }
}

// ─────────────────────────────────────────
// FETCH: STUDENT SCHEDULE
// ─────────────────────────────────────────
async function fetchAndRenderSchedule() {
  try {
    const schedule = await apiFetch('/student/schedule');
    dashboardData.schedule = schedule;
    renderSchedule(schedule);
  } catch (err) {
    showToast('Failed to load schedule: ' + err.message, 'error');
  }
}

// ─────────────────────────────────────────
// FETCH: TEACHER CLASS LIST
// ─────────────────────────────────────────
async function fetchAndRenderClassList(search = '', courseId = '') {
  try {
    let url = '/teacher/students';
    const params = new URLSearchParams();
    if (search)   params.set('search', search);
    if (courseId) params.set('course_id', courseId);
    if (params.toString()) url += '?' + params.toString();

    const students = await apiFetch(url);
    dashboardData.students = students;
    renderStudentsTable(students);

    const select = $('grade-student');
    if (select) {
      select.innerHTML = '<option value="">Select student</option>' +
        students.map(s => `<option value="${s.id}">${s.name}</option>`).join('');
    }
  } catch (err) {
    showToast('Failed to load class list: ' + err.message, 'error');
  }
}

// ─────────────────────────────────────────
// FETCH: TEACHER COURSES
// ─────────────────────────────────────────
async function fetchTeacherCourses() {
  try {
    const courses = await apiFetch('/teacher/courses');
    dashboardData.courses = courses;

    const filter = $('class-filter');
    if (filter) {
      filter.innerHTML = '<option value="">All Classes</option>' +
        courses.map(c => `<option value="${c.id}">${c.code}</option>`).join('');
    }
    const subjectSelect = $('grade-subject');
    if (subjectSelect) {
      subjectSelect.innerHTML = courses.map(c =>
        `<option value="${c.id}">${c.code} — ${c.name}</option>`
      ).join('');
    }
  } catch (err) {
    showToast('Failed to load courses: ' + err.message, 'error');
  }
}

// ─────────────────────────────────────────
// FETCH: RECENT GRADES (teacher)
// ─────────────────────────────────────────
async function fetchAndRenderRecentGrades() {
  try {
    const grades = await apiFetch('/grades/recent?limit=10');
    dashboardData.recentGrades = grades;
    renderRecentGrades(grades);
  } catch (err) {
    const tbody = $('recent-grades-tbody');
    if (tbody) tbody.innerHTML = `<tr><td colspan="4" style="text-align:center;color:var(--text-muted);padding:20px">No grades submitted yet</td></tr>`;
  }
}

// ─────────────────────────────────────────
// FETCH: ADMIN USERS
// ─────────────────────────────────────────
async function fetchAndRenderUsers(role = '', search = '') {
  try {
    let url = '/admin/users';
    const params = new URLSearchParams();
    if (role)   params.set('role', role);
    if (search) params.set('search', search);
    if (params.toString()) url += '?' + params.toString();

    const users = await apiFetch(url);
    dashboardData.users = users;
    renderUsersTable(users);
  } catch (err) {
    showToast('Failed to load users: ' + err.message, 'error');
  }
}

// ─────────────────────────────────────────
// FETCH: ADMIN REPORTS
// ─────────────────────────────────────────
async function fetchAndRenderReports() {
  try {
    const [dashData, reports] = await Promise.all([
      apiFetch('/admin/dashboard'),
      apiFetch('/admin/reports')
    ]);
    dashboardData.reports = reports;

    const ICONS = {
      s: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2M9 11a4 4 0 100-8 4 4 0 000 8zM23 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75"/></svg>`,
      t: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 3L2 8l10 5 10-5-10-5zM2 16l10 5 10-5M2 12l10 5 10-5"/></svg>`,
    };
    renderStats($('admin-stats'), [
      { label: 'Total Students', value: dashData.total_students.toLocaleString(), icon: ICONS.s, color: '#4f8cff', change: '', dir: 'up' },
      { label: 'Faculty',        value: dashData.total_teachers,                  icon: ICONS.t, color: '#7c5cfc', change: '', dir: 'up' },
      { label: 'Avg Attendance', value: `${dashData.avg_attendance}%`,            icon: '',       color: '#ffc84a', change: '', dir: 'neutral' },
    ]);

    const deptPerf = reports.dept_performance || [];
    renderBarChart($('dept-chart'), deptPerf.map(d => ({ label: d.label, val: d.val })));
    renderEnrollChart(deptPerf);
  } catch (err) {
    showToast('Failed to load reports: ' + err.message, 'error');
  }
}

// ─────────────────────────────────────────
// RENDER HELPERS
// ─────────────────────────────────────────
function renderStats(container, stats) {
  if (!container) return;
  container.innerHTML = stats.map((s, i) => `
    <div class="stat-card" style="--delay:${i * 0.08}s">
      <div class="stat-icon" style="background:${s.color}1a;color:${s.color}">${s.icon || ''}</div>
      <div>
        <div class="stat-value">${s.value}</div>
        <div class="stat-label">${s.label}</div>
      </div>
      <div class="stat-change ${s.dir}">${s.change}</div>
    </div>`).join('');
}

function renderActivity(container, activities) {
  if (!container) return;
  container.innerHTML = activities.map(a => `
    <li class="activity-item">
      <span class="activity-dot" style="background:${a.color}"></span>
      <div class="activity-info">
        <span class="activity-text">${a.text}</span>
        <span class="activity-time">${a.time}</span>
      </div>
    </li>`).join('');
}

function renderInfoCard(container, info, role) {
  if (!container) return;
  const titles = { student: 'Student Profile', teacher: 'Faculty Profile', admin: 'Admin Info' };
  container.innerHTML = `
    <h3 class="card-title">${titles[role] || 'Profile'}</h3>
    <div class="info-list">
      ${info.map(r => `
        <div class="info-row">
          <span class="info-label">${r.label}</span>
          <span class="info-value">${r.value}</span>
        </div>`).join('')}
    </div>`;
}

function renderSubjectAttendance(container, subjects) {
  if (!container) return;
  if (!subjects.length) {
    container.innerHTML = '<p style="color:var(--text-muted);text-align:center;padding:20px">No attendance records found. Enroll in courses to see data here.</p>';
    return;
  }
  container.innerHTML = subjects.map(s => `
    <div class="subject-row">
      <div class="subject-info">
        <span class="subject-name">${s.course_code} — ${s.course_name}</span>
        <span class="subject-pct" style="color:${s.percentage >= 75 ? 'var(--green)' : 'var(--red)'}">${s.percentage}%</span>
      </div>
      <div class="progress-bar">
        <div class="progress-fill ${s.percentage < 75 ? 'warn' : ''}" style="width:${s.percentage}%"></div>
      </div>
    </div>`).join('');

  const avg = Math.round(subjects.reduce((a, s) => a + s.percentage, 0) / subjects.length);
  const circumference = 2 * Math.PI * 50;
  $('donut-pct').textContent = avg + '%';
  $('donut-circle').style.strokeDashoffset = circumference * (1 - avg / 100);
}

function renderCalendar(records = []) {
  const container = $('attendance-calendar');
  if (!container) return;

  const map = {};
  records.forEach(r => { map[r.date] = r.present; });

  const now   = new Date();
  const year  = now.getFullYear();
  const month = now.getMonth();
  const days  = new Date(year, month + 1, 0).getDate();
  const first = new Date(year, month, 1).getDay();

  let html = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'].map(d => `<div class="cal-header">${d}</div>`).join('');
  for (let i = 0; i < first; i++) html += `<div class="cal-day empty"></div>`;
  for (let d = 1; d <= days; d++) {
    const str = `${year}-${String(month+1).padStart(2,'0')}-${String(d).padStart(2,'0')}`;
    const future = new Date(year, month, d) > now;
    const cls = future ? '' : (map[str] === false ? 'absent' : map[str] === true ? 'present' : '');
    html += `<div class="cal-day ${cls}">${d}</div>`;
  }
  container.innerHTML = html;
}

function renderGradesTable(tbody, grades) {
  if (!tbody) return;
  if (!grades.length) {
    tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:24px">No grades recorded yet.</td></tr>`;
    return;
  }
  tbody.innerHTML = grades.map(g => {
    const letter = g.grade_letter || '—';
    return `
      <tr>
        <td><strong>${g.course_code}</strong></td>
        <td>${g.assignment ?? '—'}</td>
        <td>${g.midterm ?? '—'}</td>
        <td>${g.final_exam ?? '—'}</td>
        <td><span class="grade-pill ${gradeColor(letter)}">${letter}</span></td>
        <td><span class="status-pill ${g.pass ? 'pass' : 'fail'}">${g.pass ? 'Pass' : 'Fail'}</span></td>
      </tr>`;
  }).join('');
}

function renderBarChart(container, data) {
  if (!container || !data.length) return;
  const max = Math.max(...data.map(d => d.val), 1);
  container.innerHTML = data.map(d => `
    <div class="bar-wrap">
      <span class="bar-val">${d.val}</span>
      <div class="bar" style="height:${Math.max(4, (d.val / max) * 100)}%"></div>
      <span class="bar-lbl">${d.label}</span>
    </div>`).join('');
}

function renderSchedule(schedule) {
  const daysEl = $('schedule-days');
  const gridEl = $('schedule-grid');
  if (!daysEl || !gridEl) return;

  const days = Object.keys(schedule);
  if (!days.length) {
    gridEl.innerHTML = '<div style="text-align:center;padding:40px;color:var(--text-muted)">No schedule found. Please enroll in courses.</div>';
    daysEl.innerHTML = '';
    return;
  }

  daysEl.innerHTML = days.map(d => `
    <button class="day-chip ${d === currentScheduleDay ? 'active' : ''}" data-day="${d}">${d}</button>
  `).join('');

  daysEl.querySelectorAll('.day-chip').forEach(btn => {
    btn.addEventListener('click', () => {
      currentScheduleDay = btn.dataset.day;
      daysEl.querySelectorAll('.day-chip').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      renderScheduleDay(schedule[currentScheduleDay] || [], gridEl);
    });
  });

  renderScheduleDay(schedule[currentScheduleDay] || schedule[days[0]] || [], gridEl);
}

function renderScheduleDay(classes, container) {
  if (!classes.length) {
    container.innerHTML = '<div style="text-align:center;padding:40px;color:var(--text-muted)">No classes on this day 🎉</div>';
    return;
  }
  container.innerHTML = classes.map(c => `
    <div class="schedule-item">
      <div class="schedule-color" style="background:${c.color}"></div>
      <div>
        <div class="schedule-subject">${c.subject}</div>
        <div class="schedule-room">${c.room}</div>
      </div>
      <div class="schedule-time">${c.time}</div>
    </div>`).join('');
}

function renderStudentsTable(students) {
  const tbody = $('students-tbody');
  if (!tbody) return;
  if (!students.length) {
    tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:24px">No students found.</td></tr>`;
    return;
  }
  tbody.innerHTML = students.map((s, i) => `
    <tr>
      <td>${i + 1}</td>
      <td><strong>${s.name}</strong><br><small style="color:var(--text-muted)">${s.email}</small></td>
      <td><span class="grade-pill B">${s.class}</span></td>
      <td>
        <div style="display:flex;align-items:center;gap:8px">
          <div class="progress-bar" style="flex:1;max-width:80px">
            <div class="progress-fill ${s.attendance < 75 ? 'warn' : ''}" style="width:${s.attendance}%"></div>
          </div>${s.attendance}%
        </div>
      </td>
      <td><span class="grade-pill ${gradeColor(s.grade)}">${s.grade}</span></td>
      <td><span class="status-pill ${s.status}">${s.status}</span></td>
    </tr>`).join('');
}

function renderRecentGrades(grades) {
  const tbody = $('recent-grades-tbody');
  if (!tbody) return;
  if (!grades.length) {
    tbody.innerHTML = `<tr><td colspan="4" style="text-align:center;color:var(--text-muted);padding:20px">No grades submitted yet.</td></tr>`;
    return;
  }
  tbody.innerHTML = grades.map(g => `
    <tr>
      <td>${g.student}</td>
      <td>${g.subject}</td>
      <td><span class="grade-pill ${gradeColor(g.grade)}">${g.grade}</span></td>
      <td style="color:var(--text-muted)">${g.date}</td>
    </tr>`).join('');
}

function renderUsersTable(users) {
  const tbody = $('users-tbody');
  if (!tbody) return;
  if (!users.length) {
    tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:24px">No users found.</td></tr>`;
    return;
  }
  tbody.innerHTML = users.map((u, i) => `
    <tr>
      <td>${i + 1}</td>
      <td><strong>${u.full_name}</strong></td>
      <td style="color:var(--text-muted)">${u.email}</td>
      <td><span class="grade-pill ${u.role === 'admin' ? 'A' : u.role === 'teacher' ? 'B' : 'C'}"
           style="text-transform:capitalize">${u.role}</span></td>
      <td style="color:var(--text-muted)">${formatDate(u.created_at)}</td>
      <td>
        <span class="status-pill ${u.status}">${u.status}</span>
        <button onclick="toggleUserStatus(${u.id}, '${u.status}')"
          style="margin-left:6px;background:none;border:1px solid var(--border);
          border-radius:6px;padding:3px 8px;cursor:pointer;font-size:.75rem;color:var(--text-muted)">
          ${u.status === 'active' ? 'Deactivate' : 'Activate'}
        </button>
      </td>
    </tr>`).join('');
}

async function toggleUserStatus(userId, currentStatus) {
  const newStatus = currentStatus === 'active' ? 'inactive' : 'active';
  try {
    await apiFetch(`/admin/users/${userId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status: newStatus })
    });
    showToast(`User status updated to ${newStatus}`, 'success');
    fetchAndRenderUsers($('role-filter')?.value, $('user-search')?.value);
  } catch (err) {
    showToast('Failed to update status: ' + err.message, 'error');
  }
}
window.toggleUserStatus = toggleUserStatus;

function renderEnrollChart(deptData = []) {
  const container = $('enroll-chart');
  if (!container) return;
  const colors = ['#4f8cff','#7c5cfc','#00e5c0','#ffc84a','#ff5c6c','#4ade80'];
  const total = deptData.reduce((s, d) => s + (d.enrollments || 1), 0) || 1;
  const segments = deptData.map((d, i) => ({
    label: d.label,
    pct:   Math.round((d.enrollments || 1) / total * 100),
    color: colors[i % colors.length]
  }));

  if (!segments.length) {
    container.innerHTML = '<p style="color:var(--text-muted)">No enrollment data yet.</p>';
    return;
  }

  container.innerHTML = `
    <div style="display:flex;gap:20px;align-items:center;flex-wrap:wrap">
      <svg viewBox="0 0 40 40" style="width:120px;height:120px;transform:rotate(-90deg);flex-shrink:0">
        ${(() => {
          let offset = 0;
          return segments.map(s => {
            const circ = Math.PI * 2 * 15.9155;
            const dash = circ * s.pct / 100;
            const el = `<circle cx="20" cy="20" r="15.9155" fill="none" stroke="${s.color}" stroke-width="8"
              stroke-dasharray="${dash} ${circ}" stroke-dashoffset="${-offset}" />`;
            offset += dash;
            return el;
          }).join('');
        })()}
      </svg>
      <div style="display:flex;flex-direction:column;gap:8px">
        ${segments.map(s => `
          <div class="legend-item">
            <span class="dot" style="background:${s.color}"></span>
            ${s.label} <strong style="margin-left:auto;padding-left:16px">${s.pct}%</strong>
          </div>`).join('')}
      </div>
    </div>`;
}

// ─────────────────────────────────────────
// GRADE FORM (teacher)
// ─────────────────────────────────────────
function calcGradeLocal(avg) {
  if (avg >= 90) return 'A';
  if (avg >= 85) return 'A-';
  if (avg >= 80) return 'B+';
  if (avg >= 75) return 'B';
  if (avg >= 70) return 'B-';
  if (avg >= 60) return 'C';
  return 'F';
}

['g-assign','g-mid','g-final'].forEach(id => {
  const el = $(id);
  if (el) el.addEventListener('input', updateGradePreview);
});

function updateGradePreview() {
  const a = parseFloat($('g-assign')?.value) || 0;
  const m = parseFloat($('g-mid')?.value) || 0;
  const f = parseFloat($('g-final')?.value) || 0;
  if (a || m || f) {
    const avg = Math.round(a * 0.3 + m * 0.3 + f * 0.4);
    $('grade-preview').style.display = 'block';
    $('calc-grade').textContent = `${calcGradeLocal(avg)} (${avg}/100)`;
  }
}

const gradeForm = $('grade-submit-form');
if (gradeForm) {
  gradeForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const studentId = $('grade-student').value;
    const courseId  = $('grade-subject').value;
    if (!studentId) { showToast('Please select a student', 'error'); return; }
    if (!courseId)  { showToast('Please select a course', 'error');  return; }

    const btn = gradeForm.querySelector('.btn-primary');
    setLoading(btn, true);
    try {
      await apiFetch('/grades', {
        method: 'POST',
        body: JSON.stringify({
          student_id : parseInt(studentId),
          course_id  : parseInt(courseId),
          assignment : parseFloat($('g-assign').value) || null,
          midterm    : parseFloat($('g-mid').value) || null,
          final_exam : parseFloat($('g-final').value) || null,
        })
      });
      showToast('Grades submitted successfully!', 'success');
      gradeForm.reset();
      $('grade-preview').style.display = 'none';
      dashboardData.recentGrades = null;
      fetchAndRenderRecentGrades();
    } catch (err) {
      showToast('Failed to submit grades: ' + err.message, 'error');
    } finally {
      setLoading(btn, false);
    }
  });
}

// ─────────────────────────────────────────
// NAVIGATION + LAZY FETCH
// ─────────────────────────────────────────
function navigateTo(viewId) {
  currentView = viewId;
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));

  const view = $(`view-${viewId}`);
  if (view) view.classList.add('active');

  const navItem = document.querySelector(`.nav-item[data-view="${viewId}"]`);
  if (navItem) navItem.classList.add('active');

  const titles = {
    overview: 'Dashboard', attendance: 'Attendance', grades: 'Grades',
    schedule: 'Schedule', classlist: 'Class List', gradeinput: 'Grade Input',
    users: 'User Management', reports: 'Reports',todos: 'To-Do List'
  };
  $('page-title').textContent = titles[viewId] || 'Dashboard';
  closeSidebar();

  const role = currentUser?.role;
 if (role === 'student') {
    if (viewId === 'attendance' && !dashboardData.attendance) fetchAndRenderAttendance();
    if (viewId === 'grades'     && !dashboardData.grades)     fetchAndRenderGrades();
    if (viewId === 'schedule'   && !dashboardData.schedule)   fetchAndRenderSchedule();
}
if (viewId === 'todos') setTimeout(() => fetchAndRenderTodos('todo-container'), 300);
  if (role === 'teacher') {
    if ((viewId === 'classlist' || viewId === 'gradeinput') && !dashboardData.courses) {
      fetchTeacherCourses().then(() => {
        if (!dashboardData.students) fetchAndRenderClassList();
      });
    }
    if (viewId === 'gradeinput' && !dashboardData.recentGrades) fetchAndRenderRecentGrades();
  }
  if (role === 'admin') {
    if (viewId === 'users'   && !dashboardData.users)   fetchAndRenderUsers();
    if (viewId === 'reports' && !dashboardData.reports) fetchAndRenderReports();
  }
}

document.querySelectorAll('.nav-item').forEach(item => {
  item.addEventListener('click', (e) => {
    e.preventDefault();
    navigateTo(item.dataset.view);
  });
});

// Sidebar mobile
$('menu-toggle').addEventListener('click', () => {
  $('sidebar').classList.add('open');
  $('sidebar-overlay').classList.add('active');
});
function closeSidebar() {
  $('sidebar').classList.remove('open');
  $('sidebar-overlay').classList.remove('active');
}
$('sidebar-close').addEventListener('click', closeSidebar);
$('sidebar-overlay').addEventListener('click', closeSidebar);

// Live search/filter for admin users
const userSearchEl = $('user-search');
const roleFilterEl = $('role-filter');
if (userSearchEl) userSearchEl.addEventListener('input', () => fetchAndRenderUsers(roleFilterEl?.value, userSearchEl.value));
if (roleFilterEl) roleFilterEl.addEventListener('change', () => fetchAndRenderUsers(roleFilterEl.value, userSearchEl?.value));

// Live search/filter for teacher students
const studentSearchEl = $('student-search');
const classFilterEl   = $('class-filter');
if (studentSearchEl) studentSearchEl.addEventListener('input', () => fetchAndRenderClassList(studentSearchEl.value, classFilterEl?.value));
if (classFilterEl)   classFilterEl.addEventListener('change', () => fetchAndRenderClassList(studentSearchEl?.value, classFilterEl.value));

// ─────────────────────────────────────────
// INIT — restore session
// ─────────────────────────────────────────
(function init() {
  const token = localStorage.getItem('edunexus_token');
  const user  = localStorage.getItem('edunexus_user');
  if (!token || !user) return;

  // Check URL param — landing page will send ?login=1
  const params = new URLSearchParams(window.location.search);
  if (params.get('login') === '1') {
    // came from landing — clear token, show form, clean URL
    localStorage.removeItem('edunexus_token');
    localStorage.removeItem('edunexus_user');
    history.replaceState(null, '', 'index.html');
    return;
  }

  try {
    currentUser = JSON.parse(user);
    bootstrapDashboard();
  } catch {
    logoutCleanup();
  }
})();

// ══════════════════════════════════════════════
//  TODO LIST
// ══════════════════════════════════════════════

async function fetchAndRenderTodos(containerId) {
    const container = document.getElementById(containerId);
    console.log('container:', container);
    if (!container) return;
    try {
        const todos = await apiFetch('/todos');
        console.log('todos:', todos);
        renderTodoList(container, todos);
    } catch(e) { 
        console.log('error:', e);
        container.innerHTML = '<p style="color:var(--muted);font-size:0.9rem;">Failed to load tasks.</p>'; 
    }
}

function renderTodoList(container, todos) {
    const pending = todos.filter(t => !t.completed);
    const done = todos.filter(t => t.completed);
    container.innerHTML = `
        <div class="todo-input-row">
            <input type="text" id="todo-input" placeholder="Add a new task..." class="todo-input"/>
            <input type="datetime-local" id="todo-deadline" class="todo-deadline-input"/>
            <button onclick="addTodo()" class="todo-add-btn">+ Add</button>
        </div>
        <div class="todo-items" id="todo-items">
           ${pending.length === 0 && done.length === 0 ? '<p class="todo-empty">No tasks given yet. Add one above! 📋</p>' : ''}
            ${pending.map(t => todoItemHTML(t)).join('')}
            ${done.length > 0 ? `<div class="todo-divider">✓ Completed (${done.length})</div>` : ''}
            ${done.map(t => todoItemHTML(t)).join('')}
        </div>
    `;
}

function todoItemHTML(t) {
    const deadlineStr = t.deadline ? new Date(t.deadline).toLocaleString('en-IN', {day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}) : '';
    const overdueClass = t.overdue ? 'todo-overdue' : '';
    const doneClass = t.completed ? 'todo-done' : '';
    return `
        <div class="todo-item ${doneClass} ${overdueClass}" id="todo-${t.id}">
            <button class="todo-check" onclick="toggleTodo(${t.id})" title="${t.completed ? 'Mark incomplete' : 'Mark complete'}">
                ${t.completed ? '✓' : ''}
            </button>
            <div class="todo-text">
                <span class="todo-title">${t.title}</span>
                ${t.description ? `<span class="todo-desc">${t.description}</span>` : ''}
                ${deadlineStr ? `<span class="todo-deadline ${t.overdue ? 'overdue-text' : ''}">${t.overdue ? '⚠ Overdue · ' : '📅 '}${deadlineStr}</span>` : ''}
            </div>
            <button class="todo-delete" onclick="deleteTodo(${t.id})" title="Delete">✕</button>
        </div>
    `;
}

async function addTodo() {
    const input = document.getElementById('todo-input');
    const deadlineInput = document.getElementById('todo-deadline');
    const title = input.value.trim();
    if (!title) { showToast('Please enter a task title', 'error'); return; }
    const deadline = deadlineInput.value || null;
    try {
        let url = `/todos?title=${encodeURIComponent(title)}`;
        if (deadline) url += `&deadline=${encodeURIComponent(deadline)}`;
        await apiFetch(url, { method: 'POST' });
        input.value = ''; deadlineInput.value = '';
        const containerId = document.querySelector('.todo-input-row')?.closest('[id]')?.id;
        await fetchAndRenderTodos(containerId || 'todo-container');
        showToast('Task added!', 'success');
    } catch(e) { showToast('Failed to add task', 'error'); }
}

async function toggleTodo(id) {
    try {
        const res = await apiFetch(`/todos/${id}/complete`, { method: 'PATCH' });
        if (res.praise) {
            showPraise();
        }
        const containerId = document.querySelector(`#todo-${id}`)?.closest('[id]')?.id;
        await fetchAndRenderTodos(containerId || 'todo-container');
    } catch(e) { showToast('Failed to update task', 'error'); }
}

async function deleteTodo(id) {
    try {
        await apiFetch(`/todos/${id}`, { method: 'DELETE' });
        const containerId = document.querySelector(`#todo-${id}`)?.closest('[id]')?.id;
        await fetchAndRenderTodos(containerId || 'todo-container');
        showToast('Task deleted', 'info');
    } catch(e) { showToast('Failed to delete task', 'error'); }
}

function showPraise() {
    const messages = ['🌟 Amazing work!', '🎉 You crushed it!', '🔥 On fire!', '💪 Keep it up!', '⭐ Superstar!'];
    const msg = messages[Math.floor(Math.random() * messages.length)];
    const el = document.createElement('div');
    el.className = 'praise-popup';
    el.textContent = msg;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 2500);
}



// ════════════════════════════
//  ADD SINGLE USER
// ════════════════════════════
function openAddUser(){
  document.getElementById('addUserModal').style.display='flex';
  ['au-name','au-email','au-password'].forEach(id=>document.getElementById(id).value='');
  ['au-name-err','au-email-err','au-pass-err'].forEach(id=>document.getElementById(id).textContent='');
  document.getElementById('au-role').value='student';
}
function closeAddUser(){
  document.getElementById('addUserModal').style.display='none';
}
document.getElementById('addUserModal').addEventListener('click',function(e){
  if(e.target===this) closeAddUser();
});
async function submitAddUser(){
  const name     = document.getElementById('au-name').value.trim();
  const email    = document.getElementById('au-email').value.trim();
  const password = document.getElementById('au-password').value;
  const role     = document.getElementById('au-role').value;
  let valid = true;
  ['au-name-err','au-email-err','au-pass-err'].forEach(id=>document.getElementById(id).textContent='');
  if(!name||name.length<2){document.getElementById('au-name-err').textContent='Name is required.';valid=false}
  if(!email||!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)){document.getElementById('au-email-err').textContent='Valid email required.';valid=false}
  if(!password||password.length<8){document.getElementById('au-pass-err').textContent='Min. 8 characters.';valid=false}
  if(!valid) return;
  const btn=document.getElementById('au-submit');
  btn.textContent='Creating...';btn.disabled=true;
  try{
    await apiFetch('/register',{
      method:'POST',
      body:JSON.stringify({full_name:name,email,password,role})
    });
    showToast(`✓ ${role} account created for ${name}!`,'success');
    closeAddUser();
    fetchAndRenderUsers(
      document.getElementById('role-filter')?.value,
      document.getElementById('user-search')?.value
    );
  }catch(err){
    showToast(err.message||'Failed to create user','error');
  }finally{
    btn.textContent='Create Account';btn.disabled=false;
  }
}

// ════════════════════════════
//  BULK CSV IMPORT
// ════════════════════════════
function openBulkImport(){
  document.getElementById('bulkModal').style.display='flex';
  document.getElementById('fileName').textContent='No file selected';
  document.getElementById('importResults').style.display='none';
  document.getElementById('importBtn').disabled=true;
  document.getElementById('importBtn').style.opacity='.5';
  document.getElementById('csvFile').value='';
  document.getElementById('dropzone').style.borderColor='var(--line2)';
  document.getElementById('dropzone').style.background='transparent';
}
function closeBulkImport(){
  document.getElementById('bulkModal').style.display='none';
}
document.getElementById('bulkModal').addEventListener('click',function(e){
  if(e.target===this) closeBulkImport();
});
function onFileSelect(e){
  const file=e.target.files[0];
  if(!file) return;
  document.getElementById('fileName').textContent=file.name;
  document.getElementById('importBtn').disabled=false;
  document.getElementById('importBtn').style.opacity='1';
  document.getElementById('importResults').style.display='none';
  document.getElementById('dropzone').style.borderColor='var(--gold2)';
  document.getElementById('dropzone').style.background='var(--goldl)';
}
async function submitBulkImport(){
  const file=document.getElementById('csvFile').files[0];
  if(!file){showToast('Please select a CSV file','error');return;}
  const btn=document.getElementById('importBtn');
  btn.textContent='Importing...';btn.disabled=true;
  const formData=new FormData();
  formData.append('file',file);
  const token=localStorage.getItem('edunexus_token');
  try{
    const res=await fetch(`${API}/admin/bulk-import`,{
      method:'POST',
      headers:{'Authorization':`Bearer ${token}`},
      body:formData
    });
    const data=await res.json();
    if(!res.ok) throw new Error(data.detail||'Import failed');
    const r=document.getElementById('importResults');
    r.style.display='block';
    r.innerHTML=`
      <div style="border:1px solid var(--line);border-radius:4px;overflow:hidden">
        <div style="padding:14px 16px;background:rgba(45,122,79,.06);border-bottom:1px solid var(--line);display:flex;gap:24px;flex-wrap:wrap">
          <span style="font-size:.85rem;color:var(--green);font-weight:600">✓ ${data.created} created</span>
          <span style="font-size:.85rem;color:var(--muted)">⟳ ${data.skipped} skipped</span>
          ${data.errors.length>0?`<span style="font-size:.85rem;color:var(--red)">✕ ${data.errors.length} errors</span>`:''}
        </div>
        <div style="padding:14px 16px">
          <div style="font-size:.8rem;color:var(--muted)">
            Default password: <strong style="color:var(--navy);font-family:var(--mono)">${data.default_password}</strong>
          </div>
          ${data.errors.length>0?`<div style="margin-top:10px">${data.errors.map(e=>`<div style="font-size:.75rem;color:var(--red);padding:2px 0">✕ ${e}</div>`).join('')}</div>`:''}
          ${data.skipped_list.length>0?`<div style="margin-top:10px"><div style="font-size:.7rem;color:var(--faint);margin-bottom:4px;text-transform:uppercase;letter-spacing:1px;font-family:var(--mono)">Skipped (already exist)</div>${data.skipped_list.map(e=>`<div style="font-size:.75rem;color:var(--muted);padding:2px 0">${e}</div>`).join('')}</div>`:''}
        </div>
      </div>`;
    showToast(`${data.created} users created!`,'success');
    fetchAndRenderUsers();
  }catch(err){
    showToast(err.message||'Import failed','error');
  }finally{
    btn.textContent='Import Users';btn.disabled=false;
  }
}
function downloadSample(){
  const csv=`full_name,email,role\nAlice Johnson,alice.johnson@edunexus.edu,student\nBob Smith,bob.smith@edunexus.edu,student\nDr. Ravi Kumar,ravi.kumar@edunexus.edu,teacher\nEmma Davis,emma.davis@edunexus.edu,student`;
  const blob=new Blob([csv],{type:'text/csv'});
  const url=URL.createObjectURL(blob);
  const a=document.createElement('a');
  a.href=url;a.download='edunexus_sample_import.csv';
  a.click();URL.revokeObjectURL(url);
}
