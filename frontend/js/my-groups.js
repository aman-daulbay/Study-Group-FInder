import { api } from './api.js';
import { requireAuth } from './auth.js';
import { el, setState, clearState, groupItem } from './ui.js';

const SECTIONS = [
  { title: 'Organising', match: (g) => g.is_organiser, empty: 'You do not organise any groups.' },
  { title: 'Member', match: (g) => !g.is_organiser && g.my_status === 'approved', empty: 'You are not a member of any group yet.' },
  { title: 'Pending requests', match: (g) => g.my_status === 'pending', empty: 'No requests waiting for approval.' },
  { title: 'Declined or left', match: (g) => g.my_status === 'rejected' || g.my_status === 'left', empty: 'Nothing here.' },
];

if (requireAuth()) {
  const state = document.getElementById('my-state');
  const container = document.getElementById('my-sections');

  async function load() {
    container.replaceChildren();
    setState(state, 'loading', 'Loading your groups…');
    try {
      const groups = await api('/me/groups');
      if (!groups.length) {
        setState(state, 'empty', 'You have no groups yet. Browse groups to join one, or create your own.');
        return;
      }
      clearState(state);
      for (const section of SECTIONS) {
        const items = groups.filter(section.match);
        const id = `section-${section.title.toLowerCase().replace(/\W+/g, '-')}`;
        container.append(el('section', { class: 'panel', 'aria-labelledby': id },
          el('h2', { id, text: `${section.title} (${items.length})` }),
          items.length
            ? el('ul', { class: 'group-list' }, ...items.map(groupItem))
            : el('p', { class: 'state state-empty', text: section.empty })));
      }
    } catch (error) {
      setState(state, 'error', error.message);
    }
  }

  load();
}
