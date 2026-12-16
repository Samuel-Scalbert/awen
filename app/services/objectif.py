"""L'objectif d'un exercice, et l'histoire de sa charge.

Deux questions que l'app laissait sans réponse : en arrivant à la machine,
« qu'est-ce que je dois faire, et qui l'a décidé ? » ; en regardant derrière
soi, « pourquoi la charge a baissé ce jour-là ? ».

QUI A CHOISI LA CHARGE

Le journal (CoachDecision) le dit depuis le 02/12/2026 : chaque changement y
est noté avec sa raison. Avant, seuls les conseils appliqués l'étaient. Pour
ces séances-là, la règle de progression est rejouée sur la séance d'avant :
si elle proposait exactement la charge soulevée, c'était le choix du coach ;
sinon, c'était celui de Samuel. Rien n'est écrit en base, et une décision
ainsi retrouvée est signalée (`deduit`).

Les reprises n'entrent pas dans ce raisonnement : on y fait ce qui tente.
Elles apparaissent sur le graphique, mais ne servent jamais de référence.
"""
from ..models import CoachDecision, ExerciseNote, ProgramExercise, Workout
from . import charges, charts, coach, coach_hebdo
from .progression import (DU_COACH, NATURE, REPRISE, durcit, expliquer,
                          nouvelle_cible, working_sets)
from .stats import exercise_detail

TITRES = {"coach": "Objectif du coach", "toi": "Objectif : ta charge",
          "programme": "Objectif du programme"}


# Une note qui annonce une baisse pour la fois suivante.
MOTS_DE_BAISSE = coach.PAIN_WORDS + ("descend", "baisse", "trop lourd")


def _proche(a, b):
    return abs((a or 0) - (b or 0)) < 1e-3


def _change(pe, a, b):
    """Plus d'un demi-cran d'écart : 43 tapé de tête autrefois et 45
    aujourd'hui sont la même pile."""
    return abs((a or 0) - (b or 0)) >= charges.step_kg(pe) / 2


def _decisions(pe):
    return (CoachDecision.query.filter_by(program_exercise_id=pe.id)
            .order_by(CoachDecision.created_at, CoachDecision.id).all())


def points(pe):
    """Une entrée par séance terminée, de la plus ancienne à la plus récente.

    sens : « hausse », « baisse » ou « » (en difficulté : plus d'assistance
    est une baisse). qui : « coach » ou « toi », quand la charge change.
    raisons : ce qui explique une baisse, notes de salle en premier.
    """
    history = exercise_detail(pe)
    seances = {w.id: w for w in Workout.query.filter(
        Workout.id.in_([h["workout_id"] for h in history]))}
    notes = {n.workout_id: n.text.strip() for n in
             ExerciseNote.query.filter_by(program_exercise_id=pe.id)
             if (n.text or "").strip()}
    journal = _decisions(pe)

    out, ref = [], None                   # ref : dernière séance hors reprise
    for h in history:
        w = seances[h["workout_id"]]
        p = {"workout_id": w.id, "date": h["date"], "quand": w.date,
             "reprise": w.focus == REPRISE, "weight": h["weight"],
             "sets": h["sets"], "note": notes.get(w.id, ""),
             "sens": "", "qui": "", "pourquoi": "", "deduit": False,
             "raisons": [], "depuis": None}
        if ref is not None and _change(pe, h["weight"], ref["weight"]):
            p["depuis"] = ref["weight"]
            p["sens"] = ("hausse" if durcit(pe, h["weight"], ref["weight"])
                         else "baisse")
            p["qui"], p["pourquoi"], p["deduit"] = _auteur(pe, p, ref, journal)
            if p["sens"] == "baisse":
                p["raisons"] = _raisons(p, ref)
        out.append(p)
        if not p["reprise"]:
            ref = p
    return out


def _auteur(pe, p, ref, journal):
    """(qui, pourquoi, deduit) pour un changement de charge."""
    if p["reprise"]:
        return "toi", "", False
    # Le dernier mot du journal entre la séance d'avant et celle-ci. Une
    # décision prise en finissant la séance d'avant porte son numéro.
    prises = [d for d in journal
              if d.workout_id == ref["workout_id"]
              or (d.workout_id is None
                  and ref["quand"] < coach.heure_locale(d) <= p["quand"])]
    if prises:
        d = prises[-1]
        if d.kind in DU_COACH and not _change(pe, d.new_weight, p["weight"]):
            return "coach", d.reason or "", False
        return "toi", "", False
    cible, raison = nouvelle_cible(pe, ref["sets"])
    if (pe.increment_kg and cible is not None
            and NATURE.get(raison) in DU_COACH
            and not _change(pe, cible, p["weight"])):
        return "coach", expliquer(pe, ref["sets"], raison, ref["quand"]), True
    return "toi", "", False


def _raisons(p, ref):
    """Ce qui explique une baisse. La note générale de la séance n'en fait pas
    partie : elle parle d'autre chose neuf fois sur dix."""
    raisons = []
    if p["note"]:
        raisons.append("« {} »".format(p["note"]))
    if p["reprise"]:
        raisons.append("Séance de reprise, charges libres.")
    if p["qui"] == "coach" and p["pourquoi"]:
        raisons.append(p["pourquoi"])
    # « Trop lourd, ça fait mal, on va descendre » s'écrit le jour où la charge
    # est trop lourde ; la baisse, elle, vient à la séance suivante.
    bas = ref["note"].lower()
    if not raisons and any(m in bas for m in MOTS_DE_BAISSE):
        raisons.append("Noté le {} : « {} »".format(
            ref["date"].strftime("%d/%m"), ref["note"]))
    return raisons


# --------------------------------------------------------------------------
# Le graphique
# --------------------------------------------------------------------------

def graphique(pe, pts=None):
    """La charge dans le temps, une marque par séance. None sans charge.

    cercle : séance ordinaire ; losange : le coach a changé la charge ;
    triangle : baisse expliquée, qui passe avant le losange.
    """
    pts = points(pe) if pts is None else pts
    if not any(p["weight"] for p in pts):
        return None
    entrees = []
    for p in pts:
        genre = ("baisse" if p["raisons"]
                 else "coach" if p["qui"] == "coach" else "seance")
        entrees.append({
            "date": p["date"], "value": charges.shown(p["weight"], pe),
            "kind": genre, "text": _charge_et_reps(pe, p),
            "label": p["date"].strftime("%d/%m/%Y"), "detail": _detail(pe, p),
        })
    return charts.time_chart(entrees)


def _charge_et_reps(pe, p):
    """« 22,7 kg · 13-12-12-12 reps » : le poids seul ne dit pas si la séance
    a progressé (retour du 16/12/2026). Les séries de travail, comme le coach
    les lit."""
    texte = charges.label(p["weight"], pe)
    series = working_sets(p["sets"], pe.sets)
    if not series:
        return texte
    return "{} · {} {}".format(texte, "-".join(str(s.reps or 0) for s in series),
                               "s" if pe.unit == "sec" else "reps")


def _detail(pe, p):
    """Ce que dit le point quand on le touche."""
    if not p["sens"]:
        return "Séance de reprise." if p["reprise"] else ""
    texte = "{} que la fois d'avant ({}), choix : {}{}.".format(
        "Plus dur" if p["sens"] == "hausse" else "Plus facile",
        charges.label(p["depuis"], pe),
        "le coach" if p["qui"] == "coach" else "toi",
        ", retrouvé en rejouant la règle" if p["deduit"] else "")
    suite = p["raisons"] or ([p["pourquoi"]] if p["pourquoi"] else [])
    return " ".join([texte] + suite)


def tous_les_graphiques():
    """Un graphique par exercice de force actif, groupés par séance."""
    groupes = []
    for st in ("push", "pull", "legs"):
        lignes = []
        for pe in (ProgramExercise.query
                   .filter_by(session_type=st, block="force")
                   .filter(ProgramExercise.active.is_(True))
                   .order_by(ProgramExercise.position, ProgramExercise.id)):
            g = graphique(pe)
            if g:
                lignes.append({"pe": pe, "graphique": g})
        if lignes:
            groupes.append((st, lignes))
    return groupes


# --------------------------------------------------------------------------
# L'objectif, en salle
# --------------------------------------------------------------------------

def _origine(pe, pts):
    """(qui, pourquoi) pour la charge programmée aujourd'hui."""
    journal = _decisions(pe)
    if journal and _proche(journal[-1].new_weight, pe.weight_kg):
        d = journal[-1]
        return ("coach" if d.kind in DU_COACH else "toi"), d.reason or ""

    vrais = [p for p in pts if not p["reprise"]]
    if not vrais or not pe.weight_kg or not pe.increment_kg:
        return "programme", ""
    dernier = vrais[-1]
    cible, raison = nouvelle_cible(pe, dernier["sets"])
    if cible is None or not _proche(cible, pe.weight_kg):
        return "programme", ""
    pourquoi = expliquer(pe, dernier["sets"], raison, dernier["quand"])
    if NATURE[raison] in DU_COACH:
        return "coach", pourquoi
    # Charge gardée : elle vient de qui l'avait posée la première fois.
    for p in reversed(vrais):
        if p["sens"]:
            return p["qui"], p["pourquoi"] or pourquoi
    return "programme", pourquoi


def _proposition(pe, pts, bilan):
    """Une charge que le coach propose et qui attend un oui : celle du bilan
    d'abord, sinon celle des règles."""
    for p in bilan:
        if p["exercise"].id == pe.id and not p["faite"]:
            return {"new_weight": p["new_weight"], "raison": p["raison"],
                    "journal": "Bilan de la semaine — " + p["raison"]}
    for a in coach.conseils(pe):
        if (a.get("action") == "set_weight"
                and not _proche(a["new_weight"], pe.weight_kg)):
            return {"new_weight": a["new_weight"], "raison": a["detail"],
                    "journal": "{} — {}".format(a["title"], a["detail"])}
    return None


def objectif(pe, pts, bilan=()):
    """Tout ce que l'encadré de la salle affiche pour un exercice."""
    qui, pourquoi = _origine(pe, pts)
    unite = "s" if pe.unit == "sec" else "reps"
    fourchette = (str(pe.rep_min) if pe.rep_min == pe.rep_max
                  else "{} à {}".format(pe.rep_min, pe.rep_max))
    out = {
        "qui": qui, "titre": TITRES[qui], "pourquoi": pourquoi,
        "charge": charges.label(pe.weight_kg, pe) if pe.weight_kg else "",
        "assistance": (pe.increment_kg or 0) < 0,
        "series": "{} × {} {}".format(pe.sets, fourchette, unite),
        "ecart": "", "suite": "", "blocage": pe.blocage or "",
        "proposition": None,
    }
    vrais = [p for p in pts if not p["reprise"]]
    if vrais and pe.weight_kg and _change(pe, pe.weight_kg, vrais[-1]["weight"]):
        avant = vrais[-1]
        out["ecart"] = "{} que le {} ({})".format(
            "Plus dur" if durcit(pe, pe.weight_kg, avant["weight"]) else "Plus facile",
            avant["date"].strftime("%d/%m"), charges.label(avant["weight"], pe))
    if pe.blocage:
        out["suite"] = "La charge ne monte pas tant que le blocage est là."
    elif pe.increment_kg and pe.weight_kg:
        out["suite"] = "{} {} sur les {} séries : {} la prochaine fois.".format(
            pe.rep_max, unite, pe.sets,
            charges.label(charges.snap(pe.weight_kg + pe.increment_kg, pe), pe))
    if pe.weight_kg and pe.increment_kg:
        out["proposition"] = _proposition(pe, pts, bilan)
    return out


def a_battre(pe, avant, charge, jour=None):
    """Les reps à viser, série par série, et d'où vient chaque chiffre.

    D'abord rattraper la meilleure série de la dernière fois, puis monter
    tous ensemble : « j'ai réussi la dernière fois à faire une série à 13,
    donc l'objectif devrait être 13 pour les 4 sets » (16/12/2026). La
    meilleure série ne monte donc pas tant que les autres ne l'ont pas
    rejointe ; quand toutes sont égales, une de plus partout (« 4 sets avec
    +1 en rep », 14/12/2026). Jamais plus d'une rep de plus qu'une série a
    faite, ni au-delà du haut de la fourchette. À une autre charge, ou sans
    repère, le bas de la fourchette : c'est là qu'on repart après une hausse.

    `avant` : les séries de la dernière fois, en charges affichées (« v ») ;
    `charge` : la charge prévue, affichée, None sans charge ; `jour` : la
    date de la dernière fois. Rien pour un exercice tenu au chrono.
    """
    if pe.unit == "sec" or not pe.sets:
        return []
    bas = pe.rep_min or pe.rep_max or 0
    haut = max(pe.rep_max or 0, bas)
    quand = jour.strftime("%d/%m") if jour else "La dernière fois"
    series = [avant[i] if i < len(avant) else (avant[-1] if avant else None)
              for i in range(pe.sets)]
    # Le palier commun : la meilleure série à cette charge, ou une de plus
    # quand toutes l'ont déjà atteinte.
    memes = [p["reps"] for p in series if p is not None
             and (charge is None or not _change(pe, p["v"], charge))]
    meilleure = max(memes) if memes else None
    palier = None
    if meilleure is not None:
        palier = meilleure + (1 if min(memes) == meilleure else 0)
    out = []
    for p in series:
        if p is None:
            reps, pourquoi = bas, "Pas encore de repère : le bas de la fourchette."
        elif charge is not None and _change(pe, p["v"], charge):
            reps, pourquoi = bas, ("Autre charge que le {} : on repart du bas de "
                                   "la fourchette.".format(quand))
        elif p["reps"] >= haut:
            reps, pourquoi = haut, ("Le {} : {}, le haut de la fourchette. "
                                    "Tiens-le partout et la charge monte.".format(
                                        quand, p["reps"]))
        elif p["reps"] + 1 < bas:
            reps, pourquoi = bas, "Le {} : {}, vise le bas de la fourchette.".format(
                quand, p["reps"])
        elif p["reps"] >= palier:
            reps = p["reps"]
            pourquoi = ("Le {} : {}, ta meilleure série. Garde-la : les autres "
                        "la rejoignent avant de monter.".format(quand, p["reps"]))
        elif p["reps"] + 1 == palier and palier > meilleure:
            reps = palier
            pourquoi = "Le {} : {} partout, donc {} + 1 sur toutes les séries.".format(
                quand, p["reps"], p["reps"])
        elif p["reps"] + 1 == palier:
            reps = palier
            pourquoi = "Le {} : {}, donc {} + 1 : ta meilleure série ce jour-là.".format(
                quand, p["reps"], p["reps"])
        else:
            reps = p["reps"] + 1
            pourquoi = "Le {} : {}, donc {} + 1.".format(quand, p["reps"], p["reps"])
        out.append({"reps": reps, "pourquoi": pourquoi})
    return out


def propositions_du_bilan():
    b = coach_hebdo.dernier()
    return coach_hebdo.propositions(b) if b else []
