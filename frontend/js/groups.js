import { api } from './api.js';
import { requireAuth } from './auth.js';
import { el, announce, withBusy, queryParam, flashFromQuery, isFull } from './ui.js';

// Seat meter: one segment per seat (hidden from screen readers) plus a text line.
function meter(group) {
  const bar = el('div', { class: 'meter-bar', 'aria-hidden': 'true' });
  for (let i = 0; i < group.capacity; i += 1) {
    bar.append(el('span', { class: i < group.approved_count ? 'meter-seat taken' : 'meter-seat' }));
  }
  const text = el('p', { class: 'meter-text' },
    el('strong', { text: `${group.approved_count} / ${group.capacity}` }), ' seats');
  return el('div', { class: 'meter' }, bar, text);
}

// Status word for the card; colour is never the only signal.
function badge(group) {
  if (group.is_organiser) return el('p', { class: 'badge badge-organiser', text: 'Organiser' });
  if (group.my_status === 'approved') return el('p', { class: 'badge badge-approved', text: 'Member' });
  if (group.my_status === 'pending') return el('p', { class: 'badge badge-pending', text: 'Request sent' });
  if (isFull(group)) return el('p', { class: 'badge badge-full', text: 'Full' });
  if (group.my_status === 'rejected') return el('p', { class: 'badge badge-rejected', text: 'Request declined' });
  return el('p', { class: 'badge', text: 'Open' });
}

// The one action a card offers, depending on the current user's relation to the group.
function action(group) {
  const id = encodeURIComponent(group.id);
  if (group.is_organiser) {
    return el('div', { class: 'card-action' },
      el('a', { class: 'button button-secondary', href: `group.html?id=${id}`, text: 'Manage group',
        'aria-label': `Manage group ${group.title}` }));
  }
  if (group.my_status === 'approved') {
    return el('div', { class: 'card-action' },
      el('button', { type: 'button', class: 'button button-secondary', text: 'Leave group',
        'aria-label': `Leave group ${group.title}`, 'data-action': 'leave', 'data-id': group.id }));
  }
  if (group.my_status === 'pending') {
    return el('div', { class: 'card-action' },
      el('button', { type: 'button', class: 'button button-secondary', text: 'Cancel request',
        'aria-label': `Cancel request to ${group.title}`, 'data-action': 'cancel', 'data-id': group.id }));
  }
  if (isFull(group)) {
    const noteId = `full-note-${group.id}`;
    return el('div', { class: 'card-action' },
      el('button', { type: 'button', class: 'button button-unavailable', text: 'Group full',
        disabled: true, 'aria-describedby': noteId }),
      el('p', { id: noteId, class: 'card-note', text: `All ${group.capacity} seats are taken.` }));
  }
  return el('div', { class: 'card-action' },
    el('button', { type: 'button', class: 'button button-primary', text: 'Request to join',
      'aria-label': `Request to join ${group.title}`, 'data-action': 'join', 'data-id': group.id }));
}

function card(group) {
  return el('li', { class: 'group-card', 'data-id': group.id },
    el('p', { class: 'card-subject', text: group.subject }),
    el('h3', { class: 'card-title' },
      el('a', { href: `group.html?id=${encodeURIComponent(group.id)}`, text: group.title })),
    el('p', { class: 'card-organiser', text: `Organised by ${group.organiser.display_name}` }),
    el('div', { class: 'card-footer' },
      el('div', { class: 'card-status' }, meter(group), badge(group)),
      action(group)),
  );
}

function skeletonCard() {
  return el('li', { class: 'group-card skeleton', 'aria-hidden': 'true' },
    el('span', { class: 'sk sk-short' }),
    el('span', { class: 'sk sk-title' }),
    el('span', { class: 'sk sk-short' }),
    el('span', { class: 'sk' }),
    el('span', { class: 'sk sk-button' }));
}

if (requireAuth()) {
  flashFromQuery({ deleted: 'Group deleted.', registered: 'Account created. You are logged in.' });

  const form = document.getElementById('filter-form');
  const input = document.getElementById('subject');
  const clearButton = document.getElementById('clear-filter');
  const state = document.getElementById('groups-state');
  const list = document.getElementById('groups-list');
  const heading = document.getElementById('groups-heading');
  const count = document.getElementById('groups-count');
  let currentSubject = '';

  function showBlock(kind, title, text, ...buttons) {
    state.className = `state-block state-${kind}`;
    state.setAttribute('role', kind === 'error' ? 'alert' : 'status');
    state.replaceChildren(
      el('p', { class: 'state-title', text: title }),
      el('p', { text }),
      el('div', { class: 'row-actions' }, ...buttons),
    );
  }

  function clearBlock() {
    state.className = '';
    state.setAttribute('role', 'status');
    state.replaceChildren();
  }

  async function load(subject, focusId = null) {
    currentSubject = subject;
    heading.textContent = subject ? `Groups in “${subject}”` : 'All groups';
    clearButton.hidden = !subject;
    count.textContent = '';
    clearBlock();
    state.append(el('span', { class: 'visually-hidden', text: 'Loading groups…' }));
    list.replaceChildren(...Array.from({ length: 6 }, skeletonCard));
    list.setAttribute('aria-busy', 'true');
    const query = subject ? `?subject=${encodeURIComponent(subject)}` : '';
    try {
      const groups = await api(`/groups${query}`);
      list.replaceChildren();
      clearBlock();
      if (!groups.length) {
        const create = el('a', { class: 'button button-primary', href: 'group-form.html', text: 'Create a group' });
        if (subject) {
          const showAll = el('button', { type: 'button', class: 'button button-secondary', text: 'Show all groups' });
          showAll.addEventListener('click', () => clearButton.click());
          showBlock('empty', `No groups for “${subject}” yet.`,
            'Check the spelling, or create the first group for this subject.', create, showAll);
        } else {
          showBlock('empty', 'No groups yet.', 'Create the first one and invite your classmates.', create);
        }
        return;
      }
      count.textContent = groups.length === 1 ? '1 group' : `${groups.length} groups`;
      list.append(...groups.map(card));
      if (focusId != null) {
        const key = CSS.escape(String(focusId));
        const target = list.querySelector(`li[data-id="${key}"] .card-action .button:not(:disabled)`)
          || list.querySelector(`li[data-id="${key}"] .card-title a`);
        target?.focus();
      }
    } catch (error) {
      list.replaceChildren();
      const retry = el('button', { type: 'button', class: 'button button-secondary', text: 'Try again' });
      retry.addEventListener('click', () => load(currentSubject));
      showBlock('error', 'Could not load groups.', error.message, retry);
      // The clicked card button is gone; keep keyboard focus on the page.
      if (focusId != null) retry.focus();
    } finally {
      list.removeAttribute('aria-busy');
    }
  }

  const ACTIONS = {
    join: { path: 'join', done: (title) => `Request sent to join ${title}.` },
    cancel: { path: 'leave', done: (title) => `Request to ${title} cancelled.` },
    leave: {
      path: 'leave',
      done: (title) => `You left ${title}.`,
      confirm: (title) => `Leave ${title}? Your seat may go to someone else.`,
    },
  };

  list.addEventListener('click', async (event) => {
    const button = event.target.closest('button[data-action]');
    if (!button || button.disabled) return;
    const spec = Object.hasOwn(ACTIONS, button.dataset.action) ? ACTIONS[button.dataset.action] : null;
    if (!spec) return;
    const id = button.dataset.id;
    const title = button.closest('.group-card').querySelector('.card-title').textContent;
    if (spec.confirm && !window.confirm(spec.confirm(title))) return;
    try {
      await withBusy(button, () => api(`/groups/${encodeURIComponent(id)}/${spec.path}`, { method: 'POST' }));
      announce(spec.done(title), 'success');
    } catch (error) {
      announce(error.message, 'error');
    }
    await load(currentSubject, id);
  });

  function applyFilter(subject) {
    const url = subject ? `?subject=${encodeURIComponent(subject)}` : location.pathname;
    history.replaceState(null, '', url);
    announce('');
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
