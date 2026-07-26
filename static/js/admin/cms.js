(function () {
  "use strict";
  const { api, toast, escapeHtml } = window.AdminCore;

  let settingsCache = {};

  // ---------- Tabs ----------
  const tabButtons = document.querySelectorAll(".cms-tab-btn");
  const tabPanels = document.querySelectorAll(".cms-tab-panel");
  tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      tabButtons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      tabPanels.forEach((p) => p.classList.add("hidden"));
      document.getElementById(`tab-${btn.dataset.tab}`).classList.remove("hidden");
      if (btn.dataset.tab === "faq") loadFaqs();
      if (btn.dataset.tab === "announcements") loadAnnouncements();
    });
  });

  // ---------- Settings load/populate ----------
  async function loadSettings() {
    try {
      const data = await api("/admin/api/cms/settings");
      settingsCache = data.settings;
      document.querySelectorAll("[data-key]").forEach((el) => {
        const key = el.dataset.key;
        if (!(key in settingsCache)) return;
        const value = settingsCache[key];
        if (el.type === "checkbox") {
          el.checked = !!value;
        } else {
          el.value = value == null ? "" : value;
        }
      });
    } catch (e) {
      toast(e.message, "error");
    }
  }

  document.querySelectorAll(".cms-save-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const panel = document.getElementById(`tab-${btn.dataset.tab}`);
      const updates = {};
      panel.querySelectorAll("[data-key]").forEach((el) => {
        const key = el.dataset.key;
        if (el.dataset.type === "bool") {
          updates[key] = el.checked;
        } else {
          updates[key] = el.value;
        }
      });
      btn.disabled = true;
      try {
        await api("/admin/api/cms/settings", { method: "PATCH", body: updates });
        toast("Settings saved");
      } catch (e) {
        toast(e.message, "error");
      } finally {
        btn.disabled = false;
      }
    });
  });

  // ---------- FAQ ----------
  let faqEditingId = null;
  const faqModal = document.getElementById("faqModal");

  async function loadFaqs() {
    const el = document.getElementById("faqList");
    el.innerHTML = '<div class="admin-loading">Loading…</div>';
    try {
      const data = await api("/admin/api/cms/faqs");
      if (!data.faqs.length) {
        el.innerHTML = '<div class="admin-empty-state">No FAQs yet — add one above.</div>';
        return;
      }
      el.innerHTML = data.faqs.map((f) => `
        <div class="admin-toggle-row">
          <div style="max-width:75%">
            <div class="admin-toggle-row-label">${escapeHtml(f.question)}</div>
            <div class="admin-toggle-row-sub">${escapeHtml(f.answer)}</div>
          </div>
          <div class="admin-table-actions">
            <button class="admin-btn admin-btn-secondary admin-btn-sm" data-edit-faq="${f.id}" data-question="${escapeHtml(f.question)}" data-answer="${escapeHtml(f.answer)}">Edit</button>
            <button class="admin-btn admin-btn-danger admin-btn-sm" data-delete-faq="${f.id}">Delete</button>
          </div>
        </div>
      `).join("");
    } catch (e) {
      el.innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
    }
  }

  document.getElementById("addFaqBtn").addEventListener("click", () => {
    faqEditingId = null;
    document.getElementById("faqQuestion").value = "";
    document.getElementById("faqAnswer").value = "";
    faqModal.classList.remove("hidden");
  });

  document.getElementById("faqList").addEventListener("click", async (e) => {
    const editBtn = e.target.closest("[data-edit-faq]");
    const delBtn = e.target.closest("[data-delete-faq]");
    if (editBtn) {
      faqEditingId = editBtn.dataset.editFaq;
      document.getElementById("faqQuestion").value = editBtn.dataset.question;
      document.getElementById("faqAnswer").value = editBtn.dataset.answer;
      faqModal.classList.remove("hidden");
    } else if (delBtn) {
      if (!confirm("Delete this FAQ?")) return;
      try {
        await api(`/admin/api/cms/faqs/${delBtn.dataset.deleteFaq}`, { method: "DELETE" });
        toast("FAQ deleted");
        loadFaqs();
      } catch (err) {
        toast(err.message, "error");
      }
    }
  });

  document.getElementById("faqModalClose").addEventListener("click", () => faqModal.classList.add("hidden"));
  document.getElementById("faqModalCancel").addEventListener("click", () => faqModal.classList.add("hidden"));
  document.getElementById("faqModalSave").addEventListener("click", async () => {
    const question = document.getElementById("faqQuestion").value.trim();
    const answer = document.getElementById("faqAnswer").value.trim();
    if (!question || !answer) { toast("Question and answer are required", "error"); return; }
    try {
      if (faqEditingId) {
        await api(`/admin/api/cms/faqs/${faqEditingId}`, { method: "PATCH", body: { question, answer } });
      } else {
        await api("/admin/api/cms/faqs", { method: "POST", body: { question, answer } });
      }
      toast("FAQ saved");
      faqModal.classList.add("hidden");
      loadFaqs();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  // ---------- Announcements ----------
  let announcementEditingId = null;
  const announcementModal = document.getElementById("announcementModal");

  async function loadAnnouncements() {
    const el = document.getElementById("announcementsList");
    el.innerHTML = '<div class="admin-loading">Loading…</div>';
    try {
      const data = await api("/admin/api/cms/announcements");
      if (!data.announcements.length) {
        el.innerHTML = '<div class="admin-empty-state">No announcements yet.</div>';
        return;
      }
      el.innerHTML = data.announcements.map((a) => `
        <div class="admin-toggle-row">
          <div style="max-width:75%">
            <div class="admin-toggle-row-label">${escapeHtml(a.title)} ${a.is_active ? '<span class="admin-badge admin-badge-success">active</span>' : '<span class="admin-badge admin-badge-neutral">inactive</span>'}</div>
            <div class="admin-toggle-row-sub">${escapeHtml(a.body || "")}</div>
          </div>
          <div class="admin-table-actions">
            <button class="admin-btn admin-btn-secondary admin-btn-sm" data-edit-ann="${a.id}" data-title="${escapeHtml(a.title)}" data-body="${escapeHtml(a.body || "")}" data-active="${a.is_active}">Edit</button>
            <button class="admin-btn admin-btn-danger admin-btn-sm" data-delete-ann="${a.id}">Delete</button>
          </div>
        </div>
      `).join("");
    } catch (e) {
      el.innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
    }
  }

  document.getElementById("addAnnouncementBtn").addEventListener("click", () => {
    announcementEditingId = null;
    document.getElementById("announcementTitle").value = "";
    document.getElementById("announcementBody").value = "";
    document.getElementById("announcementActive").checked = true;
    announcementModal.classList.remove("hidden");
  });

  document.getElementById("announcementsList").addEventListener("click", async (e) => {
    const editBtn = e.target.closest("[data-edit-ann]");
    const delBtn = e.target.closest("[data-delete-ann]");
    if (editBtn) {
      announcementEditingId = editBtn.dataset.editAnn;
      document.getElementById("announcementTitle").value = editBtn.dataset.title;
      document.getElementById("announcementBody").value = editBtn.dataset.body;
      document.getElementById("announcementActive").checked = editBtn.dataset.active === "true";
      announcementModal.classList.remove("hidden");
    } else if (delBtn) {
      if (!confirm("Delete this announcement?")) return;
      try {
        await api(`/admin/api/cms/announcements/${delBtn.dataset.deleteAnn}`, { method: "DELETE" });
        toast("Announcement deleted");
        loadAnnouncements();
      } catch (err) {
        toast(err.message, "error");
      }
    }
  });

  document.getElementById("announcementModalClose").addEventListener("click", () => announcementModal.classList.add("hidden"));
  document.getElementById("announcementModalCancel").addEventListener("click", () => announcementModal.classList.add("hidden"));
  document.getElementById("announcementModalSave").addEventListener("click", async () => {
    const title = document.getElementById("announcementTitle").value.trim();
    const body = document.getElementById("announcementBody").value.trim();
    const is_active = document.getElementById("announcementActive").checked;
    if (!title) { toast("Title is required", "error"); return; }
    try {
      if (announcementEditingId) {
        await api(`/admin/api/cms/announcements/${announcementEditingId}`, { method: "PATCH", body: { title, body, is_active } });
      } else {
        await api("/admin/api/cms/announcements", { method: "POST", body: { title, body, is_active } });
      }
      toast("Announcement saved");
      announcementModal.classList.add("hidden");
      loadAnnouncements();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  loadSettings();
})();
