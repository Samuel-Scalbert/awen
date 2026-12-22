"""Le tri des offres : collecter les offres, puis les juger avec le skill job-matcher.

Samuel le lance avec le bouton « Lancer l'analyse » de la page Jobs ; le
tri tourne alors dans un fil. La commande `flask --app run tri-offres` fait
la même chose depuis un terminal.

Depuis le 22/12/2026, un timer passe aussi toutes les deux heures, de 8 h à
22 h (scripts/install-tri-offres.sh), avec `tri-offres --timer` : il ne
lance le tri que si quelque chose attend (une collecte, un mail d'alerte,
des offres à juger). Le timer de midi (jusqu'au 16/12) faisait attendre au
lendemain une collecte arrivée l'après-midi ; celui-ci la prend dans les
deux heures (toutes les demi-heures, essayé le jour même, faisait trop de
petits tris : chacun renvoie les consignes entières et refait le choix du
jour sur Opus). Les lots sont jugés par Sonnet 5.6 (TRI_OFFRES_MODEL) : passer
souvent ne coûte que quand il y a du nouveau.

1. La collecte (services/collecte_offres.py) relève les alertes mail et la
   liste Welcome to the Jungle, lit chaque annonce et fait un premier tri
   sans Claude.
2. Les offres restantes partent à Claude par lots, avec les consignes du
   skill (.claude/skills/job-matcher/SKILL.md) et, depuis le dossier
   « Recherche de CDI », les critères, la fiche profil, le CV et les
   compléments. Le dépôt est public : rien de personnel n'est dans le skill.
3. Claude compare entre elles les meilleures offres lues du jour et en
   garde trois au plus (`choisir`, depuis le 18/12/2026) : ce sont elles
   qui sont en haut de l'onglet Sélection ; les autres retenues restent
   dans la réserve.

Claude passe par l'abonnement de Samuel (Claude Code sans interface), comme
pour les lettres : voir lettres._appel. Un lot qui échoue (limite
d'utilisation atteinte) laisse ses offres « à juger » : le tri suivant les
reprend.
"""
import json
import re
import threading
from datetime import date, datetime, timedelta
from pathlib import Path

import click
from flask import current_app
from flask.cli import with_appcontext

from ..models import EchangeOffre, OffreCollectee, OffreRattrapee, TriOffres, db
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
POINTS_MAX = 3            # points + et points − d'une offre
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
                    "plus": {"type": "array", "items": {"type": "string"}},
                    "moins": {"type": "array", "items": {"type": "string"}},
                    "angle": {"type": "string"},
                    "question": {"type": "string"},
                    "cv": {"type": "string"},
                    "motif": {"type": "string"},
                },
                "required": ["id", "volet", "verdict", "score", "grille",
                             "experience", "salaire", "fit", "plus", "moins",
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


def _lecons():
    """Ce que Samuel a dit des offres déjà jugées : (lignes, {offre_id: sorte}).

    D'abord les erreurs à ne pas refaire : une offre où son avis contredit le
    verdict du tri (sorte « erreur »), et une offre que l'ancienne veille
    avait écartée et qu'il a rattrapée. Puis les avis d'accord qu'il a
    commentés (onglet Commentaires de la page Jobs, sorte « accord ») : son
    commentaire dit ce qui compte pour lui. Les plus récents d'abord, dans la
    limite de LECONS_MAX et ACCORDS_MAX : les plus anciens ne sont plus relus.
    """
    out, ids = [], {}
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
        ids[o.id] = "erreur"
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
        ids[o.id] = "accord"
        if len(accords) >= ACCORDS_MAX:
            break
    if accords:
        out.append("\nSes avis d'accord, avec ce qui a compté pour lui :")
        out += accords
    return out, ids


def lecons():
    """Les leçons, telles que le tri les relit dans le bloc <lecons>."""
    return "\n".join(_lecons()[0]) or "Aucune pour l'instant."


def sort_des_avis(offres):
    """Pour chaque offre qui a un avis, ce qu'il deviendra : {id: (sorte, phrase)}.

    sorte : « relu » (déjà lu par une analyse, et relu par les suivantes),
    « a_relire » (sera lu à la prochaine), « muet » (avis d'accord sans
    commentaire : rien à apprendre), « ancien » (sorti des leçons, trop vieux).
    """
    _, ids = _lecons()
    tri = (TriOffres.query.filter_by(etat="fini")
           .order_by(TriOffres.id.desc()).first())
    out = {}
    for o in offres:
        if not o.avis or not o.verdict:
            continue
        if o.id in ids:
            if tri is not None and o.avis_le and o.avis_le <= tri.debut:
                out[o.id] = ("relu", "Relu par l'analyse du {:%d/%m à %Hh%M}, "
                             "et par les suivantes".format(tri.debut))
            else:
                out[o.id] = ("a_relire", "Claude le relira à la prochaine analyse"
                             + (" : il s'était trompé" if ids[o.id] == "erreur" else ""))
        elif (o.verdict in ("postuler", "considerer")) == (o.avis in ("bonne", "postule")) \
                and not (o.avis_motif or "").strip():
            out[o.id] = ("muet", "Tu es d'accord avec Claude : sans commentaire, "
                         "il n'a rien à en apprendre")
        else:
            out[o.id] = ("ancien", "Trop ancien : il ne fait plus partie des avis relus")
    return out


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


def _points(v, n=POINTS_MAX):
    """Les points + ou − d'une offre : au plus n phrases, sans vide."""
    if not isinstance(v, list):
        return []
    out = [" ".join(str(x or "").split())[:300] for x in v]
    return [x for x in out if x][:n]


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
            "experience", "salaire", "fit", "angle", "question", "cv")}
        champs.update(plus=_points(r.get("plus")), moins=_points(r.get("moins")))
        if not o.lue or verdict == "ecarter":
            # Sur un intitulé, des points, un angle ou une question d'entretien
            # seraient inventés : seul reste ce qu'il faut vérifier en l'ouvrant.
            champs.update(plus=[], moins=[], angle="", question="", cv="")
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
    modele = cfg.get("TRI_OFFRES_MODEL") or None
    for i in range(0, len(a_juger), LOT):
        lot = a_juger[i:i + LOT]
        try:
            reponse, usage = _appel(sys_prompt, demande(lot), SCHEMA, effort,
                                    modele=modele)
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
# Les offres du jour (18/12/2026)
#
# Samuel : « garder 3 offres par jour pour que ce soit atteignable […] du
# qualitatif, pas du quantitatif ». Le tri en retenait 12 à 14 par jour,
# notées lot par lot : un 58 d'un lot ne valait pas un 58 d'un autre. Après
# le jugement, Claude compare donc entre elles les meilleures offres lues du
# jour et en garde OFFRES_PAR_JOUR au plus ; zéro un jour creux. Les autres
# retenues restent dans la réserve de la page, repliée.

OFFRES_PAR_JOUR = 3
SCORE_CHOIX = 55          # sous ce score, une offre ne concourt pas
JOURS_EN_HAUT = 3         # une offre du jour non traitée reste en haut 3 jours
EXTRAIT_CHOIX = 2500      # caractères d'annonce relus pour comparer

SCHEMA_CHOIX = {
    "type": "object",
    "properties": {
        "choix": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"id": {"type": "integer"}, "raison": {"type": "string"}},
                "required": ["id", "raison"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["choix"],
    "additionalProperties": False,
}


def _debut(jour):
    return datetime.combine(jour, datetime.min.time())


def candidates(aujourd_hui=None):
    """Les offres qui concourent aujourd'hui : jugées aujourd'hui, retenues,
    lues (une annonce non lue ne peut pas être choisie), sans avis de
    Samuel, d'un score d'au moins SCORE_CHOIX."""
    aujourd_hui = aujourd_hui or date.today()
    return (OffreCollectee.query
            .filter(OffreCollectee.etat == "jugee",
                    OffreCollectee.verdict.in_(("postuler", "considerer")),
                    OffreCollectee.lue.is_(True), OffreCollectee.avis == "",
                    OffreCollectee.score >= SCORE_CHOIX,
                    OffreCollectee.jugee_le >= _debut(aujourd_hui),
                    OffreCollectee.jugee_le < _debut(aujourd_hui + timedelta(days=1)))
            .order_by(OffreCollectee.score.desc(), OffreCollectee.id).all())


def demande_choix(offres, places, traitees, jour=None):
    jour = jour or date.today()
    blocs = []
    for o in offres:
        d = o.details
        jugement = "\n".join(x for x in (
            "Ton verdict : {} ({}/100), volet {}".format(o.verdict, o.score, o.volet),
            "En bref : " + d["fit"] if d.get("fit") else "",
            "Points + : " + " ; ".join(d["plus"]) if d.get("plus") else "",
            "Points − : " + " ; ".join(d["moins"]) if d.get("moins") else "",
            "Expérience demandée : " + d["experience"] if d.get("experience") else "",
            "Salaire : " + d["salaire"] if d.get("salaire") else "",
        ) if x)
        blocs.append('<offre id="{}" site="{}">\nIntitulé : {}\nEntreprise : {}\nLieu : {}\n\n'
                     '{}\n\nL\'annonce (début) :\n{}\n</offre>'.format(
                         o.id, _attr(collecte_offres_site(o)), o.intitule or "?",
                         o.entreprise or "?", o.lieu or "?", jugement,
                         (o.texte or "")[:EXTRAIT_CHOIX]))
    deja = "\n".join("- {}, {} : {}".format(
        o.intitule or "?", o.entreprise or "?",
        "il a postulé" if o.avis == "postule" else
        "pas pour lui{}".format(" (« {} »)".format(o.avis_motif) if o.avis_motif else "")
        if o.avis == "pas_pour_moi" else "il la garde") for o in traitees)
    return ("<mode>choix</mode>\n\nNous sommes le {:%d/%m/%Y}. Samuel lit au plus {} "
            "offres par jour. Il reste {} place{} aujourd'hui.{}\n\nVoici les {} "
            "meilleures offres du jour, déjà jugées par toi :\n\n{}\n\n"
            "Choisis-en {} au plus, la meilleure d'abord.".format(
                jour, OFFRES_PAR_JOUR, places, "s" if places > 1 else "",
                "\n\nDéjà traitées aujourd'hui :\n" + deja if deja else "",
                len(offres), "\n\n".join(blocs), places))


def choisir(nouvelles=True, aujourd_hui=None):
    """Choisit les offres du jour parmi les candidates. Renvoie (choisies, erreur).

    Les offres du jour que Samuel a déjà traitées (un avis) gardent leur
    place ; les autres places se rejouent à chaque analyse du jour, entre
    toutes les candidates. Sans nouvelle offre jugée, un choix déjà fait
    aujourd'hui ne se refait pas.
    """
    aujourd_hui = aujourd_hui or date.today()
    du_jour = (OffreCollectee.query
               .filter(OffreCollectee.choisie_le >= _debut(aujourd_hui),
                       OffreCollectee.choisie_le < _debut(aujourd_hui + timedelta(days=1)))
               .all())
    traitees = [o for o in du_jour if o.avis]
    if du_jour and not nouvelles:
        return 0, None
    places = OFFRES_PAR_JOUR - len(traitees)
    pool = candidates(aujourd_hui)
    for o in du_jour:
        if not o.avis:
            o.choisie_le, o.choix_rang, o.choix_raison = None, 0, ""
    if places <= 0 or not pool:
        db.session.commit()
        return 0, None
    erreur = None
    try:
        if moteur() is None:
            raise TriErreur("Claude n'est pas relié.")
        data, _usage = _appel(systeme(), demande_choix(pool, places, traitees, aujourd_hui),
                              SCHEMA_CHOIX,
                              current_app.config.get("TRI_OFFRES_EFFORT") or "medium")
        par_id = {o.id: o for o in pool}
        gardees = []
        for c in (data or {}).get("choix") or []:
            o = par_id.pop(c.get("id"), None) if isinstance(c, dict) else None
            if o is not None and len(gardees) < places:
                gardees.append((o, " ".join(str(c.get("raison") or "").split())[:400]))
    except (LettreErreur, TriErreur) as e:
        # Faute de comparaison, les meilleurs « postuler » : mieux vaut
        # moins d'offres que des offres moyennes.
        gardees = [(o, "") for o in pool if o.verdict == "postuler"][:places]
        erreur = "Le choix des offres du jour a échoué ({}) : les meilleurs scores sont gardés.".format(
            str(e).rstrip("."))
    maintenant = datetime.now()
    for rang, (o, raison) in enumerate(gardees, start=len(traitees) + 1):
        o.choisie_le, o.choix_rang, o.choix_raison = maintenant, rang, raison
    db.session.commit()
    return len(gardees), erreur


def offres_du_jour(aujourd_hui=None):
    """Ce que le haut de la page montre : les offres du jour pas encore
    traitées, celles des JOURS_EN_HAUT - 1 jours précédents restées sans
    suite, et combien ont été traitées aujourd'hui.

    Traitée : « J'ai postulé » ou « Pas pour moi ». Une offre gardée
    (« Elle était bonne ») reste affichée.
    """
    aujourd_hui = aujourd_hui or date.today()
    depuis = _debut(aujourd_hui - timedelta(days=JOURS_EN_HAUT - 1))
    choisies = sorted(OffreCollectee.query.filter(OffreCollectee.choisie_le >= depuis),
                      key=lambda o: (-o.choisie_le.date().toordinal(), o.choix_rang or 0))
    ouvertes = [o for o in choisies if o.avis not in ("postule", "pas_pour_moi")]
    debut = _debut(aujourd_hui)
    return {
        "aujourdhui": [o for o in ouvertes if o.choisie_le >= debut],
        "en_retard": [o for o in ouvertes if o.choisie_le < debut],
        "choisies": sum(1 for o in choisies if o.choisie_le >= debut),
        "traitees": sum(1 for o in choisies if o.choisie_le >= debut
                        and o.avis in ("postule", "pas_pour_moi")),
    }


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
            if not erreur or tri.nb_jugees:
                _, erreur = choisir(nouvelles=bool(tri.nb_jugees))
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

    Le tri se lance au bouton, et depuis le 22/12/2026 aussi par le timer
    des deux heures, qui ne passe que si ce compte n'est pas nul. Les
    fichiers de collecte se comptent sans être marqués lus.
    Depuis le 21/12, les mails en attente se comptent aussi (en-têtes seuls,
    compte gardé cinq minutes) : sans ce chiffre, l'encadré disait « rien de
    nouveau » alors que trois jours d'alertes attendaient dans la boîte.
    Les offres d'un mail ne se connaissent qu'à sa lecture : ce chiffre est
    en mails, il n'entre pas dans le total.
    """
    try:
        offres, _, fichiers = collecte_offres.releve_collectes()
    except Exception:                         # un dossier illisible : pas de chiffre
        current_app.logger.exception("compte des collectes")
        offres, fichiers = [], []
    # Un fichier relu en entier après une première lecture partielle (la
    # collecte écrivait encore) repasse : ses liens déjà en base ne seront
    # pas rejugés, ils ne comptent pas.
    urls = [o["url"] for o in offres]
    connues = {u for (u,) in db.session.query(OffreCollectee.url)
               .filter(OffreCollectee.url.in_(urls))} if urls else set()
    nouvelles = sum(1 for u in urls if u not in connues)
    en_base = en_attente()
    return {"en_base": en_base, "collectes": nouvelles, "deja_vues": len(urls) - nouvelles,
            "fichiers": len(fichiers), "total": en_base + nouvelles,
            "boite": collecte_offres.boite_reliee(),
            "mails": collecte_offres.mails_en_attente()}


def pipeline(jours=JOURS_SELECTION, aujourd_hui=None):
    """Le chemin des offres sur `jours` jours, pour l'encadré (21/12/2026).

    Samuel ne comprenait pas les chiffres de l'encadré : des mails, des
    fichiers et des offres mêlés, dans les mots du code. Ici, tout est compté
    en offres arrivées dans la fenêtre, et chaque étape est contenue dans la
    précédente : collectées ⊇ jugées ⊇ retenues ⊇ pour toi.
    """
    aujourd_hui = aujourd_hui or date.today()
    recentes = OffreCollectee.query.filter(
        OffreCollectee.created_at >= _debut(aujourd_hui - timedelta(days=jours - 1)))
    o = OffreCollectee
    retenue = o.verdict.in_(("postuler", "considerer"))
    etapes = [
        ("collectees", "Collectées", recentes.count()),
        ("jugees", "Jugées par Claude", recentes.filter(o.etat == "jugee").count()),
        ("retenues", "Retenues", recentes.filter(o.etat == "jugee", retenue).count()),
        ("choisies", "Pour toi", recentes.filter(o.choisie_le.isnot(None)).count()),
    ]
    haut = max(etapes[0][2], 1)
    return {
        "jours": jours,
        "etapes": [{"cle": c, "nom": nom, "n": n, "part": round(100 * n / haut, 1)}
                   for c, nom, n in etapes],
        "ecartees": recentes.filter(o.etat.in_(("ecartee", "deja_vue"))).count(),
        "en_attente": recentes.filter(o.etat.in_(("nouvelle", "a_juger"))).count(),
        "postulees": recentes.filter(o.avis == "postule").count(),
    }


def donner_avis(o, avis, motif=""):
    o.avis = avis if avis in AVIS else ""
    o.avis_motif = " ".join((motif or "").split())[:800] if o.avis else ""
    o.avis_le = datetime.now() if o.avis else None
    db.session.commit()


# --------------------------------------------------------------------------
# La commande du timer


def rien_a_analyser():
    """Vrai si ni collecte, ni mail d'alerte, ni offre à juger n'attend : le
    passage du timer s'arrête là, sans tri dans l'historique ni appel à
    Claude. Un compte de mails illisible (None) ne bloque pas : le tri le
    relèvera."""
    a = a_analyser()
    return a["total"] == 0 and a["mails"] == 0


@click.command("tri-offres")
@click.option("--sans-mails", is_flag=True, help="Ne pas relever la boîte mail.")
@click.option("--sans-claude", is_flag=True, help="Collecter seulement, sans juger.")
@click.option("--timer", is_flag=True,
              help="Passage du timer : rien ne se lance si rien n'attend.")
@with_appcontext
def commande(sans_mails, sans_claude, timer):
    """Collecte les offres et les juge avec le skill job-matcher."""
    if timer and en_cours() is not None:
        click.echo("Un tri tourne déjà : ce passage s'arrête là.")
        return
    if timer and rien_a_analyser():
        click.echo("Rien à analyser.")
        return
    tri = trier("timer" if timer else "main", avec_mails=not sans_mails,
                avec_claude=not sans_claude)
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


# --------------------------------------------------------------------------
# La discussion sur une offre (16/12/2026)
#
# Samuel pose une question sur une offre déjà jugée (« je ne me sens pas les
# qualités : est-ce que je fabule ? ») ; le skill y répond avec les mêmes
# sources que pour le tri, l'annonce, son propre jugement et les échanges
# précédents. Voir la rubrique « Quand Samuel discute d'une offre » du skill.

SCHEMA_DISCUSSION = {
    "type": "object",
    "properties": {"reponse": {"type": "string"}},
    "required": ["reponse"],
    "additionalProperties": False,
}
ECHANGES_RELUS = 8
DELAI_ECHANGE = timedelta(minutes=15)


def echanges(o):
    """La discussion d'une offre, la plus ancienne question d'abord. Un
    échange resté « en cours » trop longtemps a été interrompu."""
    liste = (EchangeOffre.query.filter_by(offre_id=o.id)
             .order_by(EchangeOffre.id).all())
    for e in liste:
        if e.etat == "en_cours" and datetime.now() - e.pose_le > DELAI_ECHANGE:
            e.etat, e.erreur = "erreur", "Interrompu : repose ta question."
            db.session.commit()
    return liste


def _message_discussion(o, precedents, question):
    d = o.details
    jugement = "\n".join(x for x in (
        "Verdict : {}{}".format(o.verdict or "aucun",
                                " ({}/100)".format(o.score) if o.score else ""),
        "Motif de l'écart : " + o.motif if o.motif else "",
        "Fit : " + d["fit"] if d.get("fit") else "",
        "Points + : " + " ; ".join(d["plus"]) if d.get("plus") else "",
        "Points − : " + " ; ".join(d["moins"]) if d.get("moins") else "",
        "Friction : " + d["friction"] if d.get("friction") else "",
        "Angle : " + d["angle"] if d.get("angle") else "",
        "Grille : " + ", ".join("{} {}".format(k, v) for k, v in d["grille"].items())
        if d.get("grille") else "",
        "Avis de Samuel : {}{}".format(o.avis, " : « {} »".format(o.avis_motif)
                                       if o.avis_motif else "") if o.avis else "",
    ) if x)
    annonce = (o.texte or "")[:TEXTE_LOT] if o.lue else \
        "Annonce non lue. Ce qu'en disait l'alerte : " + (o.indice or "rien")
    fil = "\n\n".join("Samuel : {}\nToi : {}".format(e.question, e.reponse)
                       for e in precedents[-ECHANGES_RELUS:])
    return """<mode>discussion</mode>

<offre site="{site}">
Intitulé : {intitule}
Entreprise : {entreprise}
Lieu : {lieu}
Lien : {url}

{annonce}
</offre>

<ton_jugement>
{jugement}
</ton_jugement>

<discussion>
{fil}
</discussion>

<question>
{question}
</question>""".format(site=_attr(collecte_offres_site(o)), intitule=o.intitule or "?",
                       entreprise=o.entreprise or "?", lieu=o.lieu or "?", url=o.url,
                       annonce=annonce, jugement=jugement or "(pas encore jugée)",
                       fil=fil or "(première question)", question=question)


def repondre(echange_id):
    """Demande la réponse à Claude. Tourne dans un fil, avec le contexte de l'appli."""
    e = db.session.get(EchangeOffre, echange_id)
    if e is None:
        return
    o = db.session.get(OffreCollectee, e.offre_id)
    precedents = [x for x in EchangeOffre.query.filter_by(offre_id=o.id, etat="fini")
                  .order_by(EchangeOffre.id) if x.id != e.id]
    try:
        if moteur() is None:
            raise LettreErreur("Claude n'est pas relié (CLAUDE_CODE_OAUTH_TOKEN vide).")
        data, _usage = _appel(systeme(), _message_discussion(o, precedents, e.question),
                              SCHEMA_DISCUSSION,
                              current_app.config.get("TRI_OFFRES_EFFORT") or "medium")
        e.reponse = (data.get("reponse") or "").strip() or "(réponse vide)"
        e.etat = "fini"
    except (LettreErreur, TriErreur) as err:
        e.etat, e.erreur = "erreur", str(err)
    e.repondu_le = datetime.now()
    db.session.commit()


def discuter(o, question):
    """Pose la question et lance la réponse en arrière-plan. Renvoie l'échange,
    ou None si la question est vide ou qu'une réponse est déjà attendue."""
    question = (question or "").strip()[:2000]
    if not question or any(e.etat == "en_cours" for e in echanges(o)):
        return None
    e = EchangeOffre(offre_id=o.id, question=question)
    db.session.add(e)
    db.session.commit()
    app = current_app._get_current_object()

    def tache(eid=e.id):
        with app.app_context():
            try:
                repondre(eid)
            finally:
                db.session.remove()

    threading.Thread(target=tache, daemon=True).start()
    return e
