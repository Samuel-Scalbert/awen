/* Page Coach : répondre sans que l'écran bouge.
 *
 * Qualifier une séance ou appliquer un conseil rechargeait la page, qui
 * sautait ailleurs sous le doigt. Les formulaires data-sur-place partent
 * désormais en arrière-plan, et seul ce qui a changé est remplacé. La ligne
 * qualifiée garde sa place : le tri se refait à la prochaine visite. Sans
 * script, ou si la connexion manque, le formulaire fonctionne comme avant.
 */
(function () {
  "use strict";
  const etat = document.getElementById("coach-etat");
  let cache = null;

  function dire(texte) {
    if (!etat || !texte) return;
    etat.textContent = texte;
    etat.hidden = false;
    clearTimeout(cache);
    cache = setTimeout(() => { etat.hidden = true; }, 4000);
  }

  function assiduite(form, page) {
    const ligne = form.closest("tr");
    const neuve = page.querySelector('tr[data-jour="' + ligne.dataset.jour + '"]');
    if (!neuve) return false;
    // Un bouton de moins : sans cette hauteur, les lignes du dessous remontent.
    ligne.style.height = ligne.getBoundingClientRect().height + "px";
    ligne.className = neuve.className;
    ligne.innerHTML = neuve.innerHTML;      // du HTML rendu par notre serveur
    const avant = document.getElementById("assiduite-chiffres");
    const apres = page.getElementById("assiduite-chiffres");
    if (avant && apres) avant.innerHTML = apres.innerHTML;
    return true;
  }

  // Le conseil appliqué s'en va, ainsi que tout autre conseil de charge sur
  // le même exercice : il a été calculé sur l'ancienne.
  function conseil(form) {
    const id = form.closest("[data-exercice]").dataset.exercice;
    document.querySelectorAll('[data-exercice="' + id + '"]').forEach((li) => {
      const liste = li.parentElement;
      li.remove();
      const titre = liste.previousElementSibling;
      if (!liste.children.length && titre && titre.matches(".bilan-titre")) {
        titre.remove();
        liste.remove();
      }
    });
  }

  // Délégué : une ligne remplacée apporte de nouveaux formulaires.
  document.addEventListener("submit", async (e) => {
    const form = e.target.closest("form[data-sur-place]");
    if (!form) return;
    e.preventDefault();
    const boutons = form.querySelectorAll("button");
    boutons.forEach((b) => { b.disabled = true; });
    let page;
    try {
      const res = await fetch(form.action, { method: "POST", body: new FormData(form) });
      if (!res.ok) throw new Error("HTTP " + res.status);
      page = new DOMParser().parseFromString(await res.text(), "text/html");
    } catch (err) {
      boutons.forEach((b) => { b.disabled = false; });
      dire("Pas enregistré : vérifie la connexion, puis réessaie.");
      return;
    }
    if (form.dataset.surPlace === "conseil") {
      conseil(form);
    } else {
      const y = window.scrollY;
      if (!assiduite(form, page)) { location.reload(); return; }
      window.scrollTo({ top: y, behavior: "instant" });
    }
    const msg = page.querySelector(".flash li");
    dire(msg ? msg.textContent : "Enregistré.");
  });
})();
