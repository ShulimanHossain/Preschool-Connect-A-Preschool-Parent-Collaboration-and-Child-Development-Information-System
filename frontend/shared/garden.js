import { escapeHtml as esc } from './api.js';

const STAGE_NAMES = ['Seed', 'Sprout', 'Small plant', 'Blooming', 'Full garden'];

export function gardenSvg(theme = 'flower', stage = 0, mini = false) {
  const s = Math.max(0, Math.min(4, Number(stage) || 0));
  const stageName = STAGE_NAMES[s];
  const cls = mini ? 'gg-svg mini' : 'gg-svg';
  const label = `Garden stage ${s + 1} of 5: ${stageName}`;

  const sky = `
    <defs>
      <linearGradient id="ggSky-${theme}-${s}" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="${theme === 'rocket' && s >= 4 ? '#1e293b' : '#bae6fd'}"/>
        <stop offset="100%" stop-color="${theme === 'rocket' && s >= 4 ? '#334155' : '#f0fdf4'}"/>
      </linearGradient>
    </defs>
    <rect width="200" height="180" rx="18" fill="url(#ggSky-${theme}-${s})"/>
    <ellipse cx="100" cy="162" rx="88" ry="18" fill="${theme === 'rocket' ? '#94a3b8' : '#86efac'}"/>
  `;

  const sun = theme === 'rocket' && s >= 4
    ? `<circle cx="158" cy="36" r="14" fill="#fde047"/>`
    : `<circle cx="164" cy="32" r="16" fill="#fde047" opacity="0.9"/>`;

  const stars = s >= 3 ? `
    <g class="gg-twinkle" fill="#fbbf24">
      <circle cx="38" cy="34" r="3.5"/>
      <circle cx="62" cy="24" r="2.5"/>
      ${s >= 4 ? '<circle cx="132" cy="24" r="3"/><circle cx="172" cy="64" r="2.5"/>' : ''}
    </g>
  ` : '';

  let body = '';
  if (theme === 'tree') {
    if (s === 0) {
      body = `
        <ellipse cx="100" cy="154" rx="28" ry="8" fill="#78350f"/>
        <ellipse cx="100" cy="146" rx="9" ry="11" fill="#b45309"/>
        <path d="M91 142 Q100 134 109 142 Z" fill="#78350f"/>
      `;
    } else if (s === 1) {
      body = `
        <g class="gg-sway">
          <path d="M100 156 L100 124" stroke="#78350f" stroke-width="5" stroke-linecap="round"/>
          <ellipse cx="90" cy="124" rx="11" ry="6" transform="rotate(-25 90 124)" fill="#22c55e"/>
          <ellipse cx="110" cy="124" rx="11" ry="6" transform="rotate(25 110 124)" fill="#4ade80"/>
        </g>
      `;
    } else if (s === 2) {
      body = `
        <g class="gg-sway">
          <rect x="93" y="106" width="14" height="50" rx="5" fill="#92400e"/>
          <circle cx="100" cy="92" r="28" fill="#22c55e"/>
          <circle cx="82" cy="100" r="18" fill="#4ade80"/>
          <circle cx="118" cy="100" r="18" fill="#4ade80"/>
        </g>
      `;
    } else if (s === 3) {
      body = `
        <g class="gg-sway">
          <rect x="91" y="96" width="18" height="60" rx="6" fill="#78350f"/>
          <circle cx="100" cy="76" r="36" fill="#16a34a"/>
          <circle cx="74" cy="92" r="24" fill="#22c55e"/>
          <circle cx="126" cy="92" r="24" fill="#22c55e"/>
          <circle cx="88" cy="68" r="5" fill="#fbcfe8"/>
          <circle cx="114" cy="78" r="5" fill="#fbcfe8"/>
          <circle cx="100" cy="94" r="5" fill="#fbcfe8"/>
        </g>
      `;
    } else {
      body = `
        <g class="gg-sway">
          <rect x="89" y="92" width="22" height="64" rx="7" fill="#78350f"/>
          <circle cx="100" cy="70" r="42" fill="#15803d"/>
          <circle cx="70" cy="88" r="28" fill="#16a34a"/>
          <circle cx="130" cy="88" r="28" fill="#16a34a"/>
          <circle cx="84" cy="62" r="6" fill="#f43f5e"/>
          <circle cx="116" cy="66" r="6" fill="#f43f5e"/>
          <circle cx="100" cy="84" r="6" fill="#f43f5e"/>
          <circle cx="72" cy="92" r="5" fill="#fde047"/>
          <circle cx="128" cy="92" r="5" fill="#fde047"/>
        </g>
      `;
    }
  } else if (theme === 'rocket') {
    if (s === 0) {
      body = `
        <rect x="74" y="144" width="52" height="10" rx="4" fill="#475569"/>
        <circle cx="100" cy="134" r="11" fill="#38bdf8"/>
      `;
    } else if (s === 1) {
      body = `
        <rect x="74" y="144" width="52" height="10" rx="4" fill="#475569"/>
        <rect x="86" y="114" width="28" height="30" rx="6" fill="#e2e8f0" stroke="#64748b" stroke-width="2"/>
        <polygon points="86,136 74,146 86,146" fill="#ef4444"/>
        <polygon points="114,136 126,146 114,146" fill="#ef4444"/>
      `;
    } else if (s === 2) {
      body = `
        <rect x="74" y="144" width="52" height="10" rx="4" fill="#475569"/>
        <rect x="84" y="88" width="32" height="56" rx="10" fill="#f8fafc" stroke="#475569" stroke-width="2"/>
        <polygon points="100,62 84,88 116,88" fill="#ef4444"/>
        <circle cx="100" cy="108" r="9" fill="#38bdf8" stroke="#1e293b" stroke-width="2"/>
        <polygon points="84,130 70,144 84,144" fill="#ef4444"/>
        <polygon points="116,130 130,144 116,144" fill="#ef4444"/>
      `;
    } else if (s === 3) {
      body = `
        <g class="gg-sway">
          <polygon points="92,130 100,158 108,130" fill="#f97316"/>
          <polygon points="95,130 100,148 105,130" fill="#fde047"/>
          <rect x="84" y="72" width="32" height="58" rx="10" fill="#f8fafc" stroke="#475569" stroke-width="2"/>
          <polygon points="100,46 84,72 116,72" fill="#ef4444"/>
          <circle cx="100" cy="94" r="9" fill="#38bdf8" stroke="#1e293b" stroke-width="2"/>
          <polygon points="84,116 70,130 84,130" fill="#ef4444"/>
          <polygon points="116,116 130,130 116,130" fill="#ef4444"/>
        </g>
      `;
    } else {
      body = `
        <circle cx="42" cy="54" r="12" fill="#a855f7"/>
        <ellipse cx="42" cy="54" rx="20" ry="5" fill="none" stroke="#e9d5ff" stroke-width="2"/>
        <g class="gg-sway">
          <polygon points="90,118 100,154 110,118" fill="#f97316"/>
          <polygon points="94,118 100,142 106,118" fill="#fde047"/>
          <rect x="84" y="58" width="32" height="60" rx="10" fill="#f8fafc" stroke="#334155" stroke-width="2"/>
          <polygon points="100,32 84,58 116,58" fill="#ef4444"/>
          <circle cx="100" cy="80" r="9" fill="#38bdf8" stroke="#1e293b" stroke-width="2"/>
          <polygon points="84,104 68,118 84,118" fill="#ef4444"/>
          <polygon points="116,104 132,118 116,118" fill="#ef4444"/>
        </g>
      `;
    }
  } else {
    // Default: flower theme
    if (s === 0) {
      body = `
        <ellipse cx="100" cy="154" rx="28" ry="8" fill="#92400e"/>
        <ellipse cx="100" cy="146" rx="8" ry="11" fill="#d97706"/>
      `;
    } else if (s === 1) {
      body = `
        <g class="gg-sway">
          <path d="M100 156 Q98 138 100 122" stroke="#16a34a" stroke-width="5" fill="none" stroke-linecap="round"/>
          <ellipse cx="89" cy="126" rx="12" ry="6" transform="rotate(-25 89 126)" fill="#22c55e"/>
          <ellipse cx="111" cy="126" rx="12" ry="6" transform="rotate(25 111 126)" fill="#4ade80"/>
        </g>
      `;
    } else if (s === 2) {
      body = `
        <g class="gg-sway">
          <path d="M100 156 Q96 122 100 94" stroke="#16a34a" stroke-width="6" fill="none" stroke-linecap="round"/>
          <ellipse cx="85" cy="130" rx="14" ry="7" transform="rotate(-25 85 130)" fill="#22c55e"/>
          <ellipse cx="115" cy="122" rx="14" ry="7" transform="rotate(25 115 122)" fill="#4ade80"/>
          <circle cx="100" cy="88" r="11" fill="#f472b6"/>
          <path d="M90 88 Q100 76 110 88" fill="#16a34a"/>
        </g>
      `;
    } else if (s === 3) {
      body = `
        <g class="gg-sway">
          <path d="M100 156 Q96 114 100 78" stroke="#16a34a" stroke-width="6" fill="none" stroke-linecap="round"/>
          <ellipse cx="84" cy="128" rx="15" ry="7" transform="rotate(-25 84 128)" fill="#22c55e"/>
          <ellipse cx="116" cy="116" rx="15" ry="7" transform="rotate(25 116 116)" fill="#4ade80"/>
          <circle cx="100" cy="54" r="14" fill="#f472b6"/>
          <circle cx="122" cy="70" r="14" fill="#f472b6"/>
          <circle cx="114" cy="94" r="14" fill="#f472b6"/>
          <circle cx="86" cy="94" r="14" fill="#f472b6"/>
          <circle cx="78" cy="70" r="14" fill="#f472b6"/>
          <circle cx="100" cy="76" r="13" fill="#fde047"/>
        </g>
      `;
    } else {
      body = `
        <g class="gg-sway">
          <path d="M56 156 Q52 130 56 108" stroke="#16a34a" stroke-width="4" fill="none" stroke-linecap="round"/>
          <circle cx="56" cy="100" r="11" fill="#60a5fa"/>
          <circle cx="56" cy="100" r="5" fill="#fde047"/>
          <path d="M146 156 Q150 130 146 112" stroke="#16a34a" stroke-width="4" fill="none" stroke-linecap="round"/>
          <circle cx="146" cy="104" r="11" fill="#c084fc"/>
          <circle cx="146" cy="104" r="5" fill="#fde047"/>
          <path d="M100 156 Q96 112 100 76" stroke="#15803d" stroke-width="6" fill="none" stroke-linecap="round"/>
          <ellipse cx="84" cy="128" rx="15" ry="7" transform="rotate(-25 84 128)" fill="#22c55e"/>
          <ellipse cx="116" cy="116" rx="15" ry="7" transform="rotate(25 116 116)" fill="#4ade80"/>
          <circle cx="100" cy="52" r="15" fill="#fb7185"/>
          <circle cx="123" cy="68" r="15" fill="#fb7185"/>
          <circle cx="115" cy="93" r="15" fill="#fb7185"/>
          <circle cx="85" cy="93" r="15" fill="#fb7185"/>
          <circle cx="77" cy="68" r="15" fill="#fb7185"/>
          <circle cx="100" cy="74" r="14" fill="#fde047"/>
        </g>
      `;
    }
  }

  return `<svg class="${cls}" viewBox="0 0 200 180" role="img" aria-label="${esc(label)}">${sky}${sun}${stars}${body}</svg>`;
}

export function checkNewCelebration(studentId, month, stage) {
  const key = `gg-seen-stage-${studentId}-${month}`;
  const prev = Number(localStorage.getItem(key) ?? -1);
  if (stage > prev && stage > 0) {
    localStorage.setItem(key, String(stage));
    return true;
  }
  if (prev < 0) localStorage.setItem(key, String(stage));
  return false;
}

export async function showParentGarden(portal, getFamilyData) {
  const { view, request, showToast } = portal;
  const family = await getFamilyData();
  const students = family.students.filter(s => s.is_active);
  if (!students.length) {
    view.innerHTML = '<section class="panel"><h2>Growth Garden</h2><p class="muted">No active children found.</p></section>';
    return;
  }

  let selectedId = students[0].id;

  const renderChildGarden = async () => {
    const [garden, history] = await Promise.all([
      request(`/garden/students/${selectedId}`),
      request(`/garden/students/${selectedId}/history`),
    ]);
    const celebrate = checkNewCelebration(selectedId, garden.month, garden.stage);
    const nextMsg = garden.next_threshold !== null
      ? `${Math.max(0, garden.next_threshold - garden.stars)} more stars to reach ${garden.stage_names[garden.stage + 1]}!`
      : 'Full garden reached this month!';

    const childButtons = students.length > 1 ? `
      <div class="toolbar" style="margin-bottom:14px">
        ${students.map(s => `<button type="button" class="button ${s.id === selectedId ? '' : 'secondary'} gg-child-btn" data-id="${s.id}">${esc(s.full_name)}</button>`).join('')}
      </div>
    ` : '';

    view.innerHTML = `
      <section class="panel">
        <h2>🌱 Growth Garden</h2>
        ${childButtons}
        ${celebrate ? `<div class="gg-celebrate">🎉 Hooray! ${esc(garden.student_name)}'s garden grew to <strong>${esc(garden.stage_name)}</strong>!</div>` : ''}
        <div class="gg-hero">
          <div class="gg-stage-box">
            ${gardenSvg(garden.theme, garden.stage)}
            <p style="margin:8px 0 0;font-weight:700">Stage ${garden.stage + 1} of 5: ${esc(garden.stage_name)}</p>
          </div>
          <div>
            <h3 style="margin-top:0">${esc(garden.student_name)} — ${esc(garden.month)}</h3>
            <p><span class="rw-pill">⭐ ${garden.stars} stars this month</span></p>
            <p class="muted">${esc(nextMsg)}</p>
            <h4>Choose garden theme</h4>
            <div class="gg-theme-row">
              ${[
                ['flower', '🌸 Flower'],
                ['tree', '🌳 Tree'],
                ['rocket', '🚀 Rocket'],
              ].map(([t, label]) => `<button type="button" class="gg-theme-btn ${garden.theme === t ? 'active' : ''}" data-theme="${t}">${label}</button>`).join('')}
            </div>
          </div>
        </div>
      </section>
      <section class="panel">
        <h2>My Garden Collection</h2>
        ${history.length ? `<div class="rw-grid">${history.map(h => `
          <article class="rw-card" style="align-items:center;text-align:center">
            ${gardenSvg(h.theme, h.stage, true)}
            <strong>${esc(h.month)}</strong>
            <span class="rw-pill green">${esc(h.stage_name)} (${h.stars} ⭐)</span>
          </article>
        `).join('')}</div>` : '<p class="muted">No past monthly gardens yet. Collect stars to grow your first garden!</p>'}
      </section>
    `;

    view.querySelectorAll('.gg-child-btn').forEach(btn => {
      btn.addEventListener('click', () => { selectedId = Number(btn.dataset.id); renderChildGarden(); });
    });
    view.querySelectorAll('.gg-theme-btn').forEach(btn => {
      btn.addEventListener('click', async () => {
        try {
          await request(`/garden/students/${selectedId}/theme`, {
            method: 'PUT',
            body: JSON.stringify({ theme: btn.dataset.theme }),
          });
          showToast('Garden theme updated!');
          await renderChildGarden();
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });
  };

  await renderChildGarden();
}
