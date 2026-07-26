(function () {
  "use strict";
  const { api, toast, escapeHtml, formatBytes } = window.AdminCore;

  async function loadBackupsList() {
    const el = document.getElementById("backupsList");
    try {
      const data = await api("/admin/api/backup/list");
      el.innerHTML = data.backups.length
        ? data.backups.map((b) => `
            <div class="admin-toggle-row">
              <span class="admin-toggle-row-label">${escapeHtml(b.filename)}</span>
              <span class="admin-hint">${formatBytes(b.size_bytes)}</span>
            </div>`).join("")
        : '<div class="admin-empty-state">No backups taken yet.</div>';
    } catch (e) {
      el.innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
    }
  }

  document.getElementById("fullBackupBtn").addEventListener("click", async () => {
    try {
      const res = await fetch("/admin/api/backup/export", { method: "POST" });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.error || "Backup failed");
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "backup.zip";
      a.click();
      URL.revokeObjectURL(url);
      toast("Backup downloaded");
      loadBackupsList();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  document.getElementById("settingsExportBtn").addEventListener("click", async () => {
    try {
      const data = await api("/admin/api/backup/settings/export");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "settings-export.json";
      a.click();
      URL.revokeObjectURL(url);
      toast("Settings exported");
    } catch (e) {
      toast(e.message, "error");
    }
  });

  document.getElementById("settingsImportInput").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      if (!confirm(`Import ${parsed.site_settings ? parsed.site_settings.length : 0} settings? This will overwrite matching keys.`)) return;
      const result = await api("/admin/api/backup/settings/import", { method: "POST", body: parsed });
      toast(`Imported ${result.imported} settings`);
    } catch (err) {
      toast("Could not import file: " + err.message, "error");
    }
    e.target.value = "";
  });

  loadBackupsList();
})();
