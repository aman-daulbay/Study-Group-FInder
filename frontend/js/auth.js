// Token handling and the shared page header. Only the JWT is stored in the browser.
import { api } from './api.js';

const TOKEN_KEY = 'sgf_token';

export const getToken = () => sessionStorage.getItem(TOKEN_KEY);
export const setToken = (token) => sessionStorage.setItem(TOKEN_KEY, token);
export const clearToken = () => sessionStorage.removeItem(TOKEN_KEY);

export function logout() {
  clearToken();
  location.replace('login.html?done=loggedout');
}

// Call first on every protected page. Returns false (and redirects) when not logged in.
export function requireAuth() {
  if (!getToken()) {
    location.replace('login.html');
    return false;
  }
  document.getElementById('logout')?.addEventListener('click', logout);
  loadNavUser();
  return true;
}

async function loadNavUser() {
  const slot = document.getElementById('nav-user');
  if (!slot) return;
  try {
    const me = await api('/auth/me');
    slot.textContent = me.display_name;
  } catch {
    slot.textContent = '';
  }
}
