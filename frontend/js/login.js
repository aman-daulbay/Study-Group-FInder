import { api } from './api.js';
import { setToken } from './auth.js';
import { announce, markInvalid, withBusy, flashFromQuery } from './ui.js';

flashFromQuery({
  loggedout: 'You are logged out.',
  expired: 'Your session has ended. Log in again.',
});

const form = document.getElementById('login-form');
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = form.querySelector('button[type="submit"]');
  announce('');
  markInvalid(form, null);
  try {
    await withBusy(button, async () => {
      const data = await api('/auth/login', {
        method: 'POST',
        body: { email: form.email.value.trim(), password: form.password.value },
      });
      setToken(data.access_token);
      location.replace('index.html');
    });
  } catch (error) {
    announce(error.message, 'error');
    markInvalid(form, error);
  }
});
