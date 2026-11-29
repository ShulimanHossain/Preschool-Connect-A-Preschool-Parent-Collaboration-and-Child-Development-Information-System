import { dateInput, dateLabel, escapeHtml as esc, request } from '/shared/api.js';
import { initBlueWhiteBg } from '/shared/bg.js';

initBlueWhiteBg(document.body);

const view = document.querySelector('#register-view');

function showToast(message, isError = false) {
  const toast = document.querySelector('#toast');
  toast.textContent = message;
  toast.hidden = false;
  toast.style.background = isError ? '#9d4f45' : '#2d5039';
  setTimeout(() => { toast.hidden = true; }, 3500);
}

async function renderRegisterForm() {
  const { years, classes } = await request('/public/enrollment-options', {}, null);
  const defaultYearId = (years.find(y => y.status === 'active') || years[0])?.id || '';

  view.innerHTML = `
    <form id="public-enrollment-form">
      <h3>1. Student information</h3>
      <label class="check-label" style="margin-bottom:10px;display:inline-flex;align-items:center;gap:8px"><input type="checkbox" id="existing-student-toggle" style="width:16px;min-height:16px"> Student already exists</label>
      <div class="toolbar" id="existing-student-lookup" hidden>
        <input id="existing-student-query" placeholder="Enter Student User ID (e.g. STU_01)" style="min-width:240px">
        <button class="button secondary" type="button" id="lookup-student-btn">Retrieve student</button>
      </div>
      <div class="form-grid">
        <label>Student full name<input id="student-full-name" name="student_full_name" required maxlength="150"></label>
        <label>Date of birth<input id="student-dob" name="student_dob" type="date"></label>
        <label>Admission date<input id="student-admission-date" name="student_admission_date" type="date" value="${dateInput()}" required></label>
      </div>

      <h3>2. Parent information</h3>
      <label class="check-label" style="margin-bottom:10px;display:inline-flex;align-items:center;gap:8px"><input type="checkbox" id="existing-parent-toggle" style="width:16px;min-height:16px"> Parent already exists</label>
      <div class="toolbar" id="existing-parent-lookup" hidden>
        <input id="existing-parent-query" placeholder="Enter Parent User ID or Email" style="min-width:240px">
        <button class="button secondary" type="button" id="lookup-parent-btn">Retrieve parent</button>
      </div>
      <div class="form-grid">
        <label>Parent full name<input id="parent-full-name" name="parent_full_name" required maxlength="150"></label>
        <label>Parent email<input id="parent-email" name="parent_email" type="email" required maxlength="255"></label>
        <label>Parent phone<input id="parent-phone" name="parent_phone" maxlength="30"></label>
      </div>

      <h3>3. Class selection (Section assigned automatically)</h3>
      <div class="form-grid">
        <label>Academic year
          <select id="enroll-year" name="academic_year_id" required>
            ${years.map(x => `<option value="${x.id}" ${x.id === defaultYearId ? 'selected' : ''}>${esc(x.year_name)}</option>`).join('')}
          </select>
        </label>
        <label>Class
          <select id="enroll-class" name="class_id" required></select>
        </label>
        <label>Enrollment date<input name="enrollment_date" type="date" value="${dateInput()}" required></label>
      </div>
      <p class="muted" style="margin:10px 0 16px">The system will automatically check Section 1 first; if full, it moves to the next available section.</p>
      <button class="button primary" type="submit">Complete registration</button>
    </form>
  `;

  let existingStudentId = null;
  let existingParentId = null;

  const studentToggle = view.querySelector('#existing-student-toggle');
  const parentToggle = view.querySelector('#existing-parent-toggle');
  const studentLookup = view.querySelector('#existing-student-lookup');
  const parentLookup = view.querySelector('#existing-parent-lookup');
  const studentFields = ['#student-full-name', '#student-dob', '#student-admission-date'].map(s => view.querySelector(s));
  const parentFields = ['#parent-full-name', '#parent-email', '#parent-phone'].map(s => view.querySelector(s));

  const setStudentReadOnly = locked => studentFields.forEach(el => { el.readOnly = locked; });
  const setParentReadOnly = locked => parentFields.forEach(el => { el.readOnly = locked; });

  const yearSelect = view.querySelector('#enroll-year');
  const classSelect = view.querySelector('#enroll-class');

  const updateClasses = () => {
    const yearId = Number(yearSelect.value);
    const matching = classes.filter(c => c.academic_year_id === yearId);
    classSelect.innerHTML = matching.length
      ? matching.map(c => `<option value="${c.id}">${esc(c.class_name)}</option>`).join('')
      : '<option value="">No classes in this year</option>';
  };
  yearSelect.addEventListener('change', updateClasses);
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
    if (!q) { showToast('Enter a Student User ID.', true); return; }
    try {
      const match = await request(`/public/students/lookup?q=${encodeURIComponent(q)}`, {}, null);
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
      showToast('Student and parent information loaded. Select the class.');
    } catch (error) { showToast(error.message, true); }
  });

  view.querySelector('#lookup-parent-btn').addEventListener('click', async () => {
    const q = view.querySelector('#existing-parent-query').value.trim();
    if (!q) { showToast('Enter a Parent User ID or email.', true); return; }
    try {
      const parent = await request(`/public/parents/lookup?q=${encodeURIComponent(q)}`, {}, null);
      existingParentId = parent.id;
      view.querySelector('#parent-full-name').value = parent.full_name;
      view.querySelector('#parent-email').value = parent.email;
      view.querySelector('#parent-phone').value = parent.phone || '';
      setParentReadOnly(true);
      showToast('Parent information loaded.');
    } catch (error) { showToast(error.message, true); }
  });

  view.querySelector('#public-enrollment-form').addEventListener('submit', async e => {
    e.preventDefault();
    const raw = Object.fromEntries(new FormData(e.currentTarget));
    if (studentToggle.checked && !existingStudentId) {
      showToast('Retrieve the existing student before submitting.', true);
      return;
    }
    if (parentToggle.checked && !existingParentId) {
      showToast('Retrieve the existing parent before submitting.', true);
      return;
    }
    if (!raw.class_id) {
      showToast('Select a valid class.', true);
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
      class_id: Number(raw.class_id),
      enrollment_date: raw.enrollment_date,
    };

    try {
      const result = await request('/public/enrollments/register', { method: 'POST', body: JSON.stringify(payload) }, null);
      showToast('Registration completed.');
      view.innerHTML = `
        <section class="panel" style="margin:0">
          <h2>Registration completed</h2>
          <p class="muted">The student has been admitted and automatically assigned to an available section. Review the details below.</p>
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
              <h3>Class &amp; assigned section</h3>
              <p><strong>Academic year:</strong> ${esc(result.year_name)}</p>
              <p><strong>Class:</strong> ${esc(result.class_name)}</p>
              <p><strong>Assigned section:</strong> ${esc(result.section_name)}</p>
              <p><strong>Enrollment date:</strong> ${dateLabel(result.enrollment.enrollment_date)}</p>
            </article>
          </div>
          ${result.parent_created ? `
            <article class="panel" style="border:2px solid var(--p-brand,#1d5fa7);background:#f4f9ff;margin-top:16px">
              <h3>Your new parent login credentials</h3>
              <p><strong>User ID:</strong> <mark style="padding:2px 8px;font-weight:700">${esc(result.user_code)}</mark></p>
              <p><strong>One-time login key:</strong> <mark style="padding:2px 8px;font-weight:700;font-size:1.1em">${esc(result.temporary_password)}</mark></p>
              <p><strong>Login email:</strong> ${esc(result.email)}</p>
              <p class="muted">Save your User ID and 4-digit one-time key to sign in to the Parent Portal.</p>
            </article>
          ` : `
            <p class="message" style="margin-top:16px">Existing parent account (<strong>${esc(result.user_code)}</strong>) was linked. No new User ID or one-time key was generated.</p>
          `}
          <div class="toolbar" style="margin-top:16px">
            <a class="button primary" href="/signin?portal=parent" style="display:inline-flex;align-items:center;text-decoration:none">Go to Parent Sign in</a>
            <button class="button secondary" type="button" id="register-another-btn">Register another student</button>
          </div>
        </section>
      `;
      view.querySelector('#register-another-btn').addEventListener('click', () => renderRegisterForm());
    } catch (error) { showToast(error.message, true); }
  });
}

renderRegisterForm().catch(err => showToast(err.message, true));
