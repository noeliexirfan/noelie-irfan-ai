(function () {
  "use strict";
  const { api, toast, escapeHtml, formatDate } = window.AdminCore;
  const pages = { errors: 1, audit: 1, logins: 1 };

  const tabButtons = document.querySelectorAll(".log-tab-btn");
  const tabPanels = document.querySelectorAll(".log-tab-panel");
  tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      tabButtons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      tabPanels.forEach((p) => p.classList.add("hidden"));
      document.getElementById(`logtab-${btn.dataset.tab}`).classList.remove("hidden");
      loadTab(btn.dataset.tab);
    });
  });

  function pager(containerId, data, tabName, loader) {
    const el = document.getElementById(containerId);
    if (data.total_pages <= 1) { el.innerHTML = ""; return; }
    el.innerHTML = `
      <button class="admin-btn admin-btn-secondary admin-btn-sm" data-prev>← Prev</button>
      <span>Page ${data.page} of ${data.total_pages} (${data.total})</span>
      <button class="admin-btn admin-btn-secondary admin-btn-sm" data-next>Next →</button>
    `;
    el.querySelector("[data-prev]").disabled = data.page <= 1;
    el.querySelector("[data-next]").disabled = data.page >= data.total_pages;
    el.querySelector("[data-prev]").addEventListener("click", () => { pages[tabName]--; loader(); });
    el.querySelector("[data-next]").addEventListener("click", () => { pages[tabName]++; loader(); });
  }

  async function loadErrors() {
    const tbody = document.getElementById("errorLogsBody");
    tbody.innerHTML = '<tr><td colspan="3" class="admin-loading">Loading…</td></tr>';
    try {
      const data = await api(`/admin/api/logs/errors?page=${pages.errors}`);
      tbody.innerHTML = data.logs.length
        ? data.logs.map((l) => `<tr><td>${escapeHtml(l.source)}</td><td>${escapeHtml(l.message).slice(0, 200)}</td><td>${formatDate(l.created_at)}</td></tr>`).join("")
        : '<tr><td colspan="3"><div class="admin-empty-state">No errors logged — good sign.</div></td></tr>';
      pager("errorLogsPagination", data, "errors", loadErrors);
    } catch (e) {
      tbody.innerHTML = `<tr><td colspan="3">${escapeHtml(e.message)}</td></tr>`;
    }
  }

  async function loadAudit() {
    const tbody = document.getElementById("auditLogsBody");
    tbody.innerHTML = '<tr><td colspan="5" class="admin-loading">Loading…</td></tr>';
    try {
      const data = await api(`/admin/api/logs/audit?page=${pages.audit}`);
      tbody.innerHTML = data.logs.length
        ? data.logs.map((l) => `<tr><td>${escapeHtml(l.admin_username)}</td><td>${escapeHtml(l.action)}</td><td>${escapeHtml(l.target_type || "")} ${escapeHtml(l.target_id || "")}</td><td>${escapeHtml(l.ip_address || "")}</td><td>${formatDate(l.created_at)}</td></tr>`).join("")
        : '<tr><td colspan="5"><div class="admin-empty-state">No admin actions logged yet.</div></td></tr>';
      pager("auditLogsPagination", data, "audit", loadAudit);
    } catch (e) {
      tbody.innerHTML = `<tr><td colspan="5">${escapeHtml(e.message)}</td></tr>`;
    }
  }

  async function loadLogins() {
    const tbody = document.getElementById("loginLogsBody");
    tbody.innerHTML = '<tr><td colspan="5" class="admin-loading">Loading…</td></tr>';
    try {
      const data = await api(`/admin/api/logs/logins?page=${pages.logins}`);
      tbody.innerHTML = data.logs.length
        ? data.logs.map((l) => `<tr><td>${escapeHtml(l.username)}</td><td>${escapeHtml(l.device_type || "")}</td><td>${escapeHtml(l.browser || "")}</td><td>${l.success ? '<span class="admin-badge admin-badge-success">success</span>' : '<span class="admin-badge admin-badge-error">failed</span>'}</td><td>${formatDate(l.created_at)}</td></tr>`).join("")
        : '<tr><td colspan="5"><div class="admin-empty-state">No login activity yet.</div></td></tr>';
      pager("loginLogsPagination", data, "logins", loadLogins);
    } catch (e) {
      tbody.innerHTML = `<tr><td colspan="5">${escapeHtml(e.message)}</td></tr>`;
    }
  }

  function loadTab(tab) {
    if (tab === "errors") loadErrors();
    if (tab === "audit") loadAudit();
    if (tab === "logins") loadLogins();
  }

  loadErrors();
})();
