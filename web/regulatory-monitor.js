(() => {
  const sourceSelect = document.querySelector('#regulatory-source-select');
  const feedInput = document.querySelector('#regulatory-feed-url');
  const intervalSelect = document.querySelector('#regulatory-monitor-interval');
  const eventList = document.querySelector('#regulatory-monitor-event-list');
  const saveButton = document.querySelector('#regulatory-monitor-save');
  const runButton = document.querySelector('#regulatory-monitor-run');
  if (!sourceSelect || !feedInput || !intervalSelect || !eventList || !saveButton || !runButton) return;
  const message = (value, error = false) => {
    const node = document.querySelector('#regulatory-message');
    node.textContent = value; node.classList.toggle('error', error);
  };
  async function refresh() {
    const response = await apiFetch('/api/regulatory/monitor', {cache:'no-store'});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Не удалось получить состояние мониторинга.');
    const config = (data.configs || []).find((item) => item.source_id === sourceSelect.value);
    feedInput.value = config?.feed_url || '';
    intervalSelect.value = String(config?.interval_seconds || 21600);
    saveButton.textContent = config?.enabled ? 'Обновить мониторинг' : 'Включить мониторинг';
    eventList.replaceChildren();
    for (const event of (data.events || []).slice(0,30)) {
      const article = document.createElement('article'); article.className = `regulatory-monitor-event ${event.status}`;
      const heading = document.createElement('strong');
      heading.textContent = document.querySelector(`#regulatory-source-select option[value="${CSS.escape(event.source_id)}"]`)?.textContent || 'Источник';
      const text = document.createElement('p'); text.textContent = event.message;
      const link = document.createElement('a'); link.href = event.url; link.target = '_blank'; link.rel = 'noopener noreferrer'; link.textContent = event.title || event.url;
      const date = document.createElement('small'); date.textContent = new Date(event.created_at).toLocaleString();
      article.append(heading,text,link,date); eventList.append(article);
    }
    if (!eventList.childElementCount) eventList.textContent = 'Событий пока нет.';
  }
  saveButton.addEventListener('click', async () => {
    if (!sourceSelect.value || !feedInput.value.trim()) { message('Выберите источник и укажите URL RSS/Atom или sitemap.', true); return; }
    saveButton.disabled = true;
    try {
      const response = await apiFetch('/api/regulatory/monitor/configure', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source_id:sourceSelect.value,feed_url:feedInput.value.trim(),interval_seconds:Number(intervalSelect.value),enabled:true})});
      const data = await response.json(); if (!response.ok) throw new Error(data.error || 'Не удалось сохранить мониторинг.');
      await refresh(); message('Мониторинг включён. Новые документы будут ждать проверки оператора.');
    } catch (error) { message(error.message, true); } finally { saveButton.disabled = false; }
  });
  runButton.addEventListener('click', async () => {
    if (!sourceSelect.value) return;
    runButton.disabled = true;
    try {
      const response = await apiFetch('/api/regulatory/monitor/run', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source_id:sourceSelect.value})});
      const data = await response.json(); if (!response.ok) throw new Error(data.error || 'Проверка не выполнена.');
      await refresh(); message(`Проверено источников: ${data.sources_checked}; новых документов: ${data.new_documents}; ошибок: ${data.errors.length}.`);
    } catch (error) { message(error.message, true); } finally { runButton.disabled = false; }
  });
  sourceSelect.addEventListener('change', () => refresh().catch((error) => message(error.message, true)));
  const open = document.querySelector('#regulatory-open');
  open?.addEventListener('click', () => setTimeout(() => refresh().catch((error) => message(error.message, true)), 0));
})();
