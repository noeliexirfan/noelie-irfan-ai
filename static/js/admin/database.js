(function () {
  "use strict";
  const { api, toast, escapeHtml } = window.AdminCore;

  async function load() {
    const connEl = document.getElementById("dbConnectionInfo");
    const tblEl = document.getElementById("dbTableBody");
    connEl.innerHTML = '<div class="admin-loading">Loading…</div>';
    tblEl.innerHTML = '<tr><td colspan="2" class="admin-loading">Loading…</td></tr>';
    try {
      const data = await api("/admin/api/database/stats");
      connEl.innerHTML = `
        <div class="admin-toggle-row"><span class="admin-toggle-row-label">Dialect</span><span class="admin-badge admin-badge-neutral">${escapeHtml(data.dialect)}</span></div>
        <div class="admin-toggle-row"><span class="admin-toggle-row-label">Connection</span><span class="admin-badge ${data.connection_ok ? "admin-badge-success" : "admin-badge-error"}">${data.connection_ok ? "connected" : "error"}</span></div>
        <div class="admin-toggle-row"><span class="admin-toggle-row-label">Total rows (all tables)</span><span>${data.total_rows}</span></div>
      `;
      tblEl.innerHTML = Object.entries(data.table_counts).map(([name, count]) => `
        <tr><td>${escapeHtml(name)}</td><td>${count}</td></tr>
      `).join("");
    } catch (e) {
      connEl.innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
      tblEl.innerHTML = "";
    }
  }

  document.getElementById("refreshDbBtn").addEventListener("click", load);
  load();
})();
