import { escapeHtml, request, signOut } from './api.js';

export async function mountPortal(role, title, menu) {
  const token = sessionStorage.getItem('preschool-connect-token');
  if (!token) { window.location.replace('/'); throw new Error('Sign in required'); }
  const me = await request('/auth/me');
  if (me.user.role !== role) { window.location.replace(`/${me.user.role}/`); throw new Error('Wrong portal'); }
  document.querySelector('#app').innerHTML = `<div class="workspace"><aside class="sidebar"><h2>✿ Preschool Connect</h2><small>${escapeHtml(title)} · ${escapeHtml(me.profile?.full_name || me.user.user_code)}</small><nav class="nav" id="nav"></nav><button class="button secondary signout" id="signout">Sign out</button></aside><main class="main"><div class="page-heading"><div><p class="eyebrow">${escapeHtml(title.toUpperCase())} WORKSPACE</p><h1 id="view-title">Overview</h1><p id="view-subtitle">Welcome, ${escapeHtml(me.profile?.full_name || me.user.user_code)}.</p></div></div><div id="view"></div></main></div><div id="toast" class="toast" hidden></div>`;
  const nav = document.querySelector('#nav');
  menu.forEach(([key, label]) => {
    const button = document.createElement('button'); button.textContent = label; button.dataset.view = key;
    button.addEventListener('click', () => activate(key));
    nav.append(button);
  });
  document.querySelector('#signout').addEventListener('click', signOut);
  async function render(key) { try { await menu.find(item => item[0] === key)[2](); } catch (error) { showToast(error.message, true); } }
  function activate(key) { nav.querySelectorAll('button').forEach(item => item.classList.toggle('active', item.dataset.view === key)); document.querySelector('#view-title').textContent = menu.find(item => item[0] === key)[1]; return render(key); }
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
