// The one fetch helper: /api prefix, Bearer token, status check, readable error text.
import { getToken, clearToken } from './auth.js';

export class ApiError extends Error {
  constructor(message, status, detail = null) {
    super(message);
    this.status = status;
    this.detail = detail; // raw server detail; a list on 422
  }
}

function errorText(data, status) {
  const detail = data && data.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail.length) {
    // FastAPI 422: [{loc: ["body", "title"], msg: "..."}]
    const first = detail[0];
    const loc = Array.isArray(first.loc) ? first.loc : [];
    const field = loc.length > 1 ? String(loc[loc.length - 1]).replace(/_/g, ' ') : '';
    const msg = String(first.msg || 'Invalid input');
    return field ? `${field[0].toUpperCase()}${field.slice(1)}: ${msg}` : msg;
  }
  if (status >= 500) return 'The server had a problem. Try again in a moment.';
  return `Request failed (${status}).`;
}

export async function api(path, { method = 'GET', body } = {}) {
  const headers = { Accept: 'application/json' };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError('Cannot reach the server. Check your connection and try again.', 0);
  }

  // A 401 on login means wrong credentials, not an expired session.
  if (response.status === 401 && path !== '/auth/login') {
    clearToken();
    location.replace('login.html?done=expired');
    throw new ApiError('Your session has ended. Log in again.', 401);
  }

  if (response.status === 204) return null;

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) throw new ApiError(errorText(data, response.status), response.status, data && data.detail);
  return data;
}
