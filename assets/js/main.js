(() => {
  'use strict';

  // ============================================================
  // Notes — loaded from assets/data/notes.json
  // ============================================================
  const worksToggle = document.querySelector('.section-toggle');
  const worksGallery = document.getElementById('works-gallery');
  if (worksToggle && worksGallery) {
    worksToggle.hidden = false;
    worksToggle.addEventListener('click', () => {
      const expanded = worksToggle.getAttribute('aria-expanded') === 'true';
      worksGallery.hidden = expanded;
      worksToggle.setAttribute('aria-expanded', String(!expanded));
      worksToggle.setAttribute('aria-label', (expanded ? '展开' : '收起') + ' Little Projects');
      worksToggle.textContent = expanded ? '▸' : '▾';
    });
  }

  function element(tag, className, text) {
    const el = document.createElement(tag);
    el.className = className;
    el.textContent = text;
    return el;
  }

  function createdDate(note) {
    if (!note.created_at) return '';
    return new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit'
    }).format(new Date(note.created_at));
  }

  function noteCard(note, archive) {
    const card = document.createElement('article');
    card.className = 'note-card';
    const title = element(archive ? 'h2' : 'h3', 'note-title', '');
    const link = element('a', 'note-title-link', note.title);
    link.href = note.url;
    link.target = '_blank';
    link.rel = 'noopener';
    title.append(link);
    card.append(title);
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
    const tags = element('span', 'note-tags', '');
    const visibleTags = archive ? (note.tags || []) : (note.tags || []).slice(0, 2);
    for (const tag of visibleTags) {
      if (archive && tags.childElementCount) tags.append(element('span', 'note-tag-divider', ' · '));
      if (!archive) {
        tags.append(element('span', 'note-tag', tag));
        continue;
      }
      const tagLink = element('a', 'note-tag', tag);
      tagLink.href = (archive ? './' : 'notes/') + '?tag=' + encodeURIComponent(tag);
      tagLink.setAttribute('aria-label', '筛选标签：' + tag);
      tags.append(tagLink);
    }
    if (tags.childElementCount) meta.append(tags);
    const created = createdDate(note);
    if (created) {
      const date = element('time', 'note-date', created);
      date.dateTime = note.created_at;
      date.title = '创建时间（北京时间）';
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
          .sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''));
        render(archive ? [] : pinned.slice(0, 6));
        if (!archive && notes.length && !pinned.length) {
          grid.textContent = 'No pinned notes yet.';
        }
        return;
      }
      const controls = document.getElementById('archive-filters');
      const tags = new Set(notes.flatMap(note => note.tags || []));
      const years = new Set(notes.map(note => createdDate(note).slice(0, 4)).filter(Boolean));
      const tagBar = element('div', 'archive-tags', '');
      tagBar.setAttribute('role', 'group');
      tagBar.setAttribute('aria-label', '按标签筛选');
      controls.append(tagBar);
      let activeTag = '';
      const tagButtons = new Map();
      for (const value of ['', ...[...tags].sort()]) {
        const button = element('button', 'archive-tag-button', value || 'All');
        button.type = 'button';
        button.addEventListener('click', () => {
          activeTag = value;
          filterNotes();
        });
        tagButtons.set(value, button);
        tagBar.append(button);
      }
      const toggleTags = element('button', 'archive-tag-toggle', '展开');
      toggleTags.type = 'button';
      toggleTags.hidden = true;
      tagBar.id = 'archive-tag-options';
      toggleTags.setAttribute('aria-controls', tagBar.id);
      toggleTags.setAttribute('aria-expanded', 'false');
      tagBar.after(toggleTags);
      let expanded = false;
      function measureTags() {
        tagBar.style.maxHeight = '';
        const buttons = [...tagButtons.values()];
        const firstTop = buttons[0].offsetTop;
        const rows = [...new Set(buttons.map(button => button.offsetTop))];
        const overflowing = rows.length > 2;
        toggleTags.hidden = !overflowing;
        if (overflowing && !expanded) {
          const secondRow = buttons.filter(button => button.offsetTop === rows[1]);
          const bottom = Math.max(...secondRow.map(button => button.offsetTop + button.offsetHeight));
          tagBar.style.maxHeight = (bottom - firstTop) + 'px';
        }
        toggleTags.textContent = expanded ? '收起' : '展开';
        toggleTags.setAttribute('aria-expanded', String(expanded));
        for (const button of buttons) {
          const collapsed = overflowing && !expanded && button.offsetTop >= rows[2];
          button.tabIndex = collapsed ? -1 : 0;
          if (collapsed) button.setAttribute('aria-hidden', 'true');
          else button.removeAttribute('aria-hidden');
        }
      }
      toggleTags.addEventListener('click', () => {
        expanded = !expanded;
        measureTags();
      });
      new ResizeObserver(measureTags).observe(controls);
      const year = archiveSelect(controls, 'Year', [...years].sort().reverse());
      const initialTag = new URLSearchParams(window.location.search).get('tag');
      if (tags.has(initialTag)) activeTag = initialTag;
      function filterNotes() {
        for (const [value, button] of tagButtons) {
          button.setAttribute('aria-pressed', String(value === activeTag));
        }
        render(notes.filter(note =>
          (!activeTag || note.tags?.includes(activeTag)) &&
          (!year.value || createdDate(note).startsWith(year.value))
        ));
      }
      controls.addEventListener('change', filterNotes);
      filterNotes();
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
          if (match) link.setAttribute('aria-current', 'location');
          else link.removeAttribute('aria-current');
        });
      }
    },
    { rootMargin: '-40% 0px -60% 0px', threshold: 0 }
  );

  sections.forEach((s) => observer.observe(s));
})();
