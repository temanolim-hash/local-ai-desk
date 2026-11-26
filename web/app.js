const statusPill = document.querySelector("#model-status");
const statusLabel = document.querySelector("#status-label");
const modelSelect = document.querySelector("#model-select");
const cpuValue = document.querySelector("#cpu-value");
const cpuChart = document.querySelector("#cpu-chart");
const memoryValue = document.querySelector("#memory-value");
const memoryChart = document.querySelector("#memory-chart");
const messages = document.querySelector("#messages");
const welcome = document.querySelector("#welcome");
const form = document.querySelector("#chat-form");
const input = document.querySelector("#message-input");
const sendButton = document.querySelector("#send-button");
const stopButton = document.querySelector("#stop-button");
const deepThinkingToggle = document.querySelector("#deep-thinking-toggle");
const reasoningSummaryToggle = document.querySelector("#reasoning-summary-toggle");
const reasoningSummaryControl = document.querySelector("#reasoning-summary-control");
const clearButton = document.querySelector("#clear-button");
const themeToggle = document.querySelector("#theme-toggle");
const themeColor = document.querySelector("#theme-color");
const errorBanner = document.querySelector("#error-banner");
const sidebar = document.querySelector("#history-sidebar");
const conversationList = document.querySelector("#conversation-list");
const sidebarNewButton = document.querySelector("#sidebar-new-button");
const sidebarToggle = document.querySelector("#sidebar-toggle");
const knowledgeToggle = document.querySelector("#knowledge-toggle");
const knowledgeDialog = document.querySelector("#knowledge-dialog");
const knowledgeForm = document.querySelector("#knowledge-form");
const knowledgeName = document.querySelector("#knowledge-name");
const knowledgeContent = document.querySelector("#knowledge-content");
const knowledgeDialogTitle = document.querySelector("#knowledge-dialog-title");
const knowledgeCharacterCount = document.querySelector("#knowledge-character-count");
const knowledgeExpectedSize = document.querySelector("#knowledge-expected-size");
const knowledgeSavedSize = document.querySelector("#knowledge-saved-size");
const knowledgeFormError = document.querySelector("#knowledge-form-error");
const knowledgeList = document.querySelector("#knowledge-list");
const knowledgeDeleteDialog = document.querySelector("#knowledge-delete-dialog");
const knowledgeDeleteName = document.querySelector("#knowledge-delete-name");
const knowledgeDeleteConfirm = document.querySelector("#knowledge-delete-confirm");

let modelReady = false;
let serverGenerating = false;
let isSending = false;
let isStopping = false;
let activeAbortController = null;
let generationTimer = null;
const CONVERSATIONS_KEY = "local-assistant-conversations-v1";
let conversations = [];
let activeConversationId = null;
let editingKnowledgeName = null;
let pendingKnowledgeDeleteName = null;
let isChangingModel = false;
let currentMaxTokens = 256;
const cpuHistory = [];
const memoryHistory = [];
const THEME_KEY = "local-assistant-theme-v1";
const TOKEN_SPEEDS_KEY = "local-assistant-token-speeds-v1";

function applyTheme(theme) {
  const isDark = theme === "dark";
  document.documentElement.dataset.theme = isDark ? "dark" : "light";
  themeToggle.setAttribute("aria-label", isDark ? "Включить светлую тему" : "Включить тёмную тему");
  themeToggle.title = isDark ? "Включить светлую тему" : "Включить тёмную тему";
  themeColor.content = isDark ? "#111111" : "#ffffff";
}

applyTheme(localStorage.getItem(THEME_KEY) || "light");
themeToggle.addEventListener("click", () => {
  const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  localStorage.setItem(THEME_KEY, nextTheme);
  applyTheme(nextTheme);
});

function makeConversationId() {
  return `conversation-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function conversationTitle(conversation) {
  const firstUser = conversation.messages.find((message) => message.role === "user");
  if (!firstUser) return conversation.title || "Новый диалог";
  const title = firstUser.content.trim().replace(/\s+/g, " ");
  return title.length > 42 ? `${title.slice(0, 42)}…` : title;
}

function saveConversations() {
  localStorage.setItem(CONVERSATIONS_KEY, JSON.stringify({ activeConversationId, conversations }));
}

function loadConversations() {
  try {
    const saved = JSON.parse(localStorage.getItem(CONVERSATIONS_KEY));
    if (saved && Array.isArray(saved.conversations) && saved.conversations.length) {
      conversations = saved.conversations;
      activeConversationId = conversations.some((item) => item.id === saved.activeConversationId)
        ? saved.activeConversationId
        : conversations[0].id;
      return;
    }
  } catch {
    // Начнём с одной новой темы при повреждённых данных браузера.
  }
  createConversation(false);
}

function activeConversation() {
  return conversations.find((item) => item.id === activeConversationId) || null;
}

function renderConversationList() {
  conversationList.replaceChildren();
  for (const conversation of conversations) {
    const item = document.createElement("button");
    item.type = "button";
    item.className = `conversation-item${conversation.id === activeConversationId ? " active" : ""}`;

    const title = document.createElement("span");
    title.className = "conversation-title";
    title.textContent = conversationTitle(conversation);

    const meta = document.createElement("span");
    meta.className = "conversation-meta";
    meta.textContent = `${conversation.messages.filter((message) => message.role === "user").length} сообщ.`;

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "conversation-delete";
    remove.title = "Удалить диалог";
    remove.setAttribute("aria-label", "Удалить диалог");
    remove.textContent = "×";
    remove.addEventListener("click", (event) => {
      event.stopPropagation();
      deleteConversation(conversation.id);
    });

    item.append(title, meta, remove);
    item.addEventListener("click", () => switchConversation(conversation.id));
    conversationList.append(item);
  }
}

function restoreActiveConversation() {
  const conversation = activeConversation();
  messages.replaceChildren(welcome);
  welcome.hidden = conversation && conversation.messages.length > 0;
  if (conversation) appendHistory(conversation.messages);
}

function switchConversation(id) {
  if (isSending || id === activeConversationId) {
    if (id === activeConversationId && window.innerWidth <= 650) sidebar.classList.toggle("open");
    return;
  }
  activeConversationId = id;
  saveConversations();
  renderConversationList();
  restoreActiveConversation();
  sidebar.classList.remove("open");
  hideError();
}

async function createConversation(save = true) {
  if (isSending) return;
  const conversation = { id: makeConversationId(), title: "Новый диалог", messages: [] };
  conversations.unshift(conversation);
  activeConversationId = conversation.id;
  if (save) {
    await clearServerHistory();
  }
  saveConversations();
  renderConversationList();
  restoreActiveConversation();
  sidebar.classList.remove("open");
  input.focus();
}

async function deleteConversation(id) {
  if (isSending) return;
  conversations = conversations.filter((item) => item.id !== id);
  if (!conversations.length) {
    await createConversation(false);
  } else if (activeConversationId === id) {
    activeConversationId = conversations[0].id;
    await clearServerHistory();
    restoreActiveConversation();
  }
  saveConversations();
  renderConversationList();
}

async function clearServerHistory() {
  if (!modelReady) return;
  try {
    await fetch("/api/clear", { method: "POST" });
  } catch {
    // Локальная история браузера остаётся доступной без сервера.
  }
}

function formatMinutesSeconds(seconds) {
  const totalSeconds = Math.max(0, Math.ceil(seconds));
  const minutes = Math.floor(totalSeconds / 60);
  return `${minutes} мин ${totalSeconds % 60} с`;
}

function approximateTokenCount(text) {
  const characterCount = Array.from(text).length;
  return characterCount === 0 ? 0 : Math.max(1, Math.ceil(characterCount / 3.5));
}

function readTokenSpeeds() {
  try {
    const speeds = JSON.parse(localStorage.getItem(TOKEN_SPEEDS_KEY) || "{}");
    return speeds && typeof speeds === "object" ? speeds : {};
  } catch {
    return {};
  }
}

function createResponseEstimate(prompt, modelName, maxTokens) {
  const modelBytes = Number(modelSelect.selectedOptions[0]?.dataset.bytes) || 2_000_000_000;
  const modelSizeGb = modelBytes / (1024 ** 3);
  const defaultSpeed = Math.max(0.5, Math.min(5, 2.8 / Math.sqrt(modelSizeGb)));
  const savedSpeed = Number(readTokenSpeeds()[modelName]);
  const tokensPerSecond = Number.isFinite(savedSpeed) && savedSpeed > 0
    ? savedSpeed
    : defaultSpeed;
  const promptTokens = approximateTokenCount(prompt);
  const expectedTokens = Math.min(maxTokens, Math.max(48, Math.ceil(32 + promptTokens * 0.8)));
  const startedAt = performance.now();

  return {
    modelName,
    maxTokens,
    expectedTokens,
    tokensPerSecond,
    startedAt,
    firstTokenAt: null,
    deadline: startedAt + expectedTokens / tokensPerSecond * 1000,
    outputText: "",
    recalculated: false,
  };
}

function showGenerationProgress(answer, estimate) {
  const now = performance.now();
  const elapsedSeconds = (now - estimate.startedAt) / 1000;
  const generatedTokens = approximateTokenCount(estimate.outputText);
  const outputSeconds = estimate.firstTokenAt === null
    ? 0
    : Math.max(0.5, (now - estimate.firstTokenAt) / 1000);
  const observedSpeed = generatedTokens >= 4 ? generatedTokens / outputSeconds : estimate.tokensPerSecond;
  const tokensPerSecond = Math.max(0.25, observedSpeed);

  if (generatedTokens >= estimate.expectedTokens && estimate.expectedTokens < estimate.maxTokens) {
    estimate.expectedTokens = Math.min(
      estimate.maxTokens,
      generatedTokens + Math.max(16, Math.ceil(generatedTokens * 0.25)),
    );
    estimate.deadline = now + (estimate.expectedTokens - generatedTokens) / tokensPerSecond * 1000;
    estimate.recalculated = true;
  } else if (now >= estimate.deadline) {
    estimate.expectedTokens = Math.min(
      estimate.maxTokens,
      Math.max(estimate.expectedTokens, generatedTokens + 16),
    );
    const remainingTokens = Math.max(0, estimate.expectedTokens - generatedTokens);
    estimate.deadline = now + Math.max(15, remainingTokens / tokensPerSecond) * 1000;
    estimate.recalculated = true;
  }

  const remainingSeconds = Math.max(0, (estimate.deadline - now) / 1000);
  const updatedLabel = estimate.recalculated ? " · оценка обновлена" : "";
  answer.body.className = "message-text generation-progress";
  answer.body.textContent = `Ответ генерируется\nПрошло ${formatMinutesSeconds(elapsedSeconds)} · осталось около ${formatMinutesSeconds(remainingSeconds)}${updatedLabel}\nОжидаемо: ~${estimate.expectedTokens} токенов`;
}

function saveObservedTokenSpeed(estimate, responseText, finishedAt) {
  const tokens = approximateTokenCount(responseText);
  if (tokens < 12 || estimate.firstTokenAt === null) return;
  const elapsedSeconds = Math.max(1, (finishedAt - estimate.firstTokenAt) / 1000);
  const observedSpeed = tokens / elapsedSeconds;
  const speeds = readTokenSpeeds();
  const previousSpeed = Number(speeds[estimate.modelName]);
  speeds[estimate.modelName] = Number.isFinite(previousSpeed) && previousSpeed > 0
    ? previousSpeed * 0.7 + observedSpeed * 0.3
    : observedSpeed;
  try {
    localStorage.setItem(TOKEN_SPEEDS_KEY, JSON.stringify(speeds));
  } catch {
    // ETA can still use the current response speed when storage is unavailable.
  }
}

function showError(message) {
  errorBanner.textContent = message;
  errorBanner.hidden = false;
}

function hideError() {
  errorBanner.textContent = "";
  errorBanner.hidden = true;
}

function updateSendButton() {
  sendButton.disabled = !modelReady || isSending || !input.value.trim();
  sendButton.hidden = isSending;
  const generationActive = isSending || serverGenerating;
  stopButton.hidden = !generationActive;
  stopButton.disabled = !generationActive || isStopping;
  const modelState = statusPill.dataset.state;
  modelSelect.disabled = isSending
    || isChangingModel
    || modelSelect.options.length === 0
    || modelState === "loading"
    || modelState === "generating";
}

function renderModelOptions(models, selectedModel) {
  const currentNames = Array.from(modelSelect.options, (option) => option.value);
  const nextNames = models.map((model) => model.name);
  if (currentNames.join("\0") !== nextNames.join("\0")) {
    modelSelect.replaceChildren();
    for (const model of models) {
      const option = document.createElement("option");
      option.value = model.name;
      option.dataset.bytes = String(model.bytes);
      option.textContent = `${model.name.replace(/\.gguf$/i, "").replace(/[_-]+/g, " ")} · ${formatKnowledgeSize(model.bytes)}`;
      modelSelect.append(option);
    }
  }
  if (!isChangingModel && nextNames.includes(selectedModel)) {
    modelSelect.value = selectedModel;
  }
  updateSendButton();
}

function updateResourceMetrics(resources = {}) {
  const cpu = resources.cpu_percent;
  const memoryPercent = resources.memory_percent;
  cpuValue.value = typeof cpu === "number" ? `${cpu}%` : "—";
  if (typeof cpu === "number") updateSparkline(cpuChart, cpuHistory, cpu);

  if (typeof memoryPercent === "number") {
    const usedGb = (resources.memory_used_mb / 1024).toFixed(1);
    const totalGb = (resources.memory_total_mb / 1024).toFixed(1);
    memoryValue.value = `${Math.round(memoryPercent)}%`;
    memoryValue.title = `${usedGb} из ${totalGb} ГБ`;
    updateSparkline(memoryChart, memoryHistory, memoryPercent);
  } else {
    memoryValue.value = "—";
    memoryValue.removeAttribute("title");
  }
}

function updateSparkline(chart, history, value) {
  const now = performance.now();
  const windowSize = 60_000;
  history.push({ at: now, value: Math.max(0, Math.min(100, value)) });
  while (history.length > 1 && history[0].at < now - windowSize) history.shift();

  const points = history.map((sample) => {
    const x = 120 - (now - sample.at) / windowSize * 120;
    const y = 30 - sample.value / 100 * 26;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  if (points.length === 1) {
    const [x, y] = points[0].split(",");
    points.unshift(`${Math.max(0, Number(x) - 1).toFixed(1)},${y}`);
  }
  chart.setAttribute("points", points.join(" "));
}

function setStatus(status, error = "") {
  statusPill.dataset.state = status;
  modelReady = status === "ready";
  serverGenerating = status === "generating";
  if (status === "ready") {
    statusLabel.textContent = "Модель готова";
  } else if (status === "generating") {
    statusLabel.textContent = "Готовит ответ";
  } else if (status === "error") {
    statusLabel.textContent = "Ошибка модели";
    if (error) showError(error);
  } else if (status === "generating") {
    statusLabel.textContent = "Готовит ответ";
  } else {
    statusLabel.textContent = "Загрузка модели";
  }
  updateSendButton();
}

async function refreshStatus() {
  try {
    const response = await fetch("/api/status", { cache: "no-store" });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось получить состояние модели.");
    currentMaxTokens = Number.isSafeInteger(payload.max_tokens) && payload.max_tokens > 0
      ? payload.max_tokens
      : currentMaxTokens;
    renderModelOptions(payload.models || [], payload.model || "");
    updateResourceMetrics(payload.resources);
    setStatus(payload.generating ? "generating" : payload.status, payload.error);
    if (payload.generating && !isSending) {
      statusLabel.textContent = "Готовит ответ";
    }
  } catch (error) {
    setStatus("error");
    showError(`Нет связи с приложением: ${error.message}`);
  }
}

modelSelect.addEventListener("change", async () => {
  const name = modelSelect.value;
  if (!name || isChangingModel) return;
  isChangingModel = true;
  updateSendButton();
  try {
    const response = await fetch("/api/model", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось переключить модель.");
  } catch (error) {
    showError(error.message);
  } finally {
    isChangingModel = false;
    await refreshStatus();
  }
});

function scrollToLatest() {
  window.requestAnimationFrame(() => {
    window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "smooth" });
  });
}

function addMessage(role, text = "", options = {}) {
  welcome.hidden = true;
  const row = document.createElement("article");
  row.className = `message ${role}${options.error ? " error" : ""}`;

  if (role === "assistant") {
    const avatar = document.createElement("span");
    avatar.className = "message-avatar";
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = "q";
    row.append(avatar);
  }

  const content = document.createElement("div");
  content.className = "message-content";
  const label = document.createElement("p");
  label.className = "message-label";
  label.textContent = role === "user" ? "Вы" : "Ассистент";
  const body = document.createElement("div");
  body.className = "message-text";
  if (options.typing) {
    const indicator = document.createElement("span");
    indicator.className = "typing-indicator";
    indicator.setAttribute("aria-label", "Ассистент печатает");
    for (let i = 0; i < 3; i += 1) indicator.append(document.createElement("i"));
    body.append(indicator);
  } else {
    body.textContent = text;
  }
  content.append(label, body);
  row.append(content);
  messages.append(row);
  scrollToLatest();
  return { row, body, content };
}

function appendResponseDuration(content, startedAt) {
  const duration = document.createElement("span");
  duration.className = "message-duration";
  const elapsedSeconds = (performance.now() - startedAt) / 1000;
  duration.textContent = `Ответ за ${formatMinutesSeconds(elapsedSeconds)}`;
  content.append(duration);
}

function appendHistory(items) {
  if (!Array.isArray(items) || items.length === 0) return;
  welcome.hidden = true;
  for (const message of items) {
    if (!message || !["user", "assistant"].includes(message.role)) continue;
    addMessage(message.role, String(message.content || ""));
  }
}

async function loadHistory() {
  try {
    const response = await fetch("/api/history", { cache: "no-store" });
    if (!response.ok) return;
    const payload = await response.json();
    appendHistory(payload.messages);
  } catch {
    // The chat can still start without restoring history.
  }
}

async function sendMessage(message) {
  if (!modelReady || isSending) return;
  hideError();
  isSending = true;
  updateSendButton();
  addMessage("user", message);
  const conversation = activeConversation();
  if (conversation) {
    conversation.messages.push({ role: "user", content: message });
    saveConversations();
    renderConversationList();
  }
  const answer = addMessage("assistant", "", { typing: true });
  const controller = new AbortController();
  const estimate = createResponseEstimate(message, modelSelect.value, currentMaxTokens);
  activeAbortController = controller;
  let answerText = "";
  setStatus("generating");
  showGenerationProgress(answer, estimate);
  generationTimer = window.setInterval(() => {
    showGenerationProgress(answer, estimate);
  }, 1000);

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        history: conversation ? conversation.messages : [],
        deep_thinking: deepThinkingToggle.checked,
        show_reasoning_summary: deepThinkingToggle.checked && reasoningSummaryToggle.checked,
      }),
      signal: controller.signal,
    });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.error || `Ошибка запроса (${response.status}).`);
    }
    if (!response.body) throw new Error("Браузер не поддерживает потоковый ответ.");

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finished = false;

    while (!finished) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";
      for (const line of lines) {
        if (!line.startsWith("data:")) continue;
        let event;
        try {
          event = JSON.parse(line.slice(5).trim());
        } catch {
          continue;
        }
        if (event.type === "token") {
          if (estimate.firstTokenAt === null) estimate.firstTokenAt = performance.now();
          answerText += event.text;
          estimate.outputText += event.text;
        } else if (event.type === "error") {
          answer.row.classList.add("error");
          answer.body.textContent = event.error;
          showError(`Не удалось получить полный ответ: ${event.error}`);
          finished = true;
          break;
        } else if (event.type === "done") {
          answer.body.className = "message-text";
          const finalText = answerText || "Модель завершила ответ без текста.";
          answer.body.textContent = finalText;
          saveObservedTokenSpeed(estimate, finalText, performance.now());
          appendResponseDuration(answer.content, estimate.startedAt);
          if (conversation) {
            conversation.messages.push({ role: "assistant", content: finalText });
            saveConversations();
            renderConversationList();
          }
          scrollToLatest();
          finished = true;
          break;
        }
      }
      if (done) break;
    }
    if (!answerText && !answer.body.textContent) {
      answer.body.textContent = "Модель завершила ответ без текста.";
    }
  } catch (error) {
    if (error.name === "AbortError") {
      answer.row.classList.add("cancelled");
      answer.body.textContent = answerText
        ? `${answerText}\n\nОтвет остановлен.`
        : "Ответ остановлен.";
    } else {
      answer.row.classList.add("error");
      answer.body.textContent = error.message;
      showError(error.message);
    }
  } finally {
    if (generationTimer !== null) {
      window.clearInterval(generationTimer);
      generationTimer = null;
    }
    isSending = false;
    isStopping = false;
    activeAbortController = null;
    await refreshStatus();
    updateSendButton();
    input.focus();
  }
}

stopButton.addEventListener("click", async () => {
  const controller = activeAbortController;
  if ((!controller && !serverGenerating) || isStopping) return;

  isStopping = true;
  updateSendButton();
  try {
    const response = await fetch("/api/stop", { method: "POST" });
    if (response.ok) {
      controller?.abort();
    } else if (response.status !== 409) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.error || "Не удалось остановить ответ.");
    }
  } catch (error) {
    controller?.abort();
    showError(`Остановка не подтверждена: ${error.message}`);
  } finally {
    isStopping = false;
    await refreshStatus();
    updateSendButton();
  }
});

input.addEventListener("input", () => {
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 180)}px`;
  updateSendButton();
});

deepThinkingToggle.addEventListener("change", () => {
  reasoningSummaryControl.hidden = !deepThinkingToggle.checked;
  if (!deepThinkingToggle.checked) reasoningSummaryToggle.checked = false;
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const message = input.value.trim();
  if (!message || !modelReady || isSending) return;
  input.value = "";
  input.style.height = "auto";
  updateSendButton();
  sendMessage(message);
});

clearButton.addEventListener("click", async () => {
  if (!modelReady || isSending) {
    showError("Дождитесь готовности модели и завершения текущего ответа.");
    return;
  }
  try {
    await createConversation(true);
    const response = await fetch("/api/clear", { method: "POST" });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось очистить диалог.");
    messages.replaceChildren(welcome);
    welcome.hidden = false;
    hideError();
    input.focus();
  } catch (error) {
    showError(error.message);
  }
});

document.querySelectorAll("[data-prompt]").forEach((button) => {
  button.addEventListener("click", () => {
    input.value = button.dataset.prompt || "";
    input.dispatchEvent(new Event("input"));
    if (modelReady) form.requestSubmit();
  });
});

function displayKnowledgeName(name) {
  return name.replace(/\.(txt|md|csv|json)$/i, "");
}

function formatKnowledgeSize(bytes) {
  if (bytes < 1024) return `${bytes} Б`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(bytes < 10240 ? 1 : 0)} КБ`;
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} ГБ`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} МБ`;
}

function updateKnowledgeStats() {
  const content = knowledgeContent.value;
  knowledgeCharacterCount.value = String(Array.from(content).length);
  knowledgeExpectedSize.value = formatKnowledgeSize(new TextEncoder().encode(content).length);
}

async function openKnowledgeEditor(documentInfo = null) {
  knowledgeForm.reset();
  knowledgeFormError.textContent = "";
  knowledgeFormError.hidden = true;
  editingKnowledgeName = null;
  knowledgeSavedSize.value = "—";
  knowledgeDialogTitle.textContent = documentInfo ? "Редактировать базу" : "Новая база";

  if (documentInfo) {
    try {
      const response = await fetch("/api/knowledge/read", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: documentInfo.name }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "Не удалось открыть базу.");
      editingKnowledgeName = payload.name;
      knowledgeName.value = displayKnowledgeName(payload.name);
      knowledgeContent.value = payload.content;
      knowledgeSavedSize.value = formatKnowledgeSize(payload.bytes);
    } catch (error) {
      showError(error.message);
      return;
    }
  }

  updateKnowledgeStats();
  knowledgeDialog.showModal();
  knowledgeName.focus();
  knowledgeToggle.setAttribute("aria-expanded", "true");
}

async function loadKnowledge() {
  try {
    const response = await fetch("/api/knowledge", { cache: "no-store" });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось загрузить базу знаний.");
    knowledgeList.replaceChildren();
    for (const knowledgeDocument of payload.documents || []) {
      const item = document.createElement("div");
      item.className = "knowledge-item";

      const details = document.createElement("div");
      details.className = "knowledge-document-info";
      const name = document.createElement("span");
      name.className = "knowledge-name";
      name.textContent = displayKnowledgeName(knowledgeDocument.name);
      const size = document.createElement("span");
      size.className = "knowledge-size";
      size.textContent = formatKnowledgeSize(knowledgeDocument.bytes);
      details.append(name, size);

      const actions = document.createElement("div");
      actions.className = "knowledge-actions";
      const edit = document.createElement("button");
      edit.type = "button";
      edit.className = "knowledge-edit";
      edit.title = "Редактировать базу";
      edit.setAttribute("aria-label", `Редактировать ${displayKnowledgeName(knowledgeDocument.name)}`);
      edit.textContent = "✎";
      edit.addEventListener("click", () => openKnowledgeEditor(knowledgeDocument));

      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "knowledge-delete";
      remove.textContent = "×";
      remove.title = "Удалить базу";
      remove.setAttribute("aria-label", `Удалить ${displayKnowledgeName(knowledgeDocument.name)}`);
      remove.addEventListener("click", () => {
        pendingKnowledgeDeleteName = knowledgeDocument.name;
        knowledgeDeleteName.textContent = displayKnowledgeName(knowledgeDocument.name);
        knowledgeDeleteDialog.showModal();
      });

      actions.append(edit, remove);
      item.append(details, actions);
      knowledgeList.append(item);
    }
  } catch (error) {
    showError(error.message);
  }
}

knowledgeToggle.addEventListener("click", () => openKnowledgeEditor());
knowledgeContent.addEventListener("input", updateKnowledgeStats);
document.querySelector("#knowledge-close").addEventListener("click", () => knowledgeDialog.close());
document.querySelector("#knowledge-cancel").addEventListener("click", () => knowledgeDialog.close());
knowledgeDialog.addEventListener("close", () => knowledgeToggle.setAttribute("aria-expanded", "false"));

knowledgeForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const name = knowledgeName.value.trim();
  const content = knowledgeContent.value;
  if (!name || !content.trim()) {
    knowledgeFormError.textContent = "Укажите название базы и добавьте данные.";
    knowledgeFormError.hidden = false;
    return;
  }
  if (new TextEncoder().encode(content).length > 2_000_000) {
    knowledgeFormError.textContent = "Размер базы не должен превышать 2 МБ.";
    knowledgeFormError.hidden = false;
    return;
  }
  const body = { name, content };
  if (editingKnowledgeName) body.previous_name = editingKnowledgeName;
  try {
    const response = await fetch("/api/knowledge", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось сохранить базу.");
    knowledgeDialog.close();
    await loadKnowledge();
  } catch (error) {
    knowledgeFormError.textContent = error.message;
    knowledgeFormError.hidden = false;
  }
});

document.querySelector("#knowledge-delete-cancel").addEventListener("click", () => knowledgeDeleteDialog.close());
knowledgeDeleteConfirm.addEventListener("click", async () => {
  if (!pendingKnowledgeDeleteName) return;
  try {
    const response = await fetch("/api/knowledge/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: pendingKnowledgeDeleteName }),
    });
    const payload = await response.json();
    if (!response.ok || !payload.deleted) throw new Error(payload.error || "Не удалось удалить базу.");
    knowledgeDeleteDialog.close();
    pendingKnowledgeDeleteName = null;
    await loadKnowledge();
  } catch (error) {
    showError(error.message);
  }
});

sidebarNewButton.addEventListener("click", () => createConversation(true));
sidebarToggle.addEventListener("click", () => sidebar.classList.toggle("open"));
document.addEventListener("click", (event) => {
  if (window.innerWidth <= 650 && sidebar.classList.contains("open") && !sidebar.contains(event.target) && !sidebarToggle.contains(event.target)) {
    sidebar.classList.remove("open");
  }
});

loadConversations();
renderConversationList();
restoreActiveConversation();
loadKnowledge();
Promise.all([refreshStatus()]);
window.setInterval(refreshStatus, 2500);
