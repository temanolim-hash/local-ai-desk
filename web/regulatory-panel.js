
const regulatoryDialog = document.querySelector("#regulatory-dialog");
const regulatoryOpenButton = document.querySelector("#regulatory-open");
const regulatoryMessage = document.querySelector("#regulatory-message");
const regulatorySourceSelect = document.querySelector("#regulatory-source-select");
const regulatoryUrl = document.querySelector("#regulatory-url");
const regulatoryCollectButton = document.querySelector("#regulatory-collect");
const regulatoryDiscoverButton = document.querySelector("#regulatory-discover");
const regulatoryDiscoveryResults = document.querySelector("#regulatory-discovery-results");
const regulatoryDocumentList = document.querySelector("#regulatory-document-list");
const regulatoryDocumentsEmpty = document.querySelector("#regulatory-documents-empty");
const regulatorySourcesPanel = document.querySelector("#regulatory-sources-panel");
const regulatoryDocumentsPanel = document.querySelector("#regulatory-documents-panel");
const regulatoryCollectPanel = document.querySelector("#regulatory-collect-panel");
const regulatoryReviewPanel = document.querySelector("#regulatory-review");
const regulatoryPendingCount = document.querySelector("#regulatory-pending-count");
const regulatoryReviewSave = document.querySelector("#regulatory-review-save");
let regulatorySources = [];
let regulatoryDocuments = [];
let regulatoryCurrentDocumentId = null;

const regulatoryStatusLabels = {
  discovered: "Обнаружен",
  pending_review: "Ожидает проверки",
  verified: "Проверен",
  in_force: "Действует",
  repealed: "Утратил силу",
  attention_required: "Требует внимания",
};
function setRegulatoryMessage(message, isError = false) {
  regulatoryMessage.textContent = message;
  regulatoryMessage.classList.toggle("error", isError);
}
function regulatoryStatusBadge(status) {
  const badge = document.createElement("span");
  badge.className = `regulatory-status ${status}`;
  badge.textContent = regulatoryStatusLabels[status] || status;
  return badge;
}
async function loadRegulatoryData() {
  setRegulatoryMessage("Загружаю реестр…");
  try {
    const [sourcesResponse, documentsResponse] = await Promise.all([
      apiFetch("/api/regulatory/sources", { cache: "no-store" }),
      apiFetch("/api/regulatory/documents", { cache: "no-store" }),
    ]);
    if (!sourcesResponse.ok || !documentsResponse.ok) throw new Error("Не удалось загрузить нормативный реестр.");
    const sourcesPayload = await sourcesResponse.json();
    const documentsPayload = await documentsResponse.json();
    regulatorySources = Array.isArray(sourcesPayload.sources) ? sourcesPayload.sources : [];
    regulatoryDocuments = Array.isArray(documentsPayload.documents) ? documentsPayload.documents : [];
    const pending = regulatoryDocuments.filter((item) => item.status === "pending_review").length;
    regulatoryPendingCount.textContent = String(pending);
    regulatorySourceSelect.replaceChildren();
    for (const source of regulatorySources.filter((item) => item.enabled)) {
      const option = new Option(source.name, source.source_id);
      regulatorySourceSelect.add(option);
    }
    renderRegulatoryDocuments();
    renderRegulatorySources();
    setRegulatoryMessage(`Источников: ${regulatorySources.length} · документов: ${regulatoryDocuments.length} · ожидают проверки: ${pending}`);
  } catch (error) {
    setRegulatoryMessage(error.message, true);
  }
}
function renderRegulatoryDocuments() {
  regulatoryDocumentList.replaceChildren();
  regulatoryDocumentsEmpty.hidden = regulatoryDocuments.length > 0;
  for (const documentInfo of regulatoryDocuments) {
    const row = document.createElement("tr");
    const title = document.createElement("td");
    const strong = document.createElement("strong");
    strong.textContent = documentInfo.title || "Без названия";
    const source = regulatorySources.find((item) => item.source_id === documentInfo.source_id);
    const small = document.createElement("small");
    small.textContent = documentInfo.document_number || documentInfo.original_filename || documentInfo.source_url || "";
    title.append(strong, small);
    const sourceCell = document.createElement("td");
    sourceCell.textContent = source?.name || documentInfo.issuer || "—";
    const statusCell = document.createElement("td");
    statusCell.append(regulatoryStatusBadge(documentInfo.status));
    const dateCell = document.createElement("td");
    dateCell.textContent = formatKnowledgeDate(documentInfo.updated_at);
    const actionCell = document.createElement("td");
    const open = document.createElement("button");
    open.type = "button";
    open.className = "regulatory-open-document";
    open.textContent = "Проверить";
    open.addEventListener("click", () => openRegulatoryDocument(documentInfo.document_id));
    actionCell.append(open);
    row.append(title, sourceCell, statusCell, dateCell, actionCell);
    regulatoryDocumentList.append(row);
  }
}
function renderRegulatorySources() {
  regulatorySourcesPanel.replaceChildren();
  for (const source of regulatorySources) {
    const card = document.createElement("article");
    card.className = "regulatory-source-card";
    const name = document.createElement("strong");
    name.textContent = source.name;
    const url = document.createElement("small");
    url.textContent = source.base_url;
    const status = document.createElement("span");
    status.className = "regulatory-status";
    status.textContent = source.enabled ? "Включён" : "Отключён";
    card.append(name, status, url);
    regulatorySourcesPanel.append(card);
  }
}
function showRegulatoryDocuments() {
  regulatoryReviewPanel.hidden = true;
  regulatoryDocumentsPanel.hidden = false;
  regulatorySourcesPanel.hidden = true;
  regulatoryCollectPanel.hidden = false;
  document.querySelector("#regulatory-tab-documents").classList.add("active");
  document.querySelector("#regulatory-tab-sources").classList.remove("active");
  document.querySelector("#regulatory-tab-documents").setAttribute("aria-selected", "true");
  document.querySelector("#regulatory-tab-sources").setAttribute("aria-selected", "false");
}
async function openRegulatoryDocument(documentId) {
  try {
    setRegulatoryMessage("Загружаю документ…");
    const response = await apiFetch(`/api/regulatory/document?id=${encodeURIComponent(documentId)}`, { cache: "no-store" });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось открыть документ.");
    const item = payload.document;
    regulatoryCurrentDocumentId = item.document_id;
    document.querySelector("#regulatory-review-title").textContent = item.title || "Без названия";
    document.querySelector("#regulatory-review-meta").textContent =
      [item.issuer, item.document_number, item.source_url, `Версия ${item.version_number || 1}`].filter(Boolean).join(" · ");
    const statusNode = document.querySelector("#regulatory-review-status");
    statusNode.className = `regulatory-status ${item.status}`;
    statusNode.textContent = regulatoryStatusLabels[item.status] || item.status;
    const historyPanel = document.querySelector("#regulatory-version-history");
    const diffList = document.querySelector("#regulatory-version-diff-list");
    diffList.replaceChildren();
    const comparisons = Array.isArray(item.version_diffs) ? item.version_diffs : [];
    historyPanel.hidden = comparisons.length === 0;
    for (const comparison of comparisons) {
      const article = document.createElement("article");
      article.className = "regulatory-diff-item";
      const heading = document.createElement("strong");
      heading.textContent = `Версия ${comparison.from_version} → ${comparison.to_version}: +${comparison.added_lines} / −${comparison.removed_lines} строк`;
      const pre = document.createElement("pre");
      pre.textContent = comparison.diff || "Текстовые отличия не обнаружены.";
      article.append(heading, pre);
      diffList.append(article);
    }
    document.querySelector("#regulatory-review-text").textContent =
      item.extracted_text || "Текст не извлечён. Оригинал сохранён в архиве; для PDF и скан-копий добавим отдельное извлечение.";
    document.querySelector("#regulatory-review-decision").value = item.status;
    document.querySelector("#regulatory-review-note").value = "";
    regulatoryDocumentsPanel.hidden = true;
    regulatorySourcesPanel.hidden = true;
    regulatoryCollectPanel.hidden = true;
    regulatoryReviewPanel.hidden = false;
    setRegulatoryMessage("Проверьте реквизиты и содержание перед изменением статуса.");
  } catch (error) {
    setRegulatoryMessage(error.message, true);
  }
}
regulatoryOpenButton.addEventListener("click", async () => {
  regulatoryDialog.showModal();
  showRegulatoryDocuments();
  await loadRegulatoryData();
});
document.querySelector("#regulatory-close").addEventListener("click", () => regulatoryDialog.close());
document.querySelector("#regulatory-back").addEventListener("click", () => {
  showRegulatoryDocuments();
  setRegulatoryMessage("Документ закрыт. Решение не изменено.");
});
document.querySelector("#regulatory-tab-documents").addEventListener("click", () => {
  showRegulatoryDocuments();
  document.querySelector("#regulatory-tab-documents").classList.add("active");
  document.querySelector("#regulatory-tab-sources").classList.remove("active");
  document.querySelector("#regulatory-tab-documents").setAttribute("aria-selected", "true");
  document.querySelector("#regulatory-tab-sources").setAttribute("aria-selected", "false");
});
document.querySelector("#regulatory-tab-sources").addEventListener("click", () => {
  regulatoryReviewPanel.hidden = true;
  regulatoryDocumentsPanel.hidden = true;
  regulatoryCollectPanel.hidden = true;
  regulatorySourcesPanel.hidden = false;
  document.querySelector("#regulatory-tab-sources").classList.add("active");
  document.querySelector("#regulatory-tab-documents").classList.remove("active");
  document.querySelector("#regulatory-tab-sources").setAttribute("aria-selected", "true");
  document.querySelector("#regulatory-tab-documents").setAttribute("aria-selected", "false");
  setRegulatoryMessage(`Зарегистрировано источников: ${regulatorySources.length}. Автоматический обход ссылок пока отключён.`);
});
regulatoryDiscoverButton.addEventListener("click", async () => {
  const sourceId = regulatorySourceSelect.value;
  const url = regulatoryUrl.value.trim();
  if (!sourceId || !url) {
    setRegulatoryMessage("Выберите источник и укажите URL RSS/Atom или sitemap XML.", true);
    return;
  }
  regulatoryDiscoverButton.disabled = true;
  regulatoryDiscoveryResults.replaceChildren();
  regulatoryDiscoveryResults.hidden = false;
  setRegulatoryMessage("Проверяю ленту публикаций…");
  try {
    const response = await apiFetch("/api/regulatory/discover", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source_id: sourceId, url }),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось прочитать ленту.");
    if (!payload.candidates || !payload.candidates.length) {
      regulatoryDiscoveryResults.textContent = "Новых ссылок не найдено.";
    } else {
      for (const candidate of payload.candidates) {
        const item = document.createElement("article");
        item.className = "regulatory-discovery-item";
        const link = document.createElement("a");
        link.href = candidate.url; link.target = "_blank"; link.rel = "noopener noreferrer";
        link.textContent = candidate.url;
        const collect = document.createElement("button");
        collect.type = "button"; collect.textContent = "Загрузить на проверку";
        collect.addEventListener("click", async () => {
          collect.disabled = true;
          try {
            const saved = await apiFetch("/api/regulatory/collect", {
              method: "POST", headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ source_id: sourceId, url: candidate.url }),
            });
            const result = await saved.json();
            if (!saved.ok) throw new Error(result.error || "Не удалось загрузить документ.");
            item.classList.add("collected");
            collect.textContent = "Добавлено · ожидает проверки";
            await loadRegulatoryData();
          } catch (error) {
            collect.disabled = false;
            setRegulatoryMessage(error.message, true);
          }
        });
        item.append(link, collect);
        regulatoryDiscoveryResults.append(item);
      }
    }
    setRegulatoryMessage("Обнаружено ссылок: " + payload.count + ". Ничего не загружено автоматически.");
  } catch (error) {
    setRegulatoryMessage(error.message, true);
  } finally {
    regulatoryDiscoverButton.disabled = false;
  }
});
regulatoryCollectButton.addEventListener("click", async () => {
  const sourceId = regulatorySourceSelect.value;
  const url = regulatoryUrl.value.trim();
  if (!sourceId || !url) {
    setRegulatoryMessage("Выберите источник и укажите URL документа.", true);
    return;
  }
  regulatoryCollectButton.disabled = true;
  setRegulatoryMessage("Загружаю оригинал и извлекаю текст…");
  try {
    const response = await apiFetch("/api/regulatory/collect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source_id: sourceId, url }),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Сбор документа не выполнен.");
    regulatoryUrl.value = "";
    await loadRegulatoryData();
    setRegulatoryMessage(`Документ сохранён. Статус: ${regulatoryStatusLabels[payload.document.status] || payload.document.status}. Требуется проверка оператора.`);
  } catch (error) {
    setRegulatoryMessage(error.message, true);
  } finally {
    regulatoryCollectButton.disabled = false;
  }
});
regulatoryReviewSave.addEventListener("click", async () => {
  if (!regulatoryCurrentDocumentId) return;
  const reviewer = document.querySelector("#regulatory-reviewer").value.trim();
  if (!reviewer) {
    setRegulatoryMessage("Укажите проверяющего.", true);
    return;
  }
  regulatoryReviewSave.disabled = true;
  try {
    const response = await apiFetch("/api/regulatory/review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        document_id: regulatoryCurrentDocumentId,
        status: document.querySelector("#regulatory-review-decision").value,
        reviewer,
        note: document.querySelector("#regulatory-review-note").value,
      }),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось сохранить решение.");
    await loadRegulatoryData();
    await openRegulatoryDocument(regulatoryCurrentDocumentId);
    setRegulatoryMessage("Решение сохранено в журнал аудита.");
  } catch (error) {
    setRegulatoryMessage(error.message, true);
  } finally {
    regulatoryReviewSave.disabled = false;
  }
});
