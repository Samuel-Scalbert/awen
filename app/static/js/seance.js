/* Séance : la carte des exercices, un exercice ouvert à la fois, la saisie.
 *
 * Tout ce qu'il faut savoir d'un exercice arrive dans data-card. Les charges
 * sont en kilos, telles qu'écrites sur la machine (90 lb : 41), et avancent
 * d'un cran de la pile à la fois (step, dans l'unité de la pile ; factor,
 * kilos par unité selon les étiquettes ; dec, leurs décimales) : le script
 * ne propose jamais une charge qui n'existe pas sur la pile.
 *
 * Rien ne bouge sans un geste. La page ne défile pas et ne change pas
 * d'exercice toute seule : un téléphone reposé entre deux séries doit
 * retrouver l'écran qu'il a quitté.
 */
(function () {
  "use strict";

  const root = document.getElementById("seance");
  if (!root) return;
  const R = root.dataset;
  const MODE = R.mode;
  const KEY = "awen-seance-" + R.workout;
  const REDUCED = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- état persistant (survit à la sortie de l'appli) ---------- */
  function load() {
    try { return JSON.parse(localStorage.getItem(KEY)) || {}; }
    catch (e) { return {}; }
  }
  function save(patch) {
    const st = Object.assign(load(), patch);
    try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) { /* mode privé */ }
    return st;
  }
  function remember(map, id, value) {
    const st = load();
    st[map] = st[map] || {};
    if (value === null) delete st[map][id]; else st[map][id] = value;
    save(st);
  }

  const num = (v) => String(Math.round((+v || 0) * 100) / 100).replace(".", ",");
  const read = (input) => parseFloat(String(input.value).replace(",", ".")) || 0;
  const plural = (n, word) => n + " " + word + (Math.abs(n) > 1 ? "s" : "");

  /* ---------- les crans de la machine ---------- */
  // Arrondi « à l'école », comme les étiquettes : entier sur les crans de
  // 10 lb (40,5 donne 41), dixième sur les poulies, centième en kilos.
  const round = (v, dec) => {
    const k = Math.pow(10, dec);
    return Math.max(0, Math.floor(v * k + 0.5 + 1e-9) / k);
  };
  const perNotch = (d) => d.step * d.factor;          // ~4,5 kg pour 10 lb
  const label = (d, v) => round(Math.max(0, Math.floor(v / perNotch(d) + 0.5)) * perNotch(d), d.dec);
  // Le poids d'appoint (3,4 sur la presse triceps) s'ajoute à un cran :
  // 57,4 se lit 54 + 3,4. On le reconnaît à ce qu'il reste une étiquette de
  // cran une fois l'appoint retiré, et que la valeur n'en est pas une.
  const split = (d, v) => {
    const e = d.extra || 0;
    if (e && v >= e && Math.abs(label(d, v) - v) > 0.05 &&
        Math.abs(label(d, v - e) - (v - e)) < 0.05) {
      return { base: v - e, on: true };
    }
    return { base: v, on: false };
  };
  const join = (d, base, on) => on ? round(base + d.extra, 2) : base;
  const tidy = (d, v) => {
    const s = split(d, v);
    return join(d, round(s.base, d.dec), s.on);
  };
  // n crans au-dessus (ou au-dessous) de la charge v : on retrouve le cran
  // de l'étiquette, on bouge d'un cran, on rend l'étiquette du nouveau.
  // L'appoint reste comme il était : seule la pile bouge.
  const notch = (d, v, n) => {
    const s = split(d, v);
    const base = round(Math.max(0, Math.floor(s.base / perNotch(d) + 0.5) + n) * perNotch(d), d.dec);
    return join(d, base, s.on);
  };
  // Mettre ou retirer l'appoint, sans toucher au cran.
  const toggleExtra = (d, v) => {
    const s = split(d, v);
    return s.on ? round(s.base, d.dec) : join(d, label(d, s.base), true);
  };
  // Même cran : 43 kg tapés de tête autrefois et 45 aujourd'hui sur la même pile.
  const sameLoad = (d, a, b) => Math.abs(a - b) < perNotch(d) / 2;

  /* ---------- les exercices ---------- */
  const cards = [];
  document.querySelectorAll(".exo-panel").forEach((panel) => {
    const data = JSON.parse(panel.dataset.card);
    cards.push({
      id: String(data.id),
      data,
      panel,
      tile: document.querySelector('.exo-tile[data-exo="' + data.id + '"]'),
      form: panel.querySelector(".set-form"),
      list: panel.querySelector(".sets-table"),
      advice: panel.querySelector(".set-advice"),
      fini: panel.querySelector(".exo-fini"),
    });
  });
  const byId = (id) => cards.find((c) => c.id === String(id));
  const empty = document.getElementById("exo-empty");

  /* ---------- une série, en texte ---------- */
  function setText(d, s, withUnit) {
    if (d.kind === "sec") return s.reps + " s";
    if (!d.loaded || !s.v) return plural(s.reps, "rep");
    return s.reps + " × " + num(s.v) + (withUnit ? " kg" : "");
  }

  /* Ce qui a changé depuis la dernière fois, série par série. La charge
     passe avant les reps : après une montée de charge, perdre deux reps est
     attendu, et c'est bien une progression. Sur une machine d'assistance,
     moins d'assistance veut dire plus fort. */
  function delta(d, now, before) {
    if (!now || !before) return null;
    if (d.loaded && !sameLoad(d, now.v, before.v)) {
      const diff = now.v - before.v;
      const better = d.assist ? diff < 0 : diff > 0;
      return { cls: better ? "up" : "down",
               txt: (diff > 0 ? "+" : "−") + num(Math.round(Math.abs(diff) * 10) / 10) + " kg" };
    }
    const r = now.reps - before.reps;
    if (r === 0) return { cls: "same", txt: "=" };
    return { cls: r > 0 ? "up" : "down",
             txt: (r > 0 ? "+" : "−") + Math.abs(r) + (d.kind === "sec" ? " s" : " reps") };
  }

  function render(c) {
    const d = c.data;
    const total = Math.max(d.sets, d.done.length);
    // Avec un objectif, trois colonnes : la dernière fois, l'objectif,
    // aujourd'hui. « Je comprends rien entre les anciens sets et les reps
    // du coach » (14/12/2026) : chaque chiffre a sa colonne et son nom.
    const goals = d.goals || [];
    const withGoals = goals.length > 0;
    c.list.classList.toggle("with-goals", withGoals);
    const goalCell = (i) => withGoals
      ? '<span class="set-goal">' + (goals[i] ? goals[i].reps : "") + '</span>' : "";
    const rows = ['<li class="sets-head"><span></span><span>'
      + (withGoals && d.prevDate ? d.prevDate : "Dernière fois") + '</span>'
      + (withGoals ? '<span class="set-goal">Objectif</span>' : "")
      + '<span>Aujourd\'hui</span><span></span></li>'];
    for (let i = 0; i < total; i++) {
      const now = d.done[i], before = d.prev[i];
      const prevTxt = before ? setText(d, before, false) : "";
      if (now) {
        const dl = delta(d, now, before);
        rows.push('<li class="set-done" data-set="' + now.id + '">'
          + '<span class="set-n">' + (i + 1) + '</span>'
          + '<span class="set-prev">' + prevTxt + '</span>'
          + goalCell(i)
          + '<span class="set-now">' + setText(d, now, !withGoals) + '</span>'
          + '<span class="set-end">'
          + (dl ? '<span class="set-delta ' + dl.cls + '">' + dl.txt + '</span>' : "")
          + '<button type="button" class="del" aria-label="Supprimer la série ' + (i + 1) + '">✕</button>'
          + '</span></li>');
      } else {
        const next = i === d.done.length;
        rows.push('<li class="' + (next ? "set-next" : "set-todo") + '">'
          + '<span class="set-n">' + (i + 1) + '</span>'
          + '<span class="set-prev">' + prevTxt + '</span>'
          + goalCell(i)
          + '<span class="set-now">' + (next ? (withGoals ? "en cours" : "à faire") : "") + '</span>'
          + '<span class="set-end"></span></li>');
      }
    }
    c.list.innerHTML = rows.join("");

    // Au-dessus de la saisie : quelle série, et ce qu'il y a à battre. Avec
    // un objectif, il s'affiche en grand ; sinon, une ligne de rappel.
    const n = d.done.length;
    const before = d.prev[n];
    const goal = n < d.sets ? goals[n] : null;
    const big = c.panel.querySelector(".a-battre");
    const cueEl = c.panel.querySelector(".set-cue");
    if (big) big.hidden = !goal;
    cueEl.hidden = !!goal;
    if (goal) {
      big.querySelector(".a-battre-serie").textContent =
        "Série " + (n + 1) + " sur " + d.sets + " · à battre";
      big.querySelector(".a-battre-n").textContent = goal.reps;
      big.querySelector(".a-battre-quoi").textContent = "reps"
        + (d.target ? (d.assist ? " avec " + num(d.target) + " kg d'assistance"
                                : " à " + num(d.target) + " kg") : "");
      big.querySelector(".a-battre-pourquoi").textContent = goal.pourquoi;
    } else {
      let cue = n < d.sets ? "Série " + (n + 1) + " sur " + d.sets
                           : "Série en plus (" + (n + 1) + ")";
      if (before) cue += ". La dernière fois : " + setText(d, before, true);
      cueEl.textContent = cue;
    }

    const done = d.done.length >= d.sets;
    c.fini.hidden = !done;
    if (done) {
      const next = nextAfter(c);
      const btn = c.fini.querySelector(".exo-next");
      btn.hidden = !next;
      if (next) {
        btn.textContent = "Passer à : " + next.data.name;
        btn.onclick = () => select(next.id, true);
      }
    }
  }

  /* L'exercice suivant non terminé, dans l'ordre du programme. Seulement
     proposé : c'est la machine libre qui décide. En reprise et en plyo, il
     n'y a pas d'ordre à suggérer. */
  function nextAfter(c) {
    if (MODE !== "force") return null;
    const i = cards.indexOf(c);
    for (let k = 1; k < cards.length; k++) {
      const other = cards[(i + k) % cards.length];
      if (other.data.done.length < other.data.sets) return other;
    }
    return null;
  }

  /* ---------- le widget Android ----------
     Dans l'application Android « Awen » (dossier android/), la page reçoit
     window.AwenWidget : chaque changement lui est envoyé, et le widget de
     l'écran d'accueil suit la séance sans interroger le serveur. Dans un
     navigateur, rien ne se passe. Même forme que GET /api/widget/salle. */
  const bridge = window.AwenWidget;
  // fin : la séance est finie ou annulée ; passe : le repos vient d'être
  // passé (sinon le widget garde le plus tardif des deux chronos).
  function widget(fin, passe) {
    if (!bridge) return;
    try {
      if (fin) { bridge.fin(); return; }
      const st = load();
      const { done, planned } = tally();
      bridge.etat(JSON.stringify({
        id: +R.workout, seance: R.focus, mode: MODE, debut: +R.debut,
        focus: st.focus ? +st.focus : null,
        deadline: deadline > Date.now() ? deadline : 0,
        faites: done, prevues: planned, passe: !!passe,
        exercices: cards.map((c) => {
          const d = c.data;
          return { id: +c.id, nom: d.name, faites: d.done.length, prevues: d.sets,
            repos: d.rest, unite: d.kind, charge: d.target, assist: d.assist,
            series: d.done.map((s) => ({ reps: s.reps, v: s.v })),
            avant: d.prev.map((s) => ({ reps: s.reps, v: s.v })),
            avant_le: d.prevDate, objectifs: (d.goals || []).map((g) => g.reps) };
        }),
      }));
    } catch (e) { console.error("[séance] widget :", e); }
  }

  /* ---------- la carte et l'en-tête ---------- */
  // Séries faites (sans compter le surplus), prévues, et notées en tout.
  function tally() {
    let done = 0, planned = 0, logged = 0;
    cards.forEach((c) => {
      const n = c.data.done.length;
      done += Math.min(n, c.data.sets);
      planned += c.data.sets;
      logged += n;
    });
    return { done, planned, logged };
  }

  function refresh() {
    const { done, planned, logged } = tally();
    cards.forEach((c) => {
      const d = c.data, n = d.done.length;
      const pips = [];
      for (let i = 0; i < Math.max(d.sets, n); i++) pips.push(i < n ? '<i class="on"></i>' : "<i></i>");
      c.tile.querySelector(".exo-tile-pips").innerHTML = pips.join("");
      c.tile.classList.toggle("is-started", n > 0 && n < d.sets);
      c.tile.classList.toggle("is-done", n >= d.sets);
    });
    const count = document.getElementById("seance-count");
    const bar = document.getElementById("seance-bar");
    if (MODE === "force") {
      count.textContent = done + " / " + planned + " séries";
    } else {
      count.textContent = logged ? plural(logged, "série") + (logged > 1 ? " notées" : " notée")
                                 : "Aucune série notée";
    }
    if (bar) bar.style.width = (planned ? Math.round(100 * done / planned) : 0) + "%";
    widget();
  }

  function select(id, scroll) {
    let shown = null;
    cards.forEach((c) => {
      const on = c.id === id;
      c.panel.hidden = !on;
      c.tile.setAttribute("aria-pressed", on ? "true" : "false");
      if (on) shown = c;
    });
    if (empty) empty.hidden = !!shown;
    save({ focus: shown ? shown.id : null });
    widget();
    if (shown && scroll) {
      const top = shown.panel.getBoundingClientRect().top;
      if (top < 0 || top > window.innerHeight * 0.55) {
        shown.panel.scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "start" });
      }
    }
  }

  cards.forEach((c) => c.tile.addEventListener("click", () => select(c.id, true)));

  /* ---------- la saisie ---------- */
  function updateLabel(c) {
    const f = c.form, d = c.data;
    const reps = Math.max(0, Math.round(read(f.elements.reps)));
    let t = d.kind === "sec" ? reps + " s" : plural(reps, "rep");
    if (d.loaded) {
      const w = read(f.elements.weight);
      if (w > 0) t += " × " + num(w) + " kg";
    }
    f.querySelector(".set-submit").textContent = "Valider " + t;
  }

  /* Les reps proposées pour la série suivante, à la même charge : celles de
     la série qu'on vient de faire, sinon celles de la même série la dernière
     fois. Faute de repère, le bas de la fourchette, où l'on repart après une
     montée de charge. */
  function prefillReps(c) {
    const d = c.data, f = c.form;
    const same = (s) => s && (!d.loaded || sameLoad(d, s.v, read(f.elements.weight)));
    const last = d.done[d.done.length - 1];
    const before = d.prev[d.done.length];
    // L'objectif de la série d'abord, tant qu'on est à la charge prévue : le
    // bouton vert affiche ce qu'il y a à atteindre, un toucher s'il est tenu.
    const goal = (d.goals || [])[d.done.length];
    const atTarget = !d.target || sameLoad(d, read(f.elements.weight), d.target);
    let reps;
    if (d.kind === "sec") reps = d.repmax;
    else if (goal && atTarget) reps = goal.reps;
    else if (same(last)) reps = last.reps;
    else if (same(before)) reps = before.reps;
    else reps = d.repmin || d.repmax || 0;
    f.elements.reps.value = reps;
    updateLabel(c);
  }

  function setWeight(c, v) {
    const w = c.form.elements.weight;
    if (!w) return;
    w.value = tidy(c.data, v);
    remember("weights", c.id, w.value);
    if (c.showExtra) c.showExtra();
    updateLabel(c);
  }

  cards.forEach((c) => {
    const f = c.form, d = c.data;

    f.querySelectorAll(".stepper").forEach((s) => {
      const input = s.querySelector("input");
      const field = s.dataset.field;
      const step = field === "sec" ? 5 : 1;
      s.querySelectorAll(".stepper-btn").forEach((b) => b.addEventListener("click", () => {
        const n = +b.dataset.delta;
        input.value = field === "weight" ? notch(d, read(input), n)
                                         : Math.max(0, read(input) + step * n);
        input.dispatchEvent(new Event("input", { bubbles: true }));
      }));
      const extra = s.querySelector(".stepper-extra");
      const showExtra = () => {
        if (extra) extra.setAttribute("aria-pressed", String(split(d, read(input)).on));
      };
      if (extra) extra.addEventListener("click", () => {
        input.value = toggleExtra(d, read(input));
        input.dispatchEvent(new Event("input", { bubbles: true }));
      });
      input.addEventListener("input", () => {
        if (field === "weight") remember("weights", c.id, input.value);
        showExtra();
        updateLabel(c);
      });
      if (field === "weight") c.showExtra = showExtra;
    });

    /* Reps en réserve : un deuxième tap sur le même bouton le désélectionne. */
    f.querySelectorAll(".rir-pick button").forEach((btn) => btn.addEventListener("click", () => {
      const already = btn.classList.contains("on");
      f.querySelectorAll(".rir-pick button").forEach((b) => b.classList.remove("on"));
      btn.classList.toggle("on", !already);
      f.elements.rir.value = already ? "" : btn.dataset.rir;
    }));

    f.addEventListener("submit", (e) => { e.preventDefault(); logSet(c); });

    holdTimer(c);
  });

  /* ---------- messages du coach (variés, ton adapté à la série) ---------- */
  const MSG = {
    fix: [
      "On corrige tout de suite : {w} sur la prochaine, la technique avant l'ego.",
      "Trop lourd pour aujourd'hui. {w} sur la prochaine, exécution propre.",
      "On ajuste : {w}. Mieux vaut 10 reps propres que 4 arrachées.",
    ],
    low: [
      "Sous la fourchette ({min}-{max}) : {w} pour la suivante.",
      "Pas grave, on adapte : {w} sur la prochaine série.",
      "{w} pour la suivante, et tu restes dans la fourchette.",
    ],
    ok: [
      "Dans la cible. Garde {w} et vise {max} reps.",
      "Solide. Même charge, va chercher {max}.",
      "C'est la bonne charge. Prochaine série : {max} reps si tu peux.",
    ],
    top: [
      "Haut de fourchette ! Tiens {w} : toutes les séries au max, et la charge monte à la prochaine séance.",
      "{max} reps, propre. Encore les autres séries comme ça et on monte.",
      "Plafond touché. Garde {w}, la progression tombera toute seule.",
    ],
    boost: [
      "Beaucoup trop facile. On passe à {w} dès la prochaine série.",
      "{r} reps ?! La prochaine à {w}, on ne s'endort pas.",
      "Surperformance : {w} tout de suite, c'est cette difficulté qu'il te faut.",
    ],
    bloque: [
      "{w}, propre. La charge ne monte pas pour l'instant : soigne la descente.",
      "C'est tenu. Reste à {w}, le mouvement d'abord.",
    ],
    plain: [
      "Noté. Même chose sur la suivante si tu peux.",
      "C'est noté, continue comme ça.",
    ],
    done: [" Exercice bouclé.", " Terminé pour celui-là.", " C'est plié."],
    plyoOk: [
      "Explosif. Contact au sol le plus court possible sur la prochaine.",
      "Bien. Repos complet avant la suivante : la plyo se travaille frais.",
      "Nickel. Cherche la hauteur, pas le nombre.",
    ],
    plyoDrop: [
      "Tu perds en hauteur : récupère plus longtemps, ou arrête là.",
      "Moins que prévu : la fatigue nerveuse est arrivée, ne force pas.",
      "Qualité en baisse : mieux vaut couper la série que sauter fatigué.",
    ],
  };
  const pick = (list) => list[Math.floor(Math.random() * list.length)];
  function msg(cat, vars) {
    let t = pick(MSG[cat]);
    Object.keys(vars).forEach((k) => { t = t.split("{" + k + "}").join(vars[k]); });
    return t;
  }

  function coach(c, j) {
    // inc : la progression en crans, +1 en général, -1 sur une machine
    // d'assistance (plus dur = moins d'assistance), 0 sans progression.
    const d = c.data, rmin = d.repmin, rmax = d.repmax, inc = d.inc;
    const w = (v) => num(v) + " kg";
    let text;
    if (!d.loaded) {
      text = msg(j.reps >= rmax ? "plyoOk" : "plyoDrop", {});
    } else if (inc && j.reps <= rmin - 3) {
      const nw = notch(d, j.weight, -inc);
      text = msg("fix", { w: w(nw), min: rmin, max: rmax });
      setWeight(c, nw);
    } else if (inc && j.reps < rmin) {
      const nw = notch(d, j.weight, -inc);
      text = msg("low", { w: w(nw), min: rmin, max: rmax });
      setWeight(c, nw);
    } else if (d.bloque && j.weight && j.reps >= rmax) {
      text = msg("bloque", { w: w(j.weight) });
    } else if (inc && j.reps >= rmax + 3) {
      const nw = notch(d, j.weight, inc);
      text = msg("boost", { w: w(nw), r: j.reps });
      setWeight(c, nw);
    } else if (j.weight && j.reps >= rmax) {
      text = msg("top", { w: w(j.weight), max: rmax });
    } else if (j.weight) {
      text = msg("ok", { w: w(j.weight), max: rmax });
    } else {
      text = msg("plain", {});
    }
    if (d.done.length >= d.sets) text += pick(MSG.done);
    c.advice.textContent = text;
    c.advice.hidden = false;
    remember("advice", c.id, text);
  }

  /* ---------- enregistrer une série ---------- */
  async function logSet(c) {
    const f = c.form, btn = f.querySelector(".set-submit");
    btn.disabled = true;

    // Étape 1, l'enregistrement : seul ce bloc peut parler de connexion.
    let j;
    try {
      const res = await fetch(R.log, { method: "POST", body: new FormData(f) });
      if (!res.ok) throw new Error("HTTP " + res.status);
      j = await res.json();
    } catch (err) {
      alert("Série non enregistrée : vérifie la connexion, puis valide à nouveau.");
      btn.disabled = false;
      return;
    }
    btn.disabled = false;

    // Étape 2, l'affichage. La série est déjà en base : si quelque chose
    // casse ici, on le note en console sans jamais accuser le réseau (c'est
    // le bug vécu sur la plyo : un plantage d'affichage annonçait « pas de
    // connexion » et empêchait le chrono de démarrer).
    try {
      c.data.done.push({ id: j.id, v: j.weight, reps: j.reps, rir: j.rir });
      coach(c, j);
      f.elements.rir.value = "";
      f.querySelectorAll(".rir-pick button").forEach((b) => b.classList.remove("on"));
      render(c);
      refresh();
      prefillReps(c);
    } catch (err) {
      console.error("[séance] affichage après enregistrement :", err);
    }

    // Le repos démarre dans tous les cas : c'est lui qui compte.
    startTimer(+j.rest_sec || 60);
  }

  /* ---------- supprimer une série mal saisie ---------- */
  root.addEventListener("click", async (e) => {
    const btn = e.target.closest(".del");
    if (!btn) return;
    const li = btn.closest("li");
    const c = byId(btn.closest(".exo-panel").id.replace("exo-", ""));
    if (!c || !confirm("Supprimer cette série ?")) return;
    const res = await fetch(R.delete.replace("/0/", "/" + li.dataset.set + "/"), { method: "POST" });
    if (!res.ok) { alert("Suppression impossible."); return; }
    c.data.done = c.data.done.filter((s) => String(s.id) !== li.dataset.set);
    render(c);
    refresh();
    prefillReps(c);
  });

  /* ---------- séries tenues au chrono (rebonds de chevilles…) ---------- */
  // Décompte de la durée cible puis validation automatique. Un appui pendant
  // le décompte l'arrête et enregistre le temps réellement tenu.
  function holdTimer(c) {
    const btn = c.form.querySelector(".hold-timer");
    if (!btn) return;
    const input = c.form.elements.reps;
    const target = +btn.dataset.sec;
    let iv = null, endAt = 0;
    const stop = (elapsed) => {
      clearInterval(iv); iv = null;
      btn.textContent = "▶ Chrono " + target + " s";
      btn.classList.remove("running");
      input.value = Math.max(0, Math.round(elapsed));
      updateLabel(c);
    };
    btn.addEventListener("click", () => {
      if (iv) { stop(target - (endAt - Date.now()) / 1000); return; }
      endAt = Date.now() + target * 1000;
      btn.classList.add("running");
      iv = setInterval(() => {
        const left = Math.max(0, (endAt - Date.now()) / 1000);
        btn.textContent = "⏹ " + Math.ceil(left) + " s";
        if (left <= 0) { stop(target); beep(); c.form.requestSubmit(); }
      }, 100);
    });
  }

  /* ---------- chrono de repos ---------- */
  const timer = document.getElementById("timer");
  const countEl = document.getElementById("timer-count");
  let deadline = 0, iv = null;

  function beep() {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.connect(g); g.connect(ctx.destination);
      o.frequency.value = 880; g.gain.value = 0.25;
      o.start(); o.stop(ctx.currentTime + 0.5);
    } catch (e) { /* pas de son, la vibration suffit */ }
    if (navigator.vibrate) navigator.vibrate([250, 100, 250]);
  }
  function tick() {
    const left = Math.max(0, Math.round((deadline - Date.now()) / 1000));
    countEl.textContent = left + " s";
    if (left <= 0) { clearInterval(iv); timer.hidden = true; beep(); save({ deadline: 0 }); }
  }
  function startTimer(sec) {
    deadline = Date.now() + sec * 1000;
    save({ deadline });
    timer.hidden = false;
    clearInterval(iv); iv = setInterval(tick, 250); tick();
    widget();
  }
  document.getElementById("timer-plus").onclick = () => { deadline += 30000; save({ deadline }); tick(); widget(); };
  document.getElementById("timer-skip").onclick = () => { deadline = Date.now(); tick(); widget(false, true); };

  /* ---------- notes : sauvegarde automatique ---------- */
  async function saveNote(textarea, exerciseId, stateEl) {
    const body = new FormData();
    body.append("text", textarea.value);
    if (exerciseId) body.append("exercise_id", exerciseId);
    stateEl.textContent = "…";
    try {
      const res = await fetch(R.note, { method: "POST", body });
      if (!res.ok) throw new Error();
      stateEl.textContent = "enregistrée";
      stateEl.classList.remove("err");
      textarea.defaultValue = textarea.value;
      const flag = textarea.closest(".note-box") && textarea.closest(".note-box").querySelector(".note-flag");
      if (flag) flag.textContent = textarea.value.trim() ? "•" : "";
      setTimeout(() => { stateEl.textContent = ""; }, 2000);
    } catch (e) {
      stateEl.textContent = "non enregistrée, réessaie";
      stateEl.classList.add("err");
    }
  }
  // 1,2 s après la dernière frappe, et à toute sortie : à la salle on
  // verrouille souvent l'écran juste après avoir tapé.
  function autosave(textarea, exerciseId, stateEl) {
    let t = null;
    const run = () => saveNote(textarea, exerciseId, stateEl);
    textarea.addEventListener("input", () => { clearTimeout(t); t = setTimeout(run, 1200); });
    textarea.addEventListener("blur", () => { clearTimeout(t); if (textarea.value !== textarea.defaultValue) run(); });
    document.addEventListener("visibilitychange", () => {
      if (document.hidden && textarea.value !== textarea.defaultValue) { clearTimeout(t); run(); }
    });
  }
  document.querySelectorAll(".exo-note").forEach((t) =>
    autosave(t, t.dataset.exercise, t.parentElement.querySelector(".note-state")));
  const sessionNote = document.getElementById("session-note");
  if (sessionNote) autosave(sessionNote, null, document.getElementById("session-note-state"));

  /* ---------- la machine : graduation de la pile et cran ---------- */
  document.querySelectorAll(".machine-form").forEach((form) => {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const c = byId(form.closest(".exo-panel").id.replace("exo-", ""));
      const state = form.querySelector(".machine-state");
      state.textContent = "…";
      try {
        const res = await fetch(R.machine.replace("/0/", "/" + c.id + "/"),
                                { method: "POST", body: new FormData(form) });
        if (!res.ok) throw new Error();
        // Le cran a changé : toutes les charges proposées aussi. Le plus sûr
        // est de recharger ; l'exercice ouvert et le chrono sont conservés.
        remember("weights", c.id, null);
        location.reload();
      } catch (err) {
        state.textContent = "non enregistré, réessaie";
      }
    });
  });

  // Une proposition du coach appliquée depuis la séance : sans ça, la charge
  // retenue sur ce téléphone passerait devant la nouvelle cible.
  document.querySelectorAll(".objectif-propose").forEach((form) => {
    form.addEventListener("submit", () => {
      remember("weights", form.closest(".exo-panel").id.replace("exo-", ""), null);
    });
  });

  /* ---------- démonstration : agrandir, animer l'exercice ouvert ---------- */
  document.querySelectorAll(".exo-demo").forEach((img) =>
    img.addEventListener("click", () => img.classList.toggle("big")));
  if (!REDUCED) {
    setInterval(() => {
      if (document.hidden) return;
      const img = document.querySelector(".exo-panel:not([hidden]) .exo-demo");
      if (!img || !img.dataset.alt) return;
      const tmp = img.src;
      img.src = img.dataset.alt;
      img.dataset.alt = tmp;
    }, 1300);
  }

  /* ---------- démarrage, et retour dans l'appli ---------- */
  function start() {
    const st = load();
    cards.forEach((c) => {
      const d = c.data, w = c.form.elements.weight;
      if (w) {
        const saved = st.weights && st.weights[c.id];
        w.value = saved != null && saved !== "" ? saved
          : (d.done.length ? d.done[d.done.length - 1].v : d.start);
        if (c.showExtra) c.showExtra();
      }
      render(c);
      prefillReps(c);
      const text = st.advice && st.advice[c.id];
      if (text && d.done.length) { c.advice.textContent = text; c.advice.hidden = false; }
    });
    refresh();

    // L'exercice ouvert : celui qu'on avait quitté ; sinon, en séance
    // normale, le premier commencé puis le premier à faire. En reprise et en
    // plyo, rien d'ouvert d'office : choisir EST le geste.
    let focus = st.focus && byId(st.focus) ? st.focus : null;
    // Le widget a demandé un exercice (« Autre exercice », la machine est
    // prise) : c'est un geste, il passe devant celui qu'on avait quitté.
    // L'adresse est nettoyée, pour qu'un rechargement n'y revienne pas.
    const asked = new URLSearchParams(location.search).get("exo");
    if (asked && byId(asked)) {
      focus = asked;
      history.replaceState(null, "", location.pathname);
    }
    if (!focus && cards.length) {
      const started = cards.find((c) => c.data.done.length > 0 && c.data.done.length < c.data.sets);
      const todo = cards.find((c) => c.data.done.length < c.data.sets);
      const first = started || (MODE === "force" ? todo : null);
      focus = first ? first.id : null;
    }
    select(focus, false);

    if (st.deadline && st.deadline > Date.now()) {
      deadline = st.deadline;
      timer.hidden = false;
      clearInterval(iv); iv = setInterval(tick, 250); tick();
    }
  }
  window.addEventListener("pageshow", (e) => { if (e.persisted && deadline > Date.now()) tick(); });

  const forget = () => { try { localStorage.removeItem(KEY); } catch (e) { /* rien */ } };
  /* ---------- terminer : deux gestes, jamais un seul ----------
     Le bouton est là où le pouce passe en faisant défiler. Le premier
     toucher l'arme et dit où en est la séance ; il faut toucher une
     seconde fois pour terminer. Un double toucher trop rapide ne compte
     pas, et le bouton se désarme seul au bout de huit secondes. */
  const finish = document.querySelector("form.finish");
  const finishBtn = finish.querySelector(".finish-btn");
  const finishUndo = finish.querySelector(".finish-undo");
  const finishLabel = finishBtn.textContent;
  let armedAt = 0, disarm = null;
  const unarm = () => {
    armedAt = 0;
    clearTimeout(disarm);
    finishBtn.textContent = finishLabel;
    finishBtn.classList.remove("armed");
    finishUndo.hidden = true;
  };
  finish.addEventListener("submit", (e) => {
    const now = Date.now();
    if (!armedAt) {
      e.preventDefault();
      const { done, planned, logged } = tally();
      armedAt = now;
      finishBtn.textContent = MODE !== "force"
        ? "Confirmer : terminer avec " + plural(logged, "série")
        : done < planned
          ? "Confirmer : terminer à " + done + " séries sur " + planned
          : "Confirmer : terminer la séance";
      finishBtn.classList.add("armed");
      finishUndo.hidden = false;
      disarm = setTimeout(unarm, 8000);
      return;
    }
    if (now - armedAt < 700) { e.preventDefault(); return; }
    finish.querySelector('input[type="hidden"][name="confirme"]').value = "1";
    forget();
    widget(true);
  });
  finishUndo.addEventListener("click", unarm);
  const cancel = document.querySelector("form.cancel");
  if (cancel) cancel.addEventListener("submit", (e) => { if (!e.defaultPrevented) { forget(); widget(true); } });

  start();
})();
