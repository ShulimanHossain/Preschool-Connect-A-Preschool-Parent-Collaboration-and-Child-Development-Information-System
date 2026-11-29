import { dateLabel, escapeHtml as esc } from './api.js';
import { table } from './portal.js';

export async function showTeacherRewards(portal) {
  const { view, request, showToast } = portal;
  const [sections, categories] = await Promise.all([
    request('/sections'),
    request('/rewards/categories'),
  ]);
  const awardableCats = categories.filter(c => c.teacher_awardable);

  if (!sections.length) {
    view.innerHTML = '<section class="panel"><h2>Rewards</h2><p class="muted">You have no assigned sections.</p></section>';
    return;
  }

  let currentSectionId = sections[0].id;
  let multiMode = false;
  const selectedEnrollments = new Set();

  const openAwardSheet = (targets, dailyCap) => {
    const lastCat = localStorage.getItem('rw-last-cat') || awardableCats[0]?.code || 'kindness';
    const chosenCats = new Set([awardableCats.some(c => c.code === lastCat) ? lastCat : (awardableCats[0]?.code || 'kindness')]);
    let chosenPts = 1;

    const backdrop = document.createElement('div');
    backdrop.className = 'rw-modal-backdrop';
    backdrop.innerHTML = `
      <div class="rw-sheet" role="dialog" aria-modal="true" aria-label="Award stars">
        <div class="rw-card-head">
          <h3 style="margin:0">⭐ Award stars (${targets.length} ${targets.length === 1 ? 'child' : 'children'})</h3>
          <button type="button" class="button secondary rw-close-sheet">Close</button>
        </div>
        <p class="muted" style="margin:6px 0">${targets.map(t => esc(t.student_name)).join(', ')} · Select one or more categories</p>
        <div class="rw-cat-grid">
          ${awardableCats.map(c => `
            <button type="button" class="rw-cat-btn ${chosenCats.has(c.code) ? 'active' : ''}" data-cat="${esc(c.code)}">
              <span>${c.icon}</span><span>${esc(c.label)}</span>
            </button>
          `).join('')}
        </div>
        <div class="rw-points-row">
          ${[1, 2, 3].map(p => `<button type="button" class="rw-pt-btn ${p === chosenPts ? 'active' : ''}" data-pts="${p}">+${p} ⭐</button>`).join('')}
        </div>
        <p class="muted" id="rw-award-summary" style="margin:6px 0 10px"></p>
        <label style="display:block;margin:10px 0">
          <span class="muted">Optional note</span>
          <input type="text" id="rw-note" maxlength="255" placeholder="e.g. Helped clean up blocks" style="width:100%;margin-top:4px">
        </label>
        <div class="toolbar" style="margin-top:14px">
          <button type="button" class="button primary rw-btn" id="rw-submit-award">Give Star(s)</button>
        </div>
      </div>
    `;
    document.body.append(backdrop);

    const summaryEl = backdrop.querySelector('#rw-award-summary');
    const syncSummary = () => {
      const catCount = chosenCats.size;
      const totalPerChild = catCount * chosenPts;
      summaryEl.textContent = catCount
        ? `Total per child: +${totalPerChild} ⭐ (${catCount} categor${catCount === 1 ? 'y' : 'ies'} × +${chosenPts} ⭐ · daily cap ${dailyCap})`
        : 'Select at least one category.';
    };
    syncSummary();

    const close = () => backdrop.remove();
    backdrop.querySelector('.rw-close-sheet').addEventListener('click', close);
    backdrop.addEventListener('click', e => { if (e.target === backdrop) close(); });

    backdrop.querySelectorAll('.rw-cat-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const code = btn.dataset.cat;
        if (chosenCats.has(code)) chosenCats.delete(code);
        else chosenCats.add(code);
        btn.classList.toggle('active', chosenCats.has(code));
        syncSummary();
      });
    });

    backdrop.querySelectorAll('.rw-pt-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        chosenPts = Number(btn.dataset.pts);
        backdrop.querySelectorAll('.rw-pt-btn').forEach(b => b.classList.toggle('active', b === btn));
        syncSummary();
      });
    });

    backdrop.querySelector('#rw-submit-award').addEventListener('click', async () => {
      if (!chosenCats.size) {
        showToast('Select at least one category.', true);
        return;
      }
      const note = backdrop.querySelector('#rw-note').value.trim() || null;
      const cats = [...chosenCats];
      localStorage.setItem('rw-last-cat', cats[0]);
      const awards = [];
      for (const target of targets) {
        for (const category of cats) {
          awards.push({
            enrollment_id: target.enrollment_id,
            category,
            points: chosenPts,
            note,
          });
        }
      }
      try {
        await request('/rewards/stars', {
          method: 'POST',
          body: JSON.stringify({
            section_id: currentSectionId,
            awards,
          }),
        });
        showToast(`Awarded +${cats.length * chosenPts} star(s)!`);
        selectedEnrollments.clear();
        multiMode = false;
        close();
        await renderSection();
      } catch (err) {
        showToast(err.message, true);
      }
    });
  };

  const renderSection = async () => {
    const overview = await request(`/rewards/sections/${currentSectionId}/overview`);
    const students = overview.students;
    const cap = overview.daily_cap;

    view.innerHTML = `
      <section class="panel">
        <div class="rw-card-head" style="flex-wrap:wrap">
          <h2 style="margin:0">⭐ Award Stars</h2>
          <div class="toolbar">
            <select id="rw-section-select" aria-label="Select section">
              ${sections.map(s => `<option value="${s.id}" ${s.id === currentSectionId ? 'selected' : ''}>${esc(s.section_name)}</option>`).join('')}
            </select>
            <button type="button" class="button ${multiMode ? '' : 'secondary'} rw-btn" id="rw-multi-toggle">
              ${multiMode ? '✓ Multi-select on' : 'Select several children'}
            </button>
            ${multiMode && selectedEnrollments.size > 0 ? `<button type="button" class="button rw-btn" id="rw-award-selected">Award ${selectedEnrollments.size} selected</button>` : ''}
          </div>
        </div>
        <p class="muted">Tap a child to award stars for kindness, sharing, listening, or effort. Daily cap: ${cap} teacher stars per child.</p>
        <div class="rw-grid">
          ${students.map(s => {
            const isSel = selectedEnrollments.has(s.enrollment_id);
            const atCap = s.stars_today >= cap;
            return `
              <article class="rw-card ${isSel ? 'selected' : ''}" data-eid="${s.enrollment_id}">
                <div class="rw-card-head">
                  <span class="rw-child-name">${esc(s.student_name)}</span>
                  <span class="rw-pill ${atCap ? 'amber' : ''}">${s.stars_today} / ${cap} today</span>
                </div>
                <div class="muted">This month: <strong>${s.stars_this_month} ⭐</strong></div>
                <div class="toolbar">
                  ${multiMode
                    ? `<button type="button" class="button ${isSel ? '' : 'secondary'} rw-btn rw-pick-btn" data-eid="${s.enrollment_id}">${isSel ? 'Selected ✓' : 'Select'}</button>`
                    : `<button type="button" class="button rw-btn rw-tap-btn" data-eid="${s.enrollment_id}" ${atCap ? 'disabled' : ''}>⭐ Give star</button>`
                  }
                </div>
              </article>
            `;
          }).join('')}
        </div>
      </section>
    `;

    view.querySelector('#rw-section-select').addEventListener('change', e => {
      currentSectionId = Number(e.target.value);
      selectedEnrollments.clear();
      renderSection();
    });

    view.querySelector('#rw-multi-toggle').addEventListener('click', () => {
      multiMode = !multiMode;
      if (!multiMode) selectedEnrollments.clear();
      renderSection();
    });

    const awardSelBtn = view.querySelector('#rw-award-selected');
    if (awardSelBtn) {
      awardSelBtn.addEventListener('click', () => {
        const targets = students.filter(s => selectedEnrollments.has(s.enrollment_id));
        if (targets.length) openAwardSheet(targets, cap);
      });
    }

    view.querySelectorAll('.rw-tap-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const target = students.find(s => s.enrollment_id === Number(btn.dataset.eid));
        if (target) openAwardSheet([target], cap);
      });
    });

    view.querySelectorAll('.rw-pick-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const eid = Number(btn.dataset.eid);
        if (selectedEnrollments.has(eid)) selectedEnrollments.delete(eid);
        else selectedEnrollments.add(eid);
        renderSection();
      });
    });
  };

  await renderSection();
}

export async function showParentRewards(portal, getFamilyData) {
  const { view, request } = portal;
  const family = await getFamilyData();
  const students = family.students.filter(s => s.is_active);
  if (!students.length) {
    view.innerHTML = '<section class="panel"><h2>Rewards & Badges</h2><p class="muted">No active children found.</p></section>';
    return;
  }

  let selectedId = students[0].id;

  const renderChildRewards = async () => {
    const [summary, badgeData, history] = await Promise.all([
      request(`/rewards/students/${selectedId}/summary`),
      request(`/rewards/students/${selectedId}/badges`),
      request(`/rewards/stars?student_id=${selectedId}`),
    ]);

    const childButtons = students.length > 1 ? `
      <div class="toolbar" style="margin-bottom:14px">
        ${students.map(s => `<button type="button" class="button ${s.id === selectedId ? '' : 'secondary'} rw-child-btn" data-id="${s.id}">${esc(s.full_name)}</button>`).join('')}
      </div>
    ` : '';

    view.innerHTML = `
      <section class="panel">
        <h2>⭐ ${esc(summary.student_name)}'s Stars & Badges</h2>
        ${childButtons}
        <div class="p-stats">
          <article class="p-stat-card"><div class="p-stat-icon warm">⭐</div><div><div class="p-stat-value">${summary.total_this_month}</div><div class="p-stat-label">Stars this month</div></div></article>
          <article class="p-stat-card"><div class="p-stat-icon blue">🌟</div><div><div class="p-stat-value">${summary.total_this_year}</div><div class="p-stat-label">Stars this year</div></div></article>
          <article class="p-stat-card"><div class="p-stat-icon green">🔥</div><div><div class="p-stat-value">${summary.attendance_streak}</div><div class="p-stat-label">Attendance streak</div></div></article>
          <article class="p-stat-card"><div class="p-stat-icon amber">🏅</div><div><div class="p-stat-value">${badgeData.earned.length}</div><div class="p-stat-label">Badges earned</div></div></article>
        </div>
      </section>

      <section class="panel">
        <h2>🏅 Badge Shelf</h2>
        <div class="rw-badge-grid">
          ${badgeData.earned.map(b => `
            <article class="rw-badge-card earned">
              <div class="rw-badge-icon">${b.icon}</div>
              <strong>${esc(b.name)}</strong>
              <span class="muted">${esc(b.description)}</span>
              <span class="rw-pill green">Earned ${dateLabel(b.earned_on)}</span>
            </article>
          `).join('')}
          ${badgeData.locked.map(b => {
            const pct = Math.round((b.current_value / b.threshold) * 100);
            return `
              <article class="rw-badge-card locked">
                <div class="rw-badge-icon">${b.icon}</div>
                <strong>${esc(b.name)}</strong>
                <span class="muted">${esc(b.description)}</span>
                <div class="rw-progress-bar"><div class="rw-progress-fill" style="width:${pct}%"></div></div>
                <small>${b.remaining} more to go (${b.current_value}/${b.threshold})</small>
              </article>
            `;
          }).join('')}
        </div>
      </section>

      <section class="panel">
        <h2>✨ Recent Stars</h2>
        ${history.length ? table(
          ['Date', 'Category', 'Stars', 'Note'],
          history.map(h => [
            dateLabel(h.awarded_on),
            `${h.category_icon} ${esc(h.category_label)}`,
            `+${h.points} ⭐`,
            esc(h.note || '—'),
          ])
        ) : '<p class="muted">No stars recorded yet.</p>'}
      </section>
    `;

    view.querySelectorAll('.rw-child-btn').forEach(btn => {
      btn.addEventListener('click', () => { selectedId = Number(btn.dataset.id); renderChildRewards(); });
    });
  };

  await renderChildRewards();
}

export async function showAdminRewards(portal) {
  const { view, request, showToast } = portal;
  const [overview, badges, students] = await Promise.all([
    request('/rewards/overview'),
    request('/badges'),
    request('/students'),
  ]);

  let selectedStudentId = students[0]?.id || null;

  const render = async () => {
    const stars = selectedStudentId
      ? await request(`/rewards/stars?student_id=${selectedStudentId}&include_voided=true`)
      : [];

    view.innerHTML = `
      <section class="panel">
        <h2>⭐ Rewards Overview (Section Summary)</h2>
        <p class="muted">Positive-only reinforcement summary by section. No per-child rankings are shown.</p>
        ${overview.length ? table(
          ['Class', 'Section', 'Stars This Month', 'Badges Earned', 'Missions Assigned', 'Missions Approved'],
          overview.map(r => [
            esc(r.class_name),
            esc(r.section_name),
            String(r.stars_this_month),
            String(r.badges_earned),
            String(r.missions_assigned),
            String(r.missions_completed),
          ])
        ) : '<p class="muted">No sections found.</p>'}
      </section>

      <section class="panel">
        <div class="rw-card-head" style="flex-wrap:wrap">
          <h2 style="margin:0">Child Star Audit & Void</h2>
          ${students.length ? `
            <select id="admin-rw-student" aria-label="Select student">
              ${students.map(s => `<option value="${s.id}" ${s.id === selectedStudentId ? 'selected' : ''}>${esc(s.full_name)}</option>`).join('')}
            </select>
          ` : ''}
        </div>
        ${stars.length ? table(
          ['Date', 'Category', 'Points', 'Source', 'Note', 'Status', 'Action'],
          stars.map(st => [
            dateLabel(st.awarded_on),
            `${st.category_icon} ${esc(st.category_label)}`,
            `+${st.points}`,
            esc(st.source),
            esc(st.note || '—'),
            st.voided_at ? `<span class="rw-pill muted">Voided: ${esc(st.void_reason || '')}</span>` : '<span class="rw-pill green">Active</span>',
            st.voided_at ? '—' : `<button type="button" class="button secondary rw-void-btn" data-id="${st.id}">Void</button>`,
          ])
        ) : '<p class="muted">No star events for this student.</p>'}
      </section>

      <section class="panel">
        <h2>🏅 Badge Catalogue</h2>
        ${table(
          ['Icon', 'Name', 'Rule', 'Threshold', 'Description'],
          badges.map(b => [b.icon, esc(b.name), esc(b.rule_type), String(b.threshold), esc(b.description)])
        )}
      </section>
    `;

    const sel = view.querySelector('#admin-rw-student');
    if (sel) {
      sel.addEventListener('change', () => {
        selectedStudentId = Number(sel.value);
        render();
      });
    }

    view.querySelectorAll('.rw-void-btn').forEach(btn => {
      btn.addEventListener('click', async () => {
        const reason = window.prompt('Reason for voiding this star:');
        if (!reason || !reason.trim()) return;
        try {
          await request(`/rewards/stars/${btn.dataset.id}`, {
            method: 'DELETE',
            body: JSON.stringify({ reason: reason.trim() }),
          });
          showToast('Star voided.');
          await render();
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });
  };

  await render();
}
