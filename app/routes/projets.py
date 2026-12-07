"""Projets : le tableau de bord des projets de dev, nourri par les récaps de
fin de session Claude Code (voir app/services/dev_recap.py).

Sans clé, comme le reste de l'interface : la page ne sort pas du réseau
local. La clé DEV_API_KEY garde les routes pensées pour le PC et PhoneBox.
On y lit l'état de chaque projet, et on y corrige un récap mal tourné :
PhoneBox relit le même fichier, la correction s'y voit au rafraîchissement
suivant.
"""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from ..services import dev_recap

bp = Blueprint("projets", __name__, url_prefix="/projets")


@bp.route("/")
def index():
    return render_template("projets.html", projets=dev_recap.projets(),
                           stale_days=dev_recap.STALE_AFTER_DAYS)


@bp.route("/<nom>")
def detail(nom):
    p = dev_recap.projet(nom)
    if p is None:
        abort(404)
    return render_template("projet.html", p=p)


def _lignes(champ):
    """Une ligne du textarea = un élément de la liste."""
    return [l for l in (request.form.get(champ) or "").splitlines() if l.strip()]


@bp.route("/<nom>/modifier", methods=["GET", "POST"])
def modifier(nom):
    p = dev_recap.projet(nom)
    if p is None:
        abort(404)
    if request.method == "POST":
        champs = {k: request.form.get(k, "") for k in dev_recap.EDITABLE_TEXT}
        champs.update({k: _lignes(k) for k in dev_recap.EDITABLE_LISTS})
        dev_recap.update_recap(p["project"], champs)
        flash("Récap corrigé. PhoneBox le reprend à son prochain rafraîchissement.")
        return redirect(url_for("projets.detail", nom=p["project"]))
    return render_template("projet_modifier.html", p=p)


@bp.route("/<nom>/fil", methods=["POST"])
def fil(nom):
    """Corrige ou retire une entrée du fil, repérée par sa date `updated`."""
    p = dev_recap.projet(nom)
    if p is None:
        abort(404)
    quand = request.form.get("updated", "")
    if request.form.get("action") == "supprimer":
        dev_recap.delete_history_entry(p["project"], quand)
        flash("Entrée retirée du fil.")
    else:
        dev_recap.update_history_entry(p["project"], quand, {
            "avancee": request.form.get("avancee", ""), "done": _lignes("done")})
        flash("Entrée du fil corrigée.")
    return redirect(url_for("projets.detail", nom=p["project"], _anchor="fil"))
