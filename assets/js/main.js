(() => {
  'use strict';

  // ============================================================
  // Notes — loaded from assets/data/notes.json
  // ============================================================
  class NotesFilter {
    constructor(filterEl, gridEl) {
      this.filterEl = filterEl;
      this.gridEl = gridEl;
      this.notes = [];
      this.activeType = null;
      this.activeRating = null;
    }

    setNotes(notes) {
      this.notes = notes;
      this.filterEl.replaceChildren();
      for (const [key, labelText] of [['type', 'Type'], ['rating', 'Rating']]) {
        const label = document.createElement('label');
        label.className = 'notes-filter-label';
        label.textContent = labelText + ' ';
        const select = document.createElement('select');
        select.add(new Option('All', ''));
        for (const value of new Set(notes.map(note => note[key]).filter(Boolean))) {
          select.add(new Option(value, value));
        }
        select.addEventListener('change', () => {
          if (key === 'type') this.activeType = select.value;
          else this.activeRating = select.value;
          this.renderGrid();
        });
        label.append(select);
        this.filterEl.append(label);
      }
      this.renderGrid();
    }

    renderGrid() {
      this.gridEl.replaceChildren();
      for (const note of this.notes) {
        if (this.activeType && note.type !== this.activeType) continue;
        if (this.activeRating && note.rating !== this.activeRating) continue;
        const card = document.createElement('a');
        card.className = 'note-card';
        card.href = note.url;
        card.target = '_blank';
        card.rel = 'noopener';
        const title = document.createElement('h3');
        title.className = 'note-title';
        title.textContent = note.title;
        const meta = document.createElement('div');
        meta.className = 'note-meta';
        for (const [key, className] of [['type', 'note-type-badge'], ['rating', 'note-rating'], ['date', 'note-date']]) {
          if (!note[key]) continue;
          const value = document.createElement('span');
          value.className = className;
          value.textContent = note[key];
          meta.append(value);
        }
        card.append(title, meta);
        this.gridEl.append(card);
      }
      if (!this.gridEl.childElementCount) {
        this.gridEl.textContent = 'No notes match the selected filters.';
      }
    }
  }

  (async () => {
    const filterEl = document.getElementById('notes-filters');
    const gridEl = document.getElementById('notes-container');
    if (!filterEl || !gridEl) return;

    const filter = new NotesFilter(filterEl, gridEl);

    try {
      const res = await fetch('assets/data/notes.json');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const notes = await res.json();

      if (!notes.length) {
        gridEl.innerHTML = '<p>No notes yet.</p>';
        return;
      }

      filter.setNotes(notes);
    } catch (e) {
      console.error('Failed to load notes:', e);
      gridEl.innerHTML = '<p>Failed to load notes. Please try refreshing the page.</p>';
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
