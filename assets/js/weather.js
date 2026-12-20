(async () => {
  const panel = document.getElementById('xining-weather');
  if (!panel) return;
  const conditions = new Map([
    [0, '晴'], [1, '晴间多云'], [2, '多云'], [3, '阴'],
    [45, '雾'], [48, '雾凇'], [51, '小毛毛雨'], [53, '毛毛雨'], [55, '较强毛毛雨'],
    [56, '冻毛毛雨'], [57, '冻毛毛雨'], [61, '小雨'], [63, '中雨'], [65, '大雨'],
    [66, '冻雨'], [67, '冻雨'], [71, '小雪'], [73, '中雪'], [75, '大雪'],
    [77, '米雪'], [80, '小阵雨'], [81, '阵雨'], [82, '强阵雨'],
    [85, '小阵雪'], [86, '强阵雪'], [95, '雷雨'], [96, '雷雨伴冰雹'], [99, '雷雨伴冰雹']
  ]);
  const endpoint = new URL('https://api.open-meteo.com/v1/forecast');
  endpoint.search = new URLSearchParams({
    latitude: '36.62', longitude: '101.78', timezone: 'Asia/Shanghai',
    current: 'temperature_2m,weather_code',
    forecast_days: '1'
  });
  try {
    const response = await fetch(endpoint, { signal: AbortSignal.timeout(12000) });
    if (!response.ok) throw new Error('Weather HTTP ' + response.status);
    const data = await response.json();
    if (!Number.isFinite(data.current?.temperature_2m)) return;
    const condition = conditions.get(data.current.weather_code) || '';
    const code = data.current.weather_code;
    const icon = document.createElement('span');
    icon.className = 'weather-icon';
    icon.setAttribute('aria-hidden', 'true');
    if (code === 0 || code === 1) icon.textContent = '☀️';
    else if (code === 2) icon.textContent = '⛅';
    else if (code === 3) icon.textContent = '☁️';
    else if (code === 45 || code === 48) icon.textContent = '🌫️';
    else if (code >= 95) icon.textContent = '⛈️';
    else if ([71, 73, 75, 77, 85, 86].includes(code)) icon.textContent = '🌨️';
    else icon.textContent = '🌧️';
    const city = document.createElement('span');
    city.className = 'weather-city';
    city.textContent = '西宁';
    const temperature = document.createElement('span');
    temperature.className = 'weather-temperature';
    temperature.textContent = Math.round(data.current.temperature_2m) + '°C';
    const description = document.createElement('span');
    description.textContent = condition;
    panel.replaceChildren(city, icon, temperature, description);
    panel.title = 'Open-Meteo 预报模型数据 · 北京时间 ' + data.current.time.replace('T', ' ');
    panel.hidden = false;
  } catch {
    // Keep the compact heading clear if weather data is unavailable.
  }
})();
