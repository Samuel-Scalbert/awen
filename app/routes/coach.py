"""Page du coach : observations, application des conseils, assiduité."""
from datetime import date, timedelta
from pathlib import Path

from flask import (Blueprint, current_app, flash, jsonify, redirect,
                   render_template, request, url_for)

from ..models import CoachDecision, WeeklyBrief, db
from ..services import attendance, charges, coach, coach_hebdo
from ..services.progression import DU_COACH

bp = Blueprint("coach", __name__, url_prefix="/coach")

# Pendant que le coach réfléchit, la page tire une animation au hasard parmi
# les siennes et les GIF posés dans ce dossier (static/img/coach/).
GIFS = ("img", "coach")
EXTENSIONS = {".gif", ".webp", ".png", ".jpg", ".jpeg"}


def _gifs():
    dossier = Path(current_app.static_folder, *GIFS)
    if not dossier.is_dir():
        return []
    return sorted(url_for("static", filename="/".join(GIFS + (f.name,)))
                  for f in dossier.iterdir()
                  if f.suffix.lower() in EXTENSIONS)


@bp.route("/")
def dashboard():
    advice = coach.analyse()
    recap = coach.weekly_recap()

    bilan = coach_hebdo.dernier()
    lundi = coach_hebdo.semaine_relue()
    precedent = (WeeklyBrief.query.filter(WeeklyBrief.semaine < bilan.semaine)
                 .order_by(WeeklyBrief.semaine.desc()).first() if bilan else None)
    return render_template(
        "coach.html", advice=advice, recap=recap, bilan=bilan, precedent=precedent,
        propositions=[p for p in coach_hebdo.propositions(bilan)
                      if not p["faite"]] if bilan else [],
        attendance=attendance.summary(),
        decisions=CoachDecision.query.order_by(
            CoachDecision.created_at.desc()).limit(15).all(),
        du_coach=DU_COACH, semaine_relue=(lundi, lundi + timedelta(days=6)),
        reflechit=coach_hebdo.etat()["etat"] == "en_cours", gifs=_gifs())


def _veut_json():
    acc = request.accept_mimetypes
    return acc.best_match(["application/json", "text/html"]) == "application/json"


@bp.route("/bilan/demander", methods=["POST"])
def ask_brief():
    """Le bouton « Mettre à jour le bilan » : le coach réfléchit en fond."""
    e = coach_hebdo.demander()
    if _veut_json():
        return jsonify(e)
    flash("Le coach réfléchit : recharge la page dans deux minutes.")
    return redirect(url_for("coach.dashboard", _anchor="bilan"))


@bp.route("/bilan/etat")
def brief_state():
    return jsonify(coach_hebdo.etat())


@bp.route("/appliquer", methods=["POST"])
def apply():
    pe = coach.apply_advice(
        int(request.form["exercise_id"]),
        float(request.form["new_weight"]),
        request.form.get("reason", ""))
    if pe:
        flash(f"{pe.name} : charge réglée à {charges.label(pe.weight_kg, pe)}.")
    else:
        flash("Conseil non appliqué : cet exercice est bloqué, sa charge ne "
              "monte pas tant que le blocage est là.")
    if request.form.get("retour") == "seance":
        return redirect(url_for("workout.session"))
    return redirect(url_for("coach.dashboard",
                            _anchor=request.form.get("retour") or None))


@bp.route("/bilan/<int:bilan_id>/reponse", methods=["POST"])
def answer_brief(bilan_id):
    """La réponse à la question du bilan : relue par le bilan suivant."""
    b = db.get_or_404(WeeklyBrief, bilan_id)
    coach_hebdo.repondre(b, request.form.get("reponse", ""))
    flash("Réponse notée : le prochain bilan en tiendra compte."
          if b.reponse else "Réponse effacée.")
    return redirect(url_for("coach.dashboard", _anchor="question"))


@bp.route("/assiduite", methods=["POST"])
def qualify_missed():
    """Dit pourquoi une séance a été manquée : absent, ou ratée.

    C'est la seule chose que l'app ne peut pas déduire toute seule. Le trou
    dans le calendrier est identique dans les deux cas ; seul toi sais si tu
    pouvais y être.
    """
    day = date.fromisoformat(request.form["date"])
    kind = request.form["kind"]
    joli = day.strftime("%d/%m/%Y")
    if kind == "clear":
        attendance.unqualify(day)
        flash(f"{joli} : à qualifier de nouveau.")
    else:
        attendance.qualify(day, kind, request.form.get("note"))
        flash(f"{joli} : {'absence' if kind == 'absent' else 'séance ratée'} "
              "enregistrée.")
    return redirect(url_for("coach.dashboard", _anchor="assiduite"))
