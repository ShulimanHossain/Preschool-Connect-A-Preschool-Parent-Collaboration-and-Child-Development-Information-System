import { dateInput, dateLabel, escapeHtml as esc } from './api.js';
import { table } from './portal.js';

export async function showTeacherMissions(portal) {
  const { view, request, showToast } = portal;
  const sections = await request('/sections');
  if (!sections.length) {
    view.innerHTML = '<section class="panel"><h2>Missions</h2><p class="muted">You have no assigned sections.</p></section>';
    return;
  }

  let selectedMissionId = null;

  const render = async () => {
    const missions = await request('/missions');
    const today = dateInput();
    const nextWeek = new Date(Date.now() + 7 * 86_400_000).toISOString().slice(0, 10);

    let rosterHtml = '';
    if (selectedMissionId) {
      const m = missions.find(x => x.id === selectedMissionId);
      if (m) {
        const subs = await request(`/missions/${m.id}/submissions`);
        rosterHtml = `
          <section class="panel">
            <div class="rw-card-head">
              <h2 style="margin:0">Submissions: ${esc(m.title)}</h2>
              <button type="button" class="button secondary" id="ms-close-roster">Hide</button>
            </div>
            ${subs.length ? table(
              ['Child', 'Status', 'Parent Note', 'Teacher Feedback', 'Action'],
              subs.map(s => {
                const badge = s.status === 'approved'
                  ? '<span class="rw-pill green">Approved ⭐</span>'
                  : s.status === 'done'
                    ? '<span class="rw-pill blue">Waiting review</span>'
                    : s.status === 'redo'
                      ? '<span class="rw-pill amber">Try again</span>'
                      : '<span class="rw-pill muted">Not done</span>';
                const actions = s.submission_id && s.status !== 'approved'
                  ? `<div class="toolbar">
                      <button type="button" class="button rw-btn ms-review-btn" data-sub="${s.submission_id}" data-dec="approved">Approve ⭐</button>
                      <button type="button" class="button secondary rw-btn ms-review-btn" data-sub="${s.submission_id}" data-dec="redo">Try again</button>
                    </div>`
                  : '—';
                return [
                  esc(s.student_name),
                  badge,
                  esc(s.parent_note || '—'),
                  esc(s.teacher_feedback || '—'),
                  actions,
                ];
              })
            ) : '<p class="muted">No active students in this section.</p>'}
          </section>
        `;
      }
    }

    view.innerHTML = `
      <section class="panel">
        <h2>🎯 Create Home-Learning Mission</h2>
        <form id="ms-create-form" class="grid">
          <label>Section
            <select name="section_id" required>
              ${sections.map(s => `<option value="${s.id}">${esc(s.section_name)}</option>`).join('')}
            </select>
          </label>
          <label>Title
            <input name="title" maxlength="150" required placeholder="e.g. Find 3 red things at home">
          </label>
          <label>Star reward (1–3)
            <select name="star_reward">
              <option value="1">1 ⭐</option>
              <option value="2" selected>2 ⭐</option>
              <option value="3">3 ⭐</option>
            </select>
          </label>
          <label>Start date
            <input type="date" name="start_date" value="${today}" required>
          </label>
          <label>Due date
            <input type="date" name="due_date" value="${nextWeek}" required>
          </label>
          <label style="display:flex;align-items:center;gap:8px;padding-top:20px">
            <input type="checkbox" name="requires_review" checked style="width:auto">
            <span>Needs my confirmation</span>
          </label>
          <label style="grid-column:1/-1">Instructions
            <textarea name="instructions" rows="2" required placeholder="Short, fun instructions for parent & child"></textarea>
          </label>
          <div>
            <button type="submit" class="button rw-btn">Assign Mission</button>
          </div>
        </form>
      </section>

      ${rosterHtml}

      <section class="panel">
        <h2>📋 Your Missions</h2>
        ${missions.length ? table(
          ['Title', 'Dates', 'Reward', 'Status', 'Actions'],
          missions.map(m => [
            `<strong>${esc(m.title)}</strong><br><small class="muted">${esc(m.instructions)}</small>`,
            `${dateLabel(m.start_date)} – ${dateLabel(m.due_date)}`,
            `${m.star_reward} ⭐`,
            m.status === 'active' ? '<span class="rw-pill green">Active</span>' : '<span class="rw-pill muted">Closed</span>',
            `<div class="toolbar">
              <button type="button" class="button secondary ms-view-btn" data-id="${m.id}">Submissions</button>
              ${m.status === 'active' ? `<button type="button" class="button secondary ms-close-btn" data-id="${m.id}">Close</button>` : ''}
            </div>`,
          ])
        ) : '<p class="muted">No missions created yet.</p>'}
      </section>
    `;

    view.querySelector('#ms-create-form').addEventListener('submit', async e => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await request('/missions', {
          method: 'POST',
          body: JSON.stringify({
            section_id: Number(fd.get('section_id')),
            title: fd.get('title'),
            instructions: fd.get('instructions'),
            star_reward: Number(fd.get('star_reward')),
            start_date: fd.get('start_date'),
            due_date: fd.get('due_date'),
            requires_review: fd.get('requires_review') === 'on',
          }),
        });
        showToast('Mission created and parents notified!');
        await render();
      } catch (err) {
        showToast(err.message, true);
      }
    });

    view.querySelectorAll('.ms-view-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        selectedMissionId = Number(btn.dataset.id);
        render();
      });
    });

    view.querySelectorAll('.ms-close-btn').forEach(btn => {
      btn.addEventListener('click', async () => {
        try {
          await request(`/missions/${btn.dataset.id}/close`, { method: 'POST' });
          showToast('Mission closed.');
          await render();
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });

    const hideBtn = view.querySelector('#ms-close-roster');
    if (hideBtn) hideBtn.addEventListener('click', () => { selectedMissionId = null; render(); });

    view.querySelectorAll('.ms-review-btn').forEach(btn => {
      btn.addEventListener('click', async () => {
        const decision = btn.dataset.dec;
        let feedback = null;
        if (decision === 'redo') {
          feedback = window.prompt('Optional encouraging note for the parent/child:') || null;
        }
        try {
          await request(`/mission-submissions/${btn.dataset.sub}/review`, {
            method: 'PUT',
            body: JSON.stringify({ decision, feedback }),
          });
          showToast(decision === 'approved' ? 'Approved! Stars awarded.' : 'Sent back to try again.');
          await render();
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });
  };

  await render();
}

export async function showParentMissions(portal) {
  const { view, request, showToast } = portal;

  const render = async () => {
    const items = await request('/missions');

    const statusChip = s => {
      if (s === 'approved') return '<span class="rw-pill green">Approved ⭐</span>';
      if (s === 'done') return '<span class="rw-pill blue">Waiting for teacher</span>';
      if (s === 'redo') return '<span class="rw-pill amber">Try again</span>';
      return '<span class="rw-pill muted">To do</span>';
    };

    view.innerHTML = `
      <section class="panel">
        <h2>🎯 Home-Learning Missions</h2>
        <p class="muted">Complete fun mini-missions together at home and tap "We did it!" to earn stars.</p>
        ${items.length ? `<div class="rw-grid">${items.map(m => `
          <article class="rw-card">
            <div class="rw-card-head">
              <strong>${esc(m.title)}</strong>
              <span class="rw-pill">+${m.star_reward} ⭐</span>
            </div>
            <div class="muted"><small>For ${esc(m.student_name)} • Due ${dateLabel(m.due_date)}</small></div>
            <p style="margin:4px 0">${esc(m.instructions)}</p>
            <div>${statusChip(m.submission_status)}</div>
            ${m.parent_note && (m.submission_status === 'done' || m.submission_status === 'approved') ? `<p class="muted" style="margin:2px 0"><strong>Your note:</strong> ${esc(m.parent_note)}</p>` : ''}
            ${m.teacher_feedback ? `<p class="muted" style="margin:2px 0"><strong>Teacher:</strong> ${esc(m.teacher_feedback)}</p>` : ''}
            ${m.status === 'active' && (m.submission_status === 'not_done' || m.submission_status === 'redo') ? `
              <input type="text" class="ms-note-input" data-mid="${m.id}" data-sid="${m.student_id}" maxlength="500" placeholder="Optional note (e.g. Found an apple, ball, cup!)" value="${esc(m.parent_note || '')}">
              <button type="button" class="button primary rw-btn ms-did-it-btn" data-mid="${m.id}" data-sid="${m.student_id}">
                ✓ We did it!
              </button>
            ` : ''}
          </article>
        `).join('')}</div>` : '<p class="muted">No missions assigned right now.</p>'}
      </section>
    `;

    view.querySelectorAll('.ms-did-it-btn').forEach(btn => {
      btn.addEventListener('click', async () => {
        const mid = btn.dataset.mid;
        const sid = Number(btn.dataset.sid);
        const input = view.querySelector(`.ms-note-input[data-mid="${mid}"][data-sid="${sid}"]`);
        const parent_note = input ? input.value.trim() || null : null;
        try {
          await request(`/missions/${mid}/submissions`, {
            method: 'POST',
            body: JSON.stringify({ student_id: sid, parent_note }),
          });
          showToast('Great job! Mission marked done.');
          await render();
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });
  };

  await render();
}
