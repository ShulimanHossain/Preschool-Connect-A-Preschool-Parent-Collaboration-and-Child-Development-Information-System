import { escapeHtml, request, signOut } from './api.js';
import { initBlueWhiteBg } from './bg.js';

const DEFAULT_ICONS = {
  overview: '🏠',
  dashboard: '🏠',
  accounts: '👥',
  students: '🎓',
  academics: '🏛️',
  enrollments: '📝',
  attendance: '📅',
  curriculum: '📚',
  announcements: '📢',
  meetings: '🤝',
  reports: '📋',
  rewards: '⭐',
  garden: '🌱',
  missions: '🎯',
  sections: '🏫',
  notifications: '🔔',
  profile: '👤',
};

function initials(name) {
  return String(name || '?').trim().split(/\s+/).map(w => w[0]).slice(0, 2).join('').toUpperCase();
}

export async function mountPortal(role, title, menu) {
  const token = sessionStorage.getItem('preschool-connect-token');
  if (!token) { window.location.replace('/'); throw new Error('Sign in required'); }
  const me = await request('/auth/me');
  if (me.user.role !== role) { window.location.replace(`/${me.user.role}/`); throw new Error('Wrong portal'); }

  document.body.classList.add('modern-portal');
  initBlueWhiteBg(document.body);
  const displayName = me.profile?.full_name || me.user.user_code;

  document.querySelector('#app').innerHTML = `
    <div class="p-shell">
      <aside class="p-sidebar">
        <div class="p-brand">
          <div class="p-brand-mark">✿</div>
          <div class="p-brand-text">
            <strong>Preschool Connect</strong>
            <span>${escapeHtml(title)} Portal</span>
          </div>
          <button class="p-sidebar-close" id="sidebar-close" type="button" aria-label="Hide menu" title="Hide menu">✕</button>
        </div>

        <div class="p-user-pill">
          <div class="p-user-avatar">${escapeHtml(initials(displayName))}</div>
          <div class="p-user-meta">
            <strong>${escapeHtml(displayName)}</strong>
            <small>${escapeHtml(me.user.user_code)}</small>
          </div>
        </div>

        <nav class="p-nav" id="nav"></nav>

        <button class="p-signout" id="signout" type="button">Sign out</button>
      </aside>

      <main class="p-main">
        <header class="p-topbar">
          <div class="p-topbar-left">
            <button class="p-menu-toggle" id="menu-toggle" type="button" aria-label="Toggle menu" aria-expanded="true" title="Toggle menu">☰</button>
            <div>
              <p class="eyebrow">${escapeHtml(title.toUpperCase())} WORKSPACE</p>
              <h1 id="view-title">Overview</h1>
              <p id="view-subtitle">Welcome, ${escapeHtml(displayName)}.</p>
            </div>
          </div>
        </header>
        <div id="view"></div>
      </main>
    </div>
    <div id="toast" class="toast" hidden></div>
  `;

  const nav = document.querySelector('#nav');
  const shell = document.querySelector('.p-shell');
  const menuToggleBtn = document.querySelector('#menu-toggle');
  const sidebarCloseBtn = document.querySelector('#sidebar-close');

  const setSidebarCollapsed = collapsed => {
    shell.classList.toggle('sidebar-collapsed', collapsed);
    menuToggleBtn.setAttribute('aria-expanded', String(!collapsed));
  };

  menuToggleBtn.addEventListener('click', () => setSidebarCollapsed(!shell.classList.contains('sidebar-collapsed')));
  sidebarCloseBtn.addEventListener('click', () => setSidebarCollapsed(true));

  menu.forEach(([key, label]) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'p-nav-btn';
    button.dataset.view = key;
    const icon = DEFAULT_ICONS[key] || '•';
    button.innerHTML = `<span class="p-nav-icon">${icon}</span><span>${escapeHtml(label)}</span>`;
    button.addEventListener('click', () => activate(key));
    nav.append(button);
  });

  document.querySelector('#signout').addEventListener('click', signOut);
  async function render(key) { try { await menu.find(item => item[0] === key)[2](); } catch (error) { showToast(error.message, true); } }
  function activate(key) { nav.querySelectorAll('.p-nav-btn').forEach(item => item.classList.toggle('active', item.dataset.view === key)); document.querySelector('#view-title').textContent = menu.find(item => item[0] === key)[1]; return render(key); }
  function showToast(message, isError = false) { const toast = document.querySelector('#toast'); toast.textContent = message; toast.hidden = false; toast.style.background = isError ? '#9d4f45' : '#2d5039'; setTimeout(() => { toast.hidden = true; }, 3500); }
  return { me, view: document.querySelector('#view'), request, escapeHtml, showToast, activate };
}

export function table(headers, rows) {
  const esc = escapeHtml;
  return `<div class="table-wrap"><table><thead><tr>${headers.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.length ? rows.map(row => `<tr>${row.map(value => `<td>${value ?? '—'}</td>`).join('')}</tr>`).join('') : `<tr><td colspan="${headers.length}" class="empty">No records to show.</td></tr>`}</tbody></table></div>`;
}

export async function showProfile(portal) {
  const { view, me, request, showToast } = portal;
  const profile = me.profile;
  view.innerHTML = `<section class="panel"><h2>My profile</h2><form id="profile-form" class="form-grid"><label>Full name<input name="full_name" required maxlength="150" value="${escapeHtml(profile?.full_name || '')}"></label><label>Phone<input name="phone" maxlength="30" value="${escapeHtml(profile?.phone || '')}"></label><p class="muted">Login email: ${escapeHtml(me.user.email)} · Account ID: ${escapeHtml(me.user.user_code)}</p><button class="button primary">Save profile</button></form></section>`;
  view.querySelector('#profile-form').addEventListener('submit', async event => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    data.full_name = data.full_name.trim();
    data.phone ||= null;
    try {
      me.profile = await request('/profiles/me', { method: 'PUT', body: JSON.stringify(data) });
      showToast('Profile updated.');
    } catch (error) { showToast(error.message, true); }
  });
}

export function setViewTitle(subtitle) { document.querySelector('#view-subtitle').textContent = subtitle; }
