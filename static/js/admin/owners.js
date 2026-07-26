(function () {
  "use strict";
  const { api, toast, escapeHtml } = window.AdminCore;
  let editingId = null;

  async function loadOwners() {
    const el = document.getElementById("ownersList");
    el.innerHTML = '<div class="admin-loading">Loading…</div>';
    try {
      const data = await api("/admin/api/owners");
      if (!data.owners.length) {
        el.innerHTML = '<div class="admin-empty-state">No owners yet — add one above.</div>';
        return;
      }
      el.innerHTML = data.owners.map((o) => `
        <div class="admin-toggle-row">
          <div class="admin-inline-row">
            ${o.photo_path ? `<img src="${o.photo_path}" style="width:44px;height:44px;border-radius:10px;object-fit:cover">` : `<div class="admin-avatar">${escapeHtml(o.name.slice(0,2).toUpperCase())}</div>`}
            <div>
              <div class="admin-toggle-row-label">${escapeHtml(o.name)} ${o.is_visible ? "" : '<span class="admin-badge admin-badge-neutral">hidden</span>'}</div>
              <div class="admin-toggle-row-sub">${escapeHtml(o.role || "")}</div>
            </div>
          </div>
          <button class="admin-btn admin-btn-secondary admin-btn-sm" data-edit="${o.id}">Edit</button>
        </div>
      `).join("");

      el.querySelectorAll("[data-edit]").forEach((btn) => {
        btn.addEventListener("click", () => openOwnerModal(data.owners.find((o) => String(o.id) === btn.dataset.edit)));
      });
    } catch (e) {
      el.innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
    }
  }

  const ownerModal = document.getElementById("ownerModal");
  const photoPreview = document.getElementById("ownerPhotoPreview");

  function openOwnerModal(owner) {
    editingId = owner ? owner.id : null;
    document.getElementById("ownerModalTitle").textContent = owner ? "Edit Owner" : "Add Owner";
    document.getElementById("ownerName").value = owner ? owner.name : "";
    document.getElementById("ownerRole").value = owner ? owner.role || "" : "";
    document.getElementById("ownerBio").value = owner ? owner.bio || "" : "";
    document.getElementById("ownerTelegram").value = owner ? owner.telegram || "" : "";
    document.getElementById("ownerWhatsapp").value = owner ? owner.whatsapp || "" : "";
    document.getElementById("ownerFacebook").value = owner ? owner.facebook || "" : "";
    document.getElementById("ownerInstagram").value = owner ? owner.instagram || "" : "";
    document.getElementById("ownerLinkedin").value = owner ? owner.linkedin || "" : "";
    document.getElementById("ownerGithub").value = owner ? owner.github || "" : "";
    document.getElementById("ownerSortOrder").value = owner ? owner.sort_order : 0;
    document.getElementById("ownerVisible").checked = owner ? owner.is_visible : true;
    document.getElementById("ownerDeleteBtn").classList.toggle("hidden", !owner);
    if (owner && owner.photo_path) {
      photoPreview.src = owner.photo_path;
      photoPreview.classList.remove("hidden");
    } else {
      photoPreview.classList.add("hidden");
    }
    document.getElementById("ownerPhotoInput").value = "";
    ownerModal.classList.remove("hidden");
  }

  document.getElementById("addOwnerBtn").addEventListener("click", () => openOwnerModal(null));
  document.getElementById("ownerModalClose").addEventListener("click", () => ownerModal.classList.add("hidden"));
  document.getElementById("ownerModalCancel").addEventListener("click", () => ownerModal.classList.add("hidden"));

  document.getElementById("ownerModalSave").addEventListener("click", async () => {
    const payload = {
      name: document.getElementById("ownerName").value.trim(),
      role: document.getElementById("ownerRole").value.trim(),
      bio: document.getElementById("ownerBio").value.trim(),
      telegram: document.getElementById("ownerTelegram").value.trim(),
      whatsapp: document.getElementById("ownerWhatsapp").value.trim(),
      facebook: document.getElementById("ownerFacebook").value.trim(),
      instagram: document.getElementById("ownerInstagram").value.trim(),
      linkedin: document.getElementById("ownerLinkedin").value.trim(),
      github: document.getElementById("ownerGithub").value.trim(),
      sort_order: parseInt(document.getElementById("ownerSortOrder").value, 10) || 0,
      is_visible: document.getElementById("ownerVisible").checked,
    };
    if (!payload.name) { toast("Name is required", "error"); return; }

    try {
      let ownerId = editingId;
      if (editingId) {
        await api(`/admin/api/owners/${editingId}`, { method: "PATCH", body: payload });
      } else {
        const created = await api("/admin/api/owners", { method: "POST", body: payload });
        ownerId = created.owner.id;
      }

      const photoFile = document.getElementById("ownerPhotoInput").files[0];
      if (photoFile) {
        const formData = new FormData();
        formData.append("file", photoFile);
        await api(`/admin/api/owners/${ownerId}/photo`, { method: "POST", body: formData });
      }

      toast("Owner saved");
      ownerModal.classList.add("hidden");
      loadOwners();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  document.getElementById("ownerDeleteBtn").addEventListener("click", async () => {
    if (!editingId || !confirm("Delete this owner?")) return;
    try {
      await api(`/admin/api/owners/${editingId}`, { method: "DELETE" });
      toast("Owner deleted");
      ownerModal.classList.add("hidden");
      loadOwners();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  loadOwners();
})();
