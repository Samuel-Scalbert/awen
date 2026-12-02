"""Séances au choix, suggestion PPL et double progression automatique."""
from datetime import datetime, timedelta

from sqlalchemy import func

from ..models import db
from .charges import label, number, shown, snap

CYCLE = ["Pull", "Push", "Legs"]
# 3 séances par semaine : lundi, mercredi, vendredi. Ce sont les jours où le
# coach attend une séance, où l'accueil en propose une et où le rappel du
# soir se déclenche si rien n'a été noté.
TRAINING_WEEKDAYS = [0, 2, 4]

# Les focus hors PPL. Ils ne sont jamais dans CYCLE, ce qui suffit à les
# faire ignorer par la suggestion, mais PAS par les fonctions qui lisent
# l'historique, qui doivent les exclure explicitement.
REPRISE = "Reprise"
PLYO = "Plyo"

# L'écran de la salle propose les cinq séances dans cet ordre, toujours le
# même : c'est un geste que la main apprend. Aucune n'est imposée.
SEANCES = ["Push", "Pull", "Legs", PLYO, REPRISE]


def rotation():
    """Push, Pull et Legs, de la moins récemment faite à la plus récente.

    Depuis que la séance se choisit en arrivant à la salle, « la suivante
    dans le cycle » ne veut plus rien dire : après Legs puis Push, le cycle
    reproposait Legs. La séance la plus utile est celle qui attend depuis le
    plus longtemps. Une séance fermée sans aucune série ne compte pas :
    c'était le passage obligé de l'ancien écran, pas un entraînement.
    """
    from ..models import ExerciseSet, Workout
    rows = (db.session.query(Workout.focus, func.max(Workout.date))
            .join(ExerciseSet, ExerciseSet.workout_id == Workout.id)
            .filter(Workout.focus.in_(CYCLE))
            .group_by(Workout.focus).all())
    last = dict(rows)
    return sorted(CYCLE, key=lambda f: (f in last, last.get(f) or datetime.min,
                                        CYCLE.index(f)))


def upcoming(after_date, count=8, order=None):
    """Les prochaines séances suggérées, sur les jours d'entraînement.

    Renvoie [(date, focus), ...] strictement après after_date, en commençant
    par la séance qui attend depuis le plus longtemps. C'est une suggestion :
    l'écran de la salle laisse choisir.
    """
    order = order or rotation()
    sessions = []
    day = after_date
    while len(sessions) < count:
        day += timedelta(days=1)
        if day.weekday() in TRAINING_WEEKDAYS:
            sessions.append((day, order[len(sessions) % len(order)]))
    return sessions


# Marge de reps au-dessus du max qui déclenche un double incrément
OVERPERF_MARGIN = 3


def working_sets(sets, planned):
    """Les séries de travail retenues pour juger la progression.

    Les `planned` dernières séries saisies, dans l'ordre de saisie. On ignore
    donc ce qui a précédé (échauffement, série ratée en ouverture, essai à une
    autre charge) : ce qui compte est ce qui a réellement été tenu en fin
    d'exercice, comme le ferait un coach.
    """
    return sorted(sets, key=lambda s: s.id)[-planned:] if sets else []


def charge_tenue(recent):
    """La charge des séries de travail, et si elle est restée la même.

    Renvoie (charge, constante). Quand la charge a changé en cours
    d'exercice, c'est celle des deux dernières séries qui compte : on a
    trouvé la bonne charge en route, comme le 04/11 aux tractions (deux
    séries à 130 lb d'assistance, puis deux à 120). (None, False) quand
    rien ne se dégage.
    """
    poids = [round(s.weight_kg or 0, 2) for s in recent]
    if poids and len(set(poids)) == 1:
        return poids[0], True
    if len(poids) >= 2 and poids[-1] == poids[-2]:
        return poids[-1], False
    return None, False


def nouvelle_cible(pe, sets):
    """La charge à proposer la prochaine fois, d'après les séries d'une
    séance, et la raison du changement. (None, "") si rien ne se dit.

    La cible suit la charge réellement soulevée : « pourquoi les sets
    annoncés sont parfois plus petits que ce que j'ai fait la séance
    d'avant ? » (04/11/2026). Avant, une charge choisie plus lourde que la
    cible, sans atteindre le haut de la fourchette, ne changeait rien, et
    l'appli reproposait l'ancienne.

    - toutes les séries prévues au rep_max : un cran de plus (deux à
      rep_max + 3) ;
    - toutes sous le rep_min : un cran de moins ;
    - sinon, dans la fourchette : la charge soulevée, plus ou moins lourde
      que la cible.
    """
    recent = working_sets(sets, pe.sets)
    if len(recent) < 2:
        return None, ""                       # une série seule ne dit rien
    base, constante = charge_tenue(recent)
    if base is None:
        return None, "charges variables sur les séries de travail, progression en pause"
    if not constante:
        recent = [s for s in recent if round(s.weight_kg or 0, 2) == base]
    reps = [s.reps or 0 for s in recent]
    complete = constante and len(sets) >= pe.sets
    if complete and all(r >= pe.rep_max + OVERPERF_MARGIN for r in reps):
        return snap(base + 2 * pe.increment_kg, pe), "surperformance, double palier"
    if complete and all(r >= pe.rep_max for r in reps):
        return snap(base + pe.increment_kg, pe), ""
    if all(r < pe.rep_min for r in reps):
        return snap(base - pe.increment_kg, pe), "deload, on corrige"
    return snap(base, pe), "la charge que tu as prise"


def durcit(pe, nouvelle, ancienne):
    """La nouvelle charge rend-elle l'exercice plus dur que l'ancienne ?

    Sur une machine d'assistance, plus dur veut dire moins de kilos.
    """
    ecart = (nouvelle or 0) - (ancienne or 0)
    return (-ecart if (pe.increment_kg or 0) < 0 else ecart) > 1e-3


def retenir(pe, cible):
    """La cible, sauf si l'exercice est bloqué et qu'elle le durcirait.

    Un blocage ne retient que la hausse : redescendre reste toujours permis.
    """
    if pe.blocage and durcit(pe, cible, pe.weight_kg):
        return pe.weight_kg
    return cible


# Ce qui, dans le journal, relève du coach. Le reste vient de Samuel.
DU_COACH = {"progression", "deload", "conseil coach"}

# Ce que chaque raison de nouvelle_cible devient dans le journal.
NATURE = {"": "progression", "surperformance, double palier": "progression",
          "deload, on corrige": "deload", "la charge que tu as prise": "ta charge"}


def expliquer(pe, sets, raison, jour):
    """La décision, dite avec les séries qui l'ont causée."""
    recent = working_sets(sets, pe.sets)
    base, _ = charge_tenue(recent)
    faits = "{} à {} kg le {}".format(
        "-".join(str(s.reps or 0) for s in recent),
        number(shown(base, pe)), jour.strftime("%d/%m"))
    return {
        "": "{} : haut de la fourchette partout, un cran de plus.",
        "surperformance, double palier":
            "{} : largement au-dessus de la fourchette, deux crans de plus.",
        "deload, on corrige":
            "{} : sous la fourchette partout, un cran de moins.",
        "la charge que tu as prise":
            "{} : la charge que tu as prise.",
    }[raison].format(faits)


def apply_progression(workout):
    """Double progression appliquée à la fin d'une séance.

    Jugée sur les séries de travail (voir working_sets et nouvelle_cible).
    La nouvelle charge tombe toujours sur un cran de la machine. Chaque
    changement est journalisé avec sa raison, pour que la salle puisse dire
    d'où vient l'objectif. Renvoie la liste des changements pour affichage.
    """
    from ..models import CoachDecision

    by_exercise = {}
    for s in workout.sets:
        if s.program_exercise is not None:
            by_exercise.setdefault(s.program_exercise, []).append(s)

    changes = []
    for pe, sets in by_exercise.items():
        if not pe.increment_kg:
            continue
        cible, raison = nouvelle_cible(pe, sets)
        if cible is None:
            if raison:
                changes.append("{} : {}".format(pe.name, raison))
            continue
        old = pe.weight_kg
        voulue, cible = cible, retenir(pe, cible)
        if cible != voulue:
            changes.append("{} : reste à {}, hausse bloquée ({})".format(
                pe.name, label(old, pe), pe.blocage))
        if abs(cible - (old or 0)) > 1e-3:
            pe.weight_kg = cible
            db.session.add(CoachDecision(
                program_exercise_id=pe.id, workout_id=workout.id,
                kind=NATURE[raison], old_weight=old, new_weight=cible,
                reason=expliquer(pe, sets, raison, workout.date)[:300]))
            changes.append("{} : {} → {}{}".format(
                pe.name, label(old, pe), label(cible, pe),
                " ({})".format(raison) if raison else ""))
    db.session.commit()
    return changes


def recompute_from_history():
    """Recale la charge de chaque exercice sur ce qui a réellement été soulevé.

    Utile quand le programme et la réalité ont divergé : saisie erronée,
    machine changée, ou charge modifiée à la main en salle sans que la
    progression ait suivi. On repart de la dernière séance terminée où
    l'exercice apparaît, et on retient la charge médiane de ses séries de
    travail, ramenée sur un cran de la machine — insensible à une série
    d'essai ou d'échauffement isolée.

    La plyométrie et les exercices au poids du corps sont ignorés : ils n'ont
    pas de charge à recaler.
    """
    from ..models import CoachDecision, ExerciseSet, ProgramExercise, Workout

    # Les reprises sont exclues. On y fait ce qui tente, à l'intensité qui
    # vient : recaler le programme sur une séance de reprise remplacerait les
    # charges réelles par celles d'une remise en route. C'est précisément ce
    # que la séance de reprise promet de ne jamais faire.
    completed = {w.id: w.date for w in Workout.query.filter_by(completed=True)
                 if w.focus != REPRISE}
    changes = []

    for pe in ProgramExercise.query.filter(ProgramExercise.active.is_(True)):
        if pe.block == "plyo" or not pe.increment_kg:
            continue

        sets = [s for s in ExerciseSet.query
                .filter_by(program_exercise_id=pe.id).order_by(ExerciseSet.id)
                if s.workout_id in completed]
        if not sets:
            continue

        last_id = max(sets, key=lambda s: completed[s.workout_id]).workout_id
        last_sets = [s for s in sets if s.workout_id == last_id]
        weights = sorted((s.weight_kg or 0) for s in working_sets(last_sets, pe.sets))
        if not weights:
            continue

        actual = retenir(pe, snap(weights[len(weights) // 2], pe))
        if actual and actual != pe.weight_kg:
            db.session.add(CoachDecision(
                program_exercise_id=pe.id, kind="recalage",
                old_weight=pe.weight_kg, new_weight=actual,
                reason="Recalée sur ta séance du {}.".format(
                    completed[last_id].strftime("%d/%m"))))
            changes.append("{} : {} → {}".format(
                pe.name, label(pe.weight_kg, pe), label(actual, pe)))
            pe.weight_kg = actual

    db.session.commit()
    return changes
