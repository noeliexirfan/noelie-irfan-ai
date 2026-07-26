(function () {
  "use strict";

  const serverData = JSON.parse(document.getElementById("serverData").textContent);
  let state = {
    activeChatId: serverData.activeChatId,
    providerModels: serverData.providerModels,
    availableProviders: serverData.availableProviders,
    settings: serverData.settings,
    isStreaming: false,
    abortController: null,
    pendingAttachment: null,
    theme: serverData.settings.theme || "dark",
  };

  // ---------- DOM refs ----------
  const $ = (id) => document.getElementById(id);
  const sidebar = $("sidebar");
  const messagesArea = $("messagesArea");
  const messagesList = $("messagesList");
  const emptyState = $("emptyState");
  const messageInput = $("messageInput");
  const sendBtn = $("sendBtn");
  const stopBtn = $("stopBtn");
  const providerSelect = $("providerSelect");
  const modelSelect = $("modelSelect");
  const chatList = $("chatList");
  const attachmentPreview = $("attachmentPreview");

  document.documentElement.setAttribute("data-theme", state.theme);
  document.body.setAttribute("data-theme", state.theme);

  // ---------- Toasts ----------
  function toast(message, type = "success") {
    const container = $("toastContainer");
    const el = document.createElement("div");
    el.className = `toast toast-${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.3s ease";
      setTimeout(() => el.remove(), 300);
    }, 3500);
  }

  // ---------- Sidebar ----------
  $("closeSidebarBtn").addEventListener("click", () => {
    sidebar.classList.add("collapsed");
    $("openSidebarBtn").classList.remove("hidden");
  });
  $("openSidebarBtn").addEventListener("click", () => {
    sidebar.classList.remove("collapsed");
    $("openSidebarBtn").classList.add("hidden");
  });

  if (window.innerWidth <= 860) {
    sidebar.classList.add("collapsed");
    $("openSidebarBtn").classList.remove("hidden");
  }

  // ---------- User menu ----------
  const userMenuTrigger = $("userMenuTrigger");
  const userMenuDropdown = $("userMenuDropdown");
  userMenuTrigger.addEventListener("click", (e) => {
    e.stopPropagation();
    userMenuDropdown.classList.toggle("open");
  });
  document.addEventListener("click", (e) => {
    if (!userMenuDropdown.contains(e.target) && e.target !== userMenuTrigger) {
      userMenuDropdown.classList.remove("open");
    }
  });

  // ---------- Model selectors ----------
  function populateModelSelect(selectEl, provider) {
    selectEl.innerHTML = "";
    const models = state.providerModels[provider] || [];
    models.forEach((m) => {
      const opt = document.createElement("option");
      opt.value = m.id;
      opt.textContent = m.label;
      selectEl.appendChild(opt);
    });
  }

  function initProviderModelSelectors() {
    let provider = state.settings.provider;
    if (state.availableProviders.length && !state.availableProviders.includes(provider)) {
      provider = state.availableProviders[0];
    }
    providerSelect.value = provider;
    populateModelSelect(modelSelect, provider);
    if (state.settings.model && Array.from(modelSelect.options).some(o => o.value === state.settings.model)) {
      modelSelect.value = state.settings.model;
    }
  }
  initProviderModelSelectors();

  providerSelect.addEventListener("change", () => {
    populateModelSelect(modelSelect, providerSelect.value);
  });

  // ---------- Markdown rendering ----------
  marked.setOptions({
    breaks: true,
    gfm: true,
  });

  function renderMarkdown(text) {
    const raw = marked.parse(text || "");
    return DOMPurify.sanitize(raw, { ADD_ATTR: ["target"] });
  }

  function enhanceCodeBlocks(container) {
    container.querySelectorAll("pre code").forEach((block) => {
      if (block.dataset.enhanced) return;
      block.dataset.enhanced = "1";
      try {
        hljs.highlightElement(block);
      } catch (e) { /* ignore */ }

      const pre = block.parentElement;
      const wrap = document.createElement("div");
      wrap.className = "code-block-wrap";
      const langMatch = block.className.match(/language-(\w+)/);
      const lang = langMatch ? langMatch[1] : "text";

      const header = document.createElement("div");
      header.className = "code-block-header";
      header.innerHTML = `<span>${lang}</span>`;
      const copyBtn = document.createElement("button");
      copyBtn.className = "copy-code-btn";
      copyBtn.textContent = "Copy";
      copyBtn.addEventListener("click", () => {
        navigator.clipboard.writeText(block.textContent).then(() => {
          copyBtn.textContent = "Copied!";
          setTimeout(() => (copyBtn.textContent = "Copy"), 1500);
        });
      });
      header.appendChild(copyBtn);

      pre.parentNode.insertBefore(wrap, pre);
      wrap.appendChild(header);
      wrap.appendChild(pre);
    });
  }

  // ---------- Message rendering ----------
  function createMessageRow(role, content, opts = {}) {
    const row = document.createElement("div");
    row.className = `msg-row ${role}`;
    if (opts.id) row.dataset.messageId = opts.id;

    const avatar = document.createElement("div");
    avatar.className = "msg-avatar";
    avatar.textContent = role === "user" ? "🧑" : "✨";

    const wrap = document.createElement("div");
    wrap.className = "msg-content-wrap";

    const label = document.createElement("div");
    label.className = "msg-role-label";
    label.textContent = role === "user" ? "You" : "Assistant";

    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";
    bubble.innerHTML = renderMarkdown(content);

    wrap.appendChild(label);
    wrap.appendChild(bubble);

    if (role === "assistant") {
      const actions = document.createElement("div");
      actions.className = "msg-actions";
      actions.innerHTML = `
        <button class="msg-action-btn copy-msg-btn">📋 Copy</button>
        <button class="msg-action-btn regen-msg-btn">🔄 Regenerate</button>
        <button class="msg-action-btn speak-msg-btn">🔊 Listen</button>
      `;
      wrap.appendChild(actions);

      actions.querySelector(".copy-msg-btn").addEventListener("click", () => {
        navigator.clipboard.writeText(bubble.dataset.raw || bubble.textContent);
        toast("Copied to clipboard");
      });
      actions.querySelector(".regen-msg-btn").addEventListener("click", () => regenerateLast());
      actions.querySelector(".speak-msg-btn").addEventListener("click", () => {
        speakText(bubble.dataset.raw || bubble.textContent);
      });
    }

    bubble.dataset.raw = content;

    row.appendChild(avatar);
    row.appendChild(wrap);
    return { row, bubble };
  }

  const EMOTION_BADGES = {
    happy: { emoji: "😊", label: "sensed you're happy" },
    excited: { emoji: "🎉", label: "sensed some excitement" },
    sad: { emoji: "💙", label: "here for you" },
    angry: { emoji: "😤", label: "hearing your frustration" },
    frustrated: { emoji: "😅", label: "sensed some frustration" },
    nervous: { emoji: "🤍", label: "sensed some worry" },
    grateful: { emoji: "🙏", label: "" },
    confused: { emoji: "🤔", label: "let's clarify" },
    curious: { emoji: "✨", label: "" },
  };

  function showEmotionBadge(row, emotion) {
    const info = EMOTION_BADGES[emotion];
    if (!info) return;
    const label = row.querySelector(".msg-role-label");
    if (!label || label.dataset.badgeAdded) return;
    label.dataset.badgeAdded = "1";
    const badge = document.createElement("span");
    badge.className = "emotion-badge";
    badge.title = "A rough guess at your tone — only used to adjust how I respond, not stored as a real read on how you feel.";
    badge.textContent = info.label ? ` ${info.emoji} ${info.label}` : ` ${info.emoji}`;
    label.appendChild(badge);
  }

  function scrollToBottom() {
    messagesArea.scrollTop = messagesArea.scrollHeight;
  }

  function showEmptyState(show) {
    emptyState.classList.toggle("hidden", !show);
    messagesList.classList.toggle("hidden", show);
  }

  // ---------- Loading a chat ----------
  function renderSkeletonRows() {
    showEmptyState(false);
    messagesList.innerHTML = "";
    const widths = [["w-70", "w-40"], ["w-90", "w-70", "w-40"]];
    widths.forEach((lines) => {
      const row = document.createElement("div");
      row.className = "msg-skeleton-row";
      const avatar = document.createElement("div");
      avatar.className = "skeleton skeleton-avatar";
      const linesWrap = document.createElement("div");
      linesWrap.className = "skeleton-lines";
      lines.forEach((w) => {
        const line = document.createElement("div");
        line.className = `skeleton skeleton-line ${w}`;
        linesWrap.appendChild(line);
      });
      row.appendChild(avatar);
      row.appendChild(linesWrap);
      messagesList.appendChild(row);
    });
  }

  async function loadChat(chatId) {
    if (!chatId) {
      showEmptyState(true);
      messagesList.innerHTML = "";
      state.activeChatId = null;
      history.replaceState(null, "", "/chat");
      updateActiveChatItem(null);
      return;
    }
    renderSkeletonRows();
    try {
      const res = await fetch(`/api/chats/${chatId}`);
      if (!res.ok) throw new Error("Failed to load chat");
      const data = await res.json();

      state.activeChatId = chatId;
      providerSelect.value = state.availableProviders.includes(data.chat.provider) ? data.chat.provider : providerSelect.value;
      populateModelSelect(modelSelect, providerSelect.value);
      if (Array.from(modelSelect.options).some(o => o.value === data.chat.model)) {
        modelSelect.value = data.chat.model;
      }

      messagesList.innerHTML = "";
      if (data.messages.length === 0) {
        showEmptyState(true);
      } else {
        showEmptyState(false);
        data.messages.forEach((m) => {
          const { row, bubble } = createMessageRow(m.role, m.content, { id: m.id });
          messagesList.appendChild(row);
          enhanceCodeBlocks(bubble);
        });
      }
      history.replaceState(null, "", `/chat/${chatId}`);
      updateActiveChatItem(chatId);
      scrollToBottom();
    } catch (e) {
      messagesList.innerHTML = "";
      toast("Could not load chat", "error");
    }
  }

  function updateActiveChatItem(chatId) {
    document.querySelectorAll(".chat-item").forEach((el) => {
      el.classList.toggle("active", Number(el.dataset.chatId) === Number(chatId));
    });
  }

  // ---------- Sidebar chat list interactions ----------
  chatList.addEventListener("click", (e) => {
    const item = e.target.closest(".chat-item");
    if (!item) return;
    const chatId = item.dataset.chatId;

    if (e.target.closest(".rename-btn")) {
      openRenameModal(chatId, item.querySelector(".chat-item-title").textContent);
      return;
    }
    if (e.target.closest(".delete-btn")) {
      openDeleteModal(chatId);
      return;
    }
    loadChat(chatId);
    if (window.innerWidth <= 860) {
      sidebar.classList.add("collapsed");
      $("openSidebarBtn").classList.remove("hidden");
    }
  });

  // ---------- New chat ----------
  $("newChatBtn").addEventListener("click", async () => {
    try {
      const res = await fetch("/api/chats", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ provider: providerSelect.value, model: modelSelect.value }),
      });
      const data = await res.json();
      const chat = data.chat;

      const item = document.createElement("div");
      item.className = "chat-item active";
      item.dataset.chatId = chat.id;
      item.innerHTML = `
        <span class="chat-item-icon">💬</span>
        <span class="chat-item-title">${chat.title}</span>
        <div class="chat-item-actions">
          <button class="chat-action-btn rename-btn" title="Rename">✎</button>
          <button class="chat-action-btn delete-btn" title="Delete">🗑</button>
        </div>`;
      chatList.insertBefore(item, chatList.firstChild);
      updateActiveChatItem(chat.id);

      state.activeChatId = chat.id;
      messagesList.innerHTML = "";
      showEmptyState(true);
      history.replaceState(null, "", `/chat/${chat.id}`);
      messageInput.focus();
    } catch (e) {
      toast("Could not create new chat", "error");
    }
  });

  // ---------- Search ----------
  let searchTimeout;
  $("searchChats").addEventListener("input", (e) => {
    clearTimeout(searchTimeout);
    const q = e.target.value.trim();
    searchTimeout = setTimeout(async () => {
      const res = await fetch(`/api/chats?q=${encodeURIComponent(q)}`);
      const data = await res.json();
      chatList.innerHTML = "";
      data.chats.forEach((chat) => {
        const item = document.createElement("div");
        item.className = "chat-item" + (Number(chat.id) === Number(state.activeChatId) ? " active" : "");
        item.dataset.chatId = chat.id;
        item.innerHTML = `
          <span class="chat-item-icon">💬</span>
          <span class="chat-item-title">${escapeHtml(chat.title)}</span>
          <div class="chat-item-actions">
            <button class="chat-action-btn rename-btn" title="Rename">✎</button>
            <button class="chat-action-btn delete-btn" title="Delete">🗑</button>
          </div>`;
        chatList.appendChild(item);
      });
    }, 300);
  });

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  const PROVIDER_ERROR_COPY = {
    auth: { icon: "🔑", title: "Provider not configured correctly" },
    quota: { icon: "⏳", title: "Rate limit or quota reached" },
    config: { icon: "⚙️", title: "Provider unavailable" },
    unknown: { icon: "⚠️", title: "Something went wrong" },
  };

  function renderProviderErrorCard(message, errorType) {
    const copy = PROVIDER_ERROR_COPY[errorType] || PROVIDER_ERROR_COPY.unknown;
    return `
      <div class="provider-error-card">
        <div class="provider-error-icon">${copy.icon}</div>
        <div class="provider-error-body">
          <div class="provider-error-title">${copy.title}</div>
          <div class="provider-error-message">${escapeHtml(message)}</div>
        </div>
      </div>
    `;
  }

  function providerErrorToastMessage(errorType) {
    const copy = PROVIDER_ERROR_COPY[errorType] || PROVIDER_ERROR_COPY.unknown;
    return copy.title;
  }

  // ---------- Rename modal ----------
  let renameTargetId = null;
  function openRenameModal(chatId, currentTitle) {
    renameTargetId = chatId;
    $("renameInput").value = currentTitle;
    $("renameModal").classList.remove("hidden");
    $("renameInput").focus();
  }
  function closeRenameModal() {
    $("renameModal").classList.add("hidden");
    renameTargetId = null;
  }
  $("closeRenameBtn").addEventListener("click", closeRenameModal);
  $("cancelRenameBtn").addEventListener("click", closeRenameModal);
  $("confirmRenameBtn").addEventListener("click", async () => {
    const title = $("renameInput").value.trim();
    if (!title || !renameTargetId) return closeRenameModal();
    try {
      const res = await fetch(`/api/chats/${renameTargetId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title }),
      });
      const data = await res.json();
      const item = chatList.querySelector(`.chat-item[data-chat-id="${renameTargetId}"] .chat-item-title`);
      if (item) {
        item.textContent = data.chat.title;
        item.title = data.chat.title;
      }
      toast("Chat renamed");
    } catch (e) {
      toast("Could not rename chat", "error");
    }
    closeRenameModal();
  });

  // ---------- Delete modal ----------
  let deleteTargetId = null;
  function openDeleteModal(chatId) {
    deleteTargetId = chatId;
    $("deleteModal").classList.remove("hidden");
  }
  function closeDeleteModal() {
    $("deleteModal").classList.add("hidden");
    deleteTargetId = null;
  }
  $("closeDeleteBtn").addEventListener("click", closeDeleteModal);
  $("cancelDeleteBtn").addEventListener("click", closeDeleteModal);
  $("confirmDeleteBtn").addEventListener("click", async () => {
    if (!deleteTargetId) return closeDeleteModal();
    try {
      await fetch(`/api/chats/${deleteTargetId}`, { method: "DELETE" });
      const item = chatList.querySelector(`.chat-item[data-chat-id="${deleteTargetId}"]`);
      const wasActive = item && item.classList.contains("active");
      if (item) item.remove();
      if (wasActive) loadChat(null);
      toast("Chat deleted");
    } catch (e) {
      toast("Could not delete chat", "error");
    }
    closeDeleteModal();
  });

  const PROVIDER_DISPLAY_NAMES = {
    openai: "OpenAI", gemini: "Google Gemini", openrouter: "OpenRouter",
    anthropic: "Anthropic", deepseek: "DeepSeek", groq: "Groq",
    mistral: "Mistral", xai: "xAI", perplexity: "Perplexity",
  };

  // ---------- Settings modal ----------
  function openSettingsModal() {
    populateModelSelect($("settingsProvider").parentElement.querySelector("#settingsModel"), state.settings.provider);
    const provSelect = $("settingsProvider");
    provSelect.innerHTML = "";
    Object.keys(state.providerModels).forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p;
      const label = PROVIDER_DISPLAY_NAMES[p] || (p.charAt(0).toUpperCase() + p.slice(1));
      opt.textContent = label + (state.availableProviders.includes(p) ? "" : " (no key configured)");
      if (!state.availableProviders.includes(p)) opt.disabled = true;
      provSelect.appendChild(opt);
    });
    provSelect.value = state.settings.provider;
    populateModelSelect($("settingsModel"), state.settings.provider);
    if (Array.from($("settingsModel").options).some(o => o.value === state.settings.model)) {
      $("settingsModel").value = state.settings.model;
    }
    $("settingsTemp").value = state.settings.temperature;
    $("tempValue").textContent = state.settings.temperature;
    $("settingsTokens").value = state.settings.max_tokens;
    $("tokensValue").textContent = state.settings.max_tokens;
    document.querySelectorAll(".theme-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.theme === state.theme);
    });
    $("settingsModal").classList.remove("hidden");
  }
  $("openSettingsBtn").addEventListener("click", () => { userMenuDropdown.classList.remove("open"); openSettingsModal(); });
  $("topSettingsBtn").addEventListener("click", openSettingsModal);
  $("closeSettingsBtn").addEventListener("click", () => $("settingsModal").classList.add("hidden"));
  $("cancelSettingsBtn").addEventListener("click", () => $("settingsModal").classList.add("hidden"));

  $("settingsProvider").addEventListener("change", (e) => populateModelSelect($("settingsModel"), e.target.value));
  $("settingsTemp").addEventListener("input", (e) => $("tempValue").textContent = e.target.value);
  $("settingsTokens").addEventListener("input", (e) => $("tokensValue").textContent = e.target.value);

  let pendingTheme = state.theme;
  document.querySelectorAll(".theme-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".theme-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      pendingTheme = btn.dataset.theme;
    });
  });

  $("saveSettingsBtn").addEventListener("click", async () => {
    const payload = {
      provider: $("settingsProvider").value,
      model: $("settingsModel").value,
      temperature: parseFloat($("settingsTemp").value),
      max_tokens: parseInt($("settingsTokens").value, 10),
      theme: pendingTheme,
    };
    try {
      const res = await fetch("/api/settings", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      state.settings = data.settings;
      state.theme = data.settings.theme;
      document.documentElement.setAttribute("data-theme", state.theme);
      document.body.setAttribute("data-theme", state.theme);
      providerSelect.value = state.availableProviders.includes(state.settings.provider) ? state.settings.provider : providerSelect.value;
      populateModelSelect(modelSelect, providerSelect.value);
      if (Array.from(modelSelect.options).some(o => o.value === state.settings.model)) {
        modelSelect.value = state.settings.model;
      }
      toast("Settings saved");
    } catch (e) {
      toast("Could not save settings", "error");
    }
    $("settingsModal").classList.add("hidden");
  });

  // ---------- Suggestion chips ----------
  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      messageInput.value = chip.dataset.text;
      messageInput.dispatchEvent(new Event("input"));
      messageInput.focus();
    });
  });

  // ---------- Composer: autosize ----------
  messageInput.addEventListener("input", () => {
    messageInput.style.height = "auto";
    messageInput.style.height = Math.min(messageInput.scrollHeight, 200) + "px";
    sendBtn.disabled = messageInput.value.trim().length === 0 && !state.pendingAttachment;
  });
  messageInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });

  // ---------- File upload ----------
  const fileInput = $("fileInput");
  $("attachBtn").addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", () => {
    if (fileInput.files.length) handleFileUpload(fileInput.files[0]);
  });

  const dropZone = $("dropZone");
  ["dragover", "dragenter"].forEach((evt) => {
    dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropZone.classList.add("drag-over");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropZone.classList.remove("drag-over");
    });
  });
  dropZone.addEventListener("drop", (e) => {
    if (e.dataTransfer.files.length) handleFileUpload(e.dataTransfer.files[0]);
  });

  async function ensureChatExists() {
    if (state.activeChatId) return state.activeChatId;
    const res = await fetch("/api/chats", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider: providerSelect.value, model: modelSelect.value }),
    });
    const data = await res.json();
    state.activeChatId = data.chat.id;
    history.replaceState(null, "", `/chat/${data.chat.id}`);

    const item = document.createElement("div");
    item.className = "chat-item active";
    item.dataset.chatId = data.chat.id;
    item.innerHTML = `
      <span class="chat-item-icon">💬</span>
      <span class="chat-item-title">${data.chat.title}</span>
      <div class="chat-item-actions">
        <button class="chat-action-btn rename-btn" title="Rename">✎</button>
        <button class="chat-action-btn delete-btn" title="Delete">🗑</button>
      </div>`;
    chatList.insertBefore(item, chatList.firstChild);
    updateActiveChatItem(data.chat.id);
    return data.chat.id;
  }

  async function handleFileUpload(file) {
    try {
      const chatId = await ensureChatExists();
      const formData = new FormData();
      formData.append("file", file);
      toast("Uploading file...");
      const res = await fetch(`/api/chats/${chatId}/upload`, { method: "POST", body: formData });
      const data = await res.json();
      if (!res.ok) {
        toast(data.error || "Upload failed", "error");
        return;
      }
      state.pendingAttachment = data.file;
      renderAttachmentPreview();
      sendBtn.disabled = false;
      toast("File attached");
    } catch (e) {
      toast("Upload failed", "error");
    }
    fileInput.value = "";
  }

  function renderAttachmentPreview() {
    attachmentPreview.innerHTML = "";
    if (!state.pendingAttachment) return;
    const f = state.pendingAttachment;
    const chip = document.createElement("div");
    chip.className = "attachment-chip";
    chip.innerHTML = `<span>${f.is_image ? "🖼️" : "📄"} ${escapeHtml(f.filename)}</span> <button class="remove-attachment">&times;</button>`;
    chip.querySelector(".remove-attachment").addEventListener("click", () => {
      state.pendingAttachment = null;
      renderAttachmentPreview();
    });
    attachmentPreview.appendChild(chip);
  }

  // ---------- Voice input ----------
  let recognition = null;
  let isRecording = false;
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const voiceBtn = $("voiceBtn");

  if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.lang = "en-US";

    recognition.onresult = (event) => {
      let transcript = "";
      for (let i = 0; i < event.results.length; i++) {
        transcript += event.results[i][0].transcript;
      }
      messageInput.value = transcript;
      messageInput.dispatchEvent(new Event("input"));
    };
    recognition.onend = () => {
      isRecording = false;
      voiceBtn.classList.remove("voice-btn-active");
    };
    recognition.onerror = () => {
      isRecording = false;
      voiceBtn.classList.remove("voice-btn-active");
      toast("Voice input error", "error");
    };
  } else {
    voiceBtn.title = "Voice input not supported in this browser";
  }

  voiceBtn.addEventListener("click", () => {
    if (!recognition) {
      toast("Voice input isn't supported in this browser", "error");
      return;
    }
    if (isRecording) {
      recognition.stop();
      isRecording = false;
      voiceBtn.classList.remove("voice-btn-active");
    } else {
      recognition.start();
      isRecording = true;
      voiceBtn.classList.add("voice-btn-active");
    }
  });

  function speakText(text) {
    if (!window.speechSynthesis) {
      toast("Voice output isn't supported in this browser", "error");
      return;
    }
    window.speechSynthesis.cancel();
    const plain = text.replace(/```[\s\S]*?```/g, " code block omitted ").replace(/[#*_`>]/g, "");
    const utterance = new SpeechSynthesisUtterance(plain);
    utterance.rate = 1.0;
    window.speechSynthesis.speak(utterance);
  }

  // ---------- Sending messages / streaming ----------
  function setStreamingUI(streaming) {
    state.isStreaming = streaming;
    sendBtn.classList.toggle("hidden", streaming);
    stopBtn.classList.toggle("hidden", !streaming);
    messageInput.disabled = streaming;
  }

  async function sendMessage() {
    const content = messageInput.value.trim();
    if (!content || state.isStreaming) return;

    const chatId = await ensureChatExists();

    let displayContent = content;
    if (state.pendingAttachment) {
      const f = state.pendingAttachment;
      if (f.is_image) {
        displayContent = `<div class="msg-file-chip"><img src="${f.url}" alt="${escapeHtml(f.filename)}"></div>` + renderMarkdown(content);
      } else {
        displayContent = `<div class="msg-file-chip">📄 ${escapeHtml(f.filename)}</div>` + renderMarkdown(content);
      }
    }

    showEmptyState(false);
    const { row: userRow, bubble: userBubble } = createMessageRow("user", content);
    if (state.pendingAttachment) {
      userBubble.innerHTML = displayContent;
    }
    messagesList.appendChild(userRow);
    scrollToBottom();

    messageInput.value = "";
    messageInput.style.height = "auto";
    state.pendingAttachment = null;
    renderAttachmentPreview();
    sendBtn.disabled = true;

    await streamAssistantResponse(chatId, content);
  }

  async function streamAssistantResponse(chatId, userContent, isRegenerate = false) {
    setStreamingUI(true);

    const { row: aiRow, bubble: aiBubble } = createMessageRow("assistant", "");
    aiRow.classList.add("streaming");
    const typing = document.createElement("div");
    typing.className = "typing-indicator";
    typing.innerHTML = "<span></span><span></span><span></span>";
    aiBubble.appendChild(typing);
    messagesList.appendChild(aiRow);
    scrollToBottom();

    state.abortController = new AbortController();
    let fullText = "";
    let firstChunk = true;

    const payload = {
      provider: providerSelect.value,
      model: modelSelect.value,
      temperature: state.settings.temperature,
      max_tokens: state.settings.max_tokens,
    };
    if (!isRegenerate) payload.content = userContent;

    const url = isRegenerate ? `/api/chats/${chatId}/regenerate` : `/api/chats/${chatId}/messages`;

    try {
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        signal: state.abortController.signal,
      });

      if (!res.ok || !res.body) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.error || "Failed to get a response");
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split("\n\n");
        buffer = lines.pop();

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          const jsonStr = line.slice(6);
          let evt;
          try {
            evt = JSON.parse(jsonStr);
          } catch (e) { continue; }

          if (evt.type === "meta") {
            if (evt.emotion && evt.emotion !== "neutral") {
              showEmotionBadge(aiRow, evt.emotion);
            }
          } else if (evt.type === "chunk") {
            if (firstChunk) {
              aiBubble.innerHTML = "";
              firstChunk = false;
            }
            fullText += evt.content;
            aiBubble.innerHTML = renderMarkdown(fullText);
            aiBubble.dataset.raw = fullText;
            enhanceCodeBlocks(aiBubble);
            scrollToBottom();
          } else if (evt.type === "error") {
            if (firstChunk) aiBubble.innerHTML = "";
            aiBubble.innerHTML = renderProviderErrorCard(evt.content, evt.error_type);
            toast(providerErrorToastMessage(evt.error_type), "error");
          } else if (evt.type === "done") {
            aiRow.classList.remove("streaming");
          }
        }
      }
    } catch (e) {
      if (e.name !== "AbortError") {
        if (firstChunk) aiBubble.innerHTML = "";
        aiBubble.innerHTML += `<span style="color: var(--error)">⚠️ Connection error. Please try again.</span>`;
        toast("Connection error", "error");
      } else {
        aiRow.classList.remove("streaming");
      }
    } finally {
      setStreamingUI(false);
      updateSidebarTitleIfNeeded(chatId);
    }
  }

  async function updateSidebarTitleIfNeeded(chatId) {
    try {
      const res = await fetch(`/api/chats/${chatId}`);
      const data = await res.json();
      const titleEl = chatList.querySelector(`.chat-item[data-chat-id="${chatId}"] .chat-item-title`);
      if (titleEl && data.chat.title !== titleEl.textContent) {
        titleEl.textContent = data.chat.title;
        titleEl.title = data.chat.title;
      }
    } catch (e) { /* non-critical */ }
  }

  function regenerateLast() {
    if (!state.activeChatId || state.isStreaming) return;
    const lastAssistantRow = messagesList.querySelector(".msg-row.assistant:last-child");
    if (lastAssistantRow) lastAssistantRow.remove();
    streamAssistantResponse(state.activeChatId, null, true);
  }

  sendBtn.addEventListener("click", sendMessage);
  stopBtn.addEventListener("click", () => {
    if (state.abortController) state.abortController.abort();
    setStreamingUI(false);
  });

  // ---------- Init ----------
  if (state.activeChatId) {
    loadChat(state.activeChatId);
  } else {
    showEmptyState(true);
  }
})();
