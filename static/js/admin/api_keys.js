(function () {
  "use strict";
  const { api, toast, escapeHtml, formatDate } = window.AdminCore;
  let editingId = null;
  let currentFilter = "";

  const PROVIDER_LABELS = {
    openai: "OpenAI", gemini: "Gemini", openrouter: "OpenRouter", anthropic: "Anthropic",
    deepseek: "DeepSeek", groq: "Groq", mistral: "Mistral", xai: "xAI", perplexity: "Perplexity",
  };

  function statusBadge(status) {
    const map = {
      ok: ["admin-badge-success", "OK"],
      unknown: ["admin-badge-neutral", "untested"],
      quota_exceeded: ["admin-badge-warning", "quota exceeded"],
      invalid: ["admin-badge-error", "invalid"],
    };
    const [cls, label] = map[status] || map.unknown;
    return `<span class="admin-badge ${cls}">${label}</span>`;
  }

  function limitCell(used, remaining, limit) {
    if (remaining === null) return "unlimited";
    return `${used} used / ${remaining} left`;
  }

  async function loadKeys() {
    const tbody = document.getElementById("keysTableBody");
    tbody.innerHTML = '<tr><td colspan="9" class="admin-loading">Loading…</td></tr>';
    try {
      const params = currentFilter ? `?provider=${currentFilter}` : "";
      const data = await api(`/admin/api/keys${params}`);

      const filterSelect = document.getElementById("providerFilter");
      if (!filterSelect.dataset.populated) {
        filterSelect.innerHTML += data.providers.map((p) => `<option value="${p}">${PROVIDER_LABELS[p] || p}</option>`).join("");
        filterSelect.dataset.populated = "1";
      }
      const keyProviderSelect = document.getElementById("keyProvider");
      if (!keyProviderSelect.dataset.populated) {
        keyProviderSelect.innerHTML = data.providers.map((p) => `<option value="${p}">${PROVIDER_LABELS[p] || p}</option>`).join("");
        keyProviderSelect.dataset.populated = "1";
      }

      if (!data.keys.length) {
        tbody.innerHTML = '<tr><td colspan="9"><div class="admin-empty-state">No API keys added yet.</div></td></tr>';
        return;
      }
      tbody.innerHTML = data.keys.map((k) => `
        <tr>
          <td>${PROVIDER_LABELS[k.provider] || escapeHtml(k.provider)}</td>
          <td>${escapeHtml(k.label || "—")}</td>
          <td style="font-family:monospace;font-size:12px">${escapeHtml(k.masked_key)}</td>
          <td>${k.priority}</td>
          <td>${statusBadge(k.status)} ${k.is_enabled ? "" : '<span class="admin-badge admin-badge-neutral">disabled</span>'}</td>
          <td>${limitCell(k.daily_used, k.daily_remaining, k.daily_limit)}</td>
          <td>${limitCell(k.monthly_used, k.monthly_remaining, k.monthly_limit)}</td>
          <td>${formatDate(k.last_used_at)}</td>
          <td>
            <div class="admin-table-actions">
              <button class="admin-btn admin-btn-secondary admin-btn-sm" data-test="${k.id}">Test</button>
              <button class="admin-btn admin-btn-secondary admin-btn-sm" data-edit="${k.id}">Edit</button>
            </div>
          </td>
        </tr>
      `).join("");

      tbody.querySelectorAll("[data-edit]").forEach((btn) => {
        btn.addEventListener("click", () => openModal(data.keys.find((k) => String(k.id) === btn.dataset.edit)));
      });
      tbody.querySelectorAll("[data-test]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          btn.textContent = "Testing…";
          btn.disabled = true;
          try {
            const result = await api(`/admin/api/keys/${btn.dataset.test}/test`, { method: "POST" });
            toast(result.message, result.valid ? "success" : "error");
            loadKeys();
          } catch (e) {
            toast(e.message, "error");
            btn.textContent = "Test";
            btn.disabled = false;
          }
        });
      });
    } catch (e) {
      tbody.innerHTML = `<tr><td colspan="9"><div class="admin-empty-state">${escapeHtml(e.message)}</div></td></tr>`;
    }
  }

  document.getElementById("providerFilter").addEventListener("change", (e) => {
    currentFilter = e.target.value;
    loadKeys();
  });

  const modal = document.getElementById("keyModal");

  function openModal(key) {
    editingId = key ? key.id : null;
    document.getElementById("keyModalTitle").textContent = key ? "Edit API Key" : "Add API Key";
    if (key) document.getElementById("keyProvider").value = key.provider;
    document.getElementById("keyLabel").value = key ? key.label || "" : "";
    document.getElementById("keyValue").value = "";
    document.getElementById("keyValue").placeholder = key ? "Leave blank to keep current key" : "sk-...";
    document.getElementById("keyPriority").value = key ? key.priority : 0;
    document.getElementById("keyEnabled").checked = key ? key.is_enabled : true;
    document.getElementById("keyDailyLimit").value = key ? key.daily_limit : 0;
    document.getElementById("keyMonthlyLimit").value = key ? key.monthly_limit : 0;
    document.getElementById("keyDeleteBtn").classList.toggle("hidden", !key);
    modal.classList.remove("hidden");
  }

  document.getElementById("addKeyBtn").addEventListener("click", () => openModal(null));
  document.getElementById("keyModalClose").addEventListener("click", () => modal.classList.add("hidden"));
  document.getElementById("keyModalCancel").addEventListener("click", () => modal.classList.add("hidden"));

  document.getElementById("keyModalSave").addEventListener("click", async () => {
    const keyValue = document.getElementById("keyValue").value.trim();
    const payload = {
      provider: document.getElementById("keyProvider").value,
      label: document.getElementById("keyLabel").value.trim(),
      priority: parseInt(document.getElementById("keyPriority").value, 10) || 0,
      is_enabled: document.getElementById("keyEnabled").checked,
      daily_limit: parseInt(document.getElementById("keyDailyLimit").value, 10) || 0,
      monthly_limit: parseInt(document.getElementById("keyMonthlyLimit").value, 10) || 0,
    };
    if (keyValue) payload.key_value = keyValue;

    if (!editingId && !keyValue) { toast("API key value is required", "error"); return; }

    try {
      if (editingId) {
        await api(`/admin/api/keys/${editingId}`, { method: "PATCH", body: payload });
      } else {
        await api("/admin/api/keys", { method: "POST", body: payload });
      }
      toast("API key saved");
      modal.classList.add("hidden");
      loadKeys();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  document.getElementById("keyDeleteBtn").addEventListener("click", async () => {
    if (!editingId || !confirm("Delete this API key?")) return;
    try {
      await api(`/admin/api/keys/${editingId}`, { method: "DELETE" });
      toast("API key deleted");
      modal.classList.add("hidden");
      loadKeys();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  loadKeys();
})();
