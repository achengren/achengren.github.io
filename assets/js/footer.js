(() => {
  const startedAt = Date.parse('2026-12-20T00:00:00+08:00');
  const counter = document.getElementById('site-uptime');
  const year = document.getElementById('copyright-year');
  if (!counter || !year) return;

  function update() {
    const now = new Date();
    const seconds = Math.max(0, Math.floor((now.getTime() - startedAt) / 1000));
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor(seconds % 86400 / 3600);
    const minutes = Math.floor(seconds % 3600 / 60);
    const remainder = seconds % 60;
    counter.textContent = '已运行 ' + days + ' 天 ' + hours + ' 小时 ' + minutes + ' 分 ' + remainder + ' 秒';
    counter.hidden = false;
    const currentYear = Number(new Intl.DateTimeFormat('en', { year: 'numeric', timeZone: 'Asia/Shanghai' }).format(now));
    year.textContent = currentYear > 2026 ? '2026–' + currentYear : '2026';
  }

  update();
  setInterval(update, 1000);
})();
