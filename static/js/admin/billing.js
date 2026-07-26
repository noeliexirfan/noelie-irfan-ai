(function () {
  "use strict";
  const { api, toast, escapeHtml, formatDate } = window.AdminCore;

  const tabButtons = document.querySelectorAll(".billing-tab-btn");
  const tabPanels = document.querySelectorAll(".billing-tab-panel");
  tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      tabButtons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      tabPanels.forEach((p) => p.classList.add("hidden"));
      document.getElementById(`billingtab-${btn.dataset.tab}`).classList.remove("hidden");
      if (btn.dataset.tab === "invoices") loadInvoices();
      if (btn.dataset.tab === "payments") loadPaymentMethods();
      if (btn.dataset.tab === "membership") { loadMembership(); loadInviteCodes(); }
    });
  });

  let editingPlanId = null;

  async function loadPlans() {
    const el = document.getElementById("plansList");
    el.innerHTML = '<div class="admin-loading">Loading…</div>';
    try {
      const data = await api("/admin/api/billing/plans");
      if (!data.plans.length) {
        el.innerHTML = '<div class="admin-empty-state">No plans yet — add one above.</div>';
        return;
      }
      el.innerHTML = data.plans.map((p) => `
        <div class="admin-toggle-row">
          <div>
            <div class="admin-toggle-row-label">${escapeHtml(p.name)} — ${p.price > 0 ? `${p.currency} ${p.price}/${p.billing_cycle}` : "Free"} ${p.is_active ? "" : '<span class="admin-badge admin-badge-neutral">inactive</span>'}</div>
            <div class="admin-toggle-row-sub">${escapeHtml(p.description || "")}</div>
          </div>
          <button class="admin-btn admin-btn-secondary admin-btn-sm" data-edit-plan="${p.id}">Edit</button>
        </div>
      `).join("");
      el.querySelectorAll("[data-edit-plan]").forEach((btn) => {
        btn.addEventListener("click", () => openPlanModal(data.plans.find((p) => String(p.id) === btn.dataset.editPlan)));
      });
    } catch (e) {
      el.innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
    }
  }

  const planModal = document.getElementById("planModal");

  function openPlanModal(plan) {
    editingPlanId = plan ? plan.id : null;
    document.getElementById("planModalTitle").textContent = plan ? "Edit Plan" : "Add Plan";
    document.getElementById("planName").value = plan ? plan.name : "";
    document.getElementById("planSlug").value = plan ? plan.slug : "";
    document.getElementById("planDescription").value = plan ? plan.description || "" : "";
    document.getElementById("planPrice").value = plan ? plan.price : 0;
    document.getElementById("planCurrency").value = plan ? plan.currency : "USD";
    document.getElementById("planBillingCycle").value = plan ? plan.billing_cycle : "monthly";
    document.getElementById("planTrialDays").value = plan ? plan.trial_days : 0;
    document.getElementById("planFeatures").value = plan ? plan.features || "" : "";
    document.getElementById("planChatDaily").value = plan ? plan.chat_limit_daily : 0;
    document.getElementById("planChatMonthly").value = plan ? plan.chat_limit_monthly : 0;
    document.getElementById("planUploadLimit").value = plan ? plan.upload_limit_monthly : 0;
    document.getElementById("planVoiceLimit").value = plan ? plan.voice_limit_monthly : 0;
    document.getElementById("planImageLimit").value = plan ? plan.image_limit_monthly : 0;
    document.getElementById("planApiLimit").value = plan ? plan.api_limit_monthly : 0;
    document.getElementById("planStorageLimit").value = plan ? plan.storage_limit_mb : 0;
    document.getElementById("planTokenLimit").value = plan ? plan.token_limit_monthly : 0;
    document.getElementById("planAllowedModels").value = plan ? plan.allowed_models || "" : "";
    document.getElementById("planPrioritySpeed").checked = plan ? plan.priority_speed : false;
    document.getElementById("planActive").checked = plan ? plan.is_active : true;
    document.getElementById("planSortOrder").value = plan ? plan.sort_order : 0;
    document.getElementById("planDeleteBtn").classList.toggle("hidden", !plan);
    planModal.classList.remove("hidden");
  }

  document.getElementById("addPlanBtn").addEventListener("click", () => openPlanModal(null));
  document.getElementById("planModalClose").addEventListener("click", () => planModal.classList.add("hidden"));
  document.getElementById("planModalCancel").addEventListener("click", () => planModal.classList.add("hidden"));

  document.getElementById("planModalSave").addEventListener("click", async () => {
    const payload = {
      name: document.getElementById("planName").value.trim(),
      slug: document.getElementById("planSlug").value.trim(),
      description: document.getElementById("planDescription").value.trim(),
      price: parseFloat(document.getElementById("planPrice").value) || 0,
      currency: document.getElementById("planCurrency").value,
      billing_cycle: document.getElementById("planBillingCycle").value,
      trial_days: parseInt(document.getElementById("planTrialDays").value, 10) || 0,
      features: document.getElementById("planFeatures").value,
      chat_limit_daily: parseInt(document.getElementById("planChatDaily").value, 10) || 0,
      chat_limit_monthly: parseInt(document.getElementById("planChatMonthly").value, 10) || 0,
      upload_limit_monthly: parseInt(document.getElementById("planUploadLimit").value, 10) || 0,
      voice_limit_monthly: parseInt(document.getElementById("planVoiceLimit").value, 10) || 0,
      image_limit_monthly: parseInt(document.getElementById("planImageLimit").value, 10) || 0,
      api_limit_monthly: parseInt(document.getElementById("planApiLimit").value, 10) || 0,
      storage_limit_mb: parseInt(document.getElementById("planStorageLimit").value, 10) || 0,
      token_limit_monthly: parseInt(document.getElementById("planTokenLimit").value, 10) || 0,
      allowed_models: document.getElementById("planAllowedModels").value.trim(),
      priority_speed: document.getElementById("planPrioritySpeed").checked,
      is_active: document.getElementById("planActive").checked,
      sort_order: parseInt(document.getElementById("planSortOrder").value, 10) || 0,
    };
    if (!payload.name || !payload.slug) { toast("Name and slug are required", "error"); return; }
    try {
      if (editingPlanId) {
        await api(`/admin/api/billing/plans/${editingPlanId}`, { method: "PATCH", body: payload });
      } else {
        await api("/admin/api/billing/plans", { method: "POST", body: payload });
      }
      toast("Plan saved");
      planModal.classList.add("hidden");
      loadPlans();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  document.getElementById("planDeleteBtn").addEventListener("click", async () => {
    if (!editingPlanId || !confirm("Delete this plan?")) return;
    try {
      await api(`/admin/api/billing/plans/${editingPlanId}`, { method: "DELETE" });
      toast("Plan deleted");
      planModal.classList.add("hidden");
      loadPlans();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  async function loadInvoices() {
    const tbody = document.getElementById("invoicesTableBody");
    tbody.innerHTML = '<tr><td colspan="7" class="admin-loading">Loading…</td></tr>';
    try {
      const status = document.getElementById("invoiceStatusFilter").value;
      const params = status ? `?status=${status}` : "";
      const data = await api(`/admin/api/billing/invoices${params}`);
      if (!data.invoices.length) {
        tbody.innerHTML = '<tr><td colspan="7"><div class="admin-empty-state">No invoices yet.</div></td></tr>';
        return;
      }
      tbody.innerHTML = data.invoices.map((i) => `
        <tr>
          <td>${escapeHtml(i.username)}</td>
          <td>${escapeHtml(i.plan_name)}</td>
          <td>${i.currency} ${i.amount}</td>
          <td>${escapeHtml(i.payment_method)}</td>
          <td><span class="admin-badge ${i.status === "paid" ? "admin-badge-success" : i.status === "pending" ? "admin-badge-warning" : "admin-badge-neutral"}">${i.status}</span></td>
          <td>${formatDate(i.created_at)}</td>
          <td>${i.status === "pending" ? `<button class="admin-btn admin-btn-primary admin-btn-sm" data-mark-paid="${i.id}">Mark Paid</button>` : ""}</td>
        </tr>
      `).join("");
      tbody.querySelectorAll("[data-mark-paid]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const reference = prompt("Optional payment reference/transaction ID:") || "";
          try {
            await api(`/admin/api/billing/invoices/${btn.dataset.markPaid}/mark-paid`, { method: "POST", body: { reference } });
            toast("Invoice marked paid — subscription activated");
            loadInvoices();
          } catch (e) {
            toast(e.message, "error");
          }
        });
      });
    } catch (e) {
      tbody.innerHTML = `<tr><td colspan="7">${escapeHtml(e.message)}</td></tr>`;
    }
  }
  document.getElementById("invoiceStatusFilter").addEventListener("change", loadInvoices);

  async function loadPaymentMethods() {
    const el = document.getElementById("paymentMethodsList");
    el.innerHTML = '<div class="admin-loading">Loading…</div>';
    try {
      const data = await api("/admin/api/billing/payment-methods");
      el.innerHTML = data.methods.map((m) => `
        <div class="admin-toggle-row">
          <div>
            <div class="admin-toggle-row-label">${escapeHtml(m.display_name)}</div>
            ${m.config.note ? `<div class="admin-toggle-row-sub">${escapeHtml(m.config.note)}</div>` : ""}
            ${m.config.regions ? `<div class="admin-toggle-row-sub">Regions: ${escapeHtml(m.config.regions)}</div>` : ""}
          </div>
          <label class="admin-toggle"><input type="checkbox" data-method="${m.method_key}" ${m.is_enabled ? "checked" : ""}><span class="admin-toggle-slider"></span></label>
        </div>
      `).join("");
      el.querySelectorAll("[data-method]").forEach((toggle) => {
        toggle.addEventListener("change", async () => {
          try {
            await api(`/admin/api/billing/payment-methods/${toggle.dataset.method}`, {
              method: "PATCH", body: { is_enabled: toggle.checked },
            });
            toast(`${toggle.dataset.method} ${toggle.checked ? "enabled" : "disabled"}`);
          } catch (e) {
            toast(e.message, "error");
            toggle.checked = !toggle.checked;
          }
        });
      });
    } catch (e) {
      el.innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
    }
  }

  async function loadMembership() {
    try {
      const data = await api("/admin/api/billing/membership");
      document.getElementById("membershipMode").value = data.membership_mode;
      document.getElementById("premiumMessage").value = data.premium_only_message || "";
      document.getElementById("inviteMessage").value = data.invite_only_message || "";
    } catch (e) {
      toast(e.message, "error");
    }
  }

  document.getElementById("saveMembershipBtn").addEventListener("click", async () => {
    try {
      await api("/admin/api/billing/membership", {
        method: "PATCH",
        body: {
          membership_mode: document.getElementById("membershipMode").value,
          premium_only_message: document.getElementById("premiumMessage").value,
          invite_only_message: document.getElementById("inviteMessage").value,
        },
      });
      toast("Membership settings saved");
    } catch (e) {
      toast(e.message, "error");
    }
  });

  async function loadInviteCodes() {
    const el = document.getElementById("inviteCodesList");
    el.innerHTML = '<div class="admin-loading">Loading…</div>';
    try {
      const data = await api("/admin/api/billing/invite-codes");
      if (!data.codes.length) {
        el.innerHTML = '<div class="admin-empty-state">No invite codes yet.</div>';
        return;
      }
      el.innerHTML = data.codes.map((c) => `
        <div class="admin-toggle-row">
          <div>
            <div class="admin-toggle-row-label" style="font-family:monospace">${escapeHtml(c.code)}</div>
            <div class="admin-toggle-row-sub">${c.uses_count} / ${c.max_uses} used · created ${formatDate(c.created_at)}</div>
          </div>
          <button class="admin-btn admin-btn-danger admin-btn-sm" data-delete-invite="${c.id}">Delete</button>
        </div>
      `).join("");
      el.querySelectorAll("[data-delete-invite]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          if (!confirm("Delete this invite code?")) return;
          try {
            await api(`/admin/api/billing/invite-codes/${btn.dataset.deleteInvite}`, { method: "DELETE" });
            toast("Invite code deleted");
            loadInviteCodes();
          } catch (e) {
            toast(e.message, "error");
          }
        });
      });
    } catch (e) {
      el.innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
    }
  }

  const inviteModal = document.getElementById("inviteModal");
  document.getElementById("addInviteBtn").addEventListener("click", () => {
    document.getElementById("inviteCodeInput").value = "";
    document.getElementById("inviteMaxUses").value = 1;
    inviteModal.classList.remove("hidden");
  });
  document.getElementById("inviteModalClose").addEventListener("click", () => inviteModal.classList.add("hidden"));
  document.getElementById("inviteModalCancel").addEventListener("click", () => inviteModal.classList.add("hidden"));
  document.getElementById("inviteModalSave").addEventListener("click", async () => {
    try {
      await api("/admin/api/billing/invite-codes", {
        method: "POST",
        body: {
          code: document.getElementById("inviteCodeInput").value.trim(),
          max_uses: parseInt(document.getElementById("inviteMaxUses").value, 10) || 1,
        },
      });
      toast("Invite code created");
      inviteModal.classList.add("hidden");
      loadInviteCodes();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  loadPlans();
})();
