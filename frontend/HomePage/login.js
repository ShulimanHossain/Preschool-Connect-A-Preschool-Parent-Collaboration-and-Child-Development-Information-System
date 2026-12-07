import { request, rolePath, TOKEN_KEY } from '/shared/api.js';
import { initBlueWhiteBg } from '/shared/bg.js';

initBlueWhiteBg(document.body);

const loginForm = document.querySelector('#login-form');
const passwordForm = document.querySelector('#password-form');
const demoBox = document.querySelector('#demo-login-box');
const demoButtons = document.querySelector('#demo-buttons');
const error = document.querySelector('#auth-error');
let pending = null;
const selectedPortal = new URLSearchParams(window.location.search).get('portal');
const roles = { parent: 'Parent', teacher: 'Teacher', admin: 'Admin' };

if (roles[selectedPortal]) {
  const label = document.querySelector('#portal-label');
  label.hidden = false;
  label.textContent = `${roles[selectedPortal]} portal`;
  document.querySelector('#auth-heading').textContent = `Sign in to the ${roles[selectedPortal]} portal`;
}

function renderDemoButtons() {
  if (!demoBox || !demoButtons) return;
  const targetRoles = roles[selectedPortal] ? [selectedPortal] : ['parent', 'teacher', 'admin'];
  demoButtons.classList.toggle('multi', targetRoles.length > 1);
  demoButtons.innerHTML = targetRoles.map(role => {
    const label = targetRoles.length === 1 ? `Demo ${roles[role]} Login →` : `Demo ${roles[role]}`;
    return `<button type="button" class="demo-btn" data-demo-role="${role}">${label}</button>`;
  }).join('');
  demoBox.hidden = false;

  demoButtons.querySelectorAll('[data-demo-role]').forEach(btn => {
    btn.addEventListener('click', async () => {
      error.textContent = '';
      demoButtons.querySelectorAll('button').forEach(b => { b.disabled = true; });
      try {
        const result = await request('/auth/demo-login', {
          method: 'POST',
          body: JSON.stringify({ role: btn.dataset.demoRole }),
        }, null);
        await enter(result.access_token);
      } catch (exception) {
        error.textContent = exception.message;
        demoButtons.querySelectorAll('button').forEach(b => { b.disabled = false; });
      }
    });
  });
}

renderDemoButtons();

document.querySelectorAll('[data-show-password]').forEach(toggle => {
  toggle.addEventListener('change', () => {
    toggle.dataset.showPassword.split(',').forEach(id => {
      const input = document.getElementById(id);
      if (input) input.type = toggle.checked ? 'text' : 'password';
    });
  });
});

async function enter(token) {
  const me = await request('/auth/me', {}, token);
  if (!['admin', 'teacher', 'parent'].includes(me.user.role)) throw new Error('This account has no supported role.');
  if (roles[selectedPortal] && me.user.role !== selectedPortal) {
    throw new Error(`This account belongs to the ${roles[me.user.role]} portal. Choose that portal to continue.`);
  }
  sessionStorage.setItem(TOKEN_KEY, token);
  window.location.assign(rolePath(me.user.role));
}

loginForm.addEventListener('submit', async event => {
  event.preventDefault(); error.textContent = '';
  const values = Object.fromEntries(new FormData(loginForm));
  try {
    const result = await request('/auth/login', { method: 'POST', body: JSON.stringify(values) }, null);
    if (result.must_change_password) {
      pending = { token: result.access_token, temporaryPassword: values.password };
      loginForm.hidden = true; passwordForm.hidden = false;
      if (demoBox) demoBox.hidden = true;
      document.querySelector('#auth-heading').textContent = 'Set your password';
      document.querySelector('#auth-description').textContent = 'Choose a new password before opening your workspace.';
    } else await enter(result.access_token);
  } catch (exception) { error.textContent = exception.message; }
});

passwordForm.addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form));
  const message = document.querySelector('#password-error'); message.textContent = '';
  if (values.new_password !== values.confirm_password) { message.textContent = 'The passwords do not match.'; return; }
  try {
    await request('/auth/password', { method: 'PUT', body: JSON.stringify({ current_password: pending.temporaryPassword, new_password: values.new_password }) }, pending.token);
    await enter(pending.token);
  } catch (exception) { message.textContent = exception.message; }
});

const currentToken = sessionStorage.getItem(TOKEN_KEY);
if (currentToken) enter(currentToken).catch(() => sessionStorage.removeItem(TOKEN_KEY));
