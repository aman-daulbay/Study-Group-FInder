// DOM helpers. Data reaches the page only through textContent / createElement.

export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  for (const child of children) {
    if (child == null || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

// The single aria-live="polite" region (#messages) on every page.
export function announce(text, kind = 'info') {
  const region = document.getElementById('messages');
  if (!region) return;
  region.textContent = '';
  if (!text) {
    region.hidden = true;
    return;
  }
  region.className = `message message-${kind}`;
  region.hidden = false;
  region.append(el('span', { text }));
}

// Inline state line for a data area: kind is loading | empty | error.
// The element is its own live region (alert for errors), so these are not repeated in #messages.
export function setState(node, kind, text) {
  node.className = `state state-${kind}`;
  node.setAttribute('role', kind === 'error' ? 'alert' : 'status');
  node.textContent = text;
  node.hidden = false;
}

export function clearState(node) {
  node.hidden = true;
  node.textContent = '';
}

// Mark the field named in a 422 detail as invalid; call with error = null to clear the form.
export function markInvalid(form, error) {
  for (const field of form.querySelectorAll('[aria-invalid]')) field.removeAttribute('aria-invalid');
  const first = error && error.status === 422 && Array.isArray(error.detail) ? error.detail[0] : null;
  const loc = first && Array.isArray(first.loc) ? first.loc : [];
  const field = loc.length ? form.elements.namedItem(String(loc[loc.length - 1])) : null;
  if (field instanceof HTMLElement) {
    field.setAttribute('aria-invalid', 'true');
    field.focus();
  }
}

// Disable a button while its request runs.
export async function withBusy(button, fn) {
  button.disabled = true;
  button.setAttribute('aria-busy', 'true');
  try {
    return await fn();
  } finally {
    button.disabled = false;
    button.removeAttribute('aria-busy');
  }
}

export function queryParam(name) {
  return new URLSearchParams(location.search).get(name);
}

// Show a success message passed through ?done=... after a redirect, then drop it from the URL.
export function flashFromQuery(messages) {
  const params = new URLSearchParams(location.search);
  const key = params.get('done');
  if (!key || !Object.hasOwn(messages, key)) return; // ignore keys like "constructor"
  const text = messages[key];
  announce(text, 'success');
  params.delete('done');
  const query = params.toString();
  history.replaceState(null, '', query ? `?${query}` : location.pathname);
}

const STATUS_LABELS = {
  approved: 'Member',
  pending: 'Request pending',
  rejected: 'Request declined',
  left: 'Left',
};

export function statusLabel(group) {
  if (group.is_organiser) return 'Organiser';
  return Object.hasOwn(STATUS_LABELS, group.my_status) ? STATUS_LABELS[group.my_status] : '';
}

export const isFull = (group) => group.approved_count >= group.capacity;

// Capacity drawn as a row of seats; the text line carries the meaning for screen readers.
export function seats(group) {
  const row = el('div', { class: 'seats', 'aria-hidden': 'true' });
  for (let i = 0; i < group.capacity; i += 1) {
    row.append(el('span', { class: i < group.approved_count ? 'seat taken' : 'seat' }));
  }
  const free = Math.max(group.capacity - group.approved_count, 0);
  const text = isFull(group)
    ? `Full: ${group.approved_count} of ${group.capacity} seats taken`
    : `${group.approved_count} of ${group.capacity} seats taken, ${free} free`;
  return el('div', { class: 'capacity' }, row, el('p', { class: 'seat-text', text }));
}

export function groupItem(group) {
  const status = statusLabel(group);
  return el(
    'li',
    { class: 'group-item' },
    el('h3', { class: 'group-title' },
      el('a', { href: `group.html?id=${encodeURIComponent(group.id)}`, text: group.title })),
    el('p', { class: 'group-meta' },
      el('span', { class: 'subject', text: group.subject }),
      ` organised by ${group.organiser.display_name}`),
    status ? el('p', { class: `badge badge-${group.is_organiser ? 'organiser' : group.my_status}`, text: status }) : null,
    seats(group),
  );
}

export function formatDate(iso) {
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? ''
    : date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}
