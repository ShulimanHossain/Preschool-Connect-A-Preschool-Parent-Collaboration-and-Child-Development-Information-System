import { mountPortal, showProfile as showMyProfile, table } from '../shared/portal.js';
import { dateLabel, escapeHtml as esc } from '../shared/api.js';
import { showCurriculum, showNotifications, showReports } from '../shared/features.js';

let portal;
const menu = [['overview', 'My children', showChildren], ['attendance', 'Attendance', showAttendance], ['reports', 'Activity reports', () => showReports(portal)], ['curriculum', 'Curriculum', () => showCurriculum(portal)], ['notifications', 'Notifications', () => showNotifications(portal)], ['profile', 'My profile', () => showMyProfile(portal)]];
portal = await mountPortal('parent', 'Parent', menu);
portal.activate('overview');
const { view, request } = portal;

async function getFamilyData() {
  const [students, enrollments, years, classes, sections] = await Promise.all([request('/students?include_inactive=true'), request('/enrollments'), request('/academic-years'), request('/classes'), request('/sections')]);
  return { students, enrollments, years, classes, sections };
}

async function showChildren() {
  const data = await getFamilyData();
  view.innerHTML = `<div class="grid">${data.students.map(student => {
    const enrollments = data.enrollments.filter(e => e.student_id === student.id);
    const details = enrollments.map(e => { const section = data.sections.find(x => x.id === e.section_id); const klass = data.classes.find(x => x.id === section?.class_id); const year = data.years.find(x => x.id === e.academic_year_id); return `<p><b>${esc(year?.year_name || `Year #${e.academic_year_id}`)}</b> · ${esc(klass?.class_name || 'Class')} · Section ${esc(section?.section_name || `#${e.section_id}`)}</p>`; }).join('');
    return `<article class="panel child-card"><h2>${esc(student.full_name)}</h2><p class="muted">Date of birth: ${dateLabel(student.date_of_birth)}<br>Admitted: ${dateLabel(student.admission_date)}</p>${details || '<p class="muted">No academic enrollment records yet.</p>'}</article>`;
  }).join('') || '<section class="panel empty">No children are linked to this account.</section>'}</div>`;
}

async function showAttendance() {
  const [{ students, enrollments, years, classes, sections }, records] = await Promise.all([getFamilyData(), request('/attendance')]);
  view.innerHTML = `<section class="panel"><h2>Children's attendance</h2>${table(['Child','Date','Academic year','Class','Section','Status','Remarks'], records.map(record => {
    const enrollment = enrollments.find(x => x.id === record.enrollment_id); const student = students.find(x => x.id === enrollment?.student_id); const section = sections.find(x => x.id === record.section_id); const klass = classes.find(x => x.id === section?.class_id); const year = years.find(x => x.id === record.academic_year_id);
    return [esc(student?.full_name || 'Student'), dateLabel(record.attendance_date), esc(year?.year_name || ''), esc(klass?.class_name || ''), esc(section?.section_name || ''), esc(record.status), esc(record.remarks || '')];
  }))}</section>`;
}

