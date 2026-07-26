document.addEventListener("DOMContentLoaded", () => {
  const container = document.getElementById("flashContainer");
  if (!container) return;
  setTimeout(() => {
    container.querySelectorAll(".flash").forEach((el) => {
      el.style.transition = "opacity 0.3s ease, transform 0.3s ease";
      el.style.opacity = "0";
      el.style.transform = "translateY(-10px)";
      setTimeout(() => el.remove(), 300);
    });
  }, 4500);
});
