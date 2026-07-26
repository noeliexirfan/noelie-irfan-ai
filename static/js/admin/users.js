(function () {
  "use strict";
  const { api, toast, escapeHtml, formatDate } = window.AdminCore;

  let state = { page: 1, q: "", role: "", status: "", currentUserId: null, isSuperadmin: false };

  function statusBadge(status) {
    const cls = status === "active" ? "admin-badge-success" : status === "disabled" ? "admin-badge-warning" : "admin-badge-error";
    return `<span class="admin-badge ${cls}">${status}</span>`;
  }

  function roleBadge(role) {
    return `<span class="admin-badge admin-badge-neutral">${role}</span>`;
  }

  async function loadUsers() {
    const tbody = document.getElementById("usersTableBody");
    tbody.innerHTML = '<tr><td colspan="8" class="admin-loading">Loading…</td></tr>';
    try {
      const params = new URLSearchParams({ page: state.page, q: state.q, role: state.role, status: state.status });
      const data = await api(`/admin/api/users?${params}`);
      if (!data.users.length) {
        tbody.innerHTML = '<tr><td colspan="8"><div class="admin-empty-state">No users found</div></td></tr>';
      } else {
        tbody.innerHTML = data.users.map((u) => `
          <tr>
            <td><strong>${escapeHtml(u.username)}</strong>${u.full_name ? `<br><span class="admin-hint">${escapeHtml(u.full_name)}</span>` : ""}</td>
            <td>${escapeHtml(u.email)}</td>
            <td>${roleBadge(u.role)}</td>
            <td>${statusBadge(u.status)}</td>
            <td>${u.chat_count}</td>
            <td>${formatDate(u.created_at)}</td>
            <td>${formatDate(u.last_seen_at)}</td>
            <td>
              <div class="admin-table-actions">
                <button class="admin-btn admin-btn-secondary admin-btn-sm" data-view="${u.id}">View</button>
              </div>
            </td>
          </tr>
        `).join("");
      }
      renderPagination(data);
    } catch (e) {
      tbody.innerHTML = `<tr><td colspan="8"><div class="admin-empty-state">${escapeHtml(e.message)}</div></td></tr>`;
    }
  }

  function renderPagination(data) {
    const el = document.getElementById("usersPagination");
    if (data.total_pages <= 1) { el.innerHTML = ""; return; }
    el.innerHTML = `
      <button class="admin-btn admin-btn-secondary admin-btn-sm" id="prevPageBtn" ${data.page <= 1 ? "disabled" : ""}>← Prev</button>
      <span>Page ${data.page} of ${data.total_pages} (${data.total} users)</span>
      <button class="admin-btn admin-btn-secondary admin-btn-sm" id="nextPageBtn" ${data.page >= data.total_pages ? "disabled" : ""}>Next →</button>
    `;
    document.getElementById("prevPageBtn")?.addEventListener("click", () => { state.page--; loadUsers(); });
    document.getElementById("nextPageBtn")?.addEventListener("click", () => { state.page++; loadUsers(); });
  }

  let searchTimeout;
  document.getElementById("userSearch").addEventListener("input", (e) => {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(() => { state.q = e.target.value; state.page = 1; loadUsers(); }, 350);
  });
  document.getElementById("roleFilter").addEventListener("change", (e) => { state.role = e.target.value; state.page = 1; loadUsers(); });
  document.getElementById("statusFilter").addEventListener("change", (e) => { state.status = e.target.value; state.page = 1; loadUsers(); });

  document.getElementById("exportUsersBtn").addEventListener("click", async () => {
    try {
      const data = await api("/admin/api/users/export");
      const blob = new Blob([JSON.stringify(data.users, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "users-export.json";
      a.click();
      URL.revokeObjectURL(url);
      toast("Users exported");
    } catch (e) {
      toast(e.message, "error");
    }
  });

  // ---------- View / edit modal ----------
  const userModal = document.getElementById("userModal");
  document.getElementById("usersTableBody").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-view]");
    if (btn) openUserModal(btn.dataset.view);
  });

  async function openUserModal(userId) {
    state.currentUserId = userId;
    document.getElementById("userModalBody").innerHTML = '<div class="admin-loading">Loading…</div>';
    userModal.classList.remove("hidden");
    try {
      const data = await api(`/admin/api/users/${userId}`);
      const u = data.user;
      document.getElementById("userModalTitle").textContent = u.username;
      document.getElementById("userModalBody").innerHTML = `
        <div class="admin-form-group">
          <label>Role</label>
          <select class="admin-select" id="editUserRole">
            <option value="user" ${u.role === "user" ? "selected" : ""}>User</option>
            <option value="admin" ${u.role === "admin" ? "selected" : ""}>Admin</option>
            <option value="superadmin" ${u.role === "superadmin" ? "selected" : ""}>Superadmin</option>
          </select>
        </div>
        <div class="admin-form-group">
          <label>Status</label>
          <select class="admin-select" id="editUserStatus">
            <option value="active" ${u.status === "active" ? "selected" : ""}>Active</option>
            <option value="disabled" ${u.status === "disabled" ? "selected" : ""}>Disabled</option>
            <option value="banned" ${u.status === "banned" ? "selected" : ""}>Banned</option>
          </select>
        </div>
        <div class="admin-panel-sub" style="margin-bottom:10px">Email: ${escapeHtml(u.email)} · ${u.chat_count} chats · joined ${formatDate(u.created_at)}</div>
        <div class="admin-inline-row" style="margin-bottom:16px">
          <button class="admin-btn admin-btn-secondary admin-btn-sm" id="openResetPwBtn">Reset password</button>
          <button class="admin-btn admin-btn-danger admin-btn-sm" id="openDeleteUserBtn">Delete user</button>
        </div>
        <div class="admin-panel-title" style="font-size:13px;margin-bottom:8px">Recent logins</div>
        ${u.login_logs.length ? u.login_logs.map((l) => `
          <div class="admin-toggle-row">
            <span class="admin-toggle-row-label">${l.device_type} · ${l.browser}</span>
            <span class="admin-hint">${formatDate(l.created_at)}</span>
          </div>`).join("") : '<div class="admin-hint">No login history</div>'}
      `;
      document.getElementById("openResetPwBtn").addEventListener("click", () => {
        userModal.classList.add("hidden");
        document.getElementById("resetPwModal").classList.remove("hidden");
      });
      document.getElementById("openDeleteUserBtn").addEventListener("click", () => {
        userModal.classList.add("hidden");
        document.getElementById("deleteUserModal").classList.remove("hidden");
      });
    } catch (e) {
      document.getElementById("userModalBody").innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
    }
  }

  function closeUserModal() { userModal.classList.add("hidden"); }
  document.getElementById("userModalClose").addEventListener("click", closeUserModal);
  document.getElementById("userModalCancel").addEventListener("click", closeUserModal);

  document.getElementById("userModalSave").addEventListener("click", async () => {
    const role = document.getElementById("editUserRole")?.value;
    const status = document.getElementById("editUserStatus")?.value;
    try {
      await api(`/admin/api/users/${state.currentUserId}`, { method: "PATCH", body: { role, status } });
      toast("User updated");
      closeUserModal();
      loadUsers();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  // ---------- Reset password ----------
  const resetPwModal = document.getElementById("resetPwModal");
  document.getElementById("resetPwClose").addEventListener("click", () => resetPwModal.classList.add("hidden"));
  document.getElementById("resetPwCancel").addEventListener("click", () => resetPwModal.classList.add("hidden"));
  document.getElementById("resetPwConfirm").addEventListener("click", async () => {
    const newPassword = document.getElementById("resetPwInput").value;
    if (newPassword.length < 8) { toast("Password must be at least 8 characters", "error"); return; }
    try {
      await api(`/admin/api/users/${state.currentUserId}/reset-password`, { method: "POST", body: { new_password: newPassword } });
      toast("Password reset");
      resetPwModal.classList.add("hidden");
      document.getElementById("resetPwInput").value = "";
    } catch (e) {
      toast(e.message, "error");
    }
  });

  // ---------- Delete ----------
  const deleteUserModal = document.getElementById("deleteUserModal");
  document.getElementById("deleteUserClose").addEventListener("click", () => deleteUserModal.classList.add("hidden"));
  document.getElementById("deleteUserCancel").addEventListener("click", () => deleteUserModal.classList.add("hidden"));
  document.getElementById("deleteUserConfirm").addEventListener("click", async () => {
    try {
      await api(`/admin/api/users/${state.currentUserId}`, { method: "DELETE" });
      toast("User deleted");
      deleteUserModal.classList.add("hidden");
      loadUsers();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  loadUsers();
})();
