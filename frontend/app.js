const API = '/api/v1';
const tokenKey = 'preschool-connect-token';
const state = { token: sessionStorage.getItem(tokenKey), me: null, students: [], sessions: [], enrollments: [], relationships: [], parents: [], mode: null, recordId: null, toastTimer: null };
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

$('#today').textContent = new Intl.DateTimeFormat(undefined, { weekday: 'short', month: 'short', day: 'numeric' }).format(new Date());

function showToast(message, error = false) {
  const toast = $('#toast'); toast.textContent = message; toast.classList.toggle('error', error); toast.classList.add('show');
  clearTimeout(state.toastTimer); state.toastTimer = setTimeout(() => toast.classList.remove('show'), 3200);
}

function apiError(body, status) {
  if (typeof body?.detail === 'string') return body.detail;
  if (Array.isArray(body?.detail)) return body.detail.map(item => item.msg).join('. ');
  return `Request failed (${status})`;
}

async function request(path, options = {}) {
  const headers = { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...(state.token ? { Authorization: `Bearer ${state.token}` } : {}), ...options.headers };
  let response;
  try { response = await fetch(`${API}${path}`, { ...options, headers }); }
  catch { throw new Error('Cannot reach the API. Check that the backend is running.'); }
  if (!response.ok) {
    let body = {};
    try { body = await response.json(); } catch { /* Use status fallback. */ }
    if (response.status === 401 && state.token) logout(false);
    throw new Error(apiError(body, response.status));
  }
  return response.status === 204 ? null : response.json();
}

function initials(value = '') { return value.trim().split(/\s+/).slice(0, 2).map(part => part[0] || '').join('').toUpperCase() || 'PC'; }
function niceDate(value) { if (!value) return '—'; return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${value.slice(0, 10)}T00:00:00Z`)); }
function fullName(profile) { return profile?.full_name || state.me?.user?.email || 'Your account'; }
function hasRole(role) { return state.me?.roles?.includes(role); }

function switchAuth(mode) {
  const register = mode === 'register';
  const parent = mode === 'parent-login' || register;
  $('#login-form').hidden = register; $('#register-form').hidden = !register;
  $('#parent-signup-prompt').hidden = !parent || register;
  $$('[data-mode="admin-login"], [data-mode="parent-login"]').forEach(tab => tab.classList.toggle('selected', tab.dataset.mode === (parent ? 'parent-login' : 'admin-login')));
  $('#auth-title').textContent = register ? 'Join your school community' : parent ? 'Welcome, parents' : 'Admin sign in';
  $('#auth-subtitle').textContent = register ? 'Create a parent account to get started.' : parent ? 'Sign in to view your linked children and school updates.' : 'Sign in to manage your preschool community.';
  $('#login-email-label').firstChild.textContent = parent ? 'Email address' : 'Admin email address';
  $('#login-error').textContent = ''; $('#register-error').textContent = '';
  state.authMode = mode;
}

function showAuth() { $('#workspace').hidden = true; $('#auth-screen').hidden = false; switchAuth('admin-login'); }

async function enterWorkspace(token) {
  state.token = token; sessionStorage.setItem(tokenKey, token);
  try {
    state.me = await request('/auth/me');
    $('#auth-screen').hidden = true; $('#workspace').hidden = false;
    configureNavigation(); fillProfile(); await refreshData(); openView('overview');
  } catch (error) {
    if (state.token) showToast(error.message, true);
    logout(false);
  }
}

function logout(showMessage = true) {
  state.token = null; state.me = null; state.students = []; state.sessions = []; state.enrollments = []; state.relationships = []; state.parents = [];
  sessionStorage.removeItem(tokenKey); showAuth();
  if (showMessage) showToast('You have signed out.');
}

function configureNavigation() {
  const authority = hasRole('authority');
  const teacher = hasRole('teacher') && !hasRole('parent') && !authority;
  $$('.authority-only').forEach(element => { element.hidden = !authority; });
  $('[data-view="students"]').hidden = teacher;
  $('[data-view="enrollments"]').hidden = teacher;
  $('#teacher-notice').hidden = !teacher;
  $('#welcome-title').textContent = `Welcome, ${fullName(state.me.parent || state.me.teacher || state.me.authority).split(' ')[0]}`;
  $('#welcome-subtitle').textContent = authority ? 'Here’s a little look at your preschool community.' : hasRole('parent') ? 'Here are the records for your linked children.' : 'Your school workspace and academic calendar.';
  $('#overview-list').closest('.panel').querySelector('.panel-heading h2').textContent = teacher ? 'Your workspace' : hasRole('parent') && !authority ? 'Your children' : 'Students';
  $('#overview-list').closest('.panel').querySelector('.panel-heading p').textContent = teacher ? 'Academic sessions available at your school.' : 'The little learners in your view.';
  const profile = state.me.parent || state.me.teacher || state.me.authority;
  $('#account-name').textContent = fullName(profile); $('#account-role').textContent = state.me.roles.join(' · ');
  $('#account-initials').textContent = initials(fullName(profile)); $('#top-avatar').textContent = initials(fullName(profile));
}

function fillProfile() {
  const role = state.me.roles.includes('authority') ? 'authority' : state.me.roles.includes('teacher') ? 'teacher' : 'parent';
  const profile = state.me[role];
  $('#profile-name').textContent = fullName(profile); $('#profile-email').textContent = state.me.user.email;
  $('#profile-role').textContent = state.me.roles.join(' · '); $('#profile-avatar').textContent = initials(fullName(profile));
  $('#profile-full-name').value = profile?.full_name || ''; $('#profile-phone').value = profile?.phone || '';
  $('#profile-email-input').value = state.me.user.email;
  $('#profile-form').dataset.role = role;
}

function openView(name) {
  if (name === 'relationships' && !hasRole('authority')) name = 'overview';
  if (name === 'staff' && !hasRole('authority')) name = 'overview';
  if (hasRole('teacher') && !hasRole('parent') && !hasRole('authority') && ['students', 'enrollments'].includes(name)) name = 'overview';
  $$('.view').forEach(section => section.classList.toggle('selected-view', section.id === `view-${name}`));
  $$('.nav-link').forEach(link => link.classList.toggle('selected', link.dataset.view === name));
  $('#crumb-title').textContent = ({ overview: 'Overview', students: 'Students', enrollments: 'Enrollments', sessions: 'Academic sessions', relationships: 'Family links', staff: 'Staff', profile: 'Profile' })[name];
  if (name === 'profile') fillProfile();
}

async function refreshData() {
  const status = $('#connection-status');
  try { await fetch('/health').then(response => { if (!response.ok) throw new Error(); }); status.innerHTML = '<i></i> Connected'; }
  catch { status.innerHTML = '<i></i> API unavailable'; status.classList.add('offline'); }
  const tasks = [request('/academic-sessions').then(items => { state.sessions = items; renderSessions(); })];
  if (!hasRole('teacher') || hasRole('parent') || hasRole('authority')) {
    tasks.push(request('/students').then(items => { state.students = items; renderStudents(); }));
    tasks.push(request('/enrollments').then(items => { state.enrollments = items; renderEnrollments(); }));
  } else { state.students = []; state.enrollments = []; renderStudents(); renderEnrollments(); }
  if (hasRole('authority')) {
    tasks.push(request('/parent-student-relationships').then(items => { state.relationships = items; renderRelationships(); }));
    tasks.push(request('/profiles/parents').then(items => { state.parents = items; }));
  }
  const results = await Promise.allSettled(tasks);
  results.forEach(result => { if (result.status === 'rejected') showToast(result.reason.message, true); });
  renderStudents(); renderSessions(); renderEnrollments();
  if (hasRole('authority')) renderRelationships();
  renderOverview();
}

function addCell(row, value, className = '') {
  const cell = document.createElement('td'); if (className) cell.className = className; cell.textContent = value ?? '—'; row.append(cell); return cell;
}
function makeAvatar(name) { const node = document.createElement('span'); node.className = 'child-avatar'; node.textContent = initials(name); return node; }
function makePersonCell(name, subline = '') {
  const cell = document.createElement('td'); const wrap = document.createElement('div'); wrap.className = 'person-cell'; wrap.append(makeAvatar(name));
  const text = document.createElement('span'); text.textContent = name || '—';
  if (subline) { const small = document.createElement('small'); small.textContent = subline; text.append(small); }
  wrap.append(text); cell.append(wrap); return cell;
}
function statusPill(value) { const span = document.createElement('span'); span.className = `pill${value === 'inactive' || value === 'withdrawn' || value === 'completed' ? ' inactive' : ''}`; span.textContent = value; return span; }
function actionButton(label, title, callback, danger = false) { const button = document.createElement('button'); button.type = 'button'; button.className = `icon-btn${danger ? ' delete' : ''}`; button.textContent = label; button.title = title; button.setAttribute('aria-label', title); button.addEventListener('click', callback); return button; }

function renderStudents() {
  const body = $('#students-body'); body.replaceChildren();
  const query = ($('#student-search')?.value || '').trim().toLowerCase();
  const visible = state.students.filter(item => `${item.full_name} ${item.id}`.toLowerCase().includes(query));
  visible.forEach(student => {
    const row = document.createElement('tr'); row.append(makePersonCell(student.full_name, `STU-${String(student.id).padStart(4, '0')}`));
    addCell(row, niceDate(student.date_of_birth)); addCell(row, niceDate(student.admission_date)); const statusCell = document.createElement('td'); statusCell.append(statusPill(student.is_active ? 'active' : 'inactive')); row.append(statusCell);
    if (hasRole('authority')) { const actionCell = document.createElement('td'); const actions = document.createElement('div'); actions.className = 'row-actions'; actions.append(actionButton('✎', 'Edit student', () => openRecord('student', student))); if (student.is_active) actions.append(actionButton('⌫', 'Archive student', () => archiveStudent(student), true)); actionCell.append(actions); row.append(actionCell); }
    body.append(row);
  });
  $('#students-count').textContent = visible.length; $('#nav-students').textContent = state.students.length; $('#student-stat').textContent = state.students.length;
  $('#students-empty').hidden = visible.length > 0;
}

function renderOverview() {
  $('#session-stat').textContent = state.sessions.length; $('#student-stat').textContent = state.students.length;
  const list = $('#overview-list'); list.replaceChildren();
  state.students.slice(0, 3).forEach(student => {
    const item = document.createElement('div'); item.className = 'overview-item'; item.append(makeAvatar(student.full_name));
    const text = document.createElement('span'); const name = document.createElement('b'); name.textContent = student.full_name; const detail = document.createElement('small'); detail.textContent = `Admitted ${niceDate(student.admission_date)}`; text.append(name, detail); item.append(text); list.append(item);
  });
  if (state.students.length) { $('#overview-empty').hidden = true; } else { $('#overview-empty').hidden = false; }
}

function renderSessions() {
  const grid = $('#sessions-grid'); grid.replaceChildren();
  state.sessions.forEach(session => {
    const card = document.createElement('article'); card.className = `session-card${session.is_active ? ' active' : ''}`;
    const title = document.createElement('h3'); title.textContent = session.session_name;
    const dates = document.createElement('p'); dates.textContent = `${niceDate(session.start_date)} – ${niceDate(session.end_date)}`;
    card.append(title, dates); const pill = statusPill(session.is_active ? 'active' : 'upcoming'); card.append(pill);
    if (hasRole('authority')) { const actions = document.createElement('div'); actions.className = 'row-actions'; actions.append(actionButton('✎', 'Edit session', () => openRecord('session', session)), actionButton('⌫', 'Delete session', () => deleteSession(session), true)); card.append(actions); }
    grid.append(card);
  });
  $('#sessions-empty').hidden = state.sessions.length > 0; $('#session-stat').textContent = state.sessions.length;
}

function renderEnrollments() {
  const body = $('#enrollments-body'); body.replaceChildren();
  state.enrollments.forEach(enrollment => {
    const row = document.createElement('tr'); const student = state.students.find(item => item.id === enrollment.student_id);
    addCell(row, student?.full_name || `Student #${enrollment.student_id}`);
    const session = state.sessions.find(item => item.id === enrollment.academic_session_id); addCell(row, session?.session_name || `Session #${enrollment.academic_session_id}`);
    addCell(row, niceDate(enrollment.enrollment_date)); addCell(row, niceDate(enrollment.end_date));
    const statusCell = document.createElement('td'); statusCell.append(statusPill(enrollment.status)); row.append(statusCell);
    if (hasRole('authority')) { const cell = document.createElement('td'); const actions = document.createElement('div'); actions.className = 'row-actions'; actions.append(actionButton('✎', 'Edit enrollment', () => openRecord('enrollment', enrollment))); cell.append(actions); row.append(cell); }
    body.append(row);
  });
  $('#enrollment-count').textContent = state.enrollments.length; $('#enrollments-empty').hidden = state.enrollments.length > 0;
}

function renderRelationships() {
  const body = $('#relationships-body'); body.replaceChildren();
  state.relationships.forEach(relation => {
    const row = document.createElement('tr');
    const student = state.students.find(item => item.id === relation.student_id); const parent = state.parents.find(item => item.id === relation.parent_id);
    addCell(row, student?.full_name || `Student #${relation.student_id}`); addCell(row, parent?.full_name || `Parent #${relation.parent_id}`); addCell(row, relation.relationship_to_child || '—'); addCell(row, niceDate(relation.created_at));
    const cell = document.createElement('td'); const actions = document.createElement('div'); actions.className = 'row-actions'; actions.append(actionButton('✎', 'Edit family link', () => openRecord('relationship', relation)), actionButton('⌫', 'Remove family link', () => deleteRelationship(relation), true)); cell.append(actions); row.append(cell); body.append(row);
  });
  $('#relationships-count').textContent = state.relationships.length; $('#relationships-empty').hidden = state.relationships.length > 0;
}

function addField(labelText, name, value = '', type = 'text', options = null, wide = false) {
  const label = document.createElement('label'); if (wide) label.classList.add('span-2'); label.append(document.createTextNode(labelText));
  let input;
  if (options) {
    input = document.createElement('select');
    options.forEach(option => { const element = document.createElement('option'); element.value = option.value; element.textContent = option.label; input.append(element); });
    if (value !== undefined && value !== null) input.value = String(value);
  } else {
    input = document.createElement('input'); input.type = type; if (value !== undefined && value !== null) input.value = value;
  }
  input.name = name; if (type === 'date') input.max = name === 'date_of_birth' ? new Date().toISOString().slice(0, 10) : '';
  label.append(input); $('#dialog-fields').append(label);
}

function openRecord(kind, record = null) {
  state.mode = kind; state.recordId = record?.id ?? null; $('#dialog-fields').replaceChildren(); $('#dialog-error').textContent = '';
  const edit = Boolean(record); const verbs = { student: ['Student record', edit ? 'Edit student' : 'Add student'], session: ['Academic session', edit ? 'Edit session' : 'Add session'], enrollment: ['Enrollment record', edit ? 'Edit enrollment' : 'New enrollment'], relationship: ['Family connection', edit ? 'Edit family link' : 'Link a family'] };
  $('#dialog-eyebrow').textContent = verbs[kind][0].toUpperCase(); $('#dialog-title').textContent = verbs[kind][1]; $('#dialog-save').textContent = edit ? 'Save changes' : 'Save';
  if (kind === 'student') {
    addField('Full name', 'full_name', record?.full_name || ''); addField('Date of birth', 'date_of_birth', record?.date_of_birth || '', 'date'); addField('Admission date', 'admission_date', record?.admission_date || new Date().toISOString().slice(0, 10), 'date');
    addField('Status', 'is_active', String(record?.is_active ?? true), 'text', [{ value: 'true', label: 'Active' }, { value: 'false', label: 'Inactive' }]);
  } else if (kind === 'session') {
    addField('Session name', 'session_name', record?.session_name || ''); addField('Start date', 'start_date', record?.start_date || '', 'date'); addField('End date', 'end_date', record?.end_date || '', 'date');
    addField('Status', 'is_active', String(record?.is_active ?? false), 'text', [{ value: 'false', label: 'Upcoming / inactive' }, { value: 'true', label: 'Active' }]);
  } else if (kind === 'enrollment') {
    const studentOptions = state.students.map(item => ({ value: item.id, label: `${item.full_name} (#${item.id})` }));
    const sessionOptions = state.sessions.map(item => ({ value: item.id, label: item.session_name }));
    addField('Student', 'student_id', record?.student_id, 'text', studentOptions, true); addField('Academic session', 'academic_session_id', record?.academic_session_id, 'text', sessionOptions, true);
    addField('Enrollment date', 'enrollment_date', record?.enrollment_date || new Date().toISOString().slice(0, 10), 'date'); addField('End date', 'end_date', record?.end_date || '', 'date');
    addField('Status', 'status', record?.status || 'active', 'text', ['active', 'completed', 'withdrawn'].map(value => ({ value, label: value[0].toUpperCase() + value.slice(1) })));
  } else {
    const studentOptions = state.students.map(item => ({ value: item.id, label: `${item.full_name} (#${item.id})` }));
    const parentOptions = state.parents.map(item => ({ value: item.id, label: `${item.full_name} (#${item.id})` }));
    addField('Student', 'student_id', record?.student_id, 'text', studentOptions, true); addField('Parent profile', 'parent_id', record?.parent_id, 'text', parentOptions, true);
    addField('Relationship to child', 'relationship_to_child', record?.relationship_to_child || '', 'text', null, true);
  }
  $('#record-dialog').showModal();
}

function formValues(form) { return Object.fromEntries(new FormData(form).entries()); }

async function saveRecord(event) {
  event.preventDefault(); const values = formValues(event.currentTarget); const id = state.recordId; const edit = id !== null;
  try {
    let route, method, payload = values;
    if (state.mode === 'student') {
      route = `/students${edit ? `/${id}` : ''}`; method = edit ? 'PUT' : 'POST';
      payload = { full_name: values.full_name.trim(), date_of_birth: values.date_of_birth || null, admission_date: values.admission_date, is_active: values.is_active === 'true' };
    } else if (state.mode === 'session') {
      route = `/academic-sessions${edit ? `/${id}` : ''}`; method = edit ? 'PUT' : 'POST'; payload = { ...values, is_active: values.is_active === 'true' };
    } else if (state.mode === 'enrollment') {
      route = `/enrollments${edit ? `/${id}` : ''}`; method = edit ? 'PUT' : 'POST';
      payload = { ...values, student_id: Number(values.student_id), academic_session_id: Number(values.academic_session_id), end_date: values.end_date || null };
    } else {
      route = `/parent-student-relationships${edit ? `/${id}` : ''}`; method = edit ? 'PUT' : 'POST';
      payload = edit ? { relationship_to_child: values.relationship_to_child || null } : { ...values, student_id: Number(values.student_id), parent_id: Number(values.parent_id), relationship_to_child: values.relationship_to_child || null };
    }
    $('#dialog-save').disabled = true; await request(route, { method, body: JSON.stringify(payload) }); $('#record-dialog').close(); showToast(edit ? 'Changes saved.' : 'Record added.'); await refreshData();
  } catch (error) { $('#dialog-error').textContent = error.message; }
  finally { $('#dialog-save').disabled = false; }
}

async function archiveStudent(student) {
  if (!confirm(`Archive ${student.full_name}?`)) return;
  try { await request(`/students/${student.id}/archive`, { method: 'POST' }); showToast('Student archived.'); await refreshData(); }
  catch (error) { showToast(error.message, true); }
}
async function deleteSession(session) {
  if (!confirm(`Delete academic session “${session.session_name}”?`)) return;
  try { await request(`/academic-sessions/${session.id}`, { method: 'DELETE' }); showToast('Academic session deleted.'); await refreshData(); }
  catch (error) { showToast(error.message, true); }
}
async function deleteRelationship(relation) {
  if (!confirm('Remove this family link? The parent will no longer see this student.')) return;
  try { await request(`/parent-student-relationships/${relation.id}`, { method: 'DELETE' }); showToast('Family link removed.'); await refreshData(); }
  catch (error) { showToast(error.message, true); }
}

$$('[data-mode]').forEach(button => button.addEventListener('click', () => switchAuth(button.dataset.mode)));
$('#login-form').addEventListener('submit', async event => {
  event.preventDefault(); $('#login-error').textContent = '';
  try {
    const result = await request('/auth/login', { method: 'POST', body: JSON.stringify({ email: $('#login-email').value, password: $('#login-password').value }) });
    const actualMode = result.roles.includes('authority') ? 'admin-login' : result.roles.includes('parent') ? 'parent-login' : null;
    if (!actualMode) throw new Error('This account has no admin or parent profile. Ask your school administrator for help.');
    if (state.authMode !== actualMode) switchAuth(actualMode);
    await enterWorkspace(result.access_token);
  }
  catch (error) { $('#login-error').textContent = error.message; }
});
$('#register-form').addEventListener('submit', async event => {
  event.preventDefault(); $('#register-error').textContent = '';
  const data = { full_name: $('#register-name').value.trim(), email: $('#register-email').value.trim(), phone: $('#register-phone').value.trim() || null, password: $('#register-password').value };
  try { const result = await request('/auth/register/parent', { method: 'POST', body: JSON.stringify(data) }); await enterWorkspace(result.access_token); }
  catch (error) { $('#register-error').textContent = error.message; }
});

$$('.nav-link').forEach(button => button.addEventListener('click', () => openView(button.dataset.view)));
$$('[data-go]').forEach(button => button.addEventListener('click', () => openView(button.dataset.go)));
$$('[data-open]').forEach(button => button.addEventListener('click', () => openRecord(button.dataset.open)));
$$('[data-close]').forEach(button => button.addEventListener('click', () => $('#record-dialog').close()));
$('#record-form').addEventListener('submit', saveRecord);
$('#teacher-form').addEventListener('submit', async event => {
  event.preventDefault();
  const message = $('#teacher-message'); message.textContent = '';
  const password = $('#teacher-password').value;
  if (password !== $('#teacher-password-confirm').value) { message.textContent = 'The passwords do not match.'; return; }
  const data = {
    full_name: $('#teacher-name').value.trim(),
    email: $('#teacher-email').value.trim(),
    phone: $('#teacher-phone').value.trim() || null,
    hire_date: $('#teacher-hire-date').value || null,
    password,
  };
  try {
    await request('/staff/teachers', { method: 'POST', body: JSON.stringify(data) });
    event.currentTarget.reset(); message.textContent = 'Teacher account created. Share the sign-in email and password securely with the teacher.';
    showToast('Teacher account created.');
  } catch (error) { message.textContent = error.message; }
});
$('#student-search').addEventListener('input', renderStudents);
$('#account-button').addEventListener('click', () => openView('profile'));
$('#top-avatar').addEventListener('click', () => openView('profile'));
$('#logout-button').addEventListener('click', () => logout());
$('#profile-form').addEventListener('submit', async event => {
  event.preventDefault(); const role = event.currentTarget.dataset.role;
  try {
    await request(`/profiles/${role}/me`, { method: 'PUT', body: JSON.stringify({ full_name: $('#profile-full-name').value.trim(), phone: $('#profile-phone').value.trim() || null }) });
    state.me = await request('/auth/me'); configureNavigation(); fillProfile(); $('#profile-message').textContent = 'Profile saved.'; showToast('Profile updated.');
  } catch (error) { $('#profile-message').textContent = error.message; }
});

$('#password-form').addEventListener('submit', async event => {
  event.preventDefault(); $('#password-message').textContent = '';
  const current_password = $('#current-password').value;
  const new_password = $('#new-password').value;
  if (new_password.length < 12) { $('#password-message').textContent = 'Use at least 12 characters.'; return; }
  if (new_password !== $('#confirm-password').value) { $('#password-message').textContent = 'The new passwords do not match.'; return; }
  try {
    await request('/auth/password', { method: 'PUT', body: JSON.stringify({ current_password, new_password }) });
    event.currentTarget.reset(); $('#password-message').textContent = 'Password updated.'; showToast('Password changed successfully.');
  } catch (error) { $('#password-message').textContent = error.message; }
});

async function start() {
  if (!state.token) { showAuth(); return; }
  await enterWorkspace(state.token);
}

start();
