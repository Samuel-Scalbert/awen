"""Choisir les couleurs d'Awen : la page des palettes et le choix lui-même."""
from flask import Blueprint, abort, make_response, redirect, render_template, url_for

from ..services import couleurs

bp = Blueprint("couleurs", __name__, url_prefix="/couleurs")


@bp.route("/")
def index():
    return render_template("couleurs.html")


@bp.route("/<cle>", methods=["POST"])
def choisir(cle):
    if cle not in couleurs.PALETTES:
        abort(404)
    reponse = make_response(redirect(url_for("couleurs.index")))
    # Un an : le choix tient tant qu'on ne le change pas.
    reponse.set_cookie(couleurs.COOKIE, cle, max_age=365 * 24 * 3600,
                       samesite="Lax", httponly=True)
    return reponse
