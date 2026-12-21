"""Le dernier relevé du quota de l'abonnement Claude.

Claude Code renvoie, à chaque appel, l'utilisation des deux fenêtres de
l'abonnement (cinq heures glissantes et la semaine). Awen garde le dernier
relevé : une seule ligne, réécrite à chaque appel. Voir services/quota_claude.py.
"""
from datetime import datetime

from . import db


class QuotaClaude(db.Model):
    __tablename__ = "quota_claude"

    id = db.Column(db.Integer, primary_key=True)
    releve_le = db.Column(db.DateTime, default=datetime.now)
    statut = db.Column(db.String(40), default="")      # allowed, allowed_warning, rejected
    cinq_heures = db.Column(db.Float)                  # 0 à 1
    cinq_heures_fin = db.Column(db.DateTime)
    semaine = db.Column(db.Float)
    semaine_fin = db.Column(db.DateTime)
