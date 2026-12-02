"""Page du coach : observations, application des conseils, assiduité."""
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..models import CoachDecision, WeeklyBrief, db
from ..services import attendance, charges, coach, coach_hebdo
from ..services.progression import DU_COACH

bp = Blueprint("coach", __name__, url_prefix="/coach")


@bp.route("/")
def dashboard():
    advice = coach.analyse()
    recap = coach.weekly_recap()

    bilan = coach_hebdo.dernier()
    precedent = (WeeklyBrief.query.filter(WeeklyBrief.semaine < bilan.semaine)
                 .order_by(WeeklyBrief.semaine.desc()).first() if bilan else None)
    return render_template(
        "coach.html", advice=advice, recap=recap, bilan=bilan, precedent=precedent,
        propositions=[p for p in coach_hebdo.propositions(bilan)
                      if not p["faite"]] if bilan else [],
        attendance=attendance.summary(),
        decisions=CoachDecision.query.order_by(
            CoachDecision.created_at.desc()).limit(15).all(),
        du_coach=DU_COACH)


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
