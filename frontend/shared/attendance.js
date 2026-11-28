import { dateInput, dateLabel, escapeHtml as esc } from './api.js';
import { table } from './portal.js';

export async function showAttendancePortal(portal) {
  const { view, request, showToast } = portal;
  const [classes, sections] = await Promise.all([request('/classes'), request('/sections')]);

  if (!sections.length) {
    view.innerHTML = '<section class="panel empty">No sections are available yet.</section>';
    return;
  }

  const availableClasses = classes.filter(c => sections.some(s => s.class_id === c.id));

  const bindClassSection = (classSelect, sectionSelect, includeBlank = false) => {
    const updateSections = () => {
      const classId = Number(classSelect.value);
      const matching = classId ? sections.filter(s => s.class_id === classId) : [];
      if (includeBlank) {
        sectionSelect.innerHTML = `<option value="">Select section</option>${matching.map(s => `<option value="${s.id}">${esc(s.section_name)}</option>`).join('')}`;
      } else {
        sectionSelect.innerHTML = matching.length
          ? matching.map(s => `<option value="${s.id}">${esc(s.section_name)}</option>`).join('')
          : '<option value="">No sections</option>';
      }
    };
    classSelect.addEventListener('change', updateSections);
    updateSections();
  };

  const renderHome = () => {
    view.innerHTML = `
      <section class="panel">
        <h2>Attendance</h2>
        <p class="muted">Choose whether to take section attendance or view attendance history.</p>
        <div class="toolbar">
          <button class="button primary" type="button" id="go-take-attendance">Take attendance</button>
          <button class="button secondary" type="button" id="go-attendance-history">Attendance history</button>
        </div>
      </section>
    `;
    view.querySelector('#go-take-attendance').addEventListener('click', renderTakeAttendance);
    view.querySelector('#go-attendance-history').addEventListener('click', renderAttendanceHistory);
  };

  const renderTakeAttendance = () => {
    view.innerHTML = `
      <section class="panel">
        <div class="toolbar">
          <button class="button secondary" type="button" id="back-attendance">← Back</button>
          <h2 style="margin:0">Take attendance</h2>
        </div>
        <div class="toolbar">
          <label>Class<select id="att-class"><option value="">Select class</option>${availableClasses.map(c => `<option value="${c.id}">${esc(c.class_name)}</option>`).join('')}</select></label>
          <label>Section<select id="att-section"></select></label>
          <label>Date<input id="att-date" type="date" value="${dateInput()}"></label>
          <button class="button secondary" type="button" id="load-roster">Load students</button>
        </div>
        <form id="attendance-form"></form>
        <p class="message" id="attendance-message"></p>
      </section>
    `;
    view.querySelector('#back-attendance').addEventListener('click', renderHome);

    const classSelect = view.querySelector('#att-class');
    const sectionSelect = view.querySelector('#att-section');
    bindClassSection(classSelect, sectionSelect, true);

    const renderRosterTable = (records, submitLabel) => {
      const form = view.querySelector('#attendance-form');
      form.innerHTML = `
        <table>
          <thead><tr><th>Student User ID</th><th>Student name</th><th>Status</th><th>Remarks</th></tr></thead>
          <tbody>
            ${records.map(item => `
              <tr data-enrollment="${item.enrollment_id}">
                <td>${esc(item.student_user_code || item.student_user_id || '—')}</td>
                <td>${esc(item.student_name)}</td>
                <td>
                  <select name="status">
                    <option value="present" ${item.attendance?.status === 'present' ? 'selected' : ''}>Present</option>
                    <option value="absent" ${item.attendance?.status === 'absent' ? 'selected' : ''}>Absent</option>
                    <option value="late" ${item.attendance?.status === 'late' ? 'selected' : ''}>Late</option>
                  </select>
                </td>
                <td><input name="remarks" value="${esc(item.attendance?.remarks || '')}" placeholder="Optional remarks"></td>
              </tr>
            `).join('')}
          </tbody>
        </table>
        <button class="button primary" type="submit" style="margin-top:12px">${submitLabel}</button>
      `;
    };

    const loadRoster = async () => {
      const sectionId = sectionSelect.value;
      const date = view.querySelector('#att-date').value;
      const form = view.querySelector('#attendance-form');
      const msg = view.querySelector('#attendance-message');
      msg.textContent = '';
      if (!sectionId) {
        form.innerHTML = '';
        return;
      }
      const records = await request(`/attendance/sections/${sectionId}/roster?attendance_date=${date}`);
      if (!records.length) {
        form.innerHTML = '<p class="muted">No active students enrolled in this section.</p>';
        return;
      }
      const alreadySubmitted = records.some(item => item.attendance !== null);
      if (alreadySubmitted) {
        form.innerHTML = `
          <p class="message">Attendance has already been submitted for this day.</p>
          <button class="button secondary" type="button" id="unlock-update-btn">Update attendance</button>
        `;
        form.querySelector('#unlock-update-btn').addEventListener('click', () => {
          renderRosterTable(records, 'Save updated attendance');
        });
        return;
      }
      renderRosterTable(records, 'Submit attendance');
    };

    view.querySelector('#load-roster').addEventListener('click', () => {
      if (!sectionSelect.value) { showToast('Select a class and section first.', true); return; }
      loadRoster().catch(err => showToast(err.message, true));
    });
    sectionSelect.addEventListener('change', () => loadRoster().catch(err => showToast(err.message, true)));
    view.querySelector('#att-date').addEventListener('change', () => {
      if (sectionSelect.value) loadRoster().catch(err => showToast(err.message, true));
    });
    classSelect.addEventListener('change', () => {
      view.querySelector('#attendance-form').innerHTML = '';
      view.querySelector('#attendance-message').textContent = '';
    });

    view.querySelector('#attendance-form').addEventListener('submit', async e => {
      e.preventDefault();
      const records = [...e.currentTarget.querySelectorAll('[data-enrollment]')].map(row => ({
        enrollment_id: Number(row.dataset.enrollment),
        status: row.querySelector('[name=status]').value,
        remarks: row.querySelector('[name=remarks]').value || null,
      }));
      try {
        await request(`/attendance/sections/${sectionSelect.value}`, {
          method: 'POST',
          body: JSON.stringify({ attendance_date: view.querySelector('#att-date').value, records }),
        });
        view.querySelector('#attendance-form').innerHTML = '';
        classSelect.value = '';
        classSelect.dispatchEvent(new Event('change'));
        view.querySelector('#attendance-message').textContent = 'Attendance was submitted for this day.';
        showToast('Attendance submitted.');
      } catch (err) {
        showToast(err.message, true);
      }
    });
  };

  const renderAttendanceHistory = () => {
    view.innerHTML = `
      <section class="panel">
        <div class="toolbar">
          <button class="button secondary" type="button" id="back-attendance">← Back</button>
          <h2 style="margin:0">Attendance history</h2>
        </div>
        <div class="toolbar">
          <button class="button primary" type="button" id="mode-student">One student</button>
          <button class="button secondary" type="button" id="mode-section">Full section</button>
        </div>
        <div id="history-controls"></div>
        <div id="history-results"></div>
      </section>
    `;
    view.querySelector('#back-attendance').addEventListener('click', renderHome);

    const modeStudentBtn = view.querySelector('#mode-student');
    const modeSectionBtn = view.querySelector('#mode-section');
    const controls = view.querySelector('#history-controls');
    const results = view.querySelector('#history-results');

    const showStudentHistoryMode = () => {
      modeStudentBtn.className = 'button primary';
      modeSectionBtn.className = 'button secondary';
      results.innerHTML = '';
      controls.innerHTML = `
        <form id="student-history-form" class="toolbar">
          <input id="student-history-q" placeholder="Student ID, Parent ID (e.g. PAR_01), or Parent email" style="min-width:280px" required>
          <button class="button primary" type="submit">View history</button>
        </form>
      `;
      controls.querySelector('#student-history-form').addEventListener('submit', async e => {
        e.preventDefault();
        const q = controls.querySelector('#student-history-q').value.trim();
        try {
          const items = await request(`/attendance/history/student?q=${encodeURIComponent(q)}`);
          results.innerHTML = items.map(entry => `
            <div style="margin-top:16px">
              <h3>${esc(entry.student.full_name)} <small class="muted">(${esc(entry.student.student_user_code || entry.student.user_id || 'No User ID')} · Parent: ${esc(entry.student.parent_user_code)} · ${esc(entry.student.parent_email)})</small></h3>
              ${entry.records.length
                ? table(['Date', 'Session', 'Class / Section', 'Status', 'Remarks'], entry.records.map(r => [dateLabel(r.attendance_date), esc(r.year_name), `${esc(r.class_name)} · ${esc(r.section_name)}`, esc(r.status), esc(r.remarks || '—')]))
                : '<p class="muted">No attendance records found for this student.</p>'}
            </div>
          `).join('');
        } catch (err) {
          results.innerHTML = '';
          showToast(err.message, true);
        }
      });
    };

    const showSectionHistoryMode = () => {
      modeStudentBtn.className = 'button secondary';
      modeSectionBtn.className = 'button primary';
      results.innerHTML = '';
      controls.innerHTML = `
        <div class="toolbar">
          <label>Class<select id="hist-class">${availableClasses.map(c => `<option value="${c.id}">${esc(c.class_name)}</option>`).join('')}</select></label>
          <label>Section<select id="hist-section"></select></label>
          <button class="button primary" type="button" id="load-section-summary">View summary</button>
        </div>
      `;
      const classSelect = controls.querySelector('#hist-class');
      const sectionSelect = controls.querySelector('#hist-section');
      bindClassSection(classSelect, sectionSelect);

      const loadSummary = async () => {
        const sectionId = sectionSelect.value;
        if (!sectionId) return;
        const rows = await request(`/attendance/history/section/${sectionId}`);
        results.innerHTML = rows.length
          ? table(['Student User ID', 'Student name', 'Total present', 'Total absent', 'Total late'], rows.map(r => [esc(r.student_user_code || r.student_user_id || '—'), esc(r.student_name), r.total_present, r.total_absent, r.total_late]))
          : '<p class="muted">No active students enrolled in this section.</p>';
      };

      controls.querySelector('#load-section-summary').addEventListener('click', () => loadSummary().catch(err => showToast(err.message, true)));
      loadSummary().catch(err => showToast(err.message, true));
    };

    modeStudentBtn.addEventListener('click', showStudentHistoryMode);
    modeSectionBtn.addEventListener('click', showSectionHistoryMode);
    showStudentHistoryMode();
  };

  renderHome();
}
