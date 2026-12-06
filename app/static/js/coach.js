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

  // La réponse à la question du coach : le bloc est remplacé là où il est.
  // Avant, la page rechargeait sur l'ancre #question et l'écran descendait
  // tout seul. Le bloc garde sa hauteur le temps du remplacement, et le
  // défilement est remis où il était.
  function question(page) {
    const avant = document.getElementById("question");
    const apres = page.getElementById("question");
    if (!avant || !apres) return false;
    avant.className = apres.className;
    avant.innerHTML = apres.innerHTML;      // du HTML rendu par notre serveur
    return true;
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
    } else if (form.dataset.surPlace === "question") {
      const y = window.scrollY;
      if (!question(page)) { location.reload(); return; }
      window.scrollTo({ top: y, behavior: "instant" });
    } else {
      const y = window.scrollY;
      if (!assiduite(form, page)) { location.reload(); return; }
      window.scrollTo({ top: y, behavior: "instant" });
    }
    const msg = page.querySelector(".flash li");
    dire(msg ? msg.textContent : "Enregistré.");
  });
})();

/* Le bilan à la demande : pendant que le coach réfléchit (une à trois
 * minutes), une scène tirée au hasard occupe l'écran : une des siennes, ou
 * un GIF posé dans static/img/coach/. La page demande l'état toutes les deux
 * secondes et se recharge sur le bilan quand il est prêt.
 */
(function () {
  "use strict";
  const bloc = document.querySelector("[data-bilan-demande]");
  if (!bloc) return;
  const form = bloc.querySelector("form");
  const panneau = document.querySelector("[data-reflexion]");
  const scene = panneau.querySelector("[data-scene]");
  const texte = panneau.querySelector("[data-texte]");
  const chrono = panneau.querySelector("[data-chrono]");
  const erreur = document.querySelector("[data-erreur]");
  let gifs = [];
  try { gifs = JSON.parse(bloc.dataset.gifs || "[]"); } catch (e) { gifs = []; }

  // Chaque scène : un petit décor en emoji, animé par la feuille de style.
  const SCENES = [
    { classe: "sc-halteres", html: '<span class="perso">🏋️</span>',
      titre: "Le coach soulève ton dossier" },
    { classe: "sc-tapis", html: '<span class="perso">🏃</span><span class="sol"></span>',
      titre: "Le coach fait son cardio pour réfléchir" },
    { classe: "sc-neurones", html: '<span class="perso">🧠</span><span class="eclair e1">⚡</span><span class="eclair e2">⚡</span><span class="eclair e3">💭</span>',
      titre: "Le coach fait chauffer ses neurones" },
    { classe: "sc-shaker", html: '<span class="perso">🥤</span><span class="bulle b1"></span><span class="bulle b2"></span><span class="bulle b3"></span>',
      titre: "Le coach secoue son shaker" },
    { classe: "sc-reps", html: '<span class="perso">🤔</span><span class="compteur"></span>',
      titre: "Le coach recompte tes reps" },
    { classe: "sc-notes", html: '<span class="perso">📋</span><span class="crayon">✏️</span>',
      titre: "Le coach griffonne ton programme" },
    { classe: "sc-poulet", html: '<span class="perso">🍗</span><span class="perso deux">🍚</span><span class="perso trois">🥦</span>',
      titre: "Le coach jongle avec ta prise de masse" },
  ];

  const PHRASES = [
    "Il compte tes reps sur ses doigts…",
    "Il hésite entre +2,5 kg et +5 kg…",
    "Il relit tes commentaires de salle, même les gros mots…",
    "Il vérifie que tu n'as pas triché sur le RIR…",
    "Il cherche la séance de mercredi sous le canapé…",
    "Il fait ses étirements mentaux…",
    "Il jure qu'il n'a jamais sauté un leg day…",
    "Il demande l'avis de la machine à leg press…",
    "Il range les disques que tu as laissés sur la barre…",
    "Il calcule ta prochaine PR, au gramme près…",
    "Il boit un dernier shaker avant de trancher…",
    "Il prépare une question piège…",
  ];

  function hasard(liste) { return liste[Math.floor(Math.random() * liste.length)]; }

  function melange(liste) {
    const out = liste.slice();
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [out[i], out[j]] = [out[j], out[i]];
    }
    return out;
  }

  function poserScene() {
    // Un GIF a autant de chances qu'une scène maison.
    const choix = hasard(SCENES.map((s) => ({ scene: s })).concat(gifs.map((g) => ({ gif: g }))));
    scene.className = "reflexion-scene";
    scene.textContent = "";
    if (choix.gif) {
      const img = document.createElement("img");
      img.src = choix.gif;
      img.alt = "Le coach réfléchit";
      img.className = "reflexion-gif";
      scene.appendChild(img);
    } else {
      scene.classList.add(choix.scene.classe);
      scene.innerHTML = choix.scene.html;    // nos propres chaînes, rien d'extérieur
      scene.setAttribute("aria-label", choix.scene.titre);
      scene.setAttribute("role", "img");
    }
  }

  let phrases = [], minuteur = null, sondeur = null, debut = null;

  function tic() {
    if (!phrases.length) phrases = melange(PHRASES);
    texte.textContent = phrases.pop();
  }

  function duree() {
    if (!debut) return;
    const s = Math.max(0, Math.round((Date.now() - debut) / 1000));
    chrono.textContent = "Réfléchit depuis " + (s >= 60 ? Math.floor(s / 60) + " min " : "") + (s % 60) + " s";
  }

  function montrer(depuis) {
    debut = depuis ? new Date(depuis).getTime() : Date.now();
    if (isNaN(debut)) debut = Date.now();
    bloc.hidden = true;
    erreur.hidden = true;
    panneau.hidden = false;
    poserScene();
    tic();
    duree();
    clearInterval(minuteur);
    let n = 0;
    minuteur = setInterval(() => {
      n++;
      duree();
      if (n % 4 === 0) tic();                // une phrase toutes les 4 s
      if (n % 20 === 0) poserScene();        // une autre scène toutes les 20 s
    }, 1000);
  }

  function cacher(message) {
    clearInterval(minuteur);
    clearTimeout(sondeur);
    panneau.hidden = true;
    bloc.hidden = false;
    form.querySelector("button").disabled = false;
    if (message) { erreur.textContent = message; erreur.hidden = false; }
  }

  async function sonder() {
    let e;
    try {
      const res = await fetch(bloc.dataset.etat, { headers: { Accept: "application/json" } });
      if (!res.ok) throw new Error("HTTP " + res.status);
      e = await res.json();
    } catch (err) {
      sondeur = setTimeout(sonder, 4000);     // le wifi de la salle : on insiste
      return;
    }
    if (e.etat === "en_cours") {
      const t = new Date(e.debut).getTime();  // heure de Paris des deux côtés
      if (!isNaN(t)) debut = t;
      sondeur = setTimeout(sonder, 2000);
    } else if (e.etat === "fini") {
      clearInterval(minuteur);
      scene.className = "reflexion-scene sc-fini";
      scene.innerHTML = '<span class="perso">💪</span>';
      texte.textContent = e.erreur || "Bilan prêt !";
      setTimeout(() => {
        location.hash = "bilan";
        location.reload();
      }, e.erreur ? 3500 : 1200);
    } else if (e.etat === "erreur") {
      cacher(e.erreur || "Le coach n'a pas pu écrire le bilan.");
    } else {
      // « repos » : le serveur a redémarré pendant la réflexion.
      cacher("Le coach a été interrompu (redémarrage du serveur ?) : relance-le.");
    }
  }

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const bouton = form.querySelector("button");
    bouton.disabled = true;
    let e;
    try {
      const res = await fetch(form.action, { method: "POST", headers: { Accept: "application/json" } });
      if (!res.ok) throw new Error("HTTP " + res.status);
      e = await res.json();
    } catch (err) {
      cacher("Demande pas partie : vérifie la connexion, puis réessaie.");
      return;
    }
    montrer(e.debut);
    sondeur = setTimeout(sonder, 2000);
  });

  // Page rechargée pendant la réflexion : on reprend l'animation.
  if (bloc.hasAttribute("data-reflechit")) {
    montrer();
    sonder();
  }
})();
