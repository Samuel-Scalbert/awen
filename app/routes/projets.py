"""Projets : le tableau de bord des projets de dev, nourri par les récaps de
fin de session Claude Code (voir app/services/dev_recap.py).

Lecture seule, sans clé : comme le reste de l'interface, la page ne sort pas
du réseau local. La clé DEV_API_KEY ne garde que l'écriture et les routes
pensées pour PhoneBox.
"""
from flask import Blueprint, abort, render_template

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
