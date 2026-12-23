(() => {
  const base = '/dashboard/';
  const items = [
    ['#overview','Home','M3 10 12 3l9 7v11h-6v-7H9v7H3Z'],
    ['#requests','Requests','M3 4h18v16H3ZM7 9h10M7 14h6'],
    ['#changes','Changes','M3 7h17l-4-4M21 17H4l4 4'],
    ['#runs','History','M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v6l4 2'],
    ['areas/','Map','M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0'],
    ['insights.html','Insights','M3 4v17h18M7 15l5-6 4 3 5-8']
  ];
  const tabs = document.createElement('div');
  tabs.id = 'cr-tabs';
  tabs.setAttribute('role','navigation');
  tabs.setAttribute('aria-label','Dashboard');
  for (const [url, label, path] of items) {
    const link = document.createElement('a');
    link.href = base + url;
    link.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+path+'"/></svg>' + label;
    tabs.append(link);
  }
  document.body.append(tabs);
  function mark() {
    const current = location.pathname.includes('/areas/') ? 'areas/' :
      location.pathname.endsWith('insights.html') ? 'insights.html' : location.hash || '#overview';
    items.forEach(([url], i) => {
      const link = tabs.children[i];
      if (url === current) link.setAttribute('aria-current','page');
      else link.removeAttribute('aria-current');
    });
  }
  mark();
  window.addEventListener('hashchange', () => { mark(); window.scrollTo(0,0); });
  document.addEventListener('click', event => {
    const el = event.target.closest('button[data-city],button#chicago,button#dallas');
    if (el) {
      try {sessionStorage.setItem('civic-city',el.dataset.city || el.id)} catch {}
    }
  });
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register(base + 'sw.js').catch(error => console.warn('Offline screen unavailable',error));
  }
})();
