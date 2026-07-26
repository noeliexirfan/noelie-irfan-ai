(function () {
  "use strict";
  const { api, toast, formatBytes } = window.AdminCore;

  function statCard(label, value, sub) {
    return `
      <div class="admin-stat-card">
        <div class="admin-stat-label">${label}</div>
        <div class="admin-stat-value">${value}</div>
        ${sub ? `<div class="admin-stat-sub">${sub}</div>` : ""}
      </div>`;
  }

  function renderBars(containerId, series, labelKey, valueKey, labelFormatter) {
    const el = document.getElementById(containerId);
    if (!series || !series.length) {
      el.innerHTML = '<div class="admin-empty-state">No data yet</div>';
      return;
    }
    const max = Math.max(1, ...series.map((s) => s[valueKey]));
    el.innerHTML = series.map((s) => {
      const heightPct = Math.max(2, Math.round((s[valueKey] / max) * 100));
      const label = labelFormatter ? labelFormatter(s[labelKey]) : s[labelKey];
      return `
        <div class="admin-chart-bar-wrap" title="${s[valueKey]}">
          <div class="admin-chart-bar" style="height:${heightPct}%"></div>
          <div class="admin-chart-bar-label">${label}</div>
        </div>`;
    }).join("");
  }

  async function loadDashboard() {
    try {
      const data = await api("/admin/api/dashboard/summary");
      const { users, chats, files, errors, system, providers, returning_users_30d, top_countries, traffic_sources } = data;

      document.getElementById("statGrid").innerHTML = [
        statCard("Total Users", users.total_users, `${users.active_now} online now`),
        statCard("Users Today", users.users_today, `${users.users_this_week} this week`),
        statCard("Total Chats", chats.total_chats, `${chats.total_messages} messages`),
        statCard("AI Requests", chats.ai_requests, `${chats.requests_today} today`),
        statCard("Avg Response Time", chats.avg_response_time_ms ? `${chats.avg_response_time_ms}ms` : "—"),
        statCard("Uploaded Files", files.total_files, `${files.storage_mb} MB used`),
        statCard("Errors (24h)", errors.errors_last_24h, `${errors.total_errors} total`),
        statCard("Returning Users (30d)", returning_users_30d),
      ].join("");

      let systemHtml = "";
      systemHtml += `<div class="admin-toggle-row"><span class="admin-toggle-row-label">Database</span><span class="admin-badge ${system.database_status === "connected" ? "admin-badge-success" : "admin-badge-error"}">${system.database_status}</span></div>`;
      systemHtml += `<div class="admin-toggle-row"><span class="admin-toggle-row-label">Uptime</span><span>${Math.floor(system.uptime_seconds / 3600)}h ${Math.floor((system.uptime_seconds % 3600) / 60)}m</span></div>`;
      if (system.cpu_percent !== null) {
        systemHtml += `<div class="admin-toggle-row"><span class="admin-toggle-row-label">CPU</span><span>${system.cpu_percent}%</span></div>`;
      }
      if (system.memory_percent !== null) {
        systemHtml += `<div class="admin-toggle-row"><span class="admin-toggle-row-label">Memory</span><span>${system.memory_percent}% (${system.memory_used_mb}MB / ${system.memory_total_mb}MB)</span></div>`;
      }
      systemHtml += `<div class="admin-toggle-row"><span class="admin-toggle-row-label">Top countries</span><span class="admin-hint">${top_countries.available ? "" : "Not available — " + top_countries.reason}</span></div>`;
      document.getElementById("systemStats").innerHTML = systemHtml;

      const providerHtml = providers.by_provider.length
        ? providers.by_provider.map((p) => `
            <div class="admin-toggle-row">
              <span class="admin-toggle-row-label">${p.provider}</span>
              <span class="admin-badge admin-badge-neutral">${p.count} chats</span>
            </div>`).join("")
        : '<div class="admin-empty-state">No chats yet</div>';
      document.getElementById("providerUsage").innerHTML = providerHtml;
    } catch (e) {
      toast(e.message, "error");
      document.getElementById("statGrid").innerHTML = '<div class="admin-empty-state">Could not load dashboard data</div>';
    }
  }

  async function loadCharts() {
    try {
      const signups = await api("/admin/api/dashboard/signups?days=14");
      renderBars("signupChart", signups.series, "date", "count", (d) => d.slice(5));
    } catch (e) { /* non-critical */ }

    try {
      const hourly = await api("/admin/api/dashboard/hourly-requests?hours=24");
      renderBars("hourlyChart", hourly.series, "hour", "count", (h) => h.slice(11, 16));
    } catch (e) { /* non-critical */ }
  }

  loadDashboard();
  loadCharts();
})();
