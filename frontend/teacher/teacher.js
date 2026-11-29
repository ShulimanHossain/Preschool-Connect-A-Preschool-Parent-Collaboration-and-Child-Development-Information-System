import { mountPortal, showProfile as showMyProfile, table } from '../shared/portal.js';
import { dateLabel, escapeHtml as esc } from '../shared/api.js';
import { showAnnouncements, showCurriculum, showReports } from '../shared/features.js';
import { showAttendancePortal } from '../shared/attendance.js';
import { showTeacherRewards } from '../shared/rewards.js';
import { showTeacherMissions } from '../shared/missions.js';

let portal;
const menu = [['overview', 'Overview', showOverview], ['sections', 'My section', showSections], ['attendance', 'Attendance', () => showAttendancePortal(portal)], ['rewards', 'Rewards', () => showTeacherRewards(portal)], ['missions', 'Missions', () => showTeacherMissions(portal)], ['reports', 'Activity reports', () => showReports(portal, true)], ['curriculum', 'Curriculum', () => showCurriculum(portal)], ['announcements', 'Announcements', () => showAnnouncements(portal)], ['profile', 'My profile', () => showMyProfile(portal)]];
portal = await mountPortal('teacher', 'Teacher', menu);
const { view, request, showToast } = portal;
await portal.activate('overview');

async function showOverview() {
  const [sections, students] = await Promise.all([request('/sections'), request('/students')]);
  const todayText = new Date().toLocaleDateString(undefined, { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
  view.innerHTML = `
    <section class="p-hero">
      <div>
        <span class="p-hero-date">${esc(todayText)}</span>
        <h2>Hello, ${esc(portal.me.profile?.full_name || portal.me.user.user_code)}</h2>
        <p>Take daily section attendance, submit activity reports, and stay updated with school announcements.</p>
      </div>
    </section>
    <div class="p-stats">
      <article class="p-stat-card"><div class="p-stat-icon warm">🏫</div><div><div class="p-stat-value">${sections.length}</div><div class="p-stat-label">Assigned sections</div></div></article>
      <article class="p-stat-card"><div class="p-stat-icon blue">🎓</div><div><div class="p-stat-value">${students.length}</div><div class="p-stat-label">Assigned students</div></div></article>
    </div>
    <section class="panel"><h2>Attendance</h2><p class="muted">Open Attendance to choose your assigned section and mark each student present, absent, or late.</p></section>
    <section class="panel"><h2>Assigned students</h2>${table(['Student','Student ID'], students.map(x => [esc(x.full_name), esc(x.student_user_code || x.user_id || '—')]))}</section>
  `;
}

async function showSections() {
  const [sections, students] = await Promise.all([request('/sections'), request('/students')]);
  view.innerHTML = `<section class="panel"><h2>Your assigned sections</h2>${table(['Section','Class ID','Academic year','Capacity'], sections.map(x => [esc(x.section_name), x.class_id, x.academic_year_id, x.capacity]))}</section><section class="panel"><h2>Your assigned students</h2>${table(['Student','Date of birth','Admission date'], students.map(x => [esc(x.full_name), dateLabel(x.date_of_birth), dateLabel(x.admission_date)]))}</section>`;
}
