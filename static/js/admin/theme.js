(function () {
  "use strict";
  const { api, toast } = window.AdminCore;

  function syncColorPair(colorId, textId) {
    const colorEl = document.getElementById(colorId);
    const textEl = document.getElementById(textId);
    colorEl.addEventListener("input", () => { textEl.value = colorEl.value; });
    textEl.addEventListener("input", () => {
      if (/^#[0-9a-fA-F]{6}$/.test(textEl.value)) colorEl.value = textEl.value;
    });
  }
  syncColorPair("colorPrimary", "colorPrimaryText");
  syncColorPair("colorSecondary", "colorSecondaryText");

  async function loadTheme() {
    try {
      const data = await api("/admin/api/theme");
      const s = data.settings;
      document.getElementById("colorPrimary").value = s.theme_primary_color || "#4f8cff";
      document.getElementById("colorPrimaryText").value = s.theme_primary_color || "#4f8cff";
      document.getElementById("colorSecondary").value = s.theme_secondary_color || "#a76bff";
      document.getElementById("colorSecondaryText").value = s.theme_secondary_color || "#a76bff";
      document.getElementById("themeMode").value = s.theme_default_mode || "dark";
      document.getElementById("themeFont").value = s.theme_font || "Inter";
      document.getElementById("themeGlass").checked = s.theme_glass_effects !== false;
      document.getElementById("themeAnimations").checked = s.theme_animations !== false;
    } catch (e) {
      toast(e.message, "error");
    }
  }

  document.getElementById("saveThemeBtn").addEventListener("click", async () => {
    const payload = {
      theme_primary_color: document.getElementById("colorPrimaryText").value,
      theme_secondary_color: document.getElementById("colorSecondaryText").value,
      theme_default_mode: document.getElementById("themeMode").value,
      theme_font: document.getElementById("themeFont").value,
      theme_glass_effects: document.getElementById("themeGlass").checked,
      theme_animations: document.getElementById("themeAnimations").checked,
    };
    try {
      await api("/admin/api/theme", { method: "PATCH", body: payload });
      toast("Theme settings saved — changes apply on next page load across the site");
    } catch (e) {
      toast(e.message, "error");
    }
  });

  loadTheme();
})();
