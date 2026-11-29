import { mountPortal, showProfile as showMyProfile, table } from '../shared/portal.js';
import { dateInput, dateLabel, escapeHtml as esc } from '../shared/api.js';
import { showAnnouncements, showCurriculum, showMeetings } from '../shared/features.js';
import { showAttendancePortal } from '../shared/attendance.js';
import { showAdminRewards } from '../shared/rewards.js';

let portal;
const nav = [
  ['overview', 'Overview', showOverview], ['accounts', 'User accounts', showAccounts], ['students', 'Students', showStudents], ['teachers', 'Teachers', showTeachers],
  ['academics', 'Academic structure', showAcademics], ['section_details', 'Section details', showSectionDetails], ['enrollments', 'Enrollments', showEnrollments], ['attendance', 'Attendance', () => showAttendancePortal(portal)], ['rewards', 'Rewards', () => showAdminRewards(portal)], ['curriculum', 'Curriculum', () => showCurriculum(portal, true)], ['announcements', 'Announcements', () => showAnnouncements(portal, true)], ['meetings', 'Meetings', () => showMeetings(portal)], ['profile', 'My profile', () => showMyProfile(portal)],
];
portal = await mountPortal('admin', 'Admin', nav);
const { view, request, showToast } = portal;
await portal.activate('overview');

async function showOverview() {
  const [users, students, years, enrollments] = await Promise.all([request('/accounts'), request('/students?include_inactive=true'), request('/academic-years'), request('/enrollments')]);
  const todayText = new Date().toLocaleDateString(undefined, { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
  view.innerHTML = `
    <section class="p-hero">
      <div>
        <span class="p-hero-date">${esc(todayText)}</span>
        <h2>Hello, ${esc(portal.me.profile?.full_name || portal.me.user.user_code)}</h2>
        <p>Manage teacher accounts, student enrollments, academic years, attendance, curriculum, and announcements from one workspace.</p>
      </div>
    </section>
    <div class="p-stats">
      <article class="p-stat-card"><div class="p-stat-icon warm">👥</div><div><div class="p-stat-value">${users.length}</div><div class="p-stat-label">User accounts</div></div></article>
      <article class="p-stat-card"><div class="p-stat-icon green">🎓</div><div><div class="p-stat-value">${students.length}</div><div class="p-stat-label">Students</div></div></article>
      <article class="p-stat-card"><div class="p-stat-icon amber">🏛️</div><div><div class="p-stat-value">${years.length}</div><div class="p-stat-label">Academic years</div></div></article>
      <article class="p-stat-card"><div class="p-stat-icon blue">📝</div><div><div class="p-stat-value">${enrollments.length}</div><div class="p-stat-label">Enrollments</div></div></article>
    </div>
    <section class="panel"><h2>Getting started</h2><p class="muted">Create teacher accounts in User accounts, set up academic years, classes, and sections in Academic structure, then enroll new or existing students and parents in Enrollments.</p></section>
  `;
}

async function showAccounts() {
  const renderAccountsTable = list => list.length ? table(
    ['Account ID', 'Email', 'Role', 'Status', 'Actions'],
    list.map(account => [
      esc(account.user_code),
      esc(account.email),
      esc(account.role),
      account.is_active ? 'Active' : 'Inactive',
      `<div class="toolbar"><button class="button secondary reset" data-id="${account.id}">Reset key</button><button class="button secondary toggle-active" data-id="${account.id}" data-active="${account.is_active}">${account.is_active ? 'Inactivate' : 'Activate'}</button></div>`,
    ])
  ) : '<p class="muted">No matching user accounts found.</p>';

  const searchAndRender = async q => {
    const tableBox = view.querySelector('#accounts-table');
    if (!q) {
      tableBox.innerHTML = '<p class="muted">Enter a User ID or email above to view user accounts.</p>';
      return;
    }
    const list = await request(`/accounts/search?q=${encodeURIComponent(q)}`);
    tableBox.innerHTML = renderAccountsTable(list);
    tableBox.querySelectorAll('.reset').forEach(button => button.addEventListener('click', async () => {
      try {
        const result = await request(`/accounts/${button.dataset.id}/reset-password`, { method: 'POST' });
        window.alert(`User ID: ${result.user_code}\nLogin email: ${result.email}\nOne-time key: ${result.temporary_password}\nThe user must change it at next login.`);
      } catch (error) { showToast(error.message, true); }
    }));
    tableBox.querySelectorAll('.toggle-active').forEach(button => button.addEventListener('click', async () => {
      const nextActive = button.dataset.active !== 'true';
      try {
        await request(`/accounts/${button.dataset.id}`, { method: 'PATCH', body: JSON.stringify({ is_active: nextActive }) });
        showToast(`Account ${nextActive ? 'activated' : 'inactivated'}.`);
        await searchAndRender(view.querySelector('#account-search-input').value.trim());
      } catch (error) { showToast(error.message, true); }
    }));
  };

  view.innerHTML = `<section class="panel"><h2>Create user account</h2><p class="muted">Create a teacher or admin account and generate a 4-digit one-time login key. All required fields must be filled in.</p><form id="account-create" class="form-grid"><label>Role<select name="role" id="account-role-select"><option value="teacher">Teacher</option><option value="admin">Admin</option></select></label><label>Full name<input name="full_name" required maxlength="150"></label><label>Email<input name="email" type="email" required maxlength="255"></label><label>Phone<input name="phone" id="account-phone" maxlength="30"></label><label id="teacher-hire-wrap">Hire date<input name="hire_date" type="date"></label><label id="admin-designation-wrap" hidden>Designation<input name="designation" id="account-designation" maxlength="100" placeholder="e.g. Principal, Coordinator"></label><button class="button primary" id="account-create-btn">Create teacher</button></form><p id="account-result" class="message" aria-live="polite"></p></section><section class="panel"><h2>See user</h2><p class="muted">Search by User ID (e.g. TCH_01, ADM-01, or PAR_01) or email to view and manage an account.</p><form id="account-search-form" class="toolbar"><input id="account-search-input" placeholder="User ID or email" style="min-width:260px" required><button class="button primary" type="submit">See user</button></form><div id="accounts-table"><p class="muted">Enter a User ID or email above to view user accounts.</p></div></section>`;

  const roleSelect = view.querySelector('#account-role-select');
  const hireWrap = view.querySelector('#teacher-hire-wrap');
  const designationWrap = view.querySelector('#admin-designation-wrap');
  const phoneInput = view.querySelector('#account-phone');
  const designationInput = view.querySelector('#account-designation');
  const createBtn = view.querySelector('#account-create-btn');

  const syncRoleFields = () => {
    const isAdmin = roleSelect.value === 'admin';
    hireWrap.hidden = isAdmin;
    designationWrap.hidden = !isAdmin;
    phoneInput.required = isAdmin;
    designationInput.required = isAdmin;
    createBtn.textContent = isAdmin ? 'Create admin' : 'Create teacher';
  };
  roleSelect.addEventListener('change', syncRoleFields);
  syncRoleFields();

  view.querySelector('#account-search-form').addEventListener('submit', async e => {
    e.preventDefault();
    try { await searchAndRender(view.querySelector('#account-search-input').value.trim()); }
    catch (error) { showToast(error.message, true); }
  });

  view.querySelector('#account-create').addEventListener('submit', async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    const role = values.role || 'teacher';
    const fullName = (values.full_name || '').trim();
    const email = (values.email || '').trim();
    const phone = (values.phone || '').trim();
    const designation = (values.designation || '').trim();

    if (!fullName || !email || (role === 'admin' && (!phone || !designation))) {
      showToast('Please fill in all required fields.', true);
      return;
    }

    const payload = role === 'admin'
      ? { full_name: fullName, email, phone, designation }
      : { full_name: fullName, email, phone: phone || null, ...(values.hire_date ? { hire_date: values.hire_date } : {}) };

    try {
      const endpoint = role === 'admin' ? '/accounts/admins' : '/accounts/teachers';
      const created = await request(endpoint, { method: 'POST', body: JSON.stringify(payload) });
      const label = role === 'admin' ? 'Admin' : 'Teacher';
      view.querySelector('#account-result').textContent = `${label} account created. User ID: ${created.user.user_code} · One-time key: ${created.temporary_password} · Login email: ${created.user.email}. Provide these credentials to the user now.`;
      showToast(`${label} account created.`);
      form.reset();
      roleSelect.value = role;
      syncRoleFields();
    } catch (error) { showToast(error.message, true); }
  });
}

async function showStudents() {
  const [years, classes, sections] = await Promise.all([
    request('/academic-years'),
    request('/classes'),
    request('/sections'),
  ]);

  view.innerHTML = `
    <section class="panel">
      <h2>Search students</h2>
      <p class="muted">Search by Student ID, Parent User ID, or Parent email. New students are added from the Enrollments tab.</p>
      <form id="student-search-form" class="toolbar">
        <input id="student-search-input" name="q" placeholder="Student ID, Parent ID, or Parent email" style="min-width:260px" required>
        <button class="button primary" type="submit">Search</button>
      </form>
      <div id="student-results"><p class="muted">Enter a Student ID, Parent ID, or Parent email to search.</p></div>
    </section>

    <section class="panel">
      <h2>View students by class &amp; section</h2>
      <p class="muted">Select a class to view all enrolled students, or filter to a specific section.</p>
      <div class="form-grid" style="margin-bottom:14px">
        <label>Class
          <select id="stu-filter-class">
            <option value="">Select a class</option>
            ${classes.map(c => {
              const yr = years.find(y => y.id === c.academic_year_id);
              return `<option value="${c.id}">${esc(c.class_name)}${yr ? ` (${esc(yr.year_name)})` : ''}</option>`;
            }).join('')}
          </select>
        </label>
        <label>Section
          <select id="stu-filter-section" disabled>
            <option value="">All sections</option>
          </select>
        </label>
      </div>
      <div id="class-student-results"><p class="muted">Select a class above to view students.</p></div>
    </section>

    <section class="panel" id="student-details" hidden><div id="student-detail-header"></div><div class="toolbar" id="student-detail-tabs"><button class="button secondary" type="button" data-tab="info">Student &amp; parent info</button><button class="button secondary" type="button" data-tab="attendance">Attendance history</button><button class="button secondary" type="button" data-tab="remarks">Teacher remarks</button></div><div id="student-detail-body"></div></section>
    <section class="panel" id="student-update-panel" hidden></section>
  `;

  const classSel = view.querySelector('#stu-filter-class');
  const sectionSel = view.querySelector('#stu-filter-section');
  const classResultsBox = view.querySelector('#class-student-results');

  const loadClassStudents = async () => {
    const classId = Number(classSel.value);
    if (!classId) {
      classResultsBox.innerHTML = '<p class="muted">Select a class above to view students.</p>';
      return;
    }
    const sectionId = Number(sectionSel.value) || null;
    try {
      const url = `/students/by-class?class_id=${classId}${sectionId ? `&section_id=${sectionId}` : ''}`;
      const rows = await request(url);
      if (!rows.length) {
        classResultsBox.innerHTML = '<p class="muted">No active students found for this selection.</p>';
        return;
      }
      classResultsBox.innerHTML = table(
        ['Student Name', 'Student User ID', 'Section', 'Parent Name', 'Parent Email', 'Parent Phone'],
        rows.map(r => [
          esc(r.full_name),
          esc(r.student_user_code || '—'),
          esc(r.section_name),
          esc(r.parent_name),
          esc(r.parent_email),
          esc(r.parent_phone || '—'),
        ])
      );
    } catch (error) { showToast(error.message, true); }
  };

  classSel.addEventListener('change', () => {
    const classId = Number(classSel.value);
    if (!classId) {
      sectionSel.innerHTML = '<option value="">All sections</option>';
      sectionSel.disabled = true;
    } else {
      const matching = sections.filter(s => s.class_id === classId);
      sectionSel.disabled = false;
      sectionSel.innerHTML = `<option value="">All sections</option>${matching.map(s => `<option value="${s.id}">${esc(s.section_name)}</option>`).join('')}`;
    }
    loadClassStudents();
  });

  sectionSel.addEventListener('change', loadClassStudents);

  let activeDetails = null;
  let activeTab = 'info';
  let lastQuery = '';

  const renderDetailTab = () => {
    if (!activeDetails) return;
    const body = view.querySelector('#student-detail-body');
    view.querySelectorAll('#student-detail-tabs [data-tab]').forEach(btn => {
      btn.classList.toggle('primary', btn.dataset.tab === activeTab);
      btn.classList.toggle('secondary', btn.dataset.tab !== activeTab);
    });
    if (activeTab === 'info') {
      const s = activeDetails.student;
      const e = s.current_enrollment;
      body.innerHTML = `<div class="grid"><article class="panel"><h3>Student details</h3><p><strong>Student User ID:</strong> ${esc(s.student_user_code || s.user_id || '—')}</p><p><strong>Name:</strong> ${esc(s.full_name)}</p><p><strong>Date of birth:</strong> ${dateLabel(s.date_of_birth)}</p><p><strong>Admission date:</strong> ${dateLabel(s.admission_date)}</p><p><strong>Status:</strong> ${s.is_active ? 'Active' : 'Inactive'}</p><p><strong>Current class:</strong> ${e ? `${esc(e.class_name)} · ${esc(e.section_name)} (${esc(e.year_name)})` : 'Not enrolled'}</p></article><article class="panel"><h3>Parent details</h3><p><strong>Parent User ID:</strong> ${esc(s.parent_user_code)}</p><p><strong>Name:</strong> ${esc(s.parent_name)}</p><p><strong>Email:</strong> ${esc(s.parent_email)}</p><p><strong>Phone:</strong> ${esc(s.parent_phone || '—')}</p></article></div>`;
    } else if (activeTab === 'attendance') {
      const rows = activeDetails.attendance_history;
      body.innerHTML = rows.length
        ? table(['Date', 'Year', 'Class / Section', 'Status', 'Remarks'], rows.map(r => [dateLabel(r.attendance_date), esc(r.year_name), `${esc(r.class_name)} · ${esc(r.section_name)}`, esc(r.status), esc(r.remarks || '—')]))
        : '<p class="muted">No attendance records found for this student.</p>';
    } else if (activeTab === 'remarks') {
      const rows = activeDetails.teacher_remarks;
      body.innerHTML = rows.length
        ? table(['Date', 'Class / Section', 'Homework', 'Focus', 'Participation', 'Teacher remarks'], rows.map(r => [dateLabel(r.report_date), `${esc(r.class_name)} · ${esc(r.section_name)}`, esc(r.homework_status), esc(r.focus_level), esc(r.participation), esc(r.remarks || '—')]))
        : '<p class="muted">No teacher remarks found for this student.</p>';
    }
  };

  const loadStudentDetails = async studentId => {
    try {
      activeDetails = await request(`/students/${studentId}/details`);
      view.querySelector('#student-update-panel').hidden = true;
      view.querySelector('#student-details').hidden = false;
      view.querySelector('#student-detail-header').innerHTML = `<h2>${esc(activeDetails.student.full_name)} <small class="muted">(${esc(activeDetails.student.student_user_code || activeDetails.student.user_id || 'No User ID')})</small></h2>`;
      activeTab = 'info';
      renderDetailTab();
    } catch (error) { showToast(error.message, true); }
  };

  const openUpdateStudent = async studentId => {
    try {
      const [details, classes, sections] = await Promise.all([
        request(`/students/${studentId}/details`),
        request('/classes'),
        request('/sections'),
      ]);
      const s = details.student;
      const e = s.current_enrollment;
      view.querySelector('#student-details').hidden = true;
      const panel = view.querySelector('#student-update-panel');
      panel.hidden = false;

      const yearClasses = e ? classes.filter(c => c.academic_year_id === e.academic_year_id) : [];
      panel.innerHTML = `
        <h2>Update student · ${esc(s.full_name)} (#${s.id})</h2>
        <form id="student-update-form" class="form-grid">
          <label>Full name<input name="full_name" value="${esc(s.full_name)}" required maxlength="150"></label>
          <label>Date of birth<input name="date_of_birth" type="date" value="${s.date_of_birth || ''}"></label>
          <label>Admission date<input name="admission_date" type="date" value="${s.admission_date}" required></label>
          <label>Student status<select name="is_active"><option value="true" ${s.is_active ? 'selected' : ''}>Active</option><option value="false" ${!s.is_active ? 'selected' : ''}>Inactive</option></select></label>
          ${e ? `
            <label>Class (${esc(e.year_name)})<select id="upd-class">${yearClasses.map(c => `<option value="${c.id}" ${c.id === e.class_id ? 'selected' : ''}>${esc(c.class_name)}</option>`).join('')}</select></label>
            <label>Section<select id="upd-section" name="section_id"></select></label>
            <label>Section change reason<input name="change_reason" placeholder="Optional"></label>
          ` : '<p class="muted">Student has no enrollment yet. Use Enrollments to assign a class.</p>'}
          <div class="toolbar">
            <button class="button primary" type="submit">Save changes</button>
            <button class="button secondary" type="button" id="inactivate-parent-btn">Inactivate parent user (${esc(s.parent_user_code)})</button>
            <button class="button secondary" type="button" id="cancel-update-btn">Cancel</button>
          </div>
        </form>
      `;

      if (e) {
        const classSel = panel.querySelector('#upd-class');
        const sectionSel = panel.querySelector('#upd-section');
        const fillSections = (selectId = null) => {
          const cid = Number(classSel.value);
          const matching = sections.filter(sec => sec.class_id === cid);
          sectionSel.innerHTML = matching.map(sec => `<option value="${sec.id}" ${sec.id === selectId ? 'selected' : ''}>${esc(sec.section_name)}</option>`).join('');
        };
        classSel.addEventListener('change', () => fillSections());
        fillSections(e.section_id);
      }

      panel.querySelector('#cancel-update-btn').addEventListener('click', () => { panel.hidden = true; });
      panel.querySelector('#inactivate-parent-btn').addEventListener('click', async () => {
        try {
          await request(`/accounts/${s.parent_user_id}`, { method: 'PATCH', body: JSON.stringify({ is_active: false }) });
          showToast(`User ${s.parent_user_code} inactivated.`);
        } catch (error) { showToast(error.message, true); }
      });

      panel.querySelector('#student-update-form').addEventListener('submit', async ev => {
        ev.preventDefault();
        const raw = Object.fromEntries(new FormData(ev.currentTarget));
        try {
          await request(`/students/${s.id}`, {
            method: 'PUT',
            body: JSON.stringify({
              parent_id: s.parent_id,
              full_name: raw.full_name,
              date_of_birth: raw.date_of_birth || null,
              admission_date: raw.admission_date,
              is_active: raw.is_active === 'true',
            }),
          });
          if (e && raw.section_id && Number(raw.section_id) !== e.section_id) {
            await request(`/enrollments/${e.enrollment_id}/move`, {
              method: 'POST',
              body: JSON.stringify({ section_id: Number(raw.section_id), change_reason: raw.change_reason || null }),
            });
          }
          showToast('Student updated.');
          panel.hidden = true;
          if (lastQuery) await runSearch(lastQuery);
        } catch (error) { showToast(error.message, true); }
      });
    } catch (error) { showToast(error.message, true); }
  };

  const runSearch = async query => {
    lastQuery = query;
    try {
      const results = await request(`/students/search?q=${encodeURIComponent(query)}`);
      const container = view.querySelector('#student-results');
      if (!results.length) {
        container.innerHTML = '<p class="muted">No matching students found.</p>';
        return;
      }
      container.innerHTML = table(
        ['Student User ID', 'Student', 'Parent User ID', 'Parent email', 'Class / Section', 'Status', 'Actions'],
        results.map(s => [
          esc(s.student_user_code || s.user_id || '—'),
          esc(s.full_name),
          esc(s.parent_user_code),
          esc(s.parent_email),
          s.current_enrollment ? `${esc(s.current_enrollment.class_name)} · ${esc(s.current_enrollment.section_name)}` : '—',
          s.is_active ? 'Active' : 'Inactive',
          `<div class="toolbar"><button class="button secondary view-student" data-id="${s.id}">View details</button><button class="button secondary update-student" data-id="${s.id}">Update student</button></div>`,
        ])
      );
      container.querySelectorAll('.view-student').forEach(btn => btn.addEventListener('click', () => loadStudentDetails(btn.dataset.id)));
      container.querySelectorAll('.update-student').forEach(btn => btn.addEventListener('click', () => openUpdateStudent(btn.dataset.id)));
    } catch (error) { showToast(error.message, true); }
  };

  view.querySelectorAll('#student-detail-tabs [data-tab]').forEach(btn => btn.addEventListener('click', () => {
    activeTab = btn.dataset.tab;
    renderDetailTab();
  }));
  view.querySelector('#student-search-form').addEventListener('submit', e => {
    e.preventDefault();
    runSearch(view.querySelector('#student-search-input').value.trim());
  });
}

async function showTeachers() {
  view.innerHTML = `
    <section class="panel">
      <h2>Teachers</h2>
      <p class="muted">Search by teacher name, User ID (e.g. TCH_01), or email, or view all teachers.</p>
      <form id="teacher-search-form" class="toolbar">
        <input id="teacher-search-input" placeholder="Teacher name, User ID, or email" style="min-width:260px">
        <button class="button primary" type="submit">Search</button>
        <button class="button secondary" type="button" id="show-all-teachers-btn">Show all teachers</button>
      </form>
      <div id="teacher-results"><p class="muted">Enter a teacher name, User ID, or email to search, or click "Show all teachers".</p></div>
    </section>
  `;

  const loadTeachers = async (q = '') => {
    const box = view.querySelector('#teacher-results');
    try {
      const list = await request(`/accounts/teachers/details${q ? `?q=${encodeURIComponent(q)}` : ''}`);
      box.innerHTML = list.length
        ? table(
            ['Teacher Name', 'User ID', 'Email', 'Date of joining', 'Dedicated section', 'Class', 'Status'],
            list.map(t => [
              esc(t.full_name),
              esc(t.user_code),
              esc(t.email),
              dateLabel(t.hire_date),
              esc(t.section_name || 'Not assigned'),
              esc(t.class_name || '—'),
              t.is_active ? 'Active' : 'Inactive',
            ])
          )
        : '<p class="muted">No matching teachers found.</p>';
    } catch (error) {
      showToast(error.message, true);
    }
  };

  view.querySelector('#teacher-search-form').addEventListener('submit', e => {
    e.preventDefault();
    const q = view.querySelector('#teacher-search-input').value.trim();
    if (!q) {
      showToast('Enter a teacher name, User ID, or email to search.', true);
      return;
    }
    loadTeachers(q);
  });
  view.querySelector('#show-all-teachers-btn').addEventListener('click', () => {
    view.querySelector('#teacher-search-input').value = '';
    loadTeachers('');
  });
}

async function showAcademics() {
  const [years, classes, sections, teachers] = await Promise.all([request('/academic-years'), request('/classes'), request('/sections'), request('/accounts/teachers')]);
  view.innerHTML = `<section class="panel"><h2>Academic years</h2><form id="year-form" class="form-grid"><label>Name<input name="year_name" placeholder="2026–2027" required maxlength="20"></label><label>Starts<input name="start_date" type="date" required></label><label>Ends<input name="end_date" type="date" required></label><label>Status<select name="status"><option value="upcoming">Upcoming</option><option value="active">Active</option><option value="completed">Closed</option></select></label><button class="button primary">Save year</button></form>${table(['Year','Starts','Ends','Status'], years.map(x => [esc(x.year_name), dateLabel(x.start_date), dateLabel(x.end_date), esc(x.status)]))}</section>
  <section class="panel"><h2>Classes</h2><form id="class-form" class="form-grid"><label>Academic year<select name="academic_year_id" required>${years.map(x => `<option value="${x.id}">${esc(x.year_name)}</option>`).join('')}</select></label><label>Class name<input name="class_name" required maxlength="100"></label><label>Description<input name="description"></label><button class="button primary">Add class</button></form>${table(['Year ID','Class','Description'], classes.map(x => [x.academic_year_id, esc(x.class_name), esc(x.description || '')]))}</section>
  <section class="panel"><h2>Sections and dedicated teachers</h2><form id="section-form" class="form-grid"><label>Class<select name="class_id" required>${classes.map(x => `<option value="${x.id}" data-year="${x.academic_year_id}">${esc(x.class_name)} (#${x.id})</option>`).join('')}</select></label><label>Section<input name="section_name" required maxlength="50"></label><label>Capacity<input name="capacity" type="number" min="1" value="15" required></label><label>Teacher<select name="teacher_id"><option value="">None (assign later)</option>${teachers.map(x => `<option value="${x.id}">${esc(x.full_name)}</option>`).join('')}</select></label><button class="button primary">Create section</button></form>${table(['Section','Class ID','Year ID','Capacity'], sections.map(x => [esc(x.section_name), x.class_id, x.academic_year_id, x.capacity]))}</section>`;
  view.querySelector('#year-form').addEventListener('submit', async e => { e.preventDefault(); const data = Object.fromEntries(new FormData(e.currentTarget)); try { await request('/academic-years', { method: 'POST', body: JSON.stringify(data) }); showToast('Academic year created.'); await showAcademics(); } catch (error) { showToast(error.message, true); } });
  view.querySelector('#class-form').addEventListener('submit', async e => { e.preventDefault(); const data = Object.fromEntries(new FormData(e.currentTarget)); data.academic_year_id = Number(data.academic_year_id); data.description ||= null; try { await request('/classes', { method: 'POST', body: JSON.stringify(data) }); showToast('Class created.'); await showAcademics(); } catch (error) { showToast(error.message, true); } });
  view.querySelector('#section-form').addEventListener('submit', async e => { e.preventDefault(); const data = Object.fromEntries(new FormData(e.currentTarget)); const chosen = e.currentTarget.elements.class_id.selectedOptions[0]; data.academic_year_id = Number(chosen.dataset.year); data.class_id = Number(data.class_id); data.teacher_id = data.teacher_id ? Number(data.teacher_id) : null; data.capacity = Number(data.capacity); try { await request('/sections', { method: 'POST', body: JSON.stringify(data) }); showToast(data.teacher_id ? 'Section and teacher assignment created.' : 'Section created without a teacher.'); await showAcademics(); } catch (error) { showToast(error.message, true); } });
}

async function showSectionDetails() {
  const [years, classes, sections, teachers] = await Promise.all([
    request('/academic-years'),
    request('/classes'),
    request('/sections'),
    request('/accounts/teachers'),
  ]);

  view.innerHTML = `
    <section class="panel">
      <h2>Select class &amp; section</h2>
      <p class="muted" style="margin-bottom:14px">Choose a class and section to view capacity, student count, assigned teacher, and enrolled students.</p>
      <div class="form-grid">
        <label>Class
          <select id="sd-class">
            <option value="">Select a class</option>
            ${classes.map(c => {
              const yr = years.find(y => y.id === c.academic_year_id);
              return `<option value="${c.id}">${esc(c.class_name)}${yr ? ` (${esc(yr.year_name)})` : ''}</option>`;
            }).join('')}
          </select>
        </label>
        <label>Section
          <select id="sd-section" disabled>
            <option value="">Select a section</option>
          </select>
        </label>
      </div>
    </section>
    <div id="sd-content"></div>
  `;

  const classSelect = view.querySelector('#sd-class');
  const sectionSelect = view.querySelector('#sd-section');
  const content = view.querySelector('#sd-content');

  const fillSections = () => {
    const classId = Number(classSelect.value);
    content.innerHTML = '';
    if (!classId) {
      sectionSelect.innerHTML = '<option value="">Select a section</option>';
      sectionSelect.disabled = true;
      return;
    }
    const matching = sections.filter(s => s.class_id === classId);
    sectionSelect.disabled = false;
    sectionSelect.innerHTML = `<option value="">Select a section</option>${matching.map(s => `<option value="${s.id}">${esc(s.section_name)}</option>`).join('')}`;
  };

  const loadSectionDetails = async sectionId => {
    if (!sectionId) {
      content.innerHTML = '';
      return;
    }
    try {
      const details = await request(`/sections/${sectionId}/details`);
      const s = details.section;
      const teacher = details.assigned_teacher;
      const availableSeats = Math.max(0, s.capacity - details.total_students);

      content.innerHTML = `
        <div class="p-stats">
          <article class="p-stat-card">
            <div class="p-stat-icon blue">🎓</div>
            <div>
              <div class="p-stat-value">${details.total_students}</div>
              <div class="p-stat-label">Total students</div>
            </div>
          </article>
          <article class="p-stat-card">
            <div class="p-stat-icon green">💺</div>
            <div>
              <div class="p-stat-value">${s.capacity}</div>
              <div class="p-stat-label">Seat capacity (${availableSeats} available)</div>
            </div>
          </article>
          <article class="p-stat-card">
            <div class="p-stat-icon warm">👩‍🏫</div>
            <div>
              <div class="p-stat-value" style="font-size:20px">${teacher ? esc(teacher.full_name) : 'Not assigned'}</div>
              <div class="p-stat-label">${teacher ? esc(teacher.user_code) : 'No teacher assigned'}</div>
            </div>
          </article>
        </div>

        <section class="panel">
          <h2>Update section · ${esc(details.class_name)} — ${esc(s.section_name)}</h2>
          <form id="sd-update-form" class="form-grid">
            <label>Seat capacity
              <input name="capacity" type="number" min="${Math.max(1, details.total_students)}" value="${s.capacity}" required>
            </label>
            <label>Assigned teacher
              <select name="teacher_id">
                <option value="">None (Unassign teacher)</option>
                ${teachers.map(t => `<option value="${t.id}" ${teacher && teacher.id === t.id ? 'selected' : ''}>${esc(t.full_name)}</option>`).join('')}
              </select>
            </label>
            <button class="button primary" type="submit">Update section</button>
          </form>
        </section>

        <section class="panel">
          <div class="p-section-head" style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px">
            <h2 style="margin:0">Students in this section (${details.total_students})</h2>
            <button class="button secondary" type="button" id="sd-toggle-students">Show student list</button>
          </div>
          <div id="sd-student-list" hidden>
            ${details.students.length
              ? table(
                  ['Student User ID', 'Student Name', 'Date of birth', 'Parent Name', 'Parent User ID', 'Parent Phone', 'Enrolled'],
                  details.students.map(st => [
                    esc(st.student_user_code || '—'),
                    esc(st.full_name),
                    dateLabel(st.date_of_birth),
                    esc(st.parent_name),
                    esc(st.parent_user_code),
                    esc(st.parent_phone || '—'),
                    dateLabel(st.enrollment_date),
                  ])
                )
              : '<p class="muted">No active students enrolled in this section yet.</p>'}
          </div>
        </section>
      `;

      const toggleBtn = content.querySelector('#sd-toggle-students');
      const studentBox = content.querySelector('#sd-student-list');
      toggleBtn.addEventListener('click', () => {
        studentBox.hidden = !studentBox.hidden;
        toggleBtn.textContent = studentBox.hidden ? 'Show student list' : 'Hide student list';
      });

      content.querySelector('#sd-update-form').addEventListener('submit', async ev => {
        ev.preventDefault();
        const raw = Object.fromEntries(new FormData(ev.currentTarget));
        try {
          await request(`/sections/${s.id}`, {
            method: 'PUT',
            body: JSON.stringify({
              academic_year_id: s.academic_year_id,
              class_id: s.class_id,
              section_name: s.section_name,
              capacity: Number(raw.capacity),
              teacher_id: raw.teacher_id ? Number(raw.teacher_id) : null,
            }),
          });
          showToast('Section updated.');
          await loadSectionDetails(s.id);
        } catch (error) {
          showToast(error.message, true);
        }
      });
    } catch (error) {
      showToast(error.message, true);
    }
  };

  classSelect.addEventListener('change', fillSections);
  sectionSelect.addEventListener('change', () => loadSectionDetails(Number(sectionSelect.value)));
}

async function showEnrollments() {
  const [years, classes, sections] = await Promise.all([
    request('/academic-years'), request('/classes'), request('/sections')
  ]);
  const defaultYearId = (years.find(y => y.status === 'active') || years[0])?.id || '';

  view.innerHTML = `<section class="panel"><h2>Enroll student</h2>
    <form id="complete-enrollment-form">
      <h3>1. Student information</h3>
      <label class="check-label"><input type="checkbox" id="existing-student-toggle"> Student already exists</label>
      <div class="toolbar" id="existing-student-lookup" hidden>
        <input id="existing-student-query" placeholder="Enter Student User ID">
        <button class="button secondary" type="button" id="lookup-student-btn">Retrieve student</button>
      </div>
      <div class="form-grid">
        <label>Student full name<input id="student-full-name" name="student_full_name" required maxlength="150"></label>
        <label>Date of birth<input id="student-dob" name="student_dob" type="date"></label>
        <label>Admission date<input id="student-admission-date" name="student_admission_date" type="date" value="${dateInput()}" required></label>
      </div>

      <h3>2. Parent information</h3>
      <label class="check-label"><input type="checkbox" id="existing-parent-toggle"> Parent already exists</label>
      <div class="toolbar" id="existing-parent-lookup" hidden>
        <input id="existing-parent-query" placeholder="Enter Parent User ID or Email">
        <button class="button secondary" type="button" id="lookup-parent-btn">Retrieve parent</button>
      </div>
      <div class="form-grid">
        <label>Parent full name<input id="parent-full-name" name="parent_full_name" required maxlength="150"></label>
        <label>Parent email<input id="parent-email" name="parent_email" type="email" required maxlength="255"></label>
        <label>Parent phone<input id="parent-phone" name="parent_phone" maxlength="30"></label>
      </div>

      <h3>3. Class and section</h3>
      <div class="form-grid">
        <label>Academic year<select id="enroll-year" name="academic_year_id" required>${years.map(x => `<option value="${x.id}" ${x.id === defaultYearId ? 'selected' : ''}>${esc(x.year_name)}</option>`).join('')}</select></label>
        <label>Class<select id="enroll-class" name="class_id" required></select></label>
        <label>Section<select id="enroll-section" name="section_id" required></select></label>
        <label>Enrollment date<input name="enrollment_date" type="date" value="${dateInput()}" required></label>
      </div>
      <button class="button primary" type="submit">Complete enrollment</button>
    </form>
    <p id="enrollment-result" class="message" aria-live="polite"></p>
  </section>`;

  let existingStudentId = null;
  let existingParentId = null;

  const studentToggle = view.querySelector('#existing-student-toggle');
  const parentToggle = view.querySelector('#existing-parent-toggle');
  const studentLookup = view.querySelector('#existing-student-lookup');
  const parentLookup = view.querySelector('#existing-parent-lookup');
  const studentFields = ['#student-full-name', '#student-dob', '#student-admission-date'].map(sel => view.querySelector(sel));
  const parentFields = ['#parent-full-name', '#parent-email', '#parent-phone'].map(sel => view.querySelector(sel));

  const setStudentReadOnly = locked => studentFields.forEach(el => { el.readOnly = locked; });
  const setParentReadOnly = locked => parentFields.forEach(el => { el.readOnly = locked; });

  const yearSelect = view.querySelector('#enroll-year');
  const classSelect = view.querySelector('#enroll-class');
  const sectionSelect = view.querySelector('#enroll-section');

  const updateSections = () => {
    const classId = Number(classSelect.value);
    const matching = sections.filter(s => s.class_id === classId);
    sectionSelect.innerHTML = matching.length
      ? matching.map(s => `<option value="${s.id}">${esc(s.section_name)}</option>`).join('')
      : '<option value="">No sections in this class</option>';
  };

  const updateClasses = () => {
    const yearId = Number(yearSelect.value);
    const matching = classes.filter(c => c.academic_year_id === yearId);
    classSelect.innerHTML = matching.length
      ? matching.map(c => `<option value="${c.id}">${esc(c.class_name)}</option>`).join('')
      : '<option value="">No classes in this year</option>';
    updateSections();
  };

  yearSelect.addEventListener('change', updateClasses);
  classSelect.addEventListener('change', updateSections);
  updateClasses();

  studentToggle.addEventListener('change', () => {
    studentLookup.hidden = !studentToggle.checked;
    if (!studentToggle.checked) {
      existingStudentId = null;
      setStudentReadOnly(false);
      studentFields[0].value = '';
      studentFields[1].value = '';
      studentFields[2].value = dateInput();
    }
  });

  parentToggle.addEventListener('change', () => {
    parentLookup.hidden = !parentToggle.checked;
    if (!parentToggle.checked) {
      existingParentId = null;
      setParentReadOnly(false);
      parentFields.forEach(el => { el.value = ''; });
    }
  });

  view.querySelector('#lookup-student-btn').addEventListener('click', async () => {
    const q = view.querySelector('#existing-student-query').value.trim();
    if (!q) { showToast('Enter a Student ID.', true); return; }
    try {
      const results = await request(`/students/search?q=${encodeURIComponent(q)}`);
      const match = results.find(s => s.student_user_code === q.toUpperCase() || String(s.user_id) === q) || results[0];
      if (!match) { showToast('Student not found.', true); return; }
      existingStudentId = match.id;
      existingParentId = match.parent_id;
      view.querySelector('#student-full-name').value = match.full_name;
      view.querySelector('#student-dob').value = match.date_of_birth || '';
      view.querySelector('#student-admission-date').value = match.admission_date || dateInput();
      setStudentReadOnly(true);

      parentToggle.checked = true;
      parentLookup.hidden = false;
      view.querySelector('#existing-parent-query').value = match.parent_user_code;
      view.querySelector('#parent-full-name').value = match.parent_name;
      view.querySelector('#parent-email').value = match.parent_email;
      view.querySelector('#parent-phone').value = match.parent_phone || '';
      setParentReadOnly(true);
      showToast('Student and parent information loaded. Select the class and section.');
    } catch (error) { showToast(error.message, true); }
  });

  view.querySelector('#lookup-parent-btn').addEventListener('click', async () => {
    const q = view.querySelector('#existing-parent-query').value.trim();
    if (!q) { showToast('Enter a Parent ID or email.', true); return; }
    try {
      const parent = await request(`/accounts/parents/lookup?q=${encodeURIComponent(q)}`);
      existingParentId = parent.id;
      view.querySelector('#parent-full-name').value = parent.full_name;
      view.querySelector('#parent-email').value = parent.email;
      view.querySelector('#parent-phone').value = parent.phone || '';
      setParentReadOnly(true);
      showToast('Parent information loaded.');
    } catch (error) { showToast(error.message, true); }
  });

  view.querySelector('#complete-enrollment-form').addEventListener('submit', async e => {
    e.preventDefault();
    const form = e.currentTarget;
    const raw = Object.fromEntries(new FormData(form));
    if (studentToggle.checked && !existingStudentId) {
      showToast('Retrieve the existing student before submitting.', true);
      return;
    }
    if (parentToggle.checked && !existingParentId) {
      showToast('Retrieve the existing parent before submitting.', true);
      return;
    }
    const payload = {
      student_id: existingStudentId,
      student: existingStudentId ? null : {
        full_name: raw.student_full_name,
        date_of_birth: raw.student_dob || null,
        admission_date: raw.student_admission_date,
      },
      parent_id: existingParentId,
      parent: existingParentId ? null : {
        full_name: raw.parent_full_name,
        email: raw.parent_email,
        phone: raw.parent_phone || null,
      },
      academic_year_id: Number(raw.academic_year_id),
      section_id: Number(raw.section_id),
      enrollment_date: raw.enrollment_date,
    };
    try {
      const yearName = yearSelect.selectedOptions[0]?.textContent || '';
      const className = classSelect.selectedOptions[0]?.textContent || '';
      const sectionName = sectionSelect.selectedOptions[0]?.textContent || '';
      const result = await request('/enrollments/complete', { method: 'POST', body: JSON.stringify(payload) });
      showToast('Enrollment completed.');
      view.innerHTML = `
        <section class="panel">
          <h2>Enrollment completed</h2>
          <p class="muted">The student has been enrolled successfully. Review the details below.</p>
          <div class="grid">
            <article class="panel">
              <h3>Student information</h3>
              <p><strong>Student User ID:</strong> ${esc(result.student_user_code || result.student_user_id || '—')}</p>
              <p><strong>Name:</strong> ${esc(result.student_name)}</p>
              <p><strong>Date of birth:</strong> ${dateLabel(result.student_dob)}</p>
              <p><strong>Admission date:</strong> ${dateLabel(result.admission_date)}</p>
              <p><strong>Status:</strong> ${result.student_created ? 'New student' : 'Existing student'}</p>
            </article>
            <article class="panel">
              <h3>Parent information</h3>
              <p><strong>Parent User ID:</strong> ${esc(result.user_code)}</p>
              <p><strong>Name:</strong> ${esc(result.parent_name)}</p>
              <p><strong>Email:</strong> ${esc(result.email)}</p>
              <p><strong>Phone:</strong> ${esc(result.parent_phone || '—')}</p>
            </article>
            <article class="panel">
              <h3>Class &amp; section</h3>
              <p><strong>Academic year:</strong> ${esc(yearName)}</p>
              <p><strong>Class:</strong> ${esc(className)}</p>
              <p><strong>Section:</strong> ${esc(sectionName)}</p>
              <p><strong>Enrollment date:</strong> ${dateLabel(result.enrollment.enrollment_date)}</p>
            </article>
          </div>
          ${result.parent_created ? `
            <article class="panel" style="border:2px solid var(--green,#315e43);background:#f3f8f5;margin-top:16px">
              <h3>New parent login credentials</h3>
              <p><strong>User ID:</strong> <mark style="padding:2px 8px;font-weight:700">${esc(result.user_code)}</mark></p>
              <p><strong>One-time login key:</strong> <mark style="padding:2px 8px;font-weight:700;font-size:1.1em">${esc(result.temporary_password)}</mark></p>
              <p><strong>Login email:</strong> ${esc(result.email)}</p>
              <p class="muted">Provide this User ID and 4-digit one-time key to the parent for first-time sign in.</p>
            </article>
          ` : `
            <p class="message" style="margin-top:16px">Existing parent account (<strong>${esc(result.user_code)}</strong>) was linked. No new User ID or one-time key was generated.</p>
          `}
          <div class="toolbar" style="margin-top:16px">
            <button class="button primary" type="button" id="enroll-another-btn">Enroll another student</button>
          </div>
        </section>
      `;
      view.querySelector('#enroll-another-btn').addEventListener('click', () => showEnrollments());
    } catch (error) { showToast(error.message, true); }
  });
}
