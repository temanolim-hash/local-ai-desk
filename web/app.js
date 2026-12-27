const statusPill = document.querySelector("#model-status");
const statusLabel = document.querySelector("#status-label");
const primaryModelCaption = document.querySelector("#primary-model-caption");
const selectModelButton = document.querySelector("#select-model-button");
const modelPickerDialog = document.querySelector("#model-picker-dialog");
const modelPickerForm = document.querySelector("#model-picker-form");
const modelPickerOptions = document.querySelector("#model-picker-options");
const modelPickerEmpty = document.querySelector("#model-picker-empty");
const modelPickerError = document.querySelector("#model-picker-error");
const modelPickerStart = document.querySelector("#model-picker-start");
const settingsModelSelect = document.querySelector("#settings-model");
const cpuValue = document.querySelector("#cpu-value");
const cpuChart = document.querySelector("#cpu-chart");
const memoryValue = document.querySelector("#memory-value");
const memoryChart = document.querySelector("#memory-chart");
const gpuValue = document.querySelector("#gpu-value");
const gpuChart = document.querySelector("#gpu-chart");
const messages = document.querySelector("#messages");
const welcome = document.querySelector("#welcome");
const form = document.querySelector("#chat-form");
const input = document.querySelector("#message-input");
const sendButton = document.querySelector("#send-button");
const chatFileInput = document.querySelector("#chat-file-input");
const attachFileButton = document.querySelector("#attach-file-button");
const chatAttachmentsPanel = document.querySelector("#chat-attachments");
const stopButton = document.querySelector("#stop-button");
const deepThinkingToggle = document.querySelector("#deep-thinking-toggle");
const agentSelect = document.querySelector("#agent-select");
const reasoningSummaryToggle = document.querySelector("#reasoning-summary-toggle");
const reasoningSummaryControl = document.querySelector("#reasoning-summary-control");
const settingsButton = document.querySelector("#settings-button");
const settingsDialog = document.querySelector("#settings-dialog");
const settingsForm = document.querySelector("#settings-form");
const resourceDialog = document.querySelector("#resource-dialog");
const resourceChartButton = document.querySelector("#resource-chart-button");
const resourceDetailsButton = document.querySelector("#resource-details-button");
const resourceStatGrid = document.querySelector("#resource-stat-grid");
const resourceDataNote = document.querySelector("#resource-data-note");
const resourceLastUpdated = document.querySelector("#resource-last-updated");
const resourceViewTitle = document.querySelector("#resource-view-title");
const resourceViewEyebrow = document.querySelector("#resource-view-eyebrow");
const resourceViewDescription = document.querySelector("#resource-view-description");
const resourceChartCpu = document.querySelector("#resource-chart-cpu");
const resourceChartMemory = document.querySelector("#resource-chart-memory");
const resourceChartGpu = document.querySelector("#resource-chart-gpu");
const settingsTemperature = document.querySelector("#settings-temperature");
const settingsTemperatureValue = document.querySelector("#temperature-value");
const settingsDeviceMode = document.querySelector("#settings-device-mode");
const settingsGpuField = document.querySelector("#settings-gpu-field");
const settingsGpuDevice = document.querySelector("#settings-gpu-device");
const settingsDeviceInfo = document.querySelector("#settings-device-info");
const settingsPromptField = document.querySelector("#settings-prompt-field");
const settingsSystemPrompt = document.querySelector("#settings-system-prompt");
const promptDefaultButton = document.querySelector("#prompt-default-button");
const settingsFormError = document.querySelector("#settings-form-error");
const settingsSaveButton = document.querySelector("#settings-save");
const settingsContextSize = document.querySelector("#settings-context-size");
const settingsMaxTokens = document.querySelector("#settings-max-tokens");
const settingsThreads = document.querySelector("#settings-threads");
const appShell = document.querySelector(".app-shell");
const themeToggle = document.querySelector("#theme-toggle");
const themeColor = document.querySelector("#theme-color");
const errorBanner = document.querySelector("#error-banner");
const sidebar = document.querySelector("#history-sidebar");
const conversationList = document.querySelector("#conversation-list");
const sidebarToggle = document.querySelector("#sidebar-toggle");
const railNewChat=document.querySelector("#rail-new-chat"), railExpand=document.querySelector("#sidebar-expand-button"), railSearch=document.querySelector("#rail-search"), railTheme=document.querySelector("#rail-theme"), railSettings=document.querySelector("#rail-settings"), railKnowledge=document.querySelector("#rail-knowledge"), railRegulatory=document.querySelector("#rail-regulatory"), conversationSearch=document.querySelector("#conversation-search"), activeChatTitle=document.querySelector("#active-chat-title"), activeChatCount=document.querySelector("#active-chat-count");
let conversationFilter="all";
const chatHeaderStatus=document.querySelector(".chat-header-status");
const knowledgeOpenButton = document.querySelector("#knowledge-open");
const knowledgeDatabaseDialog = document.querySelector("#knowledge-database-dialog");
const knowledgeDatabaseTitle = document.querySelector("#knowledge-database-title");
const knowledgeDatabaseContent = document.querySelector("#knowledge-database-content");
const knowledgeDatabaseToolbar = document.querySelector("#knowledge-database-toolbar");
const knowledgeDatabaseFooter = document.querySelector("#knowledge-database-footer");
const knowledgePreviewView = document.querySelector("#knowledge-preview-view");
const knowledgePreviewTitle = document.querySelector("#knowledge-preview-title");
const knowledgePreviewMeta = document.querySelector("#knowledge-preview-meta");
const knowledgePreviewText = document.querySelector("#knowledge-preview-text");
const knowledgePreviewBackButton = document.querySelector("#knowledge-preview-back");
const knowledgeDialog = document.querySelector("#knowledge-dialog");
const knowledgeForm = document.querySelector("#knowledge-form");
const knowledgeUpload = document.querySelector("#knowledge-upload");
const knowledgeSubmitButton = knowledgeForm.querySelector('button[type="submit"]');
const knowledgeCloseButton = document.querySelector("#knowledge-close");
const knowledgeCancelButton = document.querySelector("#knowledge-cancel");
const knowledgeUploadProgress = document.querySelector("#knowledge-upload-progress");
const knowledgeUploadStatus = document.querySelector("#knowledge-upload-status");
const knowledgeUploadMeter = document.querySelector("#knowledge-upload-meter");
const knowledgeName = document.querySelector("#knowledge-name");
const knowledgeContent = document.querySelector("#knowledge-content");
const knowledgeDialogTitle = document.querySelector("#knowledge-dialog-title");
const knowledgeCharacterCount = document.querySelector("#knowledge-character-count");
const knowledgeExpectedSize = document.querySelector("#knowledge-expected-size");
const knowledgeSavedSize = document.querySelector("#knowledge-saved-size");
const knowledgeEditHint = document.querySelector("#knowledge-edit-hint");
const knowledgeFormError = document.querySelector("#knowledge-form-error");
const knowledgeList = document.querySelector("#knowledge-list");
const knowledgeTotalCount = document.querySelector("#knowledge-total-count");
const knowledgeTotalSize = document.querySelector("#knowledge-total-size");
const knowledgeDatabaseCount = document.querySelector("#knowledge-database-count");
const knowledgeDatabaseSize = document.querySelector("#knowledge-database-size");
const knowledgeSelectionCount = document.querySelector("#knowledge-selection-count");
const knowledgeEmptyState = document.querySelector("#knowledge-empty-state");
const knowledgeDatabaseError = document.querySelector("#knowledge-database-error");
const knowledgeSearch = document.querySelector("#knowledge-search");
const knowledgeTypeFilter = document.querySelector("#knowledge-type-filter");
const knowledgeSort = document.querySelector("#knowledge-sort");
const knowledgeSelectAll = document.querySelector("#knowledge-select-all");
const knowledgeAddButton = document.querySelector("#knowledge-add-button");
const knowledgeBackupButton = document.querySelector("#knowledge-backup");
const knowledgeDownloadSelectedButton = document.querySelector("#knowledge-download-selected");
const knowledgeDeleteDialog = document.querySelector("#knowledge-delete-dialog");
const knowledgeDeleteName = document.querySelector("#knowledge-delete-name");
const knowledgeDeleteConfirm = document.querySelector("#knowledge-delete-confirm");
const conversationDeleteDialog = document.querySelector("#conversation-delete-dialog");
const conversationDeleteName = document.querySelector("#conversation-delete-name");
const conversationDeleteConfirm = document.querySelector("#conversation-delete-confirm");
let pendingConversationDeleteId = null;

let chatReady = false;
let serverGenerating = false;
let isSending = false;
let isStopping = false;
let activeAbortController = null;
let generationTimer = null;
let selectedChatFiles = [];
const MAX_CHAT_FILES = 3;
const MAX_CHAT_FILE_BYTES = 50 * 1024 * 1024;
const MAX_CHAT_TOTAL_BYTES = 50 * 1024 * 1024;
const CONVERSATIONS_KEY = "local-assistant-conversations-v1";
let conversations = [];
let activeConversationId = null;
let editingKnowledgeName = null;
let selectedKnowledgeFile = null;
let isKnowledgeUploadPending = false;
let pendingKnowledgeDeleteName = null;
let knowledgeDocuments = [];
const selectedKnowledgeNames = new Set();
let isChangingModel = false;
let currentMaxTokens = 256;
let availableModelOptions = [];
let modelPickerSelection = "";
let isSelectingModel = false;
let hasShownInitialModelPicker = false;
let apiToken = "";
let apiAuthenticationPrompted = false;
const cpuHistory = [];
const memoryHistory = [];
const gpuHistory = [];
let latestResources = {};
let resourceView = "overview";
const THEME_KEY = "local-assistant-theme-v1";
const TOKEN_SPEEDS_KEY = "local-assistant-token-speeds-v1";
const SIDEBAR_COLLAPSED_KEY = "local-assistant-sidebar-collapsed-v1";
async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  if (apiToken) headers.set("Authorization", `Bearer ${apiToken}`);
  let response = await fetch(url, { ...options, headers });
  if (response.status === 401 && !apiAuthenticationPrompted) {
    apiAuthenticationPrompted = true;
    const token = window.prompt("Введите API Bearer-токен:");
    if (token) {
      apiToken = token;
      headers.set("Authorization", `Bearer ${apiToken}`);
      response = await fetch(url, { ...options, headers });
    }
  }
  return response;
}

function apiUploadWithProgress(url, body, onProgress) {
  return new Promise((resolve, reject) => {
    const send = () => {
      const request = new XMLHttpRequest();
      request.open("POST", url);
      request.setRequestHeader("Content-Type", "application/json");
      if (apiToken) request.setRequestHeader("Authorization", `Bearer ${apiToken}`);
      request.upload.addEventListener("progress", (event) => {
        onProgress(event.lengthComputable ? event.loaded / event.total : null);
      });
      request.addEventListener("load", () => {
        if (request.status === 401 && !apiAuthenticationPrompted) {
          apiAuthenticationPrompted = true;
          const token = window.prompt("Введите API Bearer-токен:");
          if (token) {
            apiToken = token;
            send();
            return;
          }
        }
        if (request.status === 0) {
          reject(new Error("Не удалось соединиться с сервером."));
          return;
        }
        try {
          const payload = JSON.parse(request.responseText);
          resolve({
            ok: request.status >= 200 && request.status < 300,
            json: async () => payload,
          });
        } catch {
          reject(new Error("Сервер вернул некорректный ответ."));
        }
      });
      request.addEventListener("error", () => {
        reject(new Error("Ошибка сети при загрузке файла."));
      });
      request.addEventListener("abort", () => {
        reject(new Error("Загрузка файла была прервана."));
      });
      request.send(body);
    };

    send();
  });
}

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
  if (conversation.manualTitle && conversation.title) return conversation.title;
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

function updateActiveConversationHeader(){const c=activeConversation();if(!c)return;activeChatTitle.textContent=conversationTitle(c);const n=c.messages.length;activeChatCount.textContent=`${n} ${n===1?"сообщение":n>=2&&n<=4?"сообщения":"сообщений"}`;}
function renderConversationList(){
 conversationList.replaceChildren();const q=(conversationSearch?.value||"").trim().toLocaleLowerCase("ru");
 const ordered=[...conversations].sort((a,b)=>Number(Boolean(b.pinned))-Number(Boolean(a.pinned)));
 for(const c of ordered){if(conversationFilter==="pinned"&&!c.pinned)continue;if(conversationFilter==="recent"&&!c.messages.length)continue;const label=conversationTitle(c);if(q&&!label.toLocaleLowerCase("ru").includes(q)&&!c.messages.some(m=>String(m.content||"").toLocaleLowerCase("ru").includes(q)))continue;
 const item=document.createElement("div");item.className=`conversation-item${c.id===activeConversationId?" active":""}${c.pinned?" pinned":""}`;
 const select=document.createElement("button");select.type="button";select.className="conversation-select";select.title=label;const title=document.createElement("span");title.className="conversation-title";title.textContent=label;select.append(title);select.addEventListener("click",()=>switchConversation(c.id));
 const more=document.createElement("button");more.type="button";more.className="conversation-menu-button";more.textContent="•••";more.title="Действия с диалогом";
 const menu=document.createElement("div");menu.className="conversation-menu";menu.hidden=true;
 const add=(name,fn)=>{const b=document.createElement("button");b.type="button";b.textContent=name;b.addEventListener("click",e=>{e.stopPropagation();menu.hidden=true;fn();});menu.append(b);};
 add(c.pinned?"Открепить":"Закрепить",()=>{c.pinned=!c.pinned;saveConversations();renderConversationList();});
 add("Переименовать",()=>{const v=prompt("Название диалога:",c.title||label);if(v&&v.trim()){c.title=v.trim().slice(0,100);c.manualTitle=true;saveConversations();renderConversationList();updateActiveConversationHeader();}});
 add("Удалить",()=>requestDeleteConversation(c.id),"conversation-menu-danger");
 more.addEventListener("click",e=>{e.stopPropagation();document.querySelectorAll(".conversation-menu").forEach(n=>{if(n!==menu)n.hidden=true;});menu.hidden=!menu.hidden;});item.append(select,more,menu);conversationList.append(item);
 }updateActiveConversationHeader();
}

function restoreActiveConversation() {
  const conversation = activeConversation();
  updateActiveConversationHeader();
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

function requestDeleteConversation(id) {
  const conversation = conversations.find((item) => item.id === id);
  if (!conversation || isSending) return;
  pendingConversationDeleteId = id;
  conversationDeleteName.textContent = `«${conversationTitle(conversation)}»`;
  conversationDeleteDialog.showModal();
}

conversationDeleteDialog.querySelector("#conversation-delete-cancel").addEventListener("click", () => {
  pendingConversationDeleteId = null;
  conversationDeleteDialog.close();
});
conversationDeleteConfirm.addEventListener("click", async () => {
  const id = pendingConversationDeleteId;
  if (!id) return;
  pendingConversationDeleteId = null;
  conversationDeleteConfirm.disabled = true;
  try {
    conversationDeleteDialog.close();
    await deleteConversation(id);
  } finally {
    conversationDeleteConfirm.disabled = false;
  }
});
conversationDeleteDialog.addEventListener("close", () => { pendingConversationDeleteId = null; });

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
  if (!chatReady) return;
  try {
    await apiFetch("/api/clear", { method: "POST" });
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
  const modelBytes = Number(settingsModelSelect.selectedOptions[0]?.dataset.bytes) || 2_000_000_000;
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
  sendButton.disabled = !chatReady || isSending || !input.value.trim();
  sendButton.hidden = isSending;
  attachFileButton.disabled = isSending;
  const generationActive = isSending || serverGenerating;
  stopButton.hidden = !generationActive;
  stopButton.disabled = !generationActive || isStopping;
}

function renderChatAttachments() {
  chatAttachmentsPanel.replaceChildren();
  chatAttachmentsPanel.hidden = selectedChatFiles.length === 0;
  for (const attachment of selectedChatFiles) {
    const chip = document.createElement("span");
    chip.className = "chat-attachment-chip";
    const filename = document.createElement("span");
    filename.className = "chat-attachment-name";
    filename.textContent = attachment.file.name;
    filename.title = attachment.file.name;
    const state = document.createElement("span");
    state.className = "chat-attachment-state";
    state.textContent = attachment.status || formatKnowledgeSize(attachment.file.size);
    chip.append(filename, state);
    if (!isSending) {
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "chat-attachment-remove";
      remove.setAttribute("aria-label", `Убрать файл ${attachment.file.name}`);
      remove.textContent = "×";
      remove.addEventListener("click", () => {
        selectedChatFiles = selectedChatFiles.filter((item) => item.id !== attachment.id);
        renderChatAttachments();
        updateSendButton();
      });
      chip.append(remove);
    }
    chatAttachmentsPanel.append(chip);
  }
}

function addChatFiles(files) {
  if (isSending) return;
  const allowedExtensions = new Set([".txt", ".docx", ".xlsx"]);
  const totalBytes = selectedChatFiles.reduce(
    (total, item) => total + item.file.size,
    0,
  );
  let nextTotalBytes = totalBytes;
  const rejected = [];
  for (const file of files) {
    const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
    if (!allowedExtensions.has(extension)) {
      rejected.push(`${file.name}: поддерживаются только TXT, DOCX и XLSX.`);
      continue;
    }
    if (file.size > MAX_CHAT_FILE_BYTES) {
      rejected.push(`${file.name}: файл больше 50 МБ.`);
      continue;
    }
    if (selectedChatFiles.some((item) => (
      item.file.name === file.name
      && item.file.size === file.size
      && item.file.lastModified === file.lastModified
    ))) {
      continue;
    }
    if (selectedChatFiles.length >= MAX_CHAT_FILES) {
      rejected.push(`Можно прикрепить не более ${MAX_CHAT_FILES} файлов.`);
      break;
    }
    if (nextTotalBytes + file.size > MAX_CHAT_TOTAL_BYTES) {
      rejected.push("Общий размер вложений не должен превышать 50 МБ.");
      continue;
    }
    selectedChatFiles.push({
      id: crypto.randomUUID(),
      file,
      status: "",
      extracted: null,
    });
    nextTotalBytes += file.size;
  }
  renderChatAttachments();
  updateSendButton();
  if (rejected.length) showError(rejected.join(" "));
  else hideError();
}

function renderModelOptions(models, selectedModel) {
  availableModelOptions = models;
  const currentNames = Array.from(settingsModelSelect.options, (option) => option.value);
  const currentSelection = settingsModelSelect.value;
  const nextNames = models.map((model) => model.name);
  if (currentNames.join("\0") !== nextNames.join("\0")) {
    settingsModelSelect.replaceChildren();
    for (const model of models) {
      const option = document.createElement("option");
      option.value = model.name;
      option.dataset.bytes = String(model.bytes);
      option.textContent = `${model.name.replace(/\.gguf$/i, "").replace(/[_-]+/g, " ")} · ${formatKnowledgeSize(model.bytes)}`;
      settingsModelSelect.append(option);
    }
  }
  const preferredSelection = settingsDialog.open ? currentSelection : selectedModel;
  if (!isChangingModel && nextNames.includes(preferredSelection)) {
    settingsModelSelect.value = preferredSelection;
  }
  updateSendButton();
}

function renderModelPicker() {
  modelPickerOptions.replaceChildren();
  modelPickerEmpty.hidden = availableModelOptions.length > 0;
  modelPickerStart.disabled = availableModelOptions.length === 0 || isSelectingModel;
  for (const model of availableModelOptions) {
    const label = document.createElement("label");
    label.className = "model-picker-option";
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "model";
    radio.value = model.name;
    radio.checked = model.name === modelPickerSelection;
    radio.addEventListener("change", () => {
      modelPickerSelection = model.name;
      modelPickerStart.disabled = isSelectingModel;
      modelPickerError.hidden = true;
    });
    const details = document.createElement("span");
    const name = document.createElement("strong");
    name.textContent = model.name;
    const size = document.createElement("small");
    size.textContent = formatKnowledgeSize(model.bytes);
    details.append(name, size);
    label.append(radio, details);
    modelPickerOptions.append(label);
  }
}

function openModelPicker() {
  const activeModel = settingsModelSelect.value;
  modelPickerSelection = availableModelOptions.some((model) => model.name === activeModel)
    ? activeModel
    : availableModelOptions[0]?.name || "";
  modelPickerError.textContent = "";
  modelPickerError.hidden = true;
  renderModelPicker();
  if (!modelPickerDialog.open) modelPickerDialog.showModal();
}

function updateResourceMetrics(resources = {}) {
  latestResources = resources && typeof resources === "object" ? resources : {};
  const gpuRecords = Array.isArray(latestResources.gpu) ? latestResources.gpu : [];
  const cpu = latestResources.cpu_percent;
  const memoryPercent = latestResources.memory_percent;
  cpuValue.value = typeof cpu === "number" ? `${cpu}%` : "—";
  if (typeof cpu === "number") updateSparkline(cpuChart, cpuHistory, cpu);

  if (typeof memoryPercent === "number" && Number.isFinite(memoryPercent)) {
    const usedGb = formatResourceSize(latestResources.memory_used_mb);
    const totalGb = formatResourceSize(latestResources.memory_total_mb);
    memoryValue.value = `${Math.round(memoryPercent)}%`;
    memoryValue.title = `${usedGb} из ${totalGb}`;
    updateSparkline(memoryChart, memoryHistory, memoryPercent);
  } else {
    memoryValue.value = "—";
    memoryValue.removeAttribute("title");
  }
  const gpuLoads = gpuRecords
    .map((gpu) => gpu.utilization_percent)
    .filter((value) => typeof value === "number" && Number.isFinite(value));
  if (gpuLoads.length) {
    const averageGpuLoad = gpuLoads.reduce((total, value) => total + value, 0) / gpuLoads.length;
    gpuValue.value = String(Math.round(averageGpuLoad)) + "%";
    gpuValue.title = gpuRecords
      .map((gpu) => (gpu.name || "GPU") + ": " + formatResourcePercent(gpu.utilization_percent))
      .join("\\n");
    updateSparkline(gpuChart, gpuHistory, averageGpuLoad);
  } else {
    gpuValue.value = "—";
    gpuValue.removeAttribute("title");
  }
  if (!resourceDialog.hidden && settingsDialog.open) renderResourceDialog();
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
  if (chart) chart.setAttribute("points", points.join(" "));
}

function formatResourceSize(megabytes) {
  if (typeof megabytes !== "number" || !Number.isFinite(megabytes) || megabytes < 0) return "—";
  return `${(megabytes / 1024).toFixed(1)} ГБ`;
}

function formatResourcePercent(value) {
  return typeof value === "number" && Number.isFinite(value)
    ? `${Math.round(value)}%`
    : "Н/Д";
}

function setResourceChartLine(line, history, visible) {
  line.style.display = visible ? "" : "none";
  const now = performance.now();
  const points = history.map((sample) => {
    const x = 54 + Math.max(0, 60_000 - (now - sample.at)) / 60_000 * 650;
    const y = 195 - Math.max(0, Math.min(100, sample.value)) / 100 * 175;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  line.setAttribute("points", visible ? points.join(" ") : "");
}

function appendResourceStat(label, value, detail) {
  const card = document.createElement("article");
  card.className = "resource-stat-card";
  const heading = document.createElement("span");
  heading.className = "resource-stat-label";
  heading.textContent = label;
  const amount = document.createElement("strong");
  amount.className = "resource-stat-value";
  amount.textContent = value;
  const note = document.createElement("span");
  note.className = "resource-stat-detail";
  note.textContent = detail;
  card.append(heading, amount, note);
  resourceStatGrid.append(card);
}

function renderResourceStats() {
  const resources = latestResources;
  const cpu = resources.cpu_percent;
  const cores = resources.cpu_logical_cores;
  const memoryUsed = resources.memory_used_mb;
  const memoryFree = resources.memory_free_mb;
  const memoryAvailable = resources.memory_available_mb;
  const memoryTotal = resources.memory_total_mb;
  const gpuRecords = Array.isArray(resources.gpu) ? resources.gpu : [];
  resourceStatGrid.replaceChildren();

  if (resourceView === "overview") {
    const cpuDetail = Number.isInteger(cores)
      ? `${cores} логических ядер`
      : "Количество ядер не определено";
    appendResourceStat("CPU · загрузка", formatResourcePercent(cpu), cpuDetail);
    appendResourceStat(
      "RAM · используется",
      formatResourceSize(memoryUsed),
      `${formatResourcePercent(resources.memory_percent)} от ${formatResourceSize(memoryTotal)}`,
    );
    const firstGpu = gpuRecords[0];
    const gpuLoad = firstGpu
      ? formatResourcePercent(firstGpu.utilization_percent)
      : "Не обнаружена";
    const gpuDetail = firstGpu
      ? String(gpuRecords.length) + " GPU · VRAM "
        + formatResourceSize(firstGpu.memory_used_mb) + " / "
        + formatResourceSize(firstGpu.memory_total_mb) + " · llama-server "
        + formatResourceSize(firstGpu.process_memory_used_mb)
      : "Данные о GPU не получены";
    appendResourceStat("GPU · загрузка", gpuLoad, gpuDetail);
    return;
  }

  if (resourceView === "cpu") {
    appendResourceStat(
      "Загрузка CPU",
      formatResourcePercent(cpu),
      "Текущая общая загрузка процессора",
    );
    appendResourceStat(
      "Свободный ресурс",
      typeof cpu === "number" ? formatResourcePercent(100 - cpu) : "Н/Д",
      "Неиспользуемая доля вычислительной мощности");
    appendResourceStat("Логические ядра", Number.isInteger(cores) ? String(cores) : "Н/Д",
      "Доступно операционной системе");
    return;
  }

  if (resourceView === "memory") {
    appendResourceStat("Используется", formatResourceSize(memoryUsed), `${formatResourcePercent(resources.memory_percent)} занято`);
    appendResourceStat("Доступно", formatResourceSize(memoryAvailable), "Можно выделить приложениям без активной подкачки");
    appendResourceStat("Свободно", formatResourceSize(memoryFree), "Незанятая физическая память");
    appendResourceStat("Всего", formatResourceSize(memoryTotal), "Установленная оперативная память");
    return;
  }

  if (!gpuRecords.length) {
    appendResourceStat("GPU", "Не обнаружена", "Данные о видеокарте недоступны в этой системе");
    return;
  }
  gpuRecords.forEach((gpu, index) => {
    const name = typeof gpu.name === "string" && gpu.name.trim() ? gpu.name : "GPU " + (index + 1);
    appendResourceStat(name + " · загрузка", formatResourcePercent(gpu.utilization_percent),
      "Вычислительные и 3D-движки Windows");
    appendResourceStat(name + " · VRAM занято", formatResourceSize(gpu.memory_used_mb),
      "Из выделенной памяти адаптера: " + formatResourceSize(gpu.memory_total_mb));
    appendResourceStat(name + " · VRAM свободно", formatResourceSize(gpu.memory_free_mb),
      "Оценка по объёму адаптера за вычетом занятой памяти");
    appendResourceStat(name + " · llama-server VRAM", formatResourceSize(gpu.process_memory_used_mb),
      "Выделенная видеопамять процесса локальной модели");
    appendResourceStat(name + " · общая GPU-память", formatResourceSize(gpu.memory_shared_mb),
      "Shared GPU memory по Windows");
    appendResourceStat(name + " · температура", typeof gpu.temperature_c === "number"
      ? gpu.temperature_c.toFixed(1) + " °C" : "Нет датчика",
      gpu.temperature_available ? "Показание аппаратного датчика" : "Windows не предоставил датчик температуры GPU");
  });
}

function renderResourceDialog() {
  const views = {
    overview: ["ОБЩИЙ ГРАФИК", "Нагрузка системы", "Загрузка CPU, использование памяти и GPU за последнюю минуту."],
    cpu: ["ПРОЦЕССОР", "Центральный процессор", "Текущая загрузка и доступная вычислительная мощность."],
    memory: ["ОПЕРАТИВНАЯ ПАМЯТЬ", "Использование памяти", "Занятая, свободная и доступная RAM."],
    gpu: ["ВИДЕОКАРТА", "Графический процессор", "Загрузка GPU и использование видеопамяти (VRAM)."],
  };
  const [eyebrow, title, description] = views[resourceView] || views.overview;
  resourceViewEyebrow.textContent = eyebrow;
  resourceViewTitle.textContent = title;
  resourceViewDescription.textContent = description;
  resourceLastUpdated.textContent = `Обновлено ${new Date().toLocaleTimeString("ru-RU")}`;
  for (const button of resourceDialog.querySelectorAll("[data-resource-view]")) {
    button.setAttribute("aria-pressed", String(button.dataset.resourceView === resourceView));
  }

  const overview = resourceView === "overview";
  setResourceChartLine(resourceChartCpu, cpuHistory, overview || resourceView === "cpu");
  setResourceChartLine(resourceChartMemory, memoryHistory, overview || resourceView === "memory");
  setResourceChartLine(resourceChartGpu, gpuHistory, overview || resourceView === "gpu");
  for (const legend of resourceDialog.querySelectorAll("[data-series-legend]")) {
    legend.hidden = !overview && legend.dataset.seriesLegend !== resourceView;
  }
  renderResourceStats();

  const gpuRecords = Array.isArray(latestResources.gpu) ? latestResources.gpu : [];
  if (!gpuRecords.length) {
    resourceDataNote.textContent = resourceView === "gpu"
      ? "GPU не обнаружена или драйвер не предоставляет метрики."
      : overview
        ? "GPU не обнаружена; график показывает доступные показатели CPU и RAM."
        : "Системные показатели обновляются автоматически; история графика хранится за последнюю минуту.";
  } else if (gpuRecords.every((gpu) => typeof gpu.utilization_percent !== "number")) {
    resourceDataNote.textContent = "Драйвер сообщает VRAM, но не процент загрузки GPU.";
  } else {
    resourceDataNote.textContent = "Системные показатели обновляются автоматически; история графика хранится за последнюю минуту.";
  }
}

function openResourceDialog(view = "overview") {
  resourceView = view;
  if (!settingsDialog.open) settingsDialog.showModal();
  activateSettingsTab("monitoring");
  renderResourceDialog();
}

resourceChartButton.addEventListener("click", (event) => {
  const target = event.target.closest("[data-resource-target]");
  openResourceDialog(target?.dataset.resourceTarget || "overview");
});
resourceDetailsButton.addEventListener("click", () => openResourceDialog());
resourceDialog.querySelector("#resource-close").addEventListener("click", () => activateSettingsTab("general"));
for (const button of resourceDialog.querySelectorAll("[data-resource-view]")) {
  button.addEventListener("click", () => openResourceDialog(button.dataset.resourceView));
}

function setStatus(status, error = "", loadingSeconds = 0, serverChatReady = false) {
  statusPill.dataset.state = status;
  chatHeaderStatus.dataset.state = status;
  chatReady = serverChatReady;
  serverGenerating = status === "generating";
  selectModelButton.hidden = status !== "select_model";
  selectModelButton.disabled = status !== "select_model";
  statusLabel.hidden = status === "select_model";
  if (status === "ready") {
    statusLabel.textContent = "Модель готова";
  } else if (status === "select_model") {
    selectModelButton.textContent = "Основная модель";
    statusLabel.hidden = false;
    statusLabel.textContent = "Быстрый режим доступен";
  } else if (status === "generating") {
    statusLabel.textContent = "Готовит ответ";
  } else if (status === "error") {
    statusLabel.textContent = "Ошибка модели";
    if (error) showError(error);
  } else {
    statusLabel.textContent = loadingSeconds > 0
      ? `Загрузка модели · ${formatMinutesSeconds(loadingSeconds)}`
      : "Загрузка модели";
  }
  updateSendButton();
}

async function refreshStatus() {
  try {
    const response = await apiFetch("/api/status", { cache: "no-store" });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось получить состояние модели.");
    currentMaxTokens = Number.isSafeInteger(payload.max_tokens) && payload.max_tokens > 0
      ? payload.max_tokens
      : currentMaxTokens;
    renderModelOptions(payload.models || [], payload.model || "");
    updateResourceMetrics(payload.resources);
    if (primaryModelCaption) {
      const target = payload.primary_parameter_target || "16-24B";
      if (payload.primary_model_role === "test_primary") {
        primaryModelCaption.textContent = "Цель " + target + " · сейчас тестовая Qwen 2.5 7B";
      } else {
        primaryModelCaption.textContent = "Основная модель · целевой класс " + target;
      }
    }
    setStatus(
      payload.generating ? "generating" : payload.status,
      payload.error,
      payload.loading_seconds,
      payload.chat_ready !== false,
    );
    if (payload.generating && !isSending) {
      statusLabel.textContent = "Готовит ответ";
    }
    if (payload.status === "ready" && payload.model_loaded
      && payload.primary_model_role === "test_primary") {
      statusLabel.textContent = "Тестовая 7B загружена";
    }
    if (payload.status === "select_model") {
      hasShownInitialModelPicker = true;
    }
  } catch (error) {
    setStatus("error");
    showError(`Нет связи с приложением: ${error.message}`);
  }
}

function scrollToLatest() {
  window.requestAnimationFrame(() => {
    messages.scrollTo({ top: messages.scrollHeight, behavior: "smooth" });
  });
}

function appendInlineMarkdown(parent, text) {
  const fileReference = String.raw`[\p{L}\p{N}_().-][\p{L}\p{N}_ ().-]*\.(?:txt|md|csv|json|docx|xlsx)(?:,\s*лист\s+\d+)?`;
  const pattern = new RegExp(
    String.raw`(?<citation>\[(${fileReference})\])|(?<plainCitation>${fileReference})(?=$|[\s,;:!?])|(?<link>\[([^\]]+)\]\((https?:\/\/[^\s)]+)\))|(?<strong>\*\*([^*]+)\*\*|__([^_]+)__)|(?<code>\x60([^\x60\n]+)\x60)|(?<emphasis>\*([^*\n]+)\*|_([^_\n]+)_)`,
    "giu",
  );
  let offset = 0;
  for (const match of text.matchAll(pattern)) {
    const index = match.index ?? 0;
    if (index > offset) parent.append(document.createTextNode(text.slice(offset, index)));

    let node;
    const groups = match.groups;
    if (groups.citation !== undefined || groups.plainCitation !== undefined) {
      const citation = groups.citation !== undefined
        ? groups.citation.slice(1, -1)
        : groups.plainCitation;
      const citationParts = citation.match(
        /^(.+\.(?:txt|md|csv|json|docx|xlsx))(?:,\s*лист\s+(\d+))?$/i,
      );
      if (citationParts) {
        node = document.createElement("button");
        node.type = "button";
        node.className = "document-citation";
        node.textContent = citation;
        node.title = `Открыть предпросмотр: ${citation}`;
        node.addEventListener("click", () => {
          void openKnowledgePreview(citationParts[1], citationParts[2] || null);
        });
      } else {
        node = document.createTextNode(match[0]);
      }
    } else if (groups.link !== undefined) {
      try {
        const url = new URL(groups.link.match(/\]\(([^)]+)\)$/)[1]);
        if (url.protocol !== "http:" && url.protocol !== "https:") {
          throw new TypeError("Unsupported link protocol");
        }
        node = document.createElement("a");
        node.href = url.href;
        node.target = "_blank";
        node.rel = "noopener noreferrer";
        node.textContent = groups.link.match(/^\[([^\]]+)\]/)[1];
      } catch {
        node = document.createTextNode(match[0]);
      }
    } else if (groups.strong !== undefined) {
      node = document.createElement("strong");
      node.textContent = groups.strong.slice(2, -2);
    } else if (groups.code !== undefined) {
      node = document.createElement("code");
      node.className = "inline-code";
      node.textContent = groups.code.slice(1, -1);
    } else {
      node = document.createElement("em");
      node.textContent = groups.emphasis.slice(1, -1);
    }
    parent.append(node);
    offset = index + match[0].length;
  }
  if (offset < text.length) parent.append(document.createTextNode(text.slice(offset)));
}

function splitMarkdownTableRow(line) {
  return line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((cell) => cell.trim());
}

function isMarkdownTableSeparator(line) {
  return /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line);
}

function renderMarkdownBlocks(parent, lines) {
  let index = 0;
  while (index < lines.length) {
    const line = lines[index];
    if (!line.trim()) {
      index += 1;
      continue;
    }

    const fence = line.match(/^\s*```([\w+-]*)\s*$/);
    if (fence) {
      const codeLines = [];
      index += 1;
      while (index < lines.length && !/^\s*```\s*$/.test(lines[index])) {
        codeLines.push(lines[index]);
        index += 1;
      }
      if (index < lines.length) index += 1;

      const wrapper = document.createElement("div");
      wrapper.className = "code-block-wrapper";
      const header = document.createElement("div");
      header.className = "code-block-header";
      const language = document.createElement("span");
      language.className = "code-lang";
      language.textContent = fence[1] || "CODE";
      const copyButton = document.createElement("button");
      copyButton.type = "button";
      copyButton.className = "code-copy-btn";
      copyButton.textContent = "Копировать";
      const pre = document.createElement("pre");
      const code = document.createElement("code");
      code.textContent = codeLines.join("\n");
      copyButton.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(code.textContent || "");
          copyButton.textContent = "Скопировано";
          copyButton.classList.add("copied");
          window.setTimeout(() => {
            copyButton.textContent = "Копировать";
            copyButton.classList.remove("copied");
          }, 1200);
        } catch {
          copyButton.textContent = "Не удалось скопировать";
        }
      });
      pre.append(code);
      header.append(language, copyButton);
      wrapper.append(header, pre);
      parent.append(wrapper);
      continue;
    }

    const heading = line.match(/^\s{0,3}(#{1,4})\s+(.+?)\s*#*\s*$/);
    if (heading) {
      const element = document.createElement(`h${heading[1].length}`);
      appendInlineMarkdown(element, heading[2]);
      parent.append(element);
      index += 1;
      continue;
    }

    if (/^\s{0,3}(?:-{3,}|_{3,}|\*{3,})\s*$/.test(line)) {
      parent.append(document.createElement("hr"));
      index += 1;
      continue;
    }

    if (line.includes("|") && index + 1 < lines.length && isMarkdownTableSeparator(lines[index + 1])) {
      const headerCells = splitMarkdownTableRow(line);
      const table = document.createElement("table");
      const thead = document.createElement("thead");
      const headerRow = document.createElement("tr");
      for (const cell of headerCells) {
        const th = document.createElement("th");
        appendInlineMarkdown(th, cell);
        headerRow.append(th);
      }
      thead.append(headerRow);
      table.append(thead);
      index += 2;
      const tbody = document.createElement("tbody");
      while (index < lines.length && lines[index].includes("|") && lines[index].trim()) {
        const cells = splitMarkdownTableRow(lines[index]);
        const row = document.createElement("tr");
        headerCells.forEach((_, cellIndex) => {
          const td = document.createElement("td");
          appendInlineMarkdown(td, cells[cellIndex] || "");
          row.append(td);
        });
        tbody.append(row);
        index += 1;
      }
      table.append(tbody);
      const tableWrapper = document.createElement("div");
      tableWrapper.className = "markdown-table-wrap";
      tableWrapper.append(table);
      parent.append(tableWrapper);
      continue;
    }

    if (/^\s*>\s?/.test(line)) {
      const quoteLines = [];
      while (index < lines.length && /^\s*>\s?/.test(lines[index])) {
        quoteLines.push(lines[index].replace(/^\s*>\s?/, ""));
        index += 1;
      }
      const quote = document.createElement("blockquote");
      renderMarkdownBlocks(quote, quoteLines);
      parent.append(quote);
      continue;
    }

    const listItem = line.match(/^\s*(?:([-+*])|(\d+)[.)])\s+(.+)$/);
    if (listItem) {
      const ordered = listItem[2] !== undefined;
      const list = document.createElement(ordered ? "ol" : "ul");
      while (index < lines.length) {
        const item = lines[index].match(/^\s*(?:([-+*])|(\d+)[.)])\s+(.+)$/);
        if (!item || (item[2] !== undefined) !== ordered) break;
        const li = document.createElement("li");
        appendInlineMarkdown(li, item[3]);
        list.append(li);
        index += 1;
      }
      parent.append(list);
      continue;
    }

    const paragraph = [];
    while (index < lines.length && lines[index].trim()) {
      if (
        paragraph.length
        && (/^\s{0,3}#{1,4}\s/.test(lines[index])
          || /^\s*```/.test(lines[index])
          || /^\s*>\s?/.test(lines[index])
          || /^\s*(?:[-+*]|\d+[.)])\s+/.test(lines[index])
          || /^\s{0,3}(?:-{3,}|_{3,}|\*{3,})\s*$/.test(lines[index]))
      ) break;
      paragraph.push(lines[index].trim());
      index += 1;
    }
    const p = document.createElement("p");
    appendInlineMarkdown(p, paragraph.join(" "));
    parent.append(p);
  }
}

function renderAssistantMarkdown(element, text) {
  element.className = "message-text markdown-body";
  element.replaceChildren();
  const hiddenThought = /<think\b[^>]*>[\s\S]*?<\/think\s*>/gi;
  const hadHiddenThought = hiddenThought.test(text);
  const visibleText = text.replace(hiddenThought, "").trim();
  if (hadHiddenThought) {
    const details = document.createElement("details");
    details.className = "reasoning-spoiler";
    const summary = document.createElement("summary");
    summary.textContent = "Ход рассуждений";
    const notice = document.createElement("p");
    notice.textContent = "Внутренняя цепочка рассуждений не отображается; ниже приведён структурированный вывод.";
    details.append(summary, notice);
    element.append(details);
  }
  renderMarkdownBlocks(element, visibleText.replace(/\r\n?/g, "\n").split("\n"));
}

function appendGeneratedFileButton(parent, artifact) {
  const filename = typeof artifact?.filename === "string" ? artifact.filename : "";
  if (!/^generated-[a-f0-9]{32}\.docx$/.test(filename)) return;
  const button = document.createElement("button");
  button.type = "button";
  button.className = "generated-docx-button";
  button.textContent = "Скачать инструкцию (.docx)";
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      await downloadFromApi(
        `/api/files/generated/${encodeURIComponent(filename)}`,
        { cache: "no-store" },
        "instruction.docx",
      );
    } catch (error) {
      showError(error.message);
    } finally {
      button.disabled = false;
    }
  });
  parent.append(button);
}

function addMessage(role, text = "", options = {}) {
  welcome.hidden = true;
  const row = document.createElement("article");
  row.className = `message ${role}${options.error ? " error" : ""}`;
  const active = activeConversation();
  const messageIndex = Number.isInteger(options.messageIndex) ? options.messageIndex : (active ? active.messages.length : 0);
  row.dataset.messageIndex = String(messageIndex);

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
  const labelName = document.createElement("span");
  labelName.textContent = role === "user" ? "Вы" : "Ассистент";
  label.append(labelName);
  if (role === "user" && options.timestamp) {
    const time = new Date(options.timestamp);
    if (!Number.isNaN(time.getTime())) {
      const timeLabel = document.createElement("time");
      timeLabel.className = "message-time";
      timeLabel.dateTime = time.toISOString();
      timeLabel.textContent = new Intl.DateTimeFormat("ru-RU", {
        hour: "2-digit",
        minute: "2-digit",
      }).format(time);
      label.append(timeLabel);
    }
  }
  const taskStatus = document.createElement("p");
  taskStatus.className = "message-task-status";
  taskStatus.hidden = true;
  const body = document.createElement("div");
  body.className = "message-text";
  if (options.typing) {
    const indicator = document.createElement("span");
    indicator.className = "typing-indicator";
    indicator.setAttribute("aria-label", "Ассистент печатает");
    for (let i = 0; i < 3; i += 1) indicator.append(document.createElement("i"));
    body.append(indicator);
  } else {
    if (role === "assistant" && !options.error) {
      renderAssistantMarkdown(body, text);
    } else {
      body.textContent = text;
    }
  }
  content.append(label, taskStatus, body);
  if (role === "assistant" && !options.typing && !options.error) {
    appendAssistantActions(content, body, messageIndex);
  } else if (role === "user") {
    appendUserActions(content, body, messageIndex);
  }
  if (role === "user" && Array.isArray(options.attachments) && options.attachments.length) {
    const attachmentList = document.createElement("div");
    attachmentList.className = "message-attachment-list";
    for (const filename of options.attachments) {
      const attachmentName = document.createElement("span");
      attachmentName.textContent = `📎 ${filename}`;
      attachmentList.append(attachmentName);
    }
    content.append(attachmentList);
  }
  if (role === "assistant" && options.artifact) {
    appendGeneratedFileButton(content, options.artifact);
  }
  row.append(content);
  messages.append(row);
  scrollToLatest();
  return { row, body, content, taskStatus };
}

function appendUserActions(container, body, messageIndex) {
  const actions = document.createElement("div");
  actions.className = "message-actions message-actions-user";
  const edit = document.createElement("button");
  edit.type = "button"; edit.className = "message-action"; edit.textContent = "\u0418\u0437\u043c\u0435\u043d\u0438\u0442\u044c";
  edit.addEventListener("click", () => {
    const conversation = activeConversation();
    const message = conversation?.messages[messageIndex];
    if (!conversation || isSending || !message || message.role !== "user") return;
    const editor = document.createElement("textarea");
    editor.className = "message-inline-editor"; editor.value = message.content;
    editor.rows = Math.min(8, Math.max(2, editor.value.split("\n").length));
    const controls = document.createElement("div"); controls.className = "message-edit-controls";
    const save = document.createElement("button"); save.type = "button"; save.className = "message-edit-save"; save.textContent = "\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u0438 \u043e\u0442\u043f\u0440\u0430\u0432\u0438\u0442\u044c";
    const cancel = document.createElement("button"); cancel.type = "button"; cancel.className = "message-edit-cancel"; cancel.textContent = "\u041e\u0442\u043c\u0435\u043d\u0430";
    cancel.addEventListener("click", () => { editor.replaceWith(body); controls.remove(); });
    save.addEventListener("click", async () => {
      const nextText = editor.value.trim(); if (!nextText || isSending) return;
      conversation.messages = conversation.messages.slice(0, messageIndex);
      saveConversations(); restoreActiveConversation(); renderConversationList();
      await sendMessage(nextText);
    });
    controls.append(save, cancel); body.replaceWith(editor); editor.after(controls); editor.focus();
  });
  actions.append(edit); appendTruncateAction(actions, messageIndex, "\u0423\u0434\u0430\u043b\u0438\u0442\u044c \u0438 \u043f\u043e\u0441\u043b\u0435\u0434\u0443\u044e\u0449\u0438\u0435");
  container.append(actions);
}

function appendTruncateAction(container, messageIndex, label = "\u041f\u0440\u043e\u0434\u043e\u043b\u0436\u0438\u0442\u044c \u043e\u0442\u0441\u044e\u0434\u0430") {
  const button = document.createElement("button"); button.type = "button";
  button.className = "message-action"; button.textContent = label;
  button.addEventListener("click", () => {
    const conversation = activeConversation();
    if (!conversation || isSending || !Number.isInteger(messageIndex) || messageIndex < 0 || messageIndex >= conversation.messages.length) return;
    conversation.messages = conversation.messages.slice(0, messageIndex);
    saveConversations(); restoreActiveConversation(); renderConversationList(); input.focus();
  });
  container.append(button);
}

function appendAssistantActions(container, body, messageIndexOverride) {
  const actions = document.createElement("div");
  actions.className = "message-actions";
  const copy = document.createElement("button");
  copy.type = "button";
  copy.className = "message-action";
  copy.textContent = "Копировать";
  copy.setAttribute("aria-label", "Копировать ответ");
  copy.addEventListener("click", async () => {
    const text = body.innerText || body.textContent || "";
    try {
      await navigator.clipboard.writeText(text);
      copy.textContent = "Скопировано";
      window.setTimeout(() => { copy.textContent = "Копировать"; }, 1400);
    } catch {
      copy.textContent = "Не удалось скопировать";
      window.setTimeout(() => { copy.textContent = "Копировать"; }, 1800);
    }
  });
  actions.append(copy);

  const regenerate = document.createElement("button");
  regenerate.type = "button";
  regenerate.className = "message-action";
  regenerate.textContent = "Повторить";
  regenerate.setAttribute("aria-label", "Сгенерировать ответ ещё раз");
  regenerate.addEventListener("click", async () => {
    const conversation = activeConversation();
    const row = container.closest(".message");
    if (!conversation || isSending || !row || row !== messages.lastElementChild) return;
    const last = conversation.messages[conversation.messages.length - 1];
    const previous = conversation.messages[conversation.messages.length - 2];
    if (!last || last.role !== "assistant" || !previous || previous.role !== "user") return;
    const prompt = previous.content;
    conversation.messages.pop();
    saveConversations();
    row.remove();
    await sendMessage(prompt, { regenerate: true });
  });
  actions.append(regenerate);
  const row = container.closest(".message");
  const messageIndex = Number.isInteger(messageIndexOverride) ? messageIndexOverride : Number(row?.dataset.messageIndex);
  if (Number.isInteger(messageIndex)) appendTruncateAction(actions, messageIndex);
  container.append(actions);
}

function appendTaskRetryButton(container, task) {
  if (!task || !task.retry_available || !task.task_id) return;
  if (container.querySelector('[data-retry-task-id="' + task.task_id + '"]')) return;

  const button = document.createElement("button");
  button.type = "button";
  button.className = "task-retry-button";
  button.dataset.retryTaskId = task.task_id;
  const remaining = Number(task.retries_remaining);
  button.textContent = Number.isFinite(remaining) && remaining > 0
    ? "Повторить · осталось " + remaining
    : "Повторить";
  button.addEventListener("click", async () => {
    if (isSending || !chatReady) return;
    button.disabled = true;
    button.textContent = "Подготовка повтора…";
    try {
      const response = await apiFetch("/api/tasks/" + encodeURIComponent(task.task_id) + "/retry", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "Не удалось подготовить повтор.");
      await sendMessage(payload.request.prompt, {
        retryTaskId: task.task_id,
        retryRequest: payload.request,
      });
      const taskResponse = await apiFetch(
        "/api/tasks/" + encodeURIComponent(task.task_id),
        { cache: "no-store" },
      );
      const latestTask = await taskResponse.json();
      if (!taskResponse.ok) throw new Error(latestTask.error || "Не удалось проверить повторную попытку.");
      if (latestTask.retry_available) {
        button.disabled = false;
        const retries = Number(latestTask.retries_remaining);
        button.textContent = Number.isFinite(retries) && retries > 0
          ? "Повторить · осталось " + retries
          : "Повторить";
      } else {
        button.disabled = true;
        button.textContent = latestTask.status === "completed" ? "Повтор выполнен" : "Повтор недоступен";
      }
    } catch (error) {
      button.disabled = false;
      button.textContent = "Повторить";
      showError(error.message);
    }
  });
  container.append(button);
}

async function loadInterruptedTasks() {
  try {
    const response = await apiFetch("/api/tasks", { cache: "no-store" });
    const payload = await response.json();
    if (!response.ok) return;
    const records = (Array.isArray(payload.tasks) ? payload.tasks : [])
      .filter((task) => !task.parent_id && ["interrupted", "failed"].includes(task.status))
      .slice(0, 5);
    for (const task of records) {
      if (messages.querySelector('[data-retry-task-id="' + task.task_id + '"]')) continue;
      const note = task.retry_available
        ? "Предыдущая задача «" + task.title + "» была прервана или завершилась с ошибкой. Сохранённый запрос можно запустить повторно."
        : "Предыдущая задача «" + task.title + "» была прервана. " + (task.retry_block_reason || "Автоматический повтор недоступен; проверьте исходные материалы.");
      const message = addMessage("assistant", note);
      message.row.dataset.taskId = task.task_id;
      message.taskStatus.hidden = false;
      message.taskStatus.textContent = "Состояние восстановлено из локального хранилища";
      appendTaskRetryButton(message.content, task);
    }
  } catch {
    // Recovery notifications are optional; the chat remains usable without the task API.
  }
}

function appendResponseDuration(content, startedAt) {
  const duration = document.createElement("span");
  duration.className = "message-duration";
  const elapsedSeconds = (performance.now() - startedAt) / 1000;
  duration.textContent = `Ответ за ${formatMinutesSeconds(elapsedSeconds)}`;
  content.append(duration);
}

function completeAssistantResponse(
  answer,
  conversation,
  estimate,
  finalText,
  artifact = null,
) {
  if (!finalText.trim()) throw new Error("Модель завершила ответ без текста.");
  renderAssistantMarkdown(answer.body, finalText);
  if (!answer.content.querySelector(".message-actions")) {
    appendAssistantActions(answer.content, answer.body);
  }
  if (artifact) appendGeneratedFileButton(answer.content, artifact);
  saveObservedTokenSpeed(estimate, finalText, performance.now());
  appendResponseDuration(answer.content, estimate.startedAt);
  if (conversation) {
    conversation.messages.push({
      role: "assistant",
      content: finalText,
      ...(artifact ? { artifact } : {}),
    });
    saveConversations();
    renderConversationList();
  }
  scrollToLatest();
}

async function recoverCompletedTurn(turnId, signal) {
  const deadline = Date.now() + 5 * 60 * 1000;
  while (Date.now() < deadline) {
    const response = await apiFetch(`/api/turn/${encodeURIComponent(turnId)}`, {
      cache: "no-store",
      signal,
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось восстановить ответ.");
    if (payload.status === "completed" && typeof payload.answer === "string") {
      return {
        answer: payload.answer,
        artifact: payload.artifact || null,
      };
    }
    if (payload.status !== "generating") {
      throw new Error(payload.error || "Не удалось получить полный ответ.");
    }
    await new Promise((resolve) => window.setTimeout(resolve, 500));
  }
  throw new Error("Ожидание завершения ответа истекло.");
}

function appendHistory(items) {
  if (!Array.isArray(items) || items.length === 0) return;
  welcome.hidden = true;
  for (const [messageIndex, message] of items.entries()) {
    if (!message || !["user", "assistant"].includes(message.role)) continue;
    addMessage(message.role, String(message.content || ""), {
      messageIndex,
      timestamp: message.timestamp,
      artifact: message.artifact,
      attachments: message.attachments,
    });
  }
}

async function loadHistory() {
  try {
    const response = await apiFetch("/api/history", { cache: "no-store" });
    if (!response.ok) return;
    const payload = await response.json();
    appendHistory(payload.messages);
  } catch {
    // The chat can still start without restoring history.
  }
}

function readChatFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => {
      if (typeof reader.result !== "string") {
        reject(new Error(`Не удалось прочитать файл «${file.name}».`));
        return;
      }
      const separator = reader.result.indexOf(",");
      if (separator < 0) {
        reject(new Error(`Не удалось подготовить файл «${file.name}» к загрузке.`));
        return;
      }
      resolve(reader.result.slice(separator + 1));
    });
    reader.addEventListener("error", () => {
      reject(reader.error || new Error(`Не удалось прочитать файл «${file.name}».`));
    });
    reader.readAsDataURL(file);
  });
}

async function prepareChatAttachments() {
  const attachments = [];
  for (const item of selectedChatFiles) {
    try {
      if (!item.extracted) {
        item.status = "Подготовка…";
        renderChatAttachments();
        const content = await readChatFile(item.file);
        item.status = "Загрузка…";
        renderChatAttachments();
        const response = await apiUploadWithProgress(
          "/api/chat/attachment",
          JSON.stringify({ name: item.file.name, content }),
          (fraction) => {
            item.status = fraction === null
              ? "Загрузка…"
              : `Загрузка ${Math.round(fraction * 100)}%`;
            renderChatAttachments();
          },
        );
        const payload = await response.json();
        if (!response.ok) {
          throw new Error(payload.error || `Не удалось обработать файл «${item.file.name}».`);
        }
        item.extracted = payload;
      }
      attachments.push(item.extracted);
      item.status = item.extracted.truncated
        ? "Текст сокращён"
        : "Готов";
    } catch (error) {
      item.status = "Ошибка";
      renderChatAttachments();
      throw error;
    }
  }
  renderChatAttachments();
  return attachments;
}

async function sendMessage(message, retryOptions = {}) {
  if (!chatReady || isSending) return;
  hideError();
  isSending = true;
  updateSendButton();
  const sentAt = new Date().toISOString();
  const retryTaskId = retryOptions.retryTaskId || null;
  const retryRequest = retryOptions.retryRequest || null;
  const isRegeneration = retryOptions.regenerate === true;
  const sentAttachments = retryTaskId || isRegeneration ? [] : [...selectedChatFiles];
  const attachmentNames = sentAttachments.map((item) => item.file.name);
  const conversation = activeConversation();
  if (!isRegeneration) {
    addMessage("user", message, { timestamp: sentAt, attachments: attachmentNames });
    if (conversation) {
      conversation.messages.push({
        role: "user",
        content: message,
        timestamp: sentAt,
        ...(attachmentNames.length ? { attachments: attachmentNames } : {}),
      });
      saveConversations();
      renderConversationList();
    }
  }
  const answer = addMessage("assistant", "", { typing: true });
  const controller = new AbortController();
  const turnId = crypto.randomUUID();
  const estimate = createResponseEstimate(message, settingsModelSelect.value, currentMaxTokens);
  let streamOpened = false;
  let recoveringResponse = false;
  let generatedArtifact = null;
  activeAbortController = controller;
  let answerText = "";
  setStatus("generating");
  showGenerationProgress(answer, estimate);
  generationTimer = window.setInterval(() => {
    showGenerationProgress(answer, estimate);
  }, 1000);

  try {
    const attachments = retryTaskId ? [] : await prepareChatAttachments();
    const requestHistory = retryRequest
      ? retryRequest.history
      : conversation
        ? conversation.messages.map(({ role, content }) => ({ role, content }))
        : [];
    const response = await apiFetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        attachments,
        turn_id: turnId,
        history: requestHistory,
        agent_id: retryRequest?.agent_id || "auto",
        ...(retryTaskId ? { resume_task_id: retryTaskId } : {}),
        deep_thinking: false,
        show_reasoning_summary: false,
      }),
      signal: controller.signal,
    });
    if (!response.ok) {
      const payload = await response.json().catch(() => ({}));
      throw new Error(payload.error || `Ошибка запроса (${response.status}).`);
    }
    if (!response.body) throw new Error("Браузер не поддерживает потоковый ответ.");
    if (sentAttachments.length) {
      selectedChatFiles = [];
      renderChatAttachments();
    }
    streamOpened = true;

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finished = false;
    let receivedDone = false;
    let receivedError = false;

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
          receivedError = true;
          answer.row.classList.add("error");
          answer.body.textContent = event.error;
          showError(`Не удалось получить полный ответ: ${event.error}`);
          finished = true;
          break;
        } else if (event.type === "done") {
          receivedDone = true;
          if (event.status && event.status !== "completed") {
            receivedError = true;
            const wasCancelled = event.status === "cancelled";
            const message = event.error || (
              wasCancelled ? "Ответ остановлен." : "Ответ завершился с ошибкой."
            );
            answer.row.classList.add(wasCancelled ? "cancelled" : "error");
            answer.body.textContent = message;
            if (!wasCancelled) showError(`Не удалось получить полный ответ: ${message}`);
          }
          finished = true;
          break;
        } else if (event.type === "task") {
          const specialistNames = {
            consultant: "консультант",
            writer: "документалист",
            analyst: "аналитик",
          };
          const specialistName = specialistNames[event.specialist_id] || "помощник";
          const prefix = event.parent_id
            ? "Подзадача · " + specialistName + ": "
            : specialistName + ": ";
          const progress = Number.isFinite(Number(event.progress))
            ? " · " + event.progress + "%"
            : "";
          answer.taskStatus.hidden = false;
          answer.taskStatus.textContent = prefix + (event.stage || "Выполняется") + progress;
          if (event.retry_available) appendTaskRetryButton(answer.content, event);
          else if (event.retry_block_reason && ["failed", "interrupted"].includes(event.status)) {
            answer.taskStatus.textContent += " · " + event.retry_block_reason;
          }
        } else if (event.type === "file") {
          generatedArtifact = {
            filename: event.filename,
            url: event.url,
          };
        } else if (event.type === "artifact_error") {
          showError(event.error || "Не удалось создать файл DOCX.");
        }
      }
      if (done) break;
    }
    if (!receivedError) {
      if (!receivedDone || !answerText.trim()) {
        recoveringResponse = true;
        const recoveredTurn = await recoverCompletedTurn(turnId, controller.signal);
        answerText = recoveredTurn.answer;
        generatedArtifact = recoveredTurn.artifact;
      }
      estimate.outputText = answerText;
      completeAssistantResponse(
        answer,
        conversation,
        estimate,
        answerText,
        generatedArtifact,
      );
    }
  } catch (error) {
    if (error.name === "AbortError") {
      answer.row.classList.add("cancelled");
      answer.body.textContent = answerText
        ? `${answerText}\n\nОтвет остановлен.`
        : "Ответ остановлен.";
    } else if (streamOpened && !recoveringResponse) {
      try {
        const recoveredTurn = await recoverCompletedTurn(turnId, controller.signal);
        estimate.outputText = recoveredTurn.answer;
        completeAssistantResponse(
          answer,
          conversation,
          estimate,
          recoveredTurn.answer,
          recoveredTurn.artifact,
        );
      } catch (recoveryError) {
        answer.row.classList.add("error");
        answer.body.textContent = `Не удалось получить полный ответ: ${recoveryError.message}`;
        showError(answer.body.textContent);
      }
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
    const response = await apiFetch("/api/stop", { method: "POST" });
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

attachFileButton.addEventListener("click", () => {
  if (!isSending) chatFileInput.click();
});

chatFileInput.addEventListener("change", () => {
  addChatFiles(Array.from(chatFileInput.files || []));
  chatFileInput.value = "";
});

input.addEventListener("paste", (event) => {
  const files = Array.from(event.clipboardData?.items || [])
    .filter((item) => item.kind === "file")
    .map((item) => item.getAsFile())
    .filter(Boolean);
  if (files.length) {
    event.preventDefault();
    addChatFiles(files);
  }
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
  if (!message) {
    if (selectedChatFiles.length) showError("Добавьте вопрос к прикреплённым файлам.");
    return;
  }
  if (!chatReady || isSending) return;
  input.value = "";
  input.style.height = "auto";
  updateSendButton();
  sendMessage(message);
});

function setSettingsError(message) {
  settingsFormError.textContent = message;
  settingsFormError.hidden = !message;
}

function updateTemperatureLabel() {
  settingsTemperatureValue.value = Number(settingsTemperature.value).toFixed(2);
}

function updateGpuControls() {
  settingsGpuField.hidden = settingsDeviceMode.value !== "gpu";
}

async function activateSettingsTab(tab = "general") {
  const valid = ["general", "model", "generation", "interface", "tools", "monitoring", "about"];
  if (!valid.includes(tab)) tab = "general";
  for (const button of settingsDialog.querySelectorAll("[data-settings-tab]")) {
    button.classList.toggle("active", button.dataset.settingsTab === tab);
    button.setAttribute("aria-current", button.dataset.settingsTab === tab ? "page" : "false");
  }
  for (const panel of settingsDialog.querySelectorAll("[data-settings-panel]")) {
    panel.hidden = panel.dataset.settingsPanel !== tab;
  }
  const monitoring = tab === "monitoring";
  settingsForm.hidden = monitoring;
  resourceDialog.hidden = !monitoring;
  const titles = {general:"Общие",model:"Модель",generation:"Генерация",interface:"Интерфейс",tools:"Инструменты",monitoring:"Мониторинг",about:"О приложении"};
  const eyebrow = settingsDialog.querySelector(".settings-heading .knowledge-dialog-eyebrow");
  if (eyebrow) eyebrow.textContent = "НАСТРОЙКИ · " + titles[tab].toLocaleUpperCase("ru");
  if (monitoring) renderResourceDialog();
}

function initializeSettingsTabs() {
  const heading = settingsForm.querySelector(".settings-heading");
  const closeButton = settingsForm.querySelector("#settings-close");
  if (closeButton) settingsDialog.querySelector(".settings-main").prepend(closeButton);
  const panel = (name) => {
    const node = document.createElement("section");
    node.className = "settings-tab-panel";
    node.dataset.settingsPanel = name;
    settingsForm.insertBefore(node, heading.nextSibling);
    return node;
  };
  const general = panel("general");
  const model = panel("model");
  const generation = panel("generation");
  const interfacePanel = panel("interface");
  const tools = panel("tools");
  const about = panel("about");
  const intro = document.createElement("p"); intro.className = "settings-tab-description"; intro.textContent = "Управляйте локальной моделью, внешним видом и инструментами LocalAIDesk в одном месте."; general.append(intro);
  const theme = document.createElement("button"); theme.type = "button"; theme.className = "knowledge-toggle settings-theme-action"; theme.textContent = "Переключить светлую / тёмную тему"; theme.addEventListener("click", () => railTheme.click()); interfacePanel.append(theme);
  const toolText = document.createElement("p"); toolText.className = "settings-tab-description"; toolText.textContent = "Управление локальными источниками и документами."; tools.append(toolText);
  const knowledgeAction = document.createElement("button"); knowledgeAction.type = "button"; knowledgeAction.className = "knowledge-toggle settings-tool-action"; knowledgeAction.textContent = "Открыть базу знаний"; knowledgeAction.addEventListener("click", () => { settingsDialog.close(); knowledgeDatabaseDialog.showModal(); }); tools.append(knowledgeAction);
  const regulatoryAction = document.createElement("button"); regulatoryAction.type = "button"; regulatoryAction.className = "knowledge-toggle settings-tool-action"; regulatoryAction.textContent = "Открыть нормативную базу"; regulatoryAction.addEventListener("click", () => { settingsDialog.close(); document.querySelector("#regulatory-open").click(); }); tools.append(regulatoryAction);
  const aboutText = document.createElement("p"); aboutText.className = "settings-tab-description"; aboutText.textContent = "LocalAIDesk — локальный ИИ-помощник. Модель и документы обрабатываются на вашем компьютере."; about.append(aboutText);
  const move = (selector, target) => { const node = settingsForm.querySelector(selector); if (node) target.append(node); };
  move('label[for="settings-model"]', model); move("#settings-model", model); move("#prompt-edit-button", model); move("#settings-prompt-field", model);
  move('label[for="settings-temperature"]', generation); move("#settings-temperature", generation); move(".settings-number-grid", generation);
  move(".settings-section-label", generation); move('label[for="settings-device-mode"]', generation); move("#settings-device-mode", generation); move("#settings-gpu-field", generation);
  for (const button of settingsDialog.querySelectorAll("[data-settings-tab]")) button.addEventListener("click", () => activateSettingsTab(button.dataset.settingsTab));
  activateSettingsTab("general");
}

initializeSettingsTabs();

async function openSettings() {
  setSettingsError("");
  try {
    const response = await apiFetch("/api/settings", { cache: "no-store" });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось загрузить настройки.");

    renderModelOptions(payload.models || [], payload.model || "");
    settingsContextSize.value = String(payload.context_size);
    settingsMaxTokens.value = String(payload.max_tokens);
    settingsThreads.value = String(payload.threads);
    settingsTemperature.value = String(payload.temperature);
    settingsSystemPrompt.value = payload.system_prompt || "";
    updateTemperatureLabel();

    settingsGpuDevice.replaceChildren();
    for (const device of payload.devices || []) {
      const option = document.createElement("option");
      option.value = device.id;
      const total = Number(device.memory_total_mb);
      const free = Number(device.memory_free_mb);
      const vram = total > 0
        ? ` · VRAM ${(free / 1024).toFixed(1)}/${(total / 1024).toFixed(1)} ГБ`
        : " · VRAM неизвестна";
      option.textContent = `${device.name}${vram}`;
      settingsGpuDevice.append(option);
    }
    const gpuOption = settingsDeviceMode.querySelector('option[value="gpu"]');
    gpuOption.disabled = settingsGpuDevice.options.length === 0;
    settingsDeviceInfo.textContent = settingsGpuDevice.options.length
      ? "Список включает только устройства, доступные текущей сборке llama.cpp."
      : "GPU недоступна в текущей сборке llama.cpp. Используйте AUTO или CPU.";
    settingsDeviceMode.value = payload.device_mode || "auto";
    if (settingsDeviceMode.value === "gpu" && !settingsGpuDevice.options.length) {
      settingsDeviceMode.value = "auto";
    }
    if (payload.device_id && Array.from(settingsGpuDevice.options).some((item) => item.value === payload.device_id)) {
      settingsGpuDevice.value = payload.device_id;
    }
    updateGpuControls();
    settingsDialog.showModal();
  } catch (error) {
    showError(error.message);
  }
}

settingsButton.addEventListener("click", openSettings);
selectModelButton.addEventListener("click", openModelPicker);
modelPickerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!modelPickerSelection || isSelectingModel) return;
  isSelectingModel = true;
  modelPickerStart.disabled = true;
  modelPickerStart.textContent = "Запуск…";
  modelPickerError.hidden = true;
  try {
    const response = await apiFetch("/api/model", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: modelPickerSelection }),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось запустить модель.");
    modelPickerDialog.close();
    hideError();
    await refreshStatus();
  } catch (error) {
    modelPickerError.textContent = error.message;
    modelPickerError.hidden = false;
  } finally {
    isSelectingModel = false;
    modelPickerStart.textContent = "Загрузить модель";
    renderModelPicker();
  }
});
settingsTemperature.addEventListener("input", updateTemperatureLabel);
settingsDeviceMode.addEventListener("change", updateGpuControls);
const settingsInfoButtons = document.querySelectorAll(".settings-info-button");

function closeSettingsTooltips() {
  for (const button of settingsInfoButtons) {
    const tooltip = document.getElementById(button.getAttribute("aria-describedby"));
    if (tooltip?.matches(":popover-open")) tooltip.hidePopover();
  }
}

for (const button of settingsInfoButtons) {
  const tooltip = document.getElementById(button.getAttribute("aria-describedby"));
  if (!tooltip || typeof tooltip.showPopover !== "function") continue;

  const showTooltip = () => {
    if (!settingsDialog.open) return;
    if (!tooltip.matches(":popover-open")) tooltip.showPopover();
    const trigger = button.getBoundingClientRect();
    const popup = tooltip.getBoundingClientRect();
    const left = Math.min(
      Math.max(8, trigger.left),
      Math.max(8, window.innerWidth - popup.width - 8),
    );
    const above = trigger.top - popup.height - 8;
    const top = above >= 8
      ? above
      : Math.min(trigger.bottom + 8, window.innerHeight - popup.height - 8);
    tooltip.style.left = `${left}px`;
    tooltip.style.top = `${Math.max(8, top)}px`;
  };
  const hideTooltip = () => {
    if (button.matches(":hover, :focus-visible")) return;
    if (tooltip.matches(":popover-open")) tooltip.hidePopover();
  };

  button.addEventListener("pointerenter", showTooltip);
  button.addEventListener("pointerleave", hideTooltip);
  button.addEventListener("focus", showTooltip);
  button.addEventListener("blur", hideTooltip);
}

settingsDialog.addEventListener("close", closeSettingsTooltips);
settingsDialog.addEventListener("scroll", closeSettingsTooltips, { passive: true });
document.querySelector("#prompt-edit-button").addEventListener("click", (event) => {
  const button = event.currentTarget;
  const expanded = button.getAttribute("aria-expanded") === "true";
  button.setAttribute("aria-expanded", String(!expanded));
  button.textContent = expanded ? "Редактировать промпт" : "Скрыть промпт";
  settingsPromptField.hidden = expanded;
});
promptDefaultButton.addEventListener("click", async () => {
  promptDefaultButton.disabled = true;
  setSettingsError("");
  try {
    const response = await apiFetch("/api/settings/default-prompt", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось восстановить промпт.");
    settingsSystemPrompt.value = payload.system_prompt;
  } catch (error) {
    setSettingsError(error.message);
  } finally {
    promptDefaultButton.disabled = false;
  }
});
document.querySelector("#settings-close").addEventListener("click", () => settingsDialog.close());
document.querySelector("#settings-cancel").addEventListener("click", () => settingsDialog.close());
settingsForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  setSettingsError("");
  isChangingModel = true;
  settingsSaveButton.disabled = true;
  try {
    const contextSize = Number(settingsContextSize.value);
    const response = await apiFetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model: settingsModelSelect.value,
        context_size: contextSize,
        max_tokens: Number(settingsMaxTokens.value),
        threads: Number(settingsThreads.value),
        temperature: Number(settingsTemperature.value),
        system_prompt: settingsSystemPrompt.value,
        device_mode: settingsDeviceMode.value,
        device_id: settingsDeviceMode.value === "gpu" ? settingsGpuDevice.value : null,
      }),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось сохранить настройки.");
    settingsDialog.close();
    hideError();
    await refreshStatus();
  } catch (error) {
    setSettingsError(error.message);
  } finally {
    isChangingModel = false;
    settingsSaveButton.disabled = false;
  }
});

document.querySelectorAll("[data-prompt]").forEach((button) => {
  button.addEventListener("click", () => {
    input.value = button.dataset.prompt || "";
    input.dispatchEvent(new Event("input"));
    if (chatReady) form.requestSubmit();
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

function formatKnowledgeCount(count) {
  const lastTwo = count % 100;
  const last = count % 10;
  const word = lastTwo >= 11 && lastTwo <= 14
    ? "файлов"
    : last === 1
      ? "файл"
      : last >= 2 && last <= 4
        ? "файла"
        : "файлов";
  return `${count} ${word}`;
}

function formatKnowledgeDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("ru-RU", {
    dateStyle: "short",
    timeStyle: "short",
  }).format(date);
}

function updateKnowledgeStats() {
  const content = knowledgeContent.value;
  knowledgeCharacterCount.value = String(Array.from(content).length);
  knowledgeExpectedSize.value = formatKnowledgeSize(new TextEncoder().encode(content).length);
}

function updateKnowledgeUploadProgress(message, fraction = null) {
  knowledgeUploadProgress.hidden = !message;
  knowledgeUploadStatus.textContent = message;
  if (fraction === null) {
    knowledgeUploadMeter.removeAttribute("value");
  } else {
    knowledgeUploadMeter.value = Math.max(0, Math.min(100, fraction * 100));
  }
}

function setKnowledgeDatabaseError(message) {
  knowledgeDatabaseError.textContent = message;
  knowledgeDatabaseError.hidden = !message;
}

async function openKnowledgeEditor(documentInfo = null) {
  knowledgeForm.reset();
  selectedKnowledgeFile = null;
  knowledgeName.readOnly = false;
  knowledgeSubmitButton.textContent = "Сохранить";
  knowledgeSubmitButton.disabled = false;
  knowledgeCloseButton.disabled = false;
  knowledgeCancelButton.disabled = false;
  updateKnowledgeUploadProgress("", 0);
  knowledgeFormError.textContent = "";
  knowledgeFormError.hidden = true;
  editingKnowledgeName = null;
  knowledgeUpload.disabled = Boolean(documentInfo);
  knowledgeSavedSize.value = "—";
  knowledgeDialogTitle.textContent = documentInfo ? "Редактировать базу" : "Новая база";
  knowledgeEditHint.textContent = documentInfo && ["DOCX", "XLSX"].includes(documentInfo.type)
    ? "Изменения сохраняются в текстовом индексе; скачиваемый оригинал DOCX/XLSX остается без изменений."
    : "Изменения сохраняются в текстовом файле базы.";

  if (documentInfo) {
    try {
      const response = await apiFetch("/api/knowledge/read", {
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
  knowledgeAddButton.setAttribute("aria-expanded", "true");
}

function visibleKnowledgeDocuments() {
  const query = knowledgeSearch.value.trim().toLocaleLowerCase("ru-RU");
  const type = knowledgeTypeFilter.value;
  const visible = knowledgeDocuments.filter((documentInfo) => {
    const name = String(documentInfo.display_name || documentInfo.name).toLocaleLowerCase("ru-RU");
    return (!query || name.includes(query))
      && (type === "all" || documentInfo.type === type);
  });
  const comparators = {
    "name-asc": (left, right) => String(left.display_name).localeCompare(String(right.display_name), "ru"),
    "name-desc": (left, right) => String(right.display_name).localeCompare(String(left.display_name), "ru"),
    "date-desc": (left, right) => Date.parse(right.added_at) - Date.parse(left.added_at),
    "date-asc": (left, right) => Date.parse(left.added_at) - Date.parse(right.added_at),
    "size-desc": (left, right) => right.bytes - left.bytes,
    "size-asc": (left, right) => left.bytes - right.bytes,
  };
  visible.sort(comparators[knowledgeSort.value] || comparators["name-asc"]);
  return visible;
}

function renderKnowledgeSelection(visibleDocuments = visibleKnowledgeDocuments()) {
  const selectedCount = selectedKnowledgeNames.size;
  knowledgeSelectionCount.textContent = `Выбрано: ${selectedCount}`;
  knowledgeDownloadSelectedButton.disabled = selectedCount === 0;
  const selectedVisible = visibleDocuments.filter((documentInfo) => (
    selectedKnowledgeNames.has(documentInfo.name)
  )).length;
  knowledgeSelectAll.checked = visibleDocuments.length > 0
    && selectedVisible === visibleDocuments.length;
  knowledgeSelectAll.indeterminate = selectedVisible > 0
    && selectedVisible < visibleDocuments.length;
}

function renderKnowledgeList() {
  const visibleDocuments = visibleKnowledgeDocuments();
  knowledgeList.replaceChildren();
  knowledgeEmptyState.hidden = visibleDocuments.length > 0;

  for (const documentInfo of visibleDocuments) {
    const row = document.createElement("tr");
    const selectionCell = document.createElement("td");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.className = "knowledge-row-checkbox";
    checkbox.checked = selectedKnowledgeNames.has(documentInfo.name);
    checkbox.setAttribute("aria-label", `Выбрать ${documentInfo.display_name}`);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) selectedKnowledgeNames.add(documentInfo.name);
      else selectedKnowledgeNames.delete(documentInfo.name);
      renderKnowledgeSelection(visibleDocuments);
    });
    selectionCell.append(checkbox);

    const nameCell = document.createElement("td");
    nameCell.className = "knowledge-table-name";
    const name = document.createElement("strong");
    name.textContent = documentInfo.display_name || documentInfo.name;
    const sizeDetails = document.createElement("small");
    sizeDetails.textContent = documentInfo.source_bytes !== documentInfo.indexed_bytes
      ? `Оригинал ${formatKnowledgeSize(documentInfo.source_bytes)} · индекс ${formatKnowledgeSize(documentInfo.indexed_bytes)}`
      : "Файл и индекс";
    nameCell.append(name, sizeDetails);

    const typeCell = document.createElement("td");
    const typeBadge = document.createElement("span");
    typeBadge.className = "knowledge-type-badge";
    typeBadge.textContent = documentInfo.type || "—";
    typeCell.append(typeBadge);

    const sizeCell = document.createElement("td");
    sizeCell.textContent = formatKnowledgeSize(documentInfo.bytes);
    sizeCell.className = "knowledge-table-size";

    const dateCell = document.createElement("td");
    const date = document.createElement("time");
    date.dateTime = documentInfo.added_at || "";
    date.textContent = formatKnowledgeDate(documentInfo.added_at);
    dateCell.append(date);

    const actionsCell = document.createElement("td");
    actionsCell.className = "knowledge-table-actions";
    const edit = document.createElement("button");
    edit.type = "button";
    edit.className = "knowledge-edit";
    edit.title = "Редактировать данные";
    edit.setAttribute("aria-label", `Редактировать ${documentInfo.display_name}`);
    edit.textContent = "✎";
    edit.addEventListener("click", () => openKnowledgeEditor(documentInfo));

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "knowledge-delete";
    remove.title = "Удалить файл";
    remove.setAttribute("aria-label", `Удалить ${documentInfo.display_name}`);
    remove.textContent = "×";
    remove.addEventListener("click", () => {
      pendingKnowledgeDeleteName = documentInfo.name;
      knowledgeDeleteName.textContent = documentInfo.display_name || documentInfo.name;
      knowledgeDeleteDialog.showModal();
    });
    actionsCell.append(edit, remove);
    row.append(selectionCell, nameCell, typeCell, sizeCell, dateCell, actionsCell);
    knowledgeList.append(row);
  }
  renderKnowledgeSelection(visibleDocuments);
}

function renderKnowledgeTypeFilter() {
  const selectedType = knowledgeTypeFilter.value;
  const types = [...new Set(knowledgeDocuments.map((documentInfo) => documentInfo.type).filter(Boolean))]
    .sort((left, right) => left.localeCompare(right, "ru"));
  knowledgeTypeFilter.replaceChildren(new Option("Все типы", "all"));
  for (const type of types) knowledgeTypeFilter.add(new Option(type, type));
  knowledgeTypeFilter.value = types.includes(selectedType) ? selectedType : "all";
}

async function loadKnowledge() {
  try {
    const response = await apiFetch("/api/knowledge", { cache: "no-store" });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Не удалось загрузить базу знаний.");
    knowledgeDocuments = Array.isArray(payload.documents) ? payload.documents : [];
    const storedNames = new Set(knowledgeDocuments.map((documentInfo) => documentInfo.name));
    for (const selectedName of selectedKnowledgeNames) {
      if (!storedNames.has(selectedName)) selectedKnowledgeNames.delete(selectedName);
    }
    const totalFiles = Number.isInteger(payload.total_files) ? payload.total_files : knowledgeDocuments.length;
    const totalBytes = Number.isFinite(payload.total_bytes)
      ? payload.total_bytes
      : knowledgeDocuments.reduce((total, documentInfo) => total + documentInfo.bytes, 0);
    knowledgeTotalCount.textContent = formatKnowledgeCount(totalFile