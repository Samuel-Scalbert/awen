"""Les offres collectées pour le tri de midi.

Depuis le 14/12/2026, la veille ne cherche plus les offres en parcourant
les sites. Elles arrivent par deux chemins :

- les alertes des sites d'emploi, reçues dans une boîte mail réservée à la
  recherche, qu'Awen lit (services/collecte_offres.py) ;
- la collecte Welcome to the Jungle, que Samuel lance depuis son PC (ce site
  n'envoie plus d'alertes) : elle dépose une liste de liens dans le dossier
  « Recherche de CDI ».

À midi, le skill job-matcher juge chaque offre nouvelle contre le profil de
Samuel (services/job_matcher.py), et les bonnes remontent sur la page Jobs.
"""
import json
from datetime import datetime

from . import db

# Le parcours d'une offre :
#   nouvelle   lien connu, annonce pas encore lue
#   a_juger    annonce lue (ou illisible), passée le premier tri
#   ecartee    écartée sans Claude : intitulé senior, stage, hors Île-de-France…
#   deja_vue   déjà examinée par l'ancienne veille (registre « Offres vues.csv »)
#   jugee      jugée par Claude : voir verdict
ETATS = ("nouvelle", "a_juger", "ecartee", "deja_vue", "jugee")
VERDICTS = {"postuler": "Postuler aujourd'hui", "considerer": "À considérer",
            "ecarter": "Écartée"}


class OffreCollectee(db.Model):
    __tablename__ = "offres_collectees"

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.now)
    # « mail » ou « wttj » ; origine dit lequel (sujet du mail, fichier).
    source = db.Column(db.String(10), default="mail")
    origine = db.Column(db.String(200), default="")
    # Le lien de l'annonce, nettoyé de ses paramètres de suivi : c'est lui
    # qui dit qu'une offre est déjà connue.
    url = db.Column(db.String(500), unique=True, nullable=False)
    intitule = db.Column(db.String(200), default="")
    entreprise = db.Column(db.String(120), default="")
    lieu = db.Column(db.String(120), default="")
    publiee_le = db.Column(db.Date)
    # Ce que disait le mail ou la liste, quand l'annonce ne se lit pas.
    indice = db.Column(db.Text, default="")
    texte = db.Column(db.Text, default="")              # l'annonce, lue sur sa page
    lue = db.Column(db.Boolean, default=False)

    etat = db.Column(db.String(10), default="nouvelle")
    motif = db.Column(db.Text, default="")              # pourquoi écartée
    # Le jugement de Claude.
    jugee_le = db.Column(db.DateTime)
    volet = db.Column(db.String(10), default="")        # ppo, po, ia, freelance, aucun
    verdict = db.Column(db.String(12), default="")      # postuler, considerer, ecarter
    score = db.Column(db.Integer, default=0)
    analyse = db.Column(db.Text, default="{}")          # grille, fit, angle, question…
    # L'avis de Samuel : « bonne », « pas_pour_moi » ou « postule » (il a
    # envoyé sa candidature), et pourquoi. Un avis contraire au verdict
    # devient une leçon pour le tri suivant.
    avis = db.Column(db.String(14), default="")
    avis_motif = db.Column(db.Text, default="")
    avis_le = db.Column(db.DateTime)
    # Les offres du jour (18/12/2026) : au plus trois par jour, choisies par
    # Claude en comparant les meilleures entre elles. rang 1 à 3 ; raison :
    # pourquoi elle plutôt que les autres.
    choisie_le = db.Column(db.DateTime)
    choix_rang = db.Column(db.Integer, default=0)
    choix_raison = db.Column(db.Text, default="")

    @property
    def details(self):
        try:
            v = json.loads(self.analyse or "{}")
        except ValueError:
            return {}
        return v if isinstance(v, dict) else {}


class MailOffres(db.Model):
    """Un mail d'alerte déjà lu : on ne le relit pas."""
    __tablename__ = "mails_offres"

    id = db.Column(db.Integer, primary_key=True)
    message_id = db.Column(db.String(300), unique=True, nullable=False)
    lu_le = db.Column(db.DateTime, default=datetime.now)
    recu_le = db.Column(db.DateTime)
    expediteur = db.Column(db.String(200), default="")
    sujet = db.Column(db.String(300), default="")
    nb_offres = db.Column(db.Integer, default=0)


class CollecteLue(db.Model):
    """Un fichier de la collecte Welcome to the Jungle déjà lu : ses offres
    et ses lignes « Problème » ne remontent qu'une fois. Un fichier réécrit
    (autre date de modification) se relit."""
    __tablename__ = "collectes_lues"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(200), nullable=False)
    modifie_le = db.Column(db.DateTime, nullable=False)
    lu_le = db.Column(db.DateTime, default=datetime.now)
    nb_offres = db.Column(db.Integer, default=0)
    __table_args__ = (db.UniqueConstraint("nom", "modifie_le"),)


class TriOffres(db.Model):
    """Un passage du tri : quand, ce qu'il a lu, ce qu'il a retenu.

    Un passage « en_cours » sert aussi de verrou : le tri de midi (lancé par
    le timer, dans un autre processus) et le bouton de la page ne tournent
    jamais ensemble.
    """
    __tablename__ = "tris_offres"

    id = db.Column(db.Integer, primary_key=True)
    debut = db.Column(db.DateTime, default=datetime.now)
    fin = db.Column(db.DateTime)
    declencheur = db.Column(db.String(10), default="midi")   # midi (avant le 16/12), bouton, main, timer
    etat = db.Column(db.String(10), default="en_cours")      # en_cours, fini, erreur
    message = db.Column(db.Text, default="")
    nb_mails = db.Column(db.Integer, default=0)
    nb_nouvelles = db.Column(db.Integer, default=0)
    nb_jugees = db.Column(db.Integer, default=0)
    nb_retenues = db.Column(db.Integer, default=0)
    # Ce que la collecte Welcome to the Jungle a signalé (session expirée…).
    problemes = db.Column(db.Text, default="")


class EchangeOffre(db.Model):
    """Une question de Samuel sur une offre, et la réponse du skill
    job-matcher (16/12/2026). Les échanges d'une offre forment une
    discussion : chacun est relu avec les précédents."""
    __tablename__ = "echanges_offres"

    id = db.Column(db.Integer, primary_key=True)
    offre_id = db.Column(db.Integer, db.ForeignKey("offres_collectees.id"),
                         nullable=False, index=True)
    question = db.Column(db.Text, nullable=False)
    reponse = db.Column(db.Text, default="")
    etat = db.Column(db.String(10), default="en_cours")     # en_cours, fini, erreur
    erreur = db.Column(db.Text, default="")
    pose_le = db.Column(db.DateTime, default=datetime.now)
    repondu_le = db.Column(db.DateTime)
