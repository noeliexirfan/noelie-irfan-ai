(function () {
  "use strict";
  const { api, toast, escapeHtml } = window.AdminCore;
  let editingId = null;

  function stars(rating) {
    return "★".repeat(rating) + "☆".repeat(5 - rating);
  }

  async function loadTestimonials() {
    const el = document.getElementById("testimonialsList");
    el.innerHTML = '<div class="admin-loading">Loading…</div>';
    try {
      const data = await api("/admin/api/testimonials");
      if (!data.testimonials.length) {
        el.innerHTML = '<div class="admin-empty-state">No testimonials yet — add one above.</div>';
        return;
      }
      el.innerHTML = data.testimonials.map((t) => `
        <div class="admin-toggle-row">
          <div style="max-width:75%">
            <div class="admin-toggle-row-label">${escapeHtml(t.author_name)} ${t.is_visible ? "" : '<span class="admin-badge admin-badge-neutral">hidden</span>'}</div>
            <div class="admin-toggle-row-sub">${escapeHtml(t.author_title || "")} · ${stars(t.rating)}</div>
            <div class="admin-toggle-row-sub">"${escapeHtml(t.quote)}"</div>
          </div>
          <button class="admin-btn admin-btn-secondary admin-btn-sm" data-edit="${t.id}">Edit</button>
        </div>
      `).join("");
      el.querySelectorAll("[data-edit]").forEach((btn) => {
        btn.addEventListener("click", () => openModal(data.testimonials.find((t) => String(t.id) === btn.dataset.edit)));
      });
    } catch (e) {
      el.innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
    }
  }

  const modal = document.getElementById("testimonialModal");

  function openModal(t) {
    editingId = t ? t.id : null;
    document.getElementById("testimonialModalTitle").textContent = t ? "Edit Testimonial" : "Add Testimonial";
    document.getElementById("testimonialAuthor").value = t ? t.author_name : "";
    document.getElementById("testimonialTitle").value = t ? t.author_title || "" : "";
    document.getElementById("testimonialQuote").value = t ? t.quote : "";
    document.getElementById("testimonialRating").value = t ? t.rating : 5;
    document.getElementById("testimonialVisible").checked = t ? t.is_visible : true;
    document.getElementById("testimonialDeleteBtn").classList.toggle("hidden", !t);
    modal.classList.remove("hidden");
  }

  document.getElementById("addTestimonialBtn").addEventListener("click", () => openModal(null));
  document.getElementById("testimonialModalClose").addEventListener("click", () => modal.classList.add("hidden"));
  document.getElementById("testimonialModalCancel").addEventListener("click", () => modal.classList.add("hidden"));

  document.getElementById("testimonialModalSave").addEventListener("click", async () => {
    const payload = {
      author_name: document.getElementById("testimonialAuthor").value.trim(),
      author_title: document.getElementById("testimonialTitle").value.trim(),
      quote: document.getElementById("testimonialQuote").value.trim(),
      rating: parseInt(document.getElementById("testimonialRating").value, 10) || 5,
      is_visible: document.getElementById("testimonialVisible").checked,
    };
    if (!payload.author_name || !payload.quote) { toast("Author name and quote are required", "error"); return; }
    try {
      if (editingId) {
        await api(`/admin/api/testimonials/${editingId}`, { method: "PATCH", body: payload });
      } else {
        await api("/admin/api/testimonials", { method: "POST", body: payload });
      }
      toast("Testimonial saved");
      modal.classList.add("hidden");
      loadTestimonials();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  document.getElementById("testimonialDeleteBtn").addEventListener("click", async () => {
    if (!editingId || !confirm("Delete this testimonial?")) return;
    try {
      await api(`/admin/api/testimonials/${editingId}`, { method: "DELETE" });
      toast("Testimonial deleted");
      modal.classList.add("hidden");
      loadTestimonials();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  loadTestimonials();
})();
