export const API = '/api/v1';
export const TOKEN_KEY = 'preschool-connect-token';
export const rolePath = role => `/${role}/`;

export async function request(path, options = {}, authToken = sessionStorage.getItem(TOKEN_KEY)) {
  const headers = { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...options.headers };
  if (authToken) headers.Authorization = `Bearer ${authToken}`;
  let response;
  try { response = await fetch(`${API}${path}`, { ...options, headers }); }
  catch { throw new Error('Cannot reach the API. Check that the backend is running.'); }
  if (!response.ok) {
    let body = {};
    try { body = await response.json(); } catch {}
    const detail = body.detail;
    const message = typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map(item => item.msg).join('. ') : `Request failed (${response.status})`;
    if (response.status === 401) sessionStorage.removeItem(TOKEN_KEY);
    throw new Error(message);
  }
  return response.status === 204 ? null : response.json();
}

export const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
export const dateInput = () => {
  const now = new Date();
  const localDate = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
  return localDate.toISOString().slice(0, 10);
};
export const dateLabel = value => value ? new Intl.DateTimeFormat(undefined, { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' }).format(new Date(`${String(value).slice(0, 10)}T00:00:00Z`)) : '—';
export function signOut() { sessionStorage.removeItem(TOKEN_KEY); window.location.assign('/'); }
