import { mountPortal, showProfile as showMyProfile, table } from '../shared/portal.js';
import { dateInput, dateLabel, escapeHtml as esc } from '../shared/api.js';
import { showAnnouncements, showCurriculum, showReports } from '../shared/features.js';

let portal;
const menu = [['overview', 'Overview', showOverview], ['sections', 'My section', showSections], ['attendance', 'Attendance', showAttendance], ['reports', 'Activity reports', () => showReports(portal, true)], ['curriculum', 'Curriculum', () => showCurriculum(portal)], ['announcements', 'Announcements', () => showAnnouncements(portal)], ['profile', 'My profile', () => showMyProfile(portal)]];
portal = await mountPortal('teacher', 'Teacher', menu);
portal.activate('overview');
const { view, request, showToast } = portal;

async function showOverview() {
  const [sections, students] = await Promise.all([request('/sections'), request('/students')]);
  view.innerHTML = `<div class="grid"><article class="panel stat"><small>Assigned sections</small><strong>${sections.length}</strong></article><article class="panel stat"><small>Assigned students</small><strong>${students.length}</strong></article></div><section class="panel"><h2>Attendance</h2><p class="muted">Open Attendance to choose your assigned section and mark each student present, absent, or late.</p></section>${table(['Student','Student ID'], students.map(x => [esc(x.full_name), x.id]))}`;
}

async function showSections() {
  const [sections, students] = await Promise.all([request('/sections'), request('/students')]);
  view.innerHTML = `<section class="panel"><h2>Your assigned sections</h2>${table(['Section','Class ID','Academic year','Capacity'], sections.map(x => [esc(x.section_name), x.class_id, x.academic_year_id, x.capacity]))}</section><section class="panel"><h2>Your assigned students</h2>${table(['Student','Date of birth','Admission date'], students.map(x => [esc(x.full_name), dateLabel(x.date_of_birth), dateLabel(x.admission_date)]))}</section>`;
}

async function showAttendance() {
  const sections = await request('/sections');
  if (!sections.length) { view.innerHTML = '<section class="panel empty">No section is assigned to your account yet. Contact the administrator.</section>'; return; }
  view.innerHTML = `<section class="panel"><h2>Section attendance</h2><div class="toolbar"><label>Assigned section<select id="section-id">${sections.map(x => `<option value="${x.id}">${esc(x.section_name)} · class #${x.class_id}</option>`).join('')}</select></label><label>Date<input id="attendance-date" type="date" value="${dateInput()}"></label><button class="button secondary" id="load-roster">Load students</button></div><form id="roster"></form></section><section class="panel"><h2>Saved attendance</h2><div id="saved-records"></div></section>`;
  const load = async () => {
    const sectionId = view.querySelector('#section-id').value; const date = view.querySelector('#attendance-date').value;
    const roster = await request(`/attendance/sections/${sectionId}/roster?attendance_date=${date}`);
    view.querySelector('#roster').innerHTML = `${roster.map(item => `<div class="form-grid" data-id="${item.enrollment_id}"><strong>${esc(item.student_name)}</strong><label>Attendance<select name="status"><option value="present" ${item.attendance?.status === 'present' ? 'selected' : ''}>Present</option><option value="absent" ${item.attendance?.status === 'absent' ? 'selected' : ''}>Absent</option><option value="late" ${item.attendance?.status === 'late' ? 'selected' : ''}>Late</option></select></label><label>Remarks<input name="remarks" value="${esc(item.attendance?.remarks || '')}"></label></div>`).join('')}<button class="button primary" type="submit" ${roster.length ? '' : 'disabled'}>Save attendance</button>`;
    const history = await request(`/attendance?section_id=${sectionId}`);
    view.querySelector('#saved-records').innerHTML = table(['Date','Enrollment ID','Status','Remarks'], history.map(item => [dateLabel(item.attendance_date), item.enrollment_id, esc(item.status), esc(item.remarks || '')]));
  };
  view.querySelector('#load-roster').addEventListener('click', () => load().catch(error => showToast(error.message, true)));
  await load();
  view.querySelector('#roster').addEventListener('submit', async event => {
    event.preventDefault(); const records = [...event.currentTarget.querySelectorAll('[data-id]')].map(row => ({ enrollment_id: Number(row.dataset.id), status: row.querySelector('[name=status]').value, remarks: row.querySelector('[name=remarks]').value || null }));
    try { await request(`/attendance/sections/${view.querySelector('#section-id').value}`, { method: 'POST', body: JSON.stringify({ attendance_date: view.querySelector('#attendance-date').value, records }) }); showToast('Attendance saved.'); await load(); }
    catch (error) { showToast(error.message, true); }
  });
}
