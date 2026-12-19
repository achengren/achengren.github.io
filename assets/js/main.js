(() => {
  'use strict';

  // ============================================================
  // Notes — loaded from assets/data/notes.json
  // ============================================================
  function element(tag, className, text) {
    const el = document.createElement(tag);
    el.className = className;
    el.textContent = text;
    return el;
  }

  function noteCard(note, archive) {
    const card = document.createElement('a');
    card.className = 'note-card';
    card.href = note.url;
    card.target = '_blank';
    card.rel = 'noopener';
    card.append(element(archive ? 'h2' : 'h3', 'note-title', note.title));
    if (note.pinned) {
      const pin = element('span', 'note-pin', '📌');
      pin.title = 'Pinned to homepage';
      pin.setAttribute('aria-label', 'Pinned to homepage');
      card.firstElementChild.append(' ', pin);
    }
    if (archive && note.comment) {
      card.append(element('p', 'note-summary', note.comment));
    }
    const meta = document.createElement('div');
    meta.className = 'note-meta';
    for (const tag of note.tags || []) {
      meta.append(element('span', 'note-tag', tag));
    }
    if (note.date) {
      const date = element('time', 'note-date', note.date);
      date.dateTime = note.date;
      meta.append(date);
    }
    if (meta.childElementCount) card.append(meta);
    return card;
  }

  function archiveSelect(container, name, options) {
    const label = element('label', '', name + ' ');
    const select = document.createElement('select');
    select.add(new Option('All', ''));
    for (const value of options) select.add(new Option(value, value));
    label.append(select);
    container.append(label);
    return select;
  }

  (async () => {
    const grid = document.getElementById('notes-container');
    if (!grid) return;
    try {
      const response = await fetch(grid.dataset.source, { cache: 'no-cache' });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const notes = await response.json();
      const archive = grid.hasAttribute('data-archive');
      function render(visible) {
        grid.replaceChildren(...visible.map(note => noteCard(note, archive)));
        if (!visible.length) {
          grid.textContent = notes.length ? 'No notes match these filters.' : 'No notes yet.';
        }
      }
      if (!archive || !notes.length) {
        const pinned = notes.filter(note => note.pinned)
          .sort((a, b) => (b.date || '').localeCompare(a.date || ''));
        render(archive ? [] : pinned.slice(0, 6));
        if (!archive && notes.length && !pinned.length) {
          grid.textContent = 'No pinned notes yet.';
        }
        return;
      }
      const controls = document.getElementById('archive-filters');
      const tags = new Set(notes.flatMap(note => note.tags || []));
      const years = new Set(notes.map(note => note.date?.slice(0, 4)).filter(Boolean));
      const tag = archiveSelect(controls, 'Tag', [...tags].sort());
      const year = archiveSelect(controls, 'Year', [...years].sort().reverse());
      controls.addEventListener('change', () => {
        render(notes.filter(note =>
          (!tag.value || note.tags?.includes(tag.value)) &&
          (!year.value || note.date?.startsWith(year.value))
        ));
      });
      render(notes);
    } catch (error) {
      console.error('Failed to load notes:', error);
      grid.textContent = 'Failed to load notes. Please try refreshing the page.';
    }
  })();

  // ============================================================
  // Sidebar active link tracking
  // ============================================================
  const sections = document.querySelectorAll('section[id]');
  const links = document.querySelectorAll('.sidebar-link');

  if (!sections.length || !links.length) return;

  const observer = new IntersectionObserver(
    (entries) => {
      let activeId = null;
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          activeId = entry.target.id;
        }
      });

      if (activeId) {
        links.forEach((link) => {
          const match = link.getAttribute('href') === `#${activeId}`;
          link.classList.toggle('active', match);
        });
      }
    },
    { rootMargin: '-40% 0px -60% 0px', threshold: 0 }
  );

  sections.forEach((s) => observer.observe(s));
})();
