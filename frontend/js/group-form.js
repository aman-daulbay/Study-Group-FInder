import { api } from './api.js';
import { requireAuth } from './auth.js';
import { announce, markInvalid, setState, clearState, withBusy, queryParam } from './ui.js';

if (requireAuth()) {
  const id = queryParam('id');
  const form = document.getElementById('group-form');
  const state = document.getElementById('form-state');
  const heading = document.getElementById('form-heading');
  const submit = form.querySelector('button[type="submit"]');
  const cancel = document.getElementById('cancel-link');

  if (id) {
    heading.textContent = 'Edit group';
    document.title = 'Edit group · Study Group Finder';
    submit.textContent = 'Save changes';
    cancel.href = `group.html?id=${encodeURIComponent(id)}`;
    loadForEdit();
  } else {
    form.hidden = false;
  }

  async function loadForEdit() {
    setState(state, 'loading', 'Loading group…');
    try {
      const group = await api(`/groups/${encodeURIComponent(id)}`);
      if (!group.is_organiser) {
        setState(state, 'error', 'Only the organiser can edit this group.');
        return;
      }
      form.title.value = group.title;
      form.subject.value = group.subject;
      form.description.value = group.description;
      form.capacity.value = group.capacity;
      clearState(state);
      form.hidden = false;
    } catch (error) {
      setState(state, 'error', error.message);
    }
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    announce('');
    markInvalid(form, null);
    const body = {
      title: form.title.value.trim(),
      subject: form.subject.value.trim(),
      description: form.description.value.trim(),
      capacity: Number.parseInt(form.capacity.value, 10),
    };
    try {
      await withBusy(submit, async () => {
        const group = id
          ? await api(`/groups/${encodeURIComponent(id)}`, { method: 'PATCH', body })
          : await api('/groups', { method: 'POST', body });
        location.replace(`group.html?id=${encodeURIComponent(group.id)}&done=${id ? 'saved' : 'created'}`);
      });
    } catch (error) {
      announce(error.message, 'error');
      markInvalid(form, error);
    }
  });
}
