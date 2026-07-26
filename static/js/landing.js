(function () {
  "use strict";

  const el = document.getElementById("heroTyping");
  if (!el) return;

  const fullText =
    "Photosynthesis converts light energy into chemical energy stored in glucose, " +
    "using carbon dioxide and water inside plant cells...";

  let i = 0;
  let typing = true;

  function tick() {
    if (typing) {
      if (i <= fullText.length) {
        el.textContent = fullText.slice(0, i);
        i++;
        setTimeout(tick, 18 + Math.random() * 22);
      } else {
        typing = false;
        setTimeout(tick, 2600);
      }
    } else {
      if (i > 0) {
        i -= 3;
        el.textContent = fullText.slice(0, Math.max(i, 0));
        setTimeout(tick, 10);
      } else {
        typing = true;
        setTimeout(tick, 500);
      }
    }
  }

  // Only run when visible to avoid wasted work off-screen
  if ("IntersectionObserver" in window) {
    const obs = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          tick();
          obs.disconnect();
        }
      });
    });
    obs.observe(el);
  } else {
    tick();
  }
})();
