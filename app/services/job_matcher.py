"""Le tri des offres : collecter les offres, puis les juger avec le skill job-matcher.

Samuel le lance avec le bouton « Lancer l'analyse » de la page Jobs, une
fois sa collecte Welcome to the Jungle arrivée ; le tri tourne alors dans un
fil. Jusqu'au 16/12/2026, un timer le lançait chaque jour à midi, et une
collecte arrivée après midi attendait le lendemain. La commande
`flask --app run tri-offres` fait la même chose depuis un terminal.

1. La collecte (services/collecte_offres.py) relève les alertes mail et la
   liste Welcome to the Jungle, lit chaque annonce et fait un premier tri
   sans Claude.
2. Les offres restantes partent à Claude par lots, avec les consignes du
   skill (.claude/skills/job-matcher/SKILL.md) et, depuis le dossier
   « Recherche de CDI », les critères, la fiche profil, le CV et les
   compléments. Le dépôt est public : rien de personnel n'est dans le skill.
3. Les bonnes offres remontent sur la page Jobs, onglet Sélection.

Claude passe par l'abonnement de Samuel (Claude Code sans interface), comme
pour les lettres : voir lettres._appel. Un lot qui échoue (limite
d'utilisation atteinte) laisse ses offres « à juger » : le tri suivant les
reprend.
"""
import json
import re
import threading
from datetime import date, datetime, time, timedelta
from pathlib import Path

import click
from flask import current_app
from flask.cli import with_appcontext

from ..models import OffreCollectee, OffreRattrapee, TriOffres, db
from . import collecte_offres
from .lettres import CV, FICHE, LettreErreur, _appel, _lire, _texte_html, moteur

SKILL = (Path(__file__).resolve().parents[2]
         / ".claude" / "skills" / "job-matcher" / "SKILL.md")
CRITERES = "_Criteres du matching.md"
COMPLEMENTS = "Fiche profil - tests et GitHub.md"

LOT = 6                   # offres par appel à Claude
TEXTE_LOT = 6000          # caractères d'annonce envoyés par offre
LECONS_MAX = 15
# Les avis où Samuel est d'accord avec le tri et dit pourquoi : ils ne
# corrigent pas une erreur, ils précisent ce qu'il cherche.
ACCORDS_MAX = 15
JOURS_COMMENTAIRES = 7
VERROU = timedelta(hours=2)    # un tri « en cours » plus vieux a été interrompu
JOURS_SELECTION = 7
JOURS_BILAN = 30

GRILLE = ("metier", "environnement", "apprentissage", "sens", "faisabilite")
NIVEAUX = ("fort", "moyen", "faible")
VOLETS = ("ppo", "po", "ia", "freelance", "aucun")

SCHEMA = {
    "type": "object",
    "properties": {
        "offres": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "volet": {"type": "string", "enum": list(VOLETS)},
                    "verdict": {"type": "string",
                                "enum": ["postuler", "considerer", "ecarter"]},
                    "score": {"type": "integer"},
                    "grille": {
                        "type": "object",
                        "properties": {k: {"type": "string", "enum": list(NIVEAUX)}
                                       for k in GRILLE},
                        "required": list(GRILLE),
                        "additionalProperties": False,
                    },
                    "experience": {"type": "string"},
                    "salaire": {"type": "string"},
                    "fit": {"type": "string"},
                    "friction": {"type": "string"},
                    "angle": {"type": "string"},
                    "question": {"type": "string"},
                    "cv": {"type": "string"},
                    "motif": {"type": "string"},
                },
                "required": ["id", "volet", "verdict", "score", "grille",
                             "experience", "salaire", "fit", "friction",
                             "angle", "question", "cv", "motif"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["offres"],
    "additionalProperties": False,
}


class TriErreur(Exception):
    pass


# --------------------------------------------------------------------------
# Le message système


def consignes():
    """Le corps du skill, sans son en-tête : relu à chaque tri."""
    try:
        texte = SKILL.read_text(encoding="utf-8")
    except OSError:
        raise TriErreur("Le skill job-matcher est introuvable ({}).".format(SKILL))
    morceaux = re.split(r"^---\s*$", texte, maxsplit=2, flags=re.M)
    return (morceaux[2] if texte.startswith("---") and len(morceaux) == 3
            else texte).strip()


def lecons():
    """Ce que Samuel a dit des offres déjà jugées, en lignes courtes.

    D'abord les erreurs à ne pas refaire : une offre où son avis contredit le
    verdict du tri, et une offre que l'ancienne veille avait écartée et qu'il
    a rattrapée. Puis les avis d'accord qu'il a commentés (onglet
    Commentaires de la page Jobs) : son commentaire dit ce qui compte pour lui.
    """
    out = []
    contraires = (OffreCollectee.query
                  .filter(OffreCollectee.avis != "", OffreCollectee.verdict != "")
                  .order_by(OffreCollectee.avis_le.desc()).limit(40))
    for o in contraires:
        retenue = o.verdict in ("postuler", "considerer")
        bonne = o.avis in ("bonne", "postule")
        if retenue == bonne:
            continue
        raison = o.motif if not retenue else (o.details.get("fit") or "")
        out.append("- {}, {} : tu l'avais {} ({}). Samuel la juge {}{}.".format(
            o.intitule or "?", o.entreprise or "?",
            "retenue" if retenue else "écartée", " ".join(raison.split())[:220],
            "assez bonne pour y postuler" if o.avis == "postule"
            else "bonne" if bonne else "pas pour lui",
            " : « {} »".format(o.avis_motif.strip()) if o.avis_motif.strip() else ""))
        if len(out) >= LECONS_MAX:
            break
    for r in OffreRattrapee.query.order_by(OffreRattrapee.id.desc()).limit(10):
        out.append("- {}, {} : l'ancienne veille l'avait écartée pour « {} ». "
                   "Samuel l'a rattrapée.".format(r.intitule, r.entreprise,
                                                  " ".join((r.motif_ecart or "?").split())[:220]))
    accords = []
    commentees = (OffreCollectee.query
                  .filter(OffreCollectee.avis != "", OffreCollectee.verdict != "",
                          OffreCollectee.avis_motif != "")
                  .order_by(OffreCollectee.avis_le.desc()).limit(80))
    for o in commentees:
        retenue = o.verdict in ("postuler", "considerer")
        if retenue != (o.avis in ("bonne", "postule")):
            continue        # déjà parmi les erreurs
        accords.append("- {}, {} : tu l'avais {}, Samuel est d'accord : « {} »".format(
            o.intitule or "?", o.entreprise or "?",
            "retenue" if retenue else "écartée", " ".join(o.avis_motif.split())[:300]))
        if len(accords) >= ACCORDS_MAX:
            break
    if accords:
        out.append("\nSes avis d'accord, avec ce qui a compté pour lui :")
        out += accords
    return "\n".join(out) or "Aucune pour l'instant."


SYSTEME = """{consignes}

# Les sources

<criteres>
{criteres}
</criteres>

<fiche_profil>
{profil}
</fiche_profil>

<cv>
{cv}
</cv>

<complements_profil>
{complements}
</complements_profil>

<lecons>
{lecons}
</lecons>"""


def systeme():
    criteres = (_lire(CRITERES) or "").strip()
    profil = (_lire(FICHE) or "").strip()
    if not criteres or not profil:
        raise TriErreur("« {} » ou la fiche profil manquent dans le dossier "
                        "Recherche de CDI (JOB_SEARCH_DIR).".format(CRITERES))
    return SYSTEME.format(
        consignes=consignes(), criteres=criteres, profil=profil,
        cv=_texte_html(_lire(CV)) or "(absent)",
        complements=(_lire(COMPLEMENTS) or "(absent)").strip(),
        lecons=lecons())


def _attr(s):
    return (s or "").replace('"', "'").replace("<", " ").replace(">", " ")


def demande(offres, jour=None):
    jour = jour or date.today()
    blocs = []
    for o in offres:
        site = collecte_offres_site(o)
        entete = "\n".join(x for x in (
            "Intitulé : " + o.intitule if o.intitule else "",
            "Entreprise : " + o.entreprise if o.entreprise else "",
            "Lieu : " + o.lieu if o.lieu else "",
            "Lien : " + o.url) if x)
        corps = (o.texte or "")[:TEXTE_LOT] if o.lue else \
            "Ce qu'en disait {} : {}".format(
                "le mail d'alerte" if o.source == "mail" else "la liste",
                o.indice or "rien")
        blocs.append('<offre id="{}" site="{}" source="{}"{} annonce="{}">\n{}\n\n{}\n</offre>'.format(
            o.id, _attr(site), "alerte mail" if o.source == "mail" else "matchs Welcome to the Jungle",
            ' publiee="{:%d/%m/%Y}"'.format(o.publiee_le) if o.publiee_le else "",
            "lue" if o.lue else "non lue", entete, corps))
    return ("Nous sommes le {:%d/%m/%Y}. Voici {} offre{} à juger.\n\n{}\n\n"
            "Juge chacune, avec son id.".format(
                jour, len(offres), "s" if len(offres) > 1 else "", "\n\n".join(blocs)))


def collecte_offres_site(o):
    from .job_watch import site_de
    s = site_de(o.url)
    return s["label"] if s else ""


# --------------------------------------------------------------------------
# Juger


def _entier(v):
    try:
        return max(0, min(100, int(v)))
    except (TypeError, ValueError):
        return 0


def appliquer(offres, reponse):
    """Range la réponse de Claude dans les offres du lot. Renvoie le nombre
    d'offres jugées ; une offre oubliée reste « à juger »."""
    par_id = {o.id: o for o in offres}
    n = 0
    for r in (reponse or {}).get("offres") or []:
        o = par_id.pop(r.get("id"), None) if isinstance(r, dict) else None
        if o is None:
            continue
        verdict = r.get("verdict") if r.get("verdict") in ("postuler", "considerer", "ecarter") else "ecarter"
        volet = r.get("volet") if r.get("volet") in VOLETS else "aucun"
        if volet == "aucun":
            verdict = "ecarter"
        # Une annonce non lue ne se postule pas sans l'avoir ouverte.
        if verdict == "postuler" and not o.lue:
            verdict = "considerer"
        grille = r.get("grille") if isinstance(r.get("grille"), dict) else {}
        o.verdict, o.volet, o.score = verdict, volet, _entier(r.get("score"))
        champs = {k: " ".join(str(r.get(k) or "").split()) for k in (
            "experience", "salaire", "fit", "friction", "angle", "question", "cv")}
        if not o.lue:
            # Sur un intitulé, un angle ou une question d'entretien seraient
            # inventés : seul reste ce qu'il faut vérifier en l'ouvrant.
            champs.update(friction="", angle="", question="", cv="")
        o.analyse = json.dumps({
            "grille": {k: grille.get(k) for k in GRILLE if grille.get(k) in NIVEAUX},
            **champs,
        }, ensure_ascii=False)
        o.motif = " ".join(str(r.get("motif") or "").split()) if verdict == "ecarter" else ""
        o.etat, o.jugee_le = "jugee", datetime.now()
        n += 1
    return n


def juger(maximum=None):
    """Juge les offres « à juger », par lots. Renvoie (jugées, retenues, erreur)."""
    cfg = current_app.config
    maximum = maximum or int(cfg.get("TRI_OFFRES_MAX") or 60)
    a_juger = (OffreCollectee.query.filter_by(etat="a_juger")
               .order_by(OffreCollectee.id).limit(maximum).all())
    if not a_juger:
        return 0, 0, None
    if moteur() is None:
        return 0, 0, "Claude n'est pas relié (CLAUDE_CODE_OAUTH_TOKEN vide)."
    try:
        sys_prompt = systeme()
    except TriErreur as e:
        return 0, 0, str(e)
    jugees = retenues = 0
    effort = cfg.get("TRI_OFFRES_EFFORT") or "medium"
    for i in range(0, len(a_juger), LOT):
        lot = a_juger[i:i + LOT]
        try:
            reponse, usage = _appel(sys_prompt, demande(lot), SCHEMA, effort)
        except LettreErreur as e:
            db.session.rollback()
            return jugees, retenues, str(e)
        n = appliquer(lot, reponse)
        jugees += n
        retenues += sum(1 for o in lot if o.etat == "jugee"
                        and o.verdict in ("postuler", "considerer"))
        db.session.commit()
        current_app.logger.info("tri des offres : lot de %d, %d jugées (%s, %s/%s jetons)",
                                len(lot), n, usage.get("modele"),
                                usage.get("entree"), usage.get("sortie"))
    return jugees, retenues, None


# --------------------------------------------------------------------------
# Le passage complet, et son verrou


def en_cours():
    """Le tri qui tourne, s'il y en a un. Un tri trop vieux a été
    interrompu (conteneur redémarré) : il est clos ici."""
    t = TriOffres.query.filter_by(etat="en_cours").order_by(TriOffres.id.desc()).first()
    if t is not None and datetime.now() - t.debut > VERROU:
        t.etat, t.fin, t.message = "erreur", datetime.now(), "Interrompu."
        db.session.commit()
        return None
    return t


def trier(declencheur="main", avec_mails=True, avec_claude=True):
    """Collecte puis juge. Renvoie le TriOffres, ou None si un tri tourne déjà."""
    if en_cours() is not None:
        return None
    tri = TriOffres(declencheur=declencheur)
    db.session.add(tri)
    db.session.commit()
    messages = []
    try:
        c = collecte_offres.collecter(avec_mails=avec_mails)
        tri.nb_mails, tri.nb_nouvelles = c["mails"], c["nouvelles"]
        tri.problemes = "\n".join(c["problemes"])
        db.session.commit()
        if avec_claude:
            tri.nb_jugees, tri.nb_retenues, erreur = juger()
            if erreur:
                messages.append(erreur)
        tri.etat = "fini"
    except Exception as e:                    # un vrai bug : on le garde visible
        db.session.rollback()
        current_app.logger.exception("tri des offres")
        tri.etat = "erreur"
        messages.append("Le tri a planté : {}".format(e))
    tri.message = " ".join(messages)
    tri.fin = datetime.now()
    db.session.commit()
    return tri


def lancer():
    """Le bouton de la page : le tri tourne dans un fil, la page se recharge."""
    if en_cours() is not None:
        return False
    app = current_app._get_current_object()

    def tache():
        with app.app_context():
            try:
                trier("bouton")
            finally:
                db.session.remove()

    threading.Thread(target=tache, daemon=True).start()
    return True


# --------------------------------------------------------------------------
# Pour la page


ORDRE = {"postuler": 0, "considerer": 1}
AVIS = ("bonne", "pas_pour_moi", "postule")


def selection(jours=JOURS_SELECTION, aujourd_hui=None):
    """Les offres retenues des derniers jours, groupées par jour de tri.

    [{"jour": date, "offres": [...]}], le plus récent d'abord ; dans un jour,
    les « postuler » avant les « considérer », puis par score. Une offre où
    Samuel a postulé quitte la sélection pour ses candidatures.
    """
    aujourd_hui = aujourd_hui or date.today()
    depuis = datetime.combine(aujourd_hui - timedelta(days=jours - 1), datetime.min.time())
    offres = (OffreCollectee.query
              .filter(OffreCollectee.etat == "jugee",
                      OffreCollectee.verdict.in_(("postuler", "considerer")),
                      OffreCollectee.avis.notin_(("pas_pour_moi", "postule")),
                      OffreCollectee.jugee_le >= depuis).all())
    offres += (OffreCollectee.query
               .filter(OffreCollectee.avis == "bonne",
                       OffreCollectee.verdict.notin_(("postuler", "considerer")),
                       OffreCollectee.avis_le >= depuis).all())
    jours_ = {}
    for o in offres:
        jours_.setdefault((o.jugee_le or o.avis_le or o.created_at).date(), []).append(o)
    return [{"jour": j, "offres": sorted(l, key=lambda o: (
                ORDRE.get(o.verdict, 0 if o.avis == "bonne" else 2), -(o.score or 0)))}
            for j, l in sorted(jours_.items(), reverse=True)]


def candidatures(jours=JOURS_BILAN, aujourd_hui=None):
    """Les offres où Samuel a postulé ces derniers jours, la plus récente d'abord."""
    aujourd_hui = aujourd_hui or date.today()
    depuis = datetime.combine(aujourd_hui - timedelta(days=jours - 1), datetime.min.time())
    return (OffreCollectee.query
            .filter(OffreCollectee.avis == "postule", OffreCollectee.avis_le >= depuis)
            .order_by(OffreCollectee.avis_le.desc()).all())


def bilan_sources(jours=JOURS_BILAN, aujourd_hui=None):
    """Ce que chaque site a apporté ces derniers jours : de quoi couper une
    alerte qui ne mène à rien.

    [{"site", "recues", "lues", "retenues", "postulees"}], le plus utile
    d'abord. `retenues` compte aussi les offres rattrapées par Samuel.
    """
    aujourd_hui = aujourd_hui or date.today()
    depuis = datetime.combine(aujourd_hui - timedelta(days=jours - 1), datetime.min.time())
    par_site = {}
    for o in OffreCollectee.query.filter(OffreCollectee.created_at >= depuis):
        s = par_site.setdefault(collecte_offres_site(o) or "Autre", {
            "recues": 0, "lues": 0, "retenues": 0, "postulees": 0})
        s["recues"] += 1
        s["lues"] += bool(o.lue)
        s["retenues"] += (o.verdict in ("postuler", "considerer")
                          or o.avis in ("bonne", "postule"))
        s["postulees"] += o.avis == "postule"
    return sorted(({"site": k, **v} for k, v in par_site.items()),
                  key=lambda s: (-s["postulees"], -s["retenues"], -s["recues"]))


def a_commenter(jours=JOURS_COMMENTAIRES, aujourd_hui=None):
    """Les offres jugées par Claude ces derniers jours, retenues ou écartées,
    pour que Samuel dise si elles lui conviennent.

    {"a_qualifier": [...], "qualifiees": [...]} ; les premières sans avis,
    les retenues d'abord puis par score ; les secondes, l'avis le plus
    récent d'abord.
    """
    aujourd_hui = aujourd_hui or date.today()
    depuis = datetime.combine(aujourd_hui - timedelta(days=jours - 1), datetime.min.time())
    offres = (OffreCollectee.query
              .filter(OffreCollectee.etat == "jugee", OffreCollectee.jugee_le >= depuis)
              .all())
    sans = [o for o in offres if not o.avis]
    avec = [o for o in offres if o.avis]
    return {
        "a_qualifier": sorted(sans, key=lambda o: (ORDRE.get(o.verdict, 2), -(o.score or 0))),
        "qualifiees": sorted(avec, key=lambda o: o.avis_le or datetime.min, reverse=True),
    }


def ecartees(jours=2, aujourd_hui=None):
    """Ce que le tri a écarté ces derniers jours, pour rattraper une erreur."""
    aujourd_hui = aujourd_hui or date.today()
    depuis = datetime.combine(aujourd_hui - timedelta(days=jours - 1), datetime.min.time())
    return (OffreCollectee.query
            .filter(OffreCollectee.created_at >= depuis, OffreCollectee.avis == "",
                    db.or_(OffreCollectee.etat.in_(("ecartee", "deja_vue")),
                           db.and_(OffreCollectee.etat == "jugee",
                                   OffreCollectee.verdict == "ecarter")))
            .order_by(OffreCollectee.id.desc()).all())


def dernier_tri():
    return TriOffres.query.order_by(TriOffres.id.desc()).first()


def en_attente():
    return OffreCollectee.query.filter(
        OffreCollectee.etat.in_(("nouvelle", "a_juger"))).count()


def a_analyser():
    """Ce qui attend l'analyse, pour l'encadré en haut de la page.

    Depuis le 16/12/2026, le tri ne passe plus à midi : Samuel le lance quand
    sa collecte Welcome to the Jungle est arrivée, sinon elle attendait le
    lendemain. Les fichiers de collecte se comptent sans être marqués lus ;
    la boîte mail, elle, n'est relevée qu'au lancement (une connexion IMAP à
    chaque affichage ralentirait la page pour rien).
    """
    try:
        offres, _, fichiers = collecte_offres.releve_collectes()
    except Exception:                         # un dossier illisible : pas de chiffre
        current_app.logger.exception("compte des collectes")
        offres, fichiers = [], []
    en_base = en_attente()
    return {"en_base": en_base, "collectes": len(offres),
            "fichiers": len(fichiers), "total": en_base + len(offres),
            "boite": collecte_offres.boite_reliee()}


def donner_avis(o, avis, motif=""):
    o.avis = avis if avis in AVIS else ""
    o.avis_motif = " ".join((motif or "").split())[:800] if o.avis else ""
    o.avis_le = datetime.now() if o.avis else None
    db.session.commit()


# --------------------------------------------------------------------------
# La commande du timer


def declencheur_cli(maintenant=None):
    """« midi » pour le passage du timer, « main » pour une commande lancée à
    une autre heure : le timer appelle la même commande, sans argument, et
    son unité systemd ne se change qu'avec sudo."""
    h = (maintenant or datetime.now()).time()
    return "midi" if time(11, 55) <= h < time(12, 30) else "main"


@click.command("tri-offres")
@click.option("--sans-mails", is_flag=True, help="Ne pas relever la boîte mail.")
@click.option("--sans-claude", is_flag=True, help="Collecter seulement, sans juger.")
@with_appcontext
def commande(sans_mails, sans_claude):
    """Collecte les offres et les juge avec le skill job-matcher (le tri de midi)."""
    tri = trier(declencheur_cli(), avec_mails=not sans_mails, avec_claude=not sans_claude)
    if tri is None:
        raise click.ClickException("Un tri tourne déjà.")
    click.echo("Tri {} : {} mail{} lu{}, {} offre{} nouvelle{}, {} jugée{}, {} retenue{}.".format(
        tri.etat, tri.nb_mails, *("s" * 2 if tri.nb_mails > 1 else ("", "")),
        tri.nb_nouvelles, *("s" * 2 if tri.nb_nouvelles > 1 else ("", "")),
        tri.nb_jugees, "s" if tri.nb_jugees > 1 else "",
        tri.nb_retenues, "s" if tri.nb_retenues > 1 else ""))
    if not sans_mails and not collecte_offres.boite_reliee():
        click.echo("Boîte mail non reliée (OFFRES_IMAP_USER vide).")
    for x in (tri.message, tri.problemes):
        if x:
            click.echo(x)
