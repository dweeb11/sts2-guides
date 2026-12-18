/* Card tilt, foil light, scroll reveal. */
(function () {
  "use strict";
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  if (!reduce && "IntersectionObserver" in window) {
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add("is-in");
            io.unobserve(e.target);
          }
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.12 }
    );
    document.querySelectorAll(".reveal").forEach((el) => io.observe(el));
  } else {
    document.querySelectorAll(".reveal").forEach((el) => el.classList.add("is-in"));
  }

  if (reduce) return;

  function wireTilt(el) {
    const max = 10;
    function onMove(e) {
      const r = el.getBoundingClientRect();
      const px = (e.clientX - r.left) / r.width;
      const py = (e.clientY - r.top) / r.height;
      const rx = (0.5 - py) * max;
      const ry = (px - 0.5) * max;
      el.style.transform = `rotateX(${rx}deg) rotateY(${ry}deg)`;
      const foil = el.querySelector(".foil");
      if (foil) foil.classList.add("is-lit");
    }
    function reset() {
      el.style.transform = "";
      const foil = el.querySelector(".foil");
      if (foil) foil.classList.remove("is-lit");
    }
    el.addEventListener("pointermove", onMove);
    el.addEventListener("pointerleave", reset);
    el.addEventListener("pointercancel", reset);
  }

  document.querySelectorAll(".card-tilt").forEach(wireTilt);

  document.querySelectorAll(".foil").forEach((foil) => {
    foil.addEventListener("click", () => {
      if (window.matchMedia("(hover: hover)").matches) return;
      foil.classList.add("is-lit");
      setTimeout(() => foil.classList.remove("is-lit"), 900);
    });
  });
})();
