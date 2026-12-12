import { api } from './api.js';
import { requireAuth } from './auth.js';
import {
  announce, el, setState, clearState, withBusy, queryParam, flashFromQuery,
  seats, statusLabel, isFull, formatDate,
} from './ui.js';

if (requireAuth()) {
  flashFromQuery({ created: 'Group created.', saved: 'Changes saved.' });

  const id = queryParam('id');
  const base = `/groups/${encodeURIComponent(id || '')}`;
  const state = document.getElementById('group-state');
  const details = document.getElementById('group-details');
  const actions = document.getElementById('group-actions');
  const membersPanel = document.getElementById('members-panel');
  const membersState = document.getElementById('members-state');
  const membersList = document.getElementById('members-list');
  const requestsPanel = document.getElementById('requests-panel');
  const requestsState = document.getElementById('requests-state');
  const requestsList = document.getElementById('requests-list');

  async function loadGroup() {
    setState(state, 'loading', 'Loading group…');
    details.hidden = true;
    if (!id) {
      setState(state, 'error', 'No group selected. Go back to the group list.');
      return;
    }
    try {
      const group = await api(base);
      clearState(state);
      renderGroup(group);
      const canSeeMembers = group.is_organiser || group.my_status === 'approved';
      membersPanel.hidden = !canSeeMembers;
      requestsPanel.hidden = !group.is_organiser;
      if (canSeeMembers) loadMembers();
      if (group.is_organiser) loadRequests();
    } catch (error) {
      setState(state, 'error', error.message);
      membersPanel.hidden = true;
      requestsPanel.hidden = true;
    }
  }

  function renderGroup(group) {
    document.title = `${group.title} · Study Group Finder`;
    document.getElementById('group-title').textContent = group.title;
    document.getElementById('group-subject').textContent = group.subject;
    document.getElementById('group-organiser').textContent = group.organiser.display_name;
    document.getElementById('group-created').textContent = formatDate(group.created_at);
    const description = document.getElementById('group-description');
    description.textContent = group.description || 'No description.';
    description.classList.toggle('muted', !group.description);
    document.getElementById('group-capacity').replaceChildren(seats(group));
    const status = statusLabel(group);
    const badge = document.getElementById('group-status');
    badge.hidden = !status;
    badge.textContent = status;
    badge.className = `badge badge-${group.is_organiser ? 'organiser' : group.my_status}`;
    renderActions(group);
    details.hidden = false;
  }

  function actionButton(label, kind, handler) {
    const button = el('button', { type: 'button', class: `button button-${kind}`, text: label });
    button.addEventListener('click', () => handler(button));
    return button;
  }

  // Shows only the buttons that fit my_status / is_organiser; the backend still enforces every rule.
  function renderActions(group) {
    actions.replaceChildren();
    if (group.is_organiser) {
      actions.append(
        el('a', { class: 'button button-secondary', href: `group-form.html?id=${encodeURIComponent(group.id)}`, text: 'Edit group' }),
        actionButton('Delete group', 'danger', deleteGroup),
      );
      return;
    }
    if (group.my_status === 'approved') {
      actions.append(actionButton('Leave group', 'secondary', (b) => leave(b, 'You left the group.')));
      return;
    }
    if (group.my_status === 'pending') {
      actions.append(
        el('p', { class: 'note', text: 'Your request is waiting for the organiser.' }),
        actionButton('Cancel request', 'secondary', (b) => leave(b, 'Request cancelled.')),
      );
      return;
    }
    if (group.my_status === 'rejected') {
      actions.append(el('p', { class: 'note', text: 'Your last request was declined. You can ask again.' }));
    }
    if (isFull(group)) {
      actions.append(el('p', { class: 'note', text: 'This group is full, so it cannot take new requests.' }));
      return;
    }
    actions.append(actionButton('Request to join', 'primary', join));
  }

  // loadGroup() rebuilds the buttons, so focus moves to a stable heading afterwards.
  async function run(button, fn, successText, focusTarget = 'group-title') {
    announce('');
    try {
      await withBusy(button, fn);
      announce(successText, 'success');
      await loadGroup();
    } catch (error) {
      announce(error.message, 'error');
      if (error.status === 409) await loadGroup(); // state changed elsewhere; show the current one
    }
    const target = document.getElementById(focusTarget);
    if (!button.isConnected && target && !target.closest('[hidden]')) target.focus();
  }

  const join = (button) => run(button, () => api(`${base}/join`, { method: 'POST' }),
    'Request sent. The organiser will review it.');
  const leave = (button, text) => run(button, () => api(`${base}/leave`, { method: 'POST' }), text);

  async function deleteGroup(button) {
    if (!window.confirm('Delete this group and all its memberships? This cannot be undone.')) return;
    announce('');
    try {
      await withBusy(button, () => api(base, { method: 'DELETE' }));
      location.replace('index.html?done=deleted');
    } catch (error) {
      announce(error.message, 'error');
    }
  }

  async function loadMembers() {
    membersList.replaceChildren();
    setState(membersState, 'loading', 'Loading members…');
    try {
      const members = await api(`${base}/members`);
      if (!members.length) {
        setState(membersState, 'empty', 'No members yet.');
        return;
      }
      clearState(membersState);
      membersList.append(...members.map((m) => el('li', { class: 'person' },
        el('span', { text: m.user.display_name }),
        m.is_organiser ? el('span', { class: 'badge badge-organiser', text: 'Organiser' }) : null)));
    } catch (error) {
      setState(membersState, 'error', error.message);
    }
  }

  async function loadRequests() {
    requestsList.replaceChildren();
    setState(requestsState, 'loading', 'Loading requests…');
    try {
      const requests = await api(`${base}/requests`);
      if (!requests.length) {
        setState(requestsState, 'empty', 'No pending requests.');
        return;
      }
      clearState(requestsState);
      requestsList.append(...requests.map(requestItem));
    } catch (error) {
      setState(requestsState, 'error', error.message);
    }
  }

  function requestItem(request) {
    const name = request.user.display_name;
    const path = `${base}/requests/${encodeURIComponent(request.id)}`;
    const approve = actionButton('Approve', 'primary', (b) =>
      run(b, () => api(`${path}/approve`, { method: 'POST' }), `${name} approved.`, 'requests-heading'));
    const reject = actionButton('Reject', 'secondary', (b) =>
      run(b, () => api(`${path}/reject`, { method: 'POST' }), `${name} rejected.`, 'requests-heading'));
    approve.setAttribute('aria-label', `Approve ${name}`);
    reject.setAttribute('aria-label', `Reject ${name}`);
    return el('li', { class: 'person' },
      el('span', {}, el('span', { text: name }),
        el('span', { class: 'muted small', text: ` asked ${formatDate(request.created_at)}` })),
      el('span', { class: 'row-actions' }, approve, reject));
  }

  loadGroup();
}
