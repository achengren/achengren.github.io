(() => {
  const key = 'homepage-sidebar-collapsed';
  let collapsed = false;
  try { collapsed = localStorage.getItem(key) === 'true'; } catch {}
  const root = document.documentElement;
  root.dataset.sidebarCollapsed = String(collapsed);

  document.addEventListener('DOMContentLoaded', () => {
    const button = document.querySelector('.sidebar-toggle');
    const content = document.getElementById('sidebar-content');
    if (!button || !content) return;
    const desktop = window.matchMedia('(min-width: 60.001rem)');
    function apply() {
      root.dataset.sidebarCollapsed = String(collapsed);
      content.inert = desktop.matches && collapsed;
      button.setAttribute('aria-expanded', String(!collapsed));
      button.setAttribute('aria-label', collapsed ? '展开侧栏' : '收起侧栏');
      button.textContent = '☰';
      button.title = collapsed ? '展开导航' : '收起导航';
      button.hidden = false;
    }
    button.addEventListener('click', () => {
      collapsed = !collapsed;
      try { localStorage.setItem(key, String(collapsed)); } catch {}
      apply();
    });
    desktop.addEventListener('change', apply);
    window.addEventListener('storage', event => {
      if (event.key === key || event.key === null) {
        collapsed = event.newValue === 'true';
        apply();
      }
    });
    apply();
  });
})();
