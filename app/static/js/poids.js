/* Historique des poids : toucher (ou survoler) le graphique montre la séance
 * la plus proche. On vise une date, jamais un point de quatre pixels. */
(function () {
  "use strict";
  document.querySelectorAll("svg[data-temps]").forEach((svg) => {
    const pts = Array.from(svg.querySelectorAll(".pt"));
    const out = svg.closest("figure").querySelector(".temps-detail");
    const curseur = svg.querySelector(".curseur");
    if (!pts.length || !out) return;

    function montre(p) {
      const d = p.dataset;
      pts.forEach((q) => q.classList.toggle("on", q === p));
      curseur.setAttribute("x1", d.x);
      curseur.setAttribute("x2", d.x);
      // textContent : le détail cite les notes tapées en salle.
      out.querySelector("strong").textContent = d.charge;
      out.querySelector("span").textContent = d.quand;
      out.querySelector("em").textContent = d.detail;
    }
    function vise(e) {
      const r = svg.getBoundingClientRect();
      if (!r.width) return;
      const x = (e.clientX - r.left) * svg.viewBox.baseVal.width / r.width;
      montre(pts.reduce((a, b) =>
        Math.abs(b.dataset.x - x) < Math.abs(a.dataset.x - x) ? b : a));
    }
    svg.addEventListener("pointermove", vise);
    svg.addEventListener("pointerdown", vise);
    pts.forEach((p) => p.addEventListener("focus", () => montre(p)));
    montre(pts[pts.length - 1]);
  });
})();
