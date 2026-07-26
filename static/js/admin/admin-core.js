window.AdminCore = (function () {
  "use strict";

  function toast(message, type = "success") {
    const container = document.getElementById("toastContainer");
    if (!container) return;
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

  async function api(path, options = {}) {
    const opts = Object.assign({ headers: { "Content-Type": "application/json" } }, options);
    if (opts.body && typeof opts.body !== "string" && !(opts.body instanceof FormData)) {
      opts.body = JSON.stringify(opts.body);
    }
    if (opts.body instanceof FormData) {
      delete opts.headers["Content-Type"];
    }
    const res = await fetch(path, opts);
    let data = null;
    try {
      data = await res.json();
    } catch (e) {
      data = null;
    }
    if (!res.ok) {
      const message = (data && data.error) || `Request failed (${res.status})`;
      throw new Error(message);
    }
    return data;
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str == null ? "" : String(str);
    return div.innerHTML;
  }

  function formatDate(iso) {
    if (!iso) return "—";
    try {
      const d = new Date(iso);
      return d.toLocaleString(undefined, { year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
    } catch (e) {
      return iso;
    }
  }

  function formatBytes(bytes) {
    if (!bytes || bytes <= 0) return "0 B";
    const units = ["B", "KB", "MB", "GB"];
    let i = 0;
    let val = bytes;
    while (val >= 1024 && i < units.length - 1) {
      val /= 1024;
      i++;
    }
    return `${val.toFixed(val >= 10 || i === 0 ? 0 : 1)} ${units[i]}`;
  }

  // ---------- Sidebar ----------
  function initSidebar() {
    const sidebar = document.getElementById("adminSidebar");
    const closeBtn = document.getElementById("adminSidebarClose");
    const openBtn = document.getElementById("adminSidebarOpen");
    if (!sidebar) return;

    closeBtn.addEventListener("click", () => {
      sidebar.classList.add("collapsed");
      openBtn.classList.remove("hidden");
    });
    openBtn.addEventListener("click", () => {
      sidebar.classList.remove("collapsed");
      openBtn.classList.add("hidden");
    });
    if (window.innerWidth <= 900) {
      sidebar.classList.add("collapsed");
      openBtn.classList.remove("hidden");
    }
  }

  // ---------- Notifications ----------
  async function loadNotifications() {
    const list = document.getElementById("adminNotifList");
    const dot = document.getElementById("adminNotifDot");
    if (!list) return;
    try {
      const data = await api("/admin/api/notifications?limit=15");
      dot.classList.toggle("hidden", data.unread_count === 0);
      if (!data.notifications.length) {
        list.innerHTML = '<div class="admin-notif-empty">No notifications yet</div>';
        return;
      }
      list.innerHTML = data.notifications.map((n) => `
        <div class="admin-notif-item">
          <div class="admin-notif-item-title">${escapeHtml(n.title)}</div>
          ${n.body ? `<div class="admin-notif-item-body">${escapeHtml(n.body)}</div>` : ""}
          <div class="admin-notif-item-body">${formatDate(n.created_at)}</div>
        </div>
      `).join("");
    } catch (e) {
      list.innerHTML = '<div class="admin-notif-empty">Could not load notifications</div>';
    }
  }

  function initNotifications() {
    const btn = document.getElementById("adminNotifBtn");
    const dropdown = document.getElementById("adminNotifDropdown");
    if (!btn) return;
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      dropdown.classList.toggle("hidden");
      if (!dropdown.classList.contains("hidden")) loadNotifications();
    });
    document.addEventListener("click", (e) => {
      if (!dropdown.contains(e.target) && e.target !== btn) dropdown.classList.add("hidden");
    });
    loadNotifications();
    setInterval(loadNotifications, 30000);
  }

  document.addEventListener("DOMContentLoaded", () => {
    initSidebar();
    initNotifications();
  });

  return { toast, api, escapeHtml, formatDate, formatBytes };
})();
