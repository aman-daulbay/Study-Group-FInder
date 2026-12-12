import { api } from './api.js';
import { requireAuth } from './auth.js';
import { setState, clearState, groupItem, queryParam, flashFromQuery } from './ui.js';

if (requireAuth()) {
  flashFromQuery({ deleted: 'Group deleted.', registered: 'Account created. You are logged in.' });

  const form = document.getElementById('filter-form');
  const input = document.getElementById('subject');
  const clearButton = document.getElementById('clear-filter');
  const state = document.getElementById('groups-state');
  const list = document.getElementById('groups-list');
  const heading = document.getElementById('groups-heading');

  async function load(subject) {
    list.replaceChildren();
    setState(state, 'loading', 'Loading groups…');
    heading.textContent = subject ? `Groups in “${subject}”` : 'All groups';
    clearButton.hidden = !subject;
    const query = subject ? `?subject=${encodeURIComponent(subject)}` : '';
    try {
      const groups = await api(`/groups${query}`);
      if (!groups.length) {
        setState(state, 'empty', subject
          ? `No groups for “${subject}” yet. Check the spelling or create the first one.`
          : 'No groups yet. Create the first one.');
        return;
      }
      clearState(state);
      list.append(...groups.map(groupItem));
    } catch (error) {
      setState(state, 'error', error.message);
    }
  }

  function applyFilter(subject) {
    const url = subject ? `?subject=${encodeURIComponent(subject)}` : location.pathname;
    history.replaceState(null, '', url);
    load(subject);
  }

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    applyFilter(input.value.trim());
  });
  clearButton.addEventListener('click', () => {
    input.value = '';
    applyFilter('');
    input.focus();
  });

  const initial = (queryParam('subject') || '').trim();
  input.value = initial;
  load(initial);
}
