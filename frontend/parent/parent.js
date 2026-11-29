import { mountPortal, showProfile as showMyProfile, table } from '../shared/portal.js';
import { dateLabel, escapeHtml as esc } from '../shared/api.js';
import { downloadFile } from '../shared/features.js';
import { showParentRewards } from '../shared/rewards.js';
import { gardenSvg, showParentGarden } from '../shared/garden.js';
import { showParentMissions } from '../shared/missions.js';

let portal;
const menu = [
  ['dashboard', 'Dashboard', showDashboard],
  ['children', 'My children', showChildren],
  ['rewards', 'Rewards & Badges', () => showParentRewards(portal, getFamilyData)],
  ['garden', 'Growth Garden', () => showParentGarden(portal, getFamilyData)],
  ['missions', 'Missions', () => showParentMissions(portal)],
  ['attendance', 'Attendance', showAttendance],
  ['reports', 'Activity reports', showParentReports],
  ['curriculum', 'Curriculum', showParentCurriculum],
  ['notifications', 'Notifications', showParentNotifications],
  ['profile', 'My profile', () => showMyProfile(portal)],
];
portal = await mountPortal('parent', 'Parent', menu);
const { me, view, request, showToast, activate } = portal;

/* ─── Add Parent Notification Badge & Topbar Shortcut ─── */
const notifNavBtn = document.querySelector('#nav button[data-view="notifications"]');
if (notifNavBtn) {
  notifNavBtn.insertAdjacentHTML('beforeend', '<span class="p-nav-badge" id="nav-unread-badge" hidden>0</span>');
}
const topbar = document.querySelector('.p-topbar');
if (topbar) {
  const actions = document.createElement('div');
  actions.className = 'p-topbar-actions';
  actions.innerHTML = '<button class="button secondary" type="button" id="top-notif-btn">🔔 Notifications <span id="top-unread-count"></span></button>';
  topbar.append(actions);
  actions.querySelector('#top-notif-btn').addEventListener('click', () => activate('notifications'));
}

function initials(name) {
  return String(name || '?').trim().split(/\s+/).map(w => w[0]).slice(0, 2).join('').toUpperCase();
}

function statusBadge(status) {
  const cls = String(status || '').toLowerCase();
  return `<span class="status-badge ${esc(cls)}">${esc(status)}</span>`;
}

async function refreshUnreadBadge() {
  try {
    const items = await request('/notifications');
    const unread = items.filter(n => !n.is_read).length;
    const badge = document.querySelector('#nav-unread-badge');
    const topCount = document.querySelector('#top-unread-count');
    if (badge) {
      badge.hidden = unread === 0;
      badge.textContent = String(unread);
    }
    if (topCount) {
      topCount.textContent = unread > 0 ? `(${unread})` : '';
    }
  } catch {}
}

/* ─── Shared Family Data ─── */
let familyCache = null;
async function getFamilyData(refresh = false) {
  if (!familyCache || refresh) {
    const [students, enrollments, years, classes, sections] = await Promise.all([
      request('/students?include_inactive=true'),
      request('/enrollments'),
      request('/academic-years'),
      request('/classes'),
      request('/sections'),
    ]);
    familyCache = { students, enrollments, years, classes, sections };
  }
  return familyCache;
}

/* ─── Dashboard ─── */
async function showDashboard() {
  const [data, attendance, notifications] = await Promise.all([
    getFamilyData(true),
    request('/attendance').catch(() => []),
    request('/notifications').catch(() => []),
  ]);

  const activeStudents = data.students.filter(s => s.is_active);
  const summaries = await Promise.all(
    activeStudents.map(s => request(`/rewards/students/${s.id}/summary`).catch(() => null))
  );
  const validSummaries = summaries.filter(Boolean);
  const activeChildren = activeStudents.length;
  const presentDays = attendance.filter(r => r.status === 'present').length;
  const unreadItems = notifications.filter(n => !n.is_read);
  const recentAttendance = attendance.slice(0, 5);
  const todayText = new Date().toLocaleDateString(undefined, { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });

  const rewardsCardsHtml = validSummaries.length ? `
    <section class="panel">
      <div class="p-section-head">
        <h2>🌱 Stars &amp; Growth Garden</h2>
        <button class="p-link-btn" type="button" data-go="garden">Open garden</button>
      </div>
      <div class="rw-grid">
        ${validSummaries.map(sum => `
          <article class="rw-dash-card">
            <div style="text-align:center">
              ${gardenSvg(sum.garden.theme, sum.garden.stage, true)}
              <small class="muted">${esc(sum.garden.stage_name)}</small>
            </div>
            <div>
              <strong>${esc(sum.student_name)}</strong>
              <div style="display:flex;gap:6px;flex-wrap:wrap;margin:6px 0">
                <span class="rw-pill">⭐ ${sum.total_this_month} this month</span>
                <span class="rw-pill green">🔥 ${sum.attendance_streak}-day streak</span>
                <span class="rw-pill blue">🎯 ${sum.open_missions_count} open missions</span>
              </div>
              <div class="muted"><small>${sum.latest_badge ? `Latest badge: ${sum.latest_badge.icon} ${esc(sum.latest_badge.name)}` : 'No badges earned yet'}</small></div>
            </div>
          </article>
        `).join('')}
      </div>
    </section>
  ` : '';

  view.innerHTML = `
    <section class="p-hero">
      <div>
        <span class="p-hero-date">${esc(todayText)}</span>
        <h2>Hello, ${esc(me.profile?.full_name || me.user.user_code)}</h2>
        <p>Follow your children's daily attendance, teacher activity reports, curriculum updates, and school announcements in one place.</p>
      </div>
      <button class="p-hero-cta" type="button" id="hero-children-btn">View my children →</button>
    </section>

    <div class="p-stats">
      <article class="p-stat-card">
        <div class="p-stat-icon warm">👶</div>
        <div>
          <div class="p-stat-value">${activeChildren}</div>
          <div class="p-stat-label">Active children</div>
        </div>
      </article>
      <article class="p-stat-card">
        <div class="p-stat-icon green">✓</div>
        <div>
          <div class="p-stat-value">${presentDays}</div>
          <div class="p-stat-label">Days present</div>
        </div>
      </article>
      <article class="p-stat-card">
        <div class="p-stat-icon amber">🔔</div>
        <div>
          <div class="p-stat-value">${unreadItems.length}</div>
          <div class="p-stat-label">Unread messages</div>
        </div>
      </article>
      <article class="p-stat-card">
        <div class="p-stat-icon blue">📅</div>
        <div>
          <div class="p-stat-value">${attendance.length}</div>
          <div class="p-stat-label">Attendance records</div>
        </div>
      </article>
    </div>

    ${rewardsCardsHtml}

    <div class="p-dash-grid">
      <section class="panel">
        <div class="p-section-head">
          <h2>Recent attendance</h2>
          <button class="p-link-btn" type="button" data-go="attendance">See all</button>
        </div>
        ${recentAttendance.length ? table(
          ['Child', 'Date', 'Status', 'Remarks'],
          recentAttendance.map(record => {
            const enrollment = data.enrollments.find(x => x.id === record.enrollment_id);
            const student = data.students.find(x => x.id === enrollment?.student_id);
            return [esc(student?.full_name || 'Student'), dateLabel(record.attendance_date), statusBadge(record.status), esc(record.remarks || '—')];
          })
        ) : '<p class="muted">No attendance records yet.</p>'}
      </section>

      <section class="panel">
        <div class="p-section-head">
          <h2>Latest messages</h2>
          <button class="p-link-btn" type="button" data-go="notifications">Open inbox</button>
        </div>
        ${notifications.slice(0, 3).map(n => `
          <article class="notice-card ${n.is_read ? '' : 'unread'}">
            <div class="notice-card-head">
              <h3>${esc(n.title)}</h3>
              ${n.is_read ? '' : '<span class="badge">New</span>'}
            </div>
            <p>${esc(n.body || '')}</p>
            <small>${new Date(n.created_at).toLocaleString()}</small>
          </article>
        `).join('') || '<p class="muted">No notifications right now.</p>'}
      </section>
    </div>
  `;

  view.querySelector('#hero-children-btn').addEventListener('click', () => activate('children'));
  view.querySelectorAll('[data-go]').forEach(btn => btn.addEventListener('click', () => activate(btn.dataset.go)));
}

/* ─── My Children ─── */
async function showChildren() {
  const data = await getFamilyData(true);
  if (!data.students.length) {
    view.innerHTML = `<section class="panel empty-state"><div class="empty-icon">👶</div><h3>No children linked</h3><p class="muted">No children are linked to this account yet.</p></section>`;
    return;
  }

  view.innerHTML = `<div class="children-grid">${data.students.map(student => {
    const enrollments = data.enrollments.filter(e => e.student_id === student.id);
    const enrollmentPills = enrollments.map(e => {
      const section = data.sections.find(x => x.id === e.section_id);
      const klass = data.classes.find(x => x.id === section?.class_id);
      const year = data.years.find(x => x.id === e.academic_year_id);
      return `<div class="enrollment-pill">${esc(year?.year_name || 'Year')} · ${esc(klass?.class_name || 'Class')} · Section ${esc(section?.section_name || '—')}</div>`;
    }).join('');

    return `
      <article class="panel child-card">
        <div class="child-header">
          <div class="child-avatar">${esc(initials(student.full_name))}</div>
          <div>
            <h2 class="child-name">${esc(student.full_name)}</h2>
            <span class="child-code">${esc(student.student_user_code || student.user_id || 'Student')}</span>
          </div>
          <span class="child-status ${student.is_active ? 'active' : 'inactive'}">${student.is_active ? 'Active' : 'Inactive'}</span>
        </div>

        <div class="child-info">
          <div class="child-info-item"><label>Date of birth</label><span>${dateLabel(student.date_of_birth)}</span></div>
          <div class="child-info-item"><label>Admission date</label><span>${dateLabel(student.admission_date)}</span></div>
        </div>

        ${enrollmentPills || '<p class="muted">No academic enrollment records yet.</p>'}

        <div class="child-actions">
          <button type="button" data-go="attendance">📅 Attendance</button>
          <button type="button" data-go="reports">📝 Activity reports</button>
        </div>
      </article>
    `;
  }).join('')}</div>`;

  view.querySelectorAll('[data-go]').forEach(btn => btn.addEventListener('click', () => activate(btn.dataset.go)));
}

/* ─── Attendance ─── */
async function showAttendance() {
  const [data, records] = await Promise.all([getFamilyData(), request('/attendance')]);
  const enriched = records.map(record => {
    const enrollment = data.enrollments.find(x => x.id === record.enrollment_id);
    const student = data.students.find(x => x.id === enrollment?.student_id);
    const section = data.sections.find(x => x.id === record.section_id);
    const klass = data.classes.find(x => x.id === section?.class_id);
    return { ...record, student_id: student?.id, student_name: student?.full_name || 'Student', class_name: klass?.class_name || '', section_name: section?.section_name || '' };
  });

  let selectedStudentId = null;
  let selectedRange = 'all';

  const getCutoffDate = range => {
    const now = new Date();
    const d = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    if (range === '7d') d.setDate(d.getDate() - 7);
    else if (range === '1m') d.setMonth(d.getMonth() - 1);
    else return null;
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  };

  const render = () => {
    const cutoff = getCutoffDate(selectedRange);
    const filtered = enriched.filter(r => {
      if (selectedStudentId && r.student_id !== selectedStudentId) return false;
      if (cutoff && String(r.attendance_date).slice(0, 10) < cutoff) return false;
      return true;
    });
    const present = filtered.filter(r => r.status === 'present').length;
    const absent = filtered.filter(r => r.status === 'absent').length;
    const late = filtered.filter(r => r.status === 'late').length;

    view.querySelector('#att-summary').innerHTML = `
      <div class="attendance-summary">
        <div class="att-summary-card total"><span class="att-num">${filtered.length}</span><span class="att-label">Total</span></div>
        <div class="att-summary-card present"><span class="att-num">${present}</span><span class="att-label">Present</span></div>
        <div class="att-summary-card absent"><span class="att-num">${absent}</span><span class="att-label">Absent</span></div>
        <div class="att-summary-card late"><span class="att-num">${late}</span><span class="att-label">Late</span></div>
      </div>
    `;
    view.querySelector('#att-table').innerHTML = table(
      ['Child', 'Date', 'Class / Section', 'Status', 'Remarks'],
      filtered.map(r => [esc(r.student_name), dateLabel(r.attendance_date), `${esc(r.class_name)} · ${esc(r.section_name)}`, statusBadge(r.status), esc(r.remarks || '—')])
    );
  };

  view.innerHTML = `
    <section class="panel">
      <h2>Attendance history</h2>
      <p class="muted" style="margin-bottom:16px">Review daily attendance status and teacher remarks.</p>
      <div class="attendance-filters">
        <div class="attendance-range-selector">
          <button type="button" class="attendance-range-btn" data-range="7d">Last 7 days</button>
          <button type="button" class="attendance-range-btn" data-range="1m">Last 1 month</button>
          <button type="button" class="attendance-range-btn selected" data-range="all">Full session</button>
        </div>
        ${data.students.length > 1 ? `
          <div class="attendance-child-selector">
            <button type="button" class="attendance-child-btn selected" data-student="">All children</button>
            ${data.students.map(s => `<button type="button" class="attendance-child-btn" data-student="${s.id}">${esc(s.full_name)}</button>`).join('')}
          </div>
        ` : ''}
      </div>
      <div id="att-summary"></div>
      <div id="att-table"></div>
    </section>
  `;

  render();
  view.querySelectorAll('.attendance-range-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      view.querySelectorAll('.attendance-range-btn').forEach(b => b.classList.remove('selected'));
      btn.classList.add('selected');
      selectedRange = btn.dataset.range;
      render();
    });
  });
  view.querySelectorAll('.attendance-child-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      view.querySelectorAll('.attendance-child-btn').forEach(b => b.classList.remove('selected'));
      btn.classList.add('selected');
      selectedStudentId = btn.dataset.student ? Number(btn.dataset.student) : null;
      render();
    });
  });
}

/* ─── Activity Reports ─── */
async function showParentReports() {
  const [data, initial] = await Promise.all([getFamilyData(), request('/activity-reports')]);
  view.innerHTML = `
    <section class="panel">
      <h2>Daily activity reports</h2>
      <p class="muted" style="margin-bottom:16px">Read homework updates, focus levels, participation, and teacher notes.</p>
      <div class="toolbar">
        <label>Date<input id="report-date" type="date"></label>
        <label>Child
          <select id="report-child">
            <option value="">All children</option>
            ${data.students.map(s => `<option value="${s.id}">${esc(s.full_name)}</option>`).join('')}
          </select>
        </label>
        <button class="button primary" type="button" id="filter-reports">Apply filter</button>
      </div>
      <div id="report-list"></div>
    </section>
  `;

  const renderRows = rows => {
    view.querySelector('#report-list').innerHTML = table(
      ['Child', 'Date', 'Homework', 'Focus', 'Participation', 'Remarks'],
      rows.map(r => [esc(r.student_name), dateLabel(r.report_date), esc(r.homework_status.replaceAll('_', ' ')), esc(r.focus_level.replaceAll('_', ' ')), esc(r.participation), esc(r.remarks || '—')])
    );
  };

  renderRows(initial);
  view.querySelector('#filter-reports').addEventListener('click', async () => {
    const d = view.querySelector('#report-date').value;
    const s = view.querySelector('#report-child').value;
    const rows = await request(`/activity-reports${d ? `?report_date=${d}` : ''}`);
    renderRows(s ? rows.filter(r => r.student_id == s) : rows);
  });
}

/* ─── Curriculum ─── */
async function showParentCurriculum() {
  const [docs, data] = await Promise.all([request('/curriculum'), getFamilyData()]);
  view.innerHTML = `
    <section class="panel">
      <h2>Curriculum documents</h2>
      <p class="muted" style="margin-bottom:16px">Download class syllabus and learning plans shared by the school.</p>
      ${table(
        ['Document', 'Class', 'Academic year', 'Action'],
        docs.map(d => {
          const klass = data.classes.find(c => c.id === d.class_id);
          const year = data.years.find(y => y.id === d.academic_year_id);
          return [
            esc(d.file_name),
            esc(klass?.class_name || `Class #${d.class_id}`),
            esc(year?.year_name || `Year #${d.academic_year_id}`),
            `<button type="button" class="button secondary download-doc" data-id="${d.id}">Download</button>`,
          ];
        })
      )}
    </section>
  `;

  view.querySelectorAll('.download-doc').forEach(btn => {
    btn.addEventListener('click', async () => {
      try {
        await downloadFile(request, docs.find(d => d.id == btn.dataset.id));
      } catch (err) {
        showToast(err.message, true);
      }
    });
  });
}

/* ─── Notifications ─── */
async function showParentNotifications() {
  const items = await request('/notifications');
  const unreadCount = items.filter(x => !x.is_read).length;

  view.innerHTML = `
    <section class="panel">
      <div class="p-section-head">
        <h2>Notifications &amp; messages</h2>
        <div style="display:flex;align-items:center;gap:12px">
          <span class="muted">${unreadCount} unread</span>
          ${unreadCount > 0 ? '<button type="button" class="button secondary" id="mark-all-read-btn">Mark all as read</button>' : ''}
        </div>
      </div>
      ${items.length ? items.map(n => `
        <article class="notice-card ${n.is_read ? '' : 'unread'}">
          <div class="notice-card-head">
            <h3>${esc(n.title)}</h3>
            ${n.is_read ? '' : '<span class="badge">New</span>'}
          </div>
          <p>${esc(n.body || 'No message details provided.')}</p>
          <small>${n.source_type === 'meeting' && n.scheduled_at ? `Meeting · ${new Date(n.scheduled_at).toLocaleString()} · ${esc(n.status)}` : 'Announcement'} · ${new Date(n.created_at).toLocaleString()}</small>
          ${n.is_read ? '' : `<div style="margin-top:12px"><button type="button" class="button secondary mark-read" data-id="${n.id}">Mark as read</button></div>`}
        </article>
      `).join('') : '<div class="empty-state"><div class="empty-icon">🔔</div><h3>All caught up</h3><p class="muted">You have no notifications right now.</p></div>'}
    </section>
  `;

  const markAllBtn = view.querySelector('#mark-all-read-btn');
  if (markAllBtn) {
    markAllBtn.addEventListener('click', async () => {
      try {
        await request('/notifications/read-all', { method: 'PUT' });
        showToast('All notifications marked as read.');
        await refreshUnreadBadge();
        await showParentNotifications();
      } catch (err) {
        showToast(err.message, true);
      }
    });
  }

  view.querySelectorAll('.mark-read').forEach(btn => {
    btn.addEventListener('click', async () => {
      try {
        await request(`/notifications/${btn.dataset.id}/read`, { method: 'PUT' });
        await refreshUnreadBadge();
        await showParentNotifications();
      } catch (err) {
        showToast(err.message, true);
      }
    });
  });
}

await refreshUnreadBadge();
await activate('dashboard');
