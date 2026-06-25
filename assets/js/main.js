(() => {
  'use strict';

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
