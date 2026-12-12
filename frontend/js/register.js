import { api } from './api.js';
import { setToken } from './auth.js';
import { announce, markInvalid, withBusy } from './ui.js';

const form = document.getElementById('register-form');
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = form.querySelector('button[type="submit"]');
  const email = form.email.value.trim();
  const password = form.password.value;
  announce('');
  markInvalid(form, null);
  try {
    await withBusy(button, async () => {
      await api('/auth/register', {
        method: 'POST',
        body: { email, password, display_name: form.display_name.value.trim() },
      });
      // Register does not log in; log in with the same credentials.
      const data = await api('/auth/login', { method: 'POST', body: { email, password } });
      setToken(data.access_token);
      location.replace('index.html?done=registered');
    });
  } catch (error) {
    announce(error.message, 'error');
    markInvalid(form, error);
  }
});
