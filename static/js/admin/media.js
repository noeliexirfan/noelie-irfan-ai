(function () {
  "use strict";
  const { api, toast, escapeHtml, formatBytes, formatDate } = window.AdminCore;
  let renamingId = null;

  const IMAGE_EXT = new Set(["png", "jpg", "jpeg", "gif", "webp", "svg", "ico"]);

  function extOf(filename) {
    return (filename.split(".").pop() || "").toLowerCase();
  }

  async function loadMedia() {
    const grid = document.getElementById("mediaGrid");
    grid.innerHTML = '<div class="admin-loading">Loading…</div>';
    try {
      const data = await api("/admin/api/media");
      if (!data.media.length) {
        grid.innerHTML = '<div class="admin-empty-state">No media uploaded yet.</div>';
        return;
      }
      grid.innerHTML = data.media.map((m) => {
        const isImg = IMAGE_EXT.has(extOf(m.filename));
        return `
        <div class="admin-media-item">
          ${isImg ? `<img src="${m.url}" class="admin-media-thumb" alt="${escapeHtml(m.filename)}">` : `<div class="admin-media-thumb" style="display:flex;align-items:center;justify-content:center;font-size:28px">🎬</div>`}
          <div class="admin-media-info">
            <div class="admin-media-name" title="${escapeHtml(m.filename)}">${escapeHtml(m.filename)}</div>
            <div class="admin-media-size">${formatBytes(m.file_size_bytes)} · ${m.media_type}</div>
          </div>
          <div class="admin-media-actions">
            <button class="admin-btn admin-btn-secondary admin-btn-sm" data-rename="${m.id}" data-name="${escapeHtml(m.filename)}">✎</button>
            <label class="admin-btn admin-btn-secondary admin-btn-sm" style="cursor:pointer">⇄<input type="file" data-replace="${m.id}" class="hidden"></label>
            <button class="admin-btn admin-btn-danger admin-btn-sm" data-delete="${m.id}">🗑</button>
          </div>
        </div>`;
      }).join("");

      grid.querySelectorAll("[data-rename]").forEach((btn) => {
        btn.addEventListener("click", () => {
          renamingId = btn.dataset.rename;
          document.getElementById("renameMediaInput").value = btn.dataset.name;
          document.getElementById("renameMediaModal").classList.remove("hidden");
        });
      });
      grid.querySelectorAll("[data-replace]").forEach((input) => {
        input.addEventListener("change", async () => {
          const file = input.files[0];
          if (!file) return;
          const formData = new FormData();
          formData.append("file", file);
          try {
            await api(`/admin/api/media/${input.dataset.replace}/replace`, { method: "POST", body: formData });
            toast("File replaced");
            loadMedia();
          } catch (e) {
            toast(e.message, "error");
          }
        });
      });
      grid.querySelectorAll("[data-delete]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          if (!confirm("Delete this file?")) return;
          try {
            await api(`/admin/api/media/${btn.dataset.delete}`, { method: "DELETE" });
            toast("File deleted");
            loadMedia();
          } catch (e) {
            toast(e.message, "error");
          }
        });
      });
    } catch (e) {
      grid.innerHTML = `<div class="admin-empty-state">${escapeHtml(e.message)}</div>`;
    }
  }

  document.getElementById("mediaUploadBtn").addEventListener("click", async () => {
    const fileInput = document.getElementById("mediaUploadInput");
    const file = fileInput.files[0];
    if (!file) { toast("Choose a file first", "error"); return; }
    const formData = new FormData();
    formData.append("file", file);
    formData.append("media_type", document.getElementById("uploadMediaType").value);
    try {
      await api("/admin/api/media/upload", { method: "POST", body: formData });
      toast("File uploaded");
      fileInput.value = "";
      loadMedia();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  document.getElementById("renameMediaClose").addEventListener("click", () => document.getElementById("renameMediaModal").classList.add("hidden"));
  document.getElementById("renameMediaCancel").addEventListener("click", () => document.getElementById("renameMediaModal").classList.add("hidden"));
  document.getElementById("renameMediaSave").addEventListener("click", async () => {
    const filename = document.getElementById("renameMediaInput").value.trim();
    if (!filename) return;
    try {
      await api(`/admin/api/media/${renamingId}`, { method: "PATCH", body: { filename } });
      toast("File renamed");
      document.getElementById("renameMediaModal").classList.add("hidden");
      loadMedia();
    } catch (e) {
      toast(e.message, "error");
    }
  });

  loadMedia();
})();
