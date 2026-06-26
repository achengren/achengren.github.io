(() => {
  'use strict';

  // ============================================================
  // Collections data — add/remove links here
  // ============================================================
  const collections = {
    'Data Visualization': [
      {
        title: 'RAWGraphs',
        url: 'https://www.rawgraphs.io/',
        desc: 'Drag-and-drop data visualization framework, no coding needed.'
      },
      {
        title: 'FlowingData',
        url: 'https://flowingdata.com/author/nathany/',
        desc: 'Nathan Yau — data visualization, statistics, and design.'
      },
      {
        title: 'Processing',
        url: 'https://processing.org/',
        desc: 'Creative coding platform for visual arts and data visualization.'
      },
      {
        title: 'Data Viz Catalogue',
        url: 'https://datavizcatalogue.com/ZH/',
        desc: 'A browsable catalogue of data visualization methods and chart types.'
      }
    ],
    'Design': [
      {
        title: 'WebGradients',
        url: 'https://webgradients.com/',
        desc: 'Free collection of 180 linear gradients for design and web.'
      }
    ],
    'Learning': [
      {
        title: 'Liao Xuefeng',
        url: 'https://liaoxuefeng.com/index.html',
        desc: 'Well-crafted tutorials on Python, JavaScript, Git, and more.'
      }
    ]
  };

  function renderCollections() {
    const container = document.getElementById('collections-container');
    if (!container) return;

    const categories = Object.entries(collections);
    if (!categories.length) return;

    let html = '<p>A hand-picked list of niche websites I enjoy.</p>';

    for (const [category, items] of categories) {
      html += '<div class="collection-category">';
      html += `<div class="collection-category-title">${category}</div>`;
      html += '<div class="collection-grid">';

      for (const item of items) {
        const domain = new URL(item.url).hostname.replace('www.', '');
        const favicon = `https://www.google.com/s2/favicons?domain=${domain}&sz=64`;

        html += `
          <a href="${item.url}" class="collection-card" target="_blank" rel="noopener">
            <img class="collection-card-icon" src="${favicon}" alt="" loading="lazy" onerror="this.style.display='none'">
            <div class="collection-card-text">
              <div class="collection-card-title">${item.title}</div>
              <div class="collection-card-desc">${item.desc}</div>
            </div>
          </a>`;
      }

      html += '</div></div>';
    }

    container.innerHTML = html;
  }

  renderCollections();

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
      this.render();
    }

    renderFilters() {
      const types = [...new Set(this.notes.map(n => n.type).filter(Boolean))];
      const ratings = [...new Set(this.notes.map(n => n.rating).filter(Boolean))];

      let html = '';

      html += '<label class="notes-filter-label">Type</label>';
      html += '<div class="notes-dropdown" data-filter="type">';
      html += `<button class="notes-dropdown-trigger">${this.activeType || 'All'}</button>`;
      html += '<div class="notes-dropdown-menu">';
      html += `<div class="notes-dropdown-option${this.activeType === null ? ' selected' : ''}" data-value="">All</div>`;
      for (const t of types) {
        const sel = this.activeType === t ? ' selected' : '';
        html += `<div class="notes-dropdown-option${sel}" data-value="${t}">${t}</div>`;
      }
      html += '</div></div>';

      html += '<label class="notes-filter-label">Rating</label>';
      html += '<div class="notes-dropdown" data-filter="rating">';
      html += `<button class="notes-dropdown-trigger">${this.activeRating || 'All'}</button>`;
      html += '<div class="notes-dropdown-menu">';
      html += `<div class="notes-dropdown-option${this.activeRating === null ? ' selected' : ''}" data-value="">All</div>`;
      for (const r of ratings) {
        const sel = this.activeRating === r ? ' selected' : '';
        html += `<div class="notes-dropdown-option${sel}" data-value="${r}">${r}</div>`;
      }
      html += '</div></div>';

      this.filterEl.innerHTML = html;
    }

    renderGrid() {
      const filtered = this.notes.filter(n => {
        if (this.activeType && n.type !== this.activeType) return false;
        if (this.activeRating && n.rating !== this.activeRating) return false;
        return true;
      });

      if (!filtered.length) {
        this.gridEl.innerHTML = '<p>No notes match the selected filters.</p>';
        return;
      }

      let html = '';
      for (const note of filtered) {
        const typeBadge = note.type ? `<span class="note-type-badge">${note.type}</span>` : '';
        const rating = note.rating ? `<span class="note-rating">${note.rating}</span>` : '';
        const date = note.date ? `<span class="note-date">${note.date}</span>` : '';

        html += `
          <a href="${note.url}" class="note-card" target="_blank" rel="noopener">
            <h3 class="note-title">${note.title}</h3>
            <div class="note-meta">
              ${typeBadge}
              ${rating}
              ${date}
            </div>
          </a>`;
      }
      this.gridEl.innerHTML = html;
    }

    render() {
      this.renderFilters();
      this.renderGrid();
      this.bindEvents();
    }

    bindEvents() {
      // Toggle dropdown
      this.filterEl.querySelectorAll('.notes-dropdown-trigger').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          const dropdown = btn.parentElement;
          const isOpen = dropdown.classList.contains('open');

          // Close all others first
          this.filterEl.querySelectorAll('.notes-dropdown.open').forEach(d => d.classList.remove('open'));

          if (!isOpen) {
            dropdown.classList.add('open');
          }
        });
      });

      // Select option
      this.filterEl.querySelectorAll('.notes-dropdown-option').forEach(opt => {
        opt.addEventListener('click', (e) => {
          e.stopPropagation();
          const dropdown = opt.closest('.notes-dropdown');
          const filter = dropdown.dataset.filter;
          const value = opt.dataset.value;

          if (filter === 'type') {
            this.activeType = value || null;
          } else if (filter === 'rating') {
            this.activeRating = value || null;
          }

          this.render();
        });
      });

      // Global click-away to close dropdowns
      this._clickAway = (e) => {
        if (!this.filterEl.contains(e.target)) {
          this.filterEl.querySelectorAll('.notes-dropdown.open').forEach(d => d.classList.remove('open'));
        }
      };
      document.addEventListener('click', this._clickAway);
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
