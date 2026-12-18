"""API des widgets Android (application « Awen », dossier android/).

Le widget « Salle » suit la séance en cours : l'exercice ouvert, les séries
faites, le chrono de repos. Hors séance, il montre la recherche d'emploi
(/emploi) et peut lancer l'analyse des offres (/analyser). La page de séance, ouverte dans l'application, le
prévient elle-même à chaque série (pont JavaScript, voir static/js/seance.js) ;
cette route sert quand la page n'est pas ouverte : au démarrage du téléphone,
quand le widget se rafraîchit, ou quand la séance a été commencée ailleurs.

Authentifiée par `WIDGET_API_KEY`, une clé à part, comme `DEV_API_KEY` : on la
révoque sans rien casser d'autre. Le serveur n'est joignable que par le réseau
local et Tailscale.
"""
import hmac
from datetime import date, datetime

from flask import Blueprint, abort, current_app, jsonify, request, url_for

from ..models import OffreCollectee
from ..services import job_matcher
from ..services.job_watch import site_de
from .workout import _cards, _current_workout, _mode

bp = Blueprint("widget", __name__, url_prefix="/api/widget")


def _check_key():
    attendue = current_app.config.get("WIDGET_API_KEY") or ""
    # Sans clé configurée, la route est fermée (voir routes/dev.py).
    if not attendue or attendue == "change-me":
        abort(503, description="WIDGET_API_KEY n'est pas définie dans le .env du serveur.")
    key = request.headers.get("X-API-Key") or request.args.get("key")
    if not key or not hmac.compare_digest(key, attendue):
        abort(401)


def exercice(d):
    """Un exercice tel que le widget le montre, depuis les données d'une carte
    de séance (`data` de workout._card, ou data-card dans la page)."""
    return {
        "id": d["id"], "nom": d["name"], "faites": len(d["done"]),
        "prevues": d["sets"], "repos": d["rest"], "unite": d["kind"],
        "charge": d["target"], "assist": d["assist"],
        "series": [{"reps": s["reps"], "v": s["v"]} for s in d["done"]],
        "avant": [{"reps": s["reps"], "v": s["v"]} for s in d["prev"]],
        "avant_le": d["prevDate"],
        "objectifs": [g["reps"] for g in d["goals"]],
    }


def etat_seance(workout):
    """La séance comme le widget la montre. Même forme que ce que la page de
    séance envoie par le pont JavaScript : le widget ne distingue pas les deux.

    Les séries en plus (au-delà du nombre prévu) ne remplissent pas la barre,
    comme le compteur de la page. `debut` en millisecondes depuis 1970, pour
    la durée de la séance.
    """
    exercices = [exercice(c["data"]) for c in _cards(workout)]
    return {
        "id": workout.id,
        "seance": workout.focus,
        "mode": _mode(workout.focus),
        "debut": int(workout.date.timestamp() * 1000),
        "exercices": exercices,
        "faites": sum(min(e["faites"], e["prevues"]) for e in exercices),
        "prevues": sum(e["prevues"] for e in exercices),
    }


@bp.route("/salle")
def salle():
    """La séance en cours, ou {"seance": null} quand il n'y en a pas."""
    _check_key()
    workout = _current_workout()
    if workout is None:
        return jsonify(seance=None, url=url_for("workout.list_workouts"))
    return jsonify(seance=etat_seance(workout), url=url_for("workout.session"))


# --------------------------------------------------------------------------
# La recherche d'emploi, quand il n'y a pas de séance

OFFRES_AFFICHEES = 6


def _offre(o):
    site = site_de(o.url)
    return {"id": o.id, "intitule": o.intitule or "Offre sans intitulé",
            "entreprise": o.entreprise or "", "score": o.score if o.lue else None,
            "verdict": o.verdict, "lue": bool(o.lue),
            "site": site["label"] if site else ""}


def etat_emploi():
    """Les trois chiffres du widget, et les offres à regarder en premier.

    récupérées : les offres entrées dans Awen aujourd'hui (une offre n'entre
    qu'à l'analyse, d'où « aujourd'hui » plutôt que « depuis la dernière ») ;
    pour Claude : ce qui attend l'analyse, comme l'encadré de la page Jobs ;
    pour toi : les offres du jour (trois au plus) et celles des jours
    précédents restées sans suite, comme le haut de la Sélection.
    """
    debut_du_jour = datetime.combine(date.today(), datetime.min.time())
    du_jour = job_matcher.offres_du_jour()
    choix = du_jour["aujourdhui"] + du_jour["en_retard"]
    tri = job_matcher.dernier_tri()
    return {
        "recuperees": OffreCollectee.query.filter(
            OffreCollectee.created_at >= debut_du_jour).count(),
        "pour_claude": job_matcher.a_analyser()["total"],
        "pour_toi": len(choix),
        "en_cours": job_matcher.en_cours() is not None,
        "offres": [_offre(o) for o in choix[:OFFRES_AFFICHEES]],
        "dernier_tri": None if tri is None else {
            "debut": tri.debut.strftime("%d/%m %Hh%M"),
            "nouvelles": tri.nb_nouvelles or 0, "jugees": tri.nb_jugees or 0,
            "retenues": tri.nb_retenues or 0, "etat": tri.etat,
        },
    }


@bp.route("/emploi")
def emploi():
    _check_key()
    return jsonify(etat_emploi())


@bp.route("/analyser", methods=["POST"])
def analyser():
    """Le bouton « Lancer l'analyse » du widget, comme celui de la page Jobs."""
    _check_key()
    lancee = job_matcher.lancer()
    return jsonify(lancee=lancee, **etat_emploi())
