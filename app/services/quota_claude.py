"""Le quota de l'abonnement Claude, pour l'encadré de l'accueil.

Il n'y a pas d'adresse documentée pour lire ce quota, et le jeton du
serveur (`claude setup-token`) n'a pas le droit de lire le profil : l'adresse
qu'utilise /usage lui répond 403 (essai du 21/12/2026). Mais Claude Code,
lancé avec `--output-format stream-json`, rapporte à chaque appel un
`rate_limit_event` :

    {"status": "allowed", "unifiedWindows": {
        "five_hour": {"utilization": 0.16, "resetsAt": 1797874800, ...},
        "seven_day": {"utilization": 0.47, "resetsAt": 1797976800, ...}}}

Awen note ce relevé à chaque lettre, à chaque tri des offres et à chaque
bilan, et le bouton « Actualiser » en demande un par un appel minuscule
(Haiku, une phrase). Le quota est celui du compte entier : Claude Code sur
le PC le consomme aussi, d'où l'heure du relevé sous les chiffres.
"""
import subprocess
import tempfile
from datetime import datetime

from flask import current_app

from ..models import QuotaClaude, db

PROCHE = 0.8               # au-delà, la barre passe à l'orange
DELAI_ACTUALISER = 90      # secondes


def _date(ts):
    try:
        return datetime.fromtimestamp(float(ts)) if ts else None
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _taux(fenetre):
    try:
        return max(0.0, min(1.0, float(fenetre.get("utilization"))))
    except (AttributeError, TypeError, ValueError):
        return None


def noter(info):
    """Garde le relevé d'un `rate_limit_event`. Ne fait jamais échouer
    l'appel qui l'a rapporté."""
    if not isinstance(info, dict):
        return
    try:
        fenetres = info.get("unifiedWindows") or {}
        cinq = fenetres.get("five_hour") or {}
        sept = fenetres.get("seven_day") or {}
        # Un ancien Claude Code ne donne que la fenêtre qui limite.
        if not fenetres and info.get("rateLimitType") == "five_hour":
            cinq = {"utilization": info.get("utilization"), "resetsAt": info.get("resetsAt")}
        q = db.session.get(QuotaClaude, 1) or QuotaClaude(id=1)
        q.releve_le = datetime.now()
        q.statut = str(info.get("status") or "")[:40]
        q.cinq_heures, q.cinq_heures_fin = _taux(cinq), _date(cinq.get("resetsAt"))
        q.semaine, q.semaine_fin = _taux(sept), _date(sept.get("resetsAt"))
        db.session.add(q)
        db.session.commit()
    except Exception:
        db.session.rollback()
        current_app.logger.exception("relevé du quota Claude")


JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def quand(fin, maintenant):
    """« à 19h00 », « demain à 9h10 », « lundi à 23h00 »."""
    heure = "{}h{:02d}".format(fin.hour, fin.minute)
    ecart = (fin.date() - maintenant.date()).days
    if ecart <= 0:
        return "à " + heure
    if ecart == 1:
        return "demain à " + heure
    return "{} à {}".format(JOURS[fin.weekday()], heure)


def _fenetre(taux, fin, maintenant):
    """Une fenêtre pour la page. Passée l'heure de remise à zéro, le relevé
    ne vaut plus : la fenêtre est repartie de zéro."""
    if taux is None:
        return None
    if fin and fin <= maintenant:
        return {"pct": 0, "fin": None, "proche": False, "remise": True}
    return {"pct": round(taux * 100), "fin": quand(fin, maintenant) if fin else None,
            "proche": taux >= PROCHE, "remise": False}


def etat(maintenant=None):
    """Le dernier relevé, prêt pour l'encadré, ou None si Awen ne passe pas
    par l'abonnement. {"releve": None} tant qu'aucun appel n'a eu lieu."""
    from . import lettres
    if lettres.moteur() != "abonnement":
        return None
    maintenant = maintenant or datetime.now()
    q = db.session.get(QuotaClaude, 1)
    if q is None:
        return {"releve": None}
    cinq = _fenetre(q.cinq_heures, q.cinq_heures_fin, maintenant)
    semaine = _fenetre(q.semaine, q.semaine_fin, maintenant)
    # Refusé tant que la fenêtre pleine n'est pas repartie de zéro. Si aucune
    # ne s'affiche pleine, c'est la fenêtre de cinq heures qui décide.
    pleines = [f for f in (cinq, semaine) if f and (f["pct"] >= 100 or f["remise"])]
    bloque = q.statut == "rejected" and (
        any(not f["remise"] for f in pleines) if pleines
        else not (cinq and cinq["remise"]))
    return {"releve": q.releve_le, "cinq_heures": cinq, "semaine": semaine,
            "bloque": bloque,
            "minutes": max(0, int((maintenant - q.releve_le).total_seconds() // 60))}


def actualiser():
    """Un appel minuscule, pour un relevé frais. Renvoie un message d'erreur,
    ou None si le relevé est arrivé."""
    from . import lettres
    if lettres.moteur() != "abonnement":
        return "Awen ne passe pas par l'abonnement Claude."
    avant = db.session.get(QuotaClaude, 1)
    avant = avant.releve_le if avant else None
    cmd = lettres.commande_claude_code() + ["--model", "haiku"]
    with tempfile.TemporaryDirectory(prefix="awen-quota-") as dossier:
        try:
            r = subprocess.run(cmd, input="Réponds seulement : ok.", capture_output=True,
                               text=True, encoding="utf-8", errors="replace",
                               cwd=dossier, env=lettres.env_claude_code(),
                               timeout=DELAI_ACTUALISER)
        except FileNotFoundError:
            return "Claude Code n'est pas installé ici."
        except subprocess.TimeoutExpired:
            return "Claude Code n'a pas répondu : réessaie."
    sortie = lettres.lire_flux(r.stdout)
    db.session.expire_all()
    apres = db.session.get(QuotaClaude, 1)
    if apres is None or apres.releve_le == avant:
        texte = (sortie or {}).get("result") or r.stderr or r.stdout
        return lettres._explique(texte)
    return None
