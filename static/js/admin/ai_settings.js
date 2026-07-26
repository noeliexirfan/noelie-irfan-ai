(function () {
  "use strict";
  const { api, toast, escapeHtml } = window.AdminCore;

  async function loadSettings() {
    try {
      const data = await api("/admin/api/ai-settings");
      const s = data.settings;
      document.getElementById("toggleOpenai").checked = !!s.ai_openai_enabled;
      document.getElementById("toggleGemini").checked = !!s.ai_gemini_enabled;
      document.getElementById("toggleOpenrouter").checked = !!s.ai_openrouter_enabled;
      document.getElementById("defaultProvider").value = s.ai_default_provider || "openai";
      document.getElementById("defaultModel").value = s.ai_default_model || "";
      document.getElementById("temperature").value = s.ai_temperature ?? 0.7;
      document.getElementById("tempVal").textContent = s.ai_temperature ?? 0.7;
      document.getElementById("topP").value = s.ai_top_p ?? 1.0;
      document.getElementById("topPVal").textContent = s.ai_top_p ?? 1.0;
      document.getElementById("maxTokens").value = s.ai_max_tokens ?? 2048;
      document.getElementById("maxConvo").value = s.ai_max_conversation_messages ?? 60;
      document.getElementById("toggleStreaming").checked = !!s.ai_streaming_enabled;
      document.getElementById("toggleEmotion").checked = !!s.ai_emotion_engine_enabled;
      document.getElementById("extraPrompt").value = s.ai_system_prompt_extra || "";

      renderStatus(s);
    } catch (e) {
      toast(e.message, "error");
    }
  }

  function renderStatus(s) {
    const rows = [
      { name: "OpenAI", configured: s.openai_key_configured },
      { name: "Gemini", configured: s.gemini_key_configured },
      { name: "OpenRouter", configured: s.openrouter_key_configured },
    ];
    document.getElementById("providerStatusList").innerHTML = rows.map((r) => `
      <div class="admin-toggle-row">
        <span class="admin-toggle-row-label">${r.name}</span>
        <span class="admin-badge ${r.configured ? "admin-badge-success" : "admin-badge-neutral"}">${r.configured ? "key configured" : "no key set"}</span>
      </div>
    `).join("");
  }

  document.getElementById("temperature").addEventListener("input", (e) => {
    document.getElementById("tempVal").textContent = e.target.value;
  });
  document.getElementById("topP").addEventListener("input", (e) => {
    document.getElementById("topPVal").textContent = e.target.value;
  });

  document.getElementById("testKeysBtn").addEventListener("click", async () => {
    const el = document.getElementById("providerStatusList");
    el.innerHTML = '<div class="admin-loading">Testing keys against live providers…</div>';
    try {
      const data = await api("/admin/api/ai-settings/test-keys", { method: "POST" });
      el.innerHTML = Object.entries(data.results).map(([provider, r]) => {
        let badgeClass = "admin-badge-neutral", label = "no key set";
        if (r.configured) {
          badgeClass = r.valid ? "admin-badge-success" : "admin-badge-error";
          label = r.valid ? "valid" : "invalid";
        }
        return `
          <div class="admin-toggle-row">
            <div>
              <div class="admin-toggle-row-label">${escapeHtml(provider)}</div>
              <div class="admin-toggle-row-sub">${escapeHtml(r.message)}</div>
            </div>
            <span class="admin-badge ${badgeClass}">${label}</span>
          </div>
        `;
      }).join("");
      toast("Key test complete");
    } catch (e) {
      toast(e.message, "error");
      loadSettings();
    }
  });

  document.getElementById("saveAiSettingsBtn").addEventListener("click", async () => {
    const payload = {
      ai_openai_enabled: document.getElementById("toggleOpenai").checked,
      ai_gemini_enabled: document.getElementById("toggleGemini").checked,
      ai_openrouter_enabled: document.getElementById("toggleOpenrouter").checked,
      ai_default_provider: document.getElementById("defaultProvider").value,
      ai_default_model: document.getElementById("defaultModel").value,
      ai_temperature: parseFloat(document.getElementById("temperature").value),
      ai_top_p: parseFloat(document.getElementById("topP").value),
      ai_max_tokens: parseInt(document.getElementById("maxTokens").value, 10),
      ai_max_conversation_messages: parseInt(document.getElementById("maxConvo").value, 10),
      ai_streaming_enabled: document.getElementById("toggleStreaming").checked,
      ai_emotion_engine_enabled: document.getElementById("toggleEmotion").checked,
      ai_system_prompt_extra: document.getElementById("extraPrompt").value,
    };
    try {
      await api("/admin/api/ai-settings", { method: "PATCH", body: payload });
      toast("AI settings saved");
    } catch (e) {
      toast(e.message, "error");
    }
  });

  loadSettings();
})();
