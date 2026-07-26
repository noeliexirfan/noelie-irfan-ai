(function () {
  "use strict";
  const { api, toast, escapeHtml, formatDate } = window.AdminCore;
  let state = { page: 1, q: "", flagged: false, currentChatId: null };

  async function loadChats() {
    const tbody = document.getElementById("chatsTableBody");
    tbody.innerHTML = '<tr><td colspan="6" class="admin-loading">Loading…</td></tr>';
    try {
      const params = new URLSearchParams({ page: state.page, q: state.q, flagged: state.flagged });
      const data = await api(`/admin/api/chats?${params}`);
      if (!data.chats.length) {
        tbody.innerHTML = '<tr><td colspan="6"><div class="admin-empty-state">No chats found</div></td></tr>';
      } else {
        tbody.innerHTML = data.chats.map((c) => `
          <tr>
            <td>${c.is_pinned ? "📌 " : ""}${escapeHtml(c.title)}${c.is_flagged ? ' <span class="admin-badge admin-badge-error">flagged</span>' : ""}</td>
            <td>${escapeHtml(c.username)}</td>
            <td>${escapeHtml(c.provider)} / ${escapeHtml(c.model)}</td>
            <td>${c.message_count}</td>
            <td>${formatDate(c.updated_at)}</td>
            <td><button class="admin-btn admin-btn-secondary admin-btn-sm" data-view="${c.id}">View</button></td>
          </tr>
        `).join("");
      }
      renderPagination(data);
    } catch (e) {
      tbody.innerHTML = `<tr><td colspan="6"><div class="admin-empty-state">${escapeHtml(e.message)}</div></td></tr>`;
    }
  }

  function renderPagination(data) {
    const el = document.getElementById("chatsPagination");
    if (data.total_pages <= 1) { el.innerHTML = ""; return; }
    el.innerHTML = `
      <button class="admin-btn admin-btn-secondary admin-btn-sm" id="chatsPrevBtn" ${data.page <= 1 ? "disabled" : ""}>← Prev</button>
      <span>Page ${data.page} of ${data.total_pages} (${data.total} chats)</span>
      <button class="admin-btn admin-btn-secondary admin-btn-sm" id="chatsNextBtn" ${data.page >= data.total_pages ? "disabled" : ""}>Next →</button>
    `;
    document.getElementById("chatsPrevBtn")?.addEventListener("click", () => { state.page--; loadChats(); });
    document.getElementById("chatsNextBtn")?.addEventListener("click", () => { state.page++; loadChats(); });
  }

  let searchTimeout;
  document.getElementById("chatSearch").addEventListener("input", (e) => {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(() => { state.q = e.target.value; state.page = 1; loadChats(); }, 350);
  });
  document.getElementById("flaggedOnly").addEventListener("change", (e) => { state.flagged = e.target.checked; state.page = 1; loadChats(); });

  const chatModal = document.getElementById("chatModal");
  document.getElementById("chatsTableBody").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-view]");
    if (btn) openChatModal(btn.dataset.view);
  });

  async function openChatModal(chatId) {
    state.currentChatId = chatId;
    document.getElementById("chatModalBody").innerHTML = '<div class="admin-loading">Loading…</div>';
    chatModal.classList.remove("hidden");
    try {
      const data = await api(`/admin/api/chats/${chatId}`);
      const c = data.chat;
      document.getElementById("chatModalTitle").textContent = c.title;
      const messagesHtml = data.messages.map((m) => `
        <div class="admin-toggle-row" style="align-items:flex-start;flex-direction:column;gap:4px">
          <span class="admin-hint" style="font-weight:700;text-transform:uppercase">${m.role}</span>
          <span style="font-size:13px">${escapeHtml(m.content).slice(0, 500)}</span>
        </div>
      `).join("") || '<div class="admin-hint">No messages</div>';

      document.getElementById("chatModalBody").innerHTML = `
        <div class="admin-panel-sub" style="margin-bottom:14px">by ${escapeHtml(c.username)} · ${escapeHtml(c.provider)} / ${escapeHtml(c.model)}</div>
        <div class="admin-inline-row" style="margin-bottom:16px">
          <label class="admin-inline-row"><input type="checkbox" id="pinToggle" ${c.is_pinned ? "checked" : ""}> Pinned</label>
          <label class="admin-inline-row"><input type="checkbox" id="flagToggle" ${c.is_flagged ? "checked" : ""}> Flagged</label>
          <button class="admin-btn admin-btn-secondary admin-btn-sm" id="saveChatFlagsBtn">Save</button>
        </div>
        <div style="max-height:320px;overflow-y:auto">${messagesHtml}</div>
      `;
      document.getElementById("saveChatFlagsBtn").addEventListener("click", async () => {
        const is_pinned = document.getElementById("pinToggle").checked;
        const is_flagged = document.getElementById("flagToggle").checked;
        try {
          await api(`/admin/api/chats/${chatId}`, { method: "PATCH", body: { is_pinned, is_flagged } });
          toast("Chat updated");
          chatModal.classList.add("hidden");
          loadChats();
        } catch (e) {
          toast(e.message, "error");
        }
      });
    } catch (e) {
      document.getElementById("chatModalBody").innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
    }
  }

  document.getElementById("chatModalClose").addEventListener("click", () => chatModal.classList.add("hidden"));

  document.getElementById("chatExportBtn").addEventListener("click", async () => {
    try {
      const data = await api(`/admin/api/chats/${state.currentChatId}/export`);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `chat-${state.currentChatId}-export.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast("Chat exported");
    } catch (e) {
      toast(e.message, "error");
    }
  });

  document.getElementById("chatDeleteBtn").addEventListener("click", async () => {
    if (!confirm("Delete this chat permanently?")) return;
    try {
      await api(`/admin/api/chats/${state.currentChatId}`, { method: "DELETE" });
      toast("Chat deleted");
      chatModal.classList.add("hidden");
      loadChats();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  loadChats();
})();
