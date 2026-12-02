from datetime import datetime
from . import db


class Workout(db.Model):
    __tablename__ = "workouts"
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    focus = db.Column(db.String(80))  # Push / Pull / Legs
    notes = db.Column(db.Text)
    completed = db.Column(db.Boolean, default=False)
    sets = db.relationship("ExerciseSet", backref="workout",
                           cascade="all, delete-orphan")
    notes_by_exercise = db.relationship("ExerciseNote", backref="workout",
                                        cascade="all, delete-orphan")


class ExerciseSet(db.Model):
    __tablename__ = "exercise_sets"
    id = db.Column(db.Integer, primary_key=True)
    workout_id = db.Column(db.Integer, db.ForeignKey("workouts.id"))
    program_exercise_id = db.Column(
        db.Integer, db.ForeignKey("program_exercises.id"), nullable=True)
    exercise = db.Column(db.String(120), nullable=False)
    set_number = db.Column(db.Integer)
    reps = db.Column(db.Integer)
    weight_kg = db.Column(db.Float)
    # Reps en réserve : combien il en restait avant l'échec. C'est la seule
    # mesure de l'effort réel — 12 reps à 3 en réserve et 12 reps à l'échec
    # n'ont pas du tout la même signification, et sans ça l'app les confond.
    # Facultatif : None = non renseigné, on retombe sur les règles de reps.
    rir = db.Column(db.Integer)


class ExerciseNote(db.Model):
    """Commentaire libre sur un exercice, pour une séance donnée.

    Un seul par (séance, exercice) : on met à jour au lieu d'empiler, pour
    que la note reste le ressenti final de l'exercice ce jour-là (« épaule
    droite sensible », « machine réglée au cran 4 »…).
    """
    __tablename__ = "exercise_notes"
    __table_args__ = (db.UniqueConstraint("workout_id", "program_exercise_id",
                                          name="uq_note_workout_exercise"),)
    id = db.Column(db.Integer, primary_key=True)
    workout_id = db.Column(db.Integer, db.ForeignKey("workouts.id"), nullable=False)
    program_exercise_id = db.Column(db.Integer,
                                    db.ForeignKey("program_exercises.id"),
                                    nullable=False)
    text = db.Column(db.Text, default="")
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,
                           onupdate=datetime.utcnow)


class ProgramExercise(db.Model):
    """Exercice du programme PPL, avec sa charge de travail courante.

    La charge évolue automatiquement (double progression) quand une séance
    est terminée. Pour les tractions assistées, la charge représente
    l'assistance : increment_kg est négatif pour qu'une progression la réduise.
    """
    __tablename__ = "program_exercises"
    id = db.Column(db.Integer, primary_key=True)
    session_type = db.Column(db.String(10), nullable=False)  # push/pull/legs/plyo
    # "force" = travail avec charges, "plyo" = bloc pliométrique (saut). Les
    # deux ne se pilotent pas pareil : la plyo progresse en hauteur et en
    # qualité d'appui, jamais en kilos ajoutés.
    block = db.Column(db.String(10), default="force")
    position = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(60), nullable=False)  # static/img/exercises/<slug>.svg
    sets = db.Column(db.Integer, default=4)
    # "reps" = répétitions comptées, "sec" = série tenue au chrono (rebonds de
    # chevilles, gainage…). rep_min/rep_max portent alors des secondes.
    unit = db.Column(db.String(6), default="reps")
    rep_min = db.Column(db.Integer)
    rep_max = db.Column(db.Integer)
    weight_kg = db.Column(db.Float, default=0)
    increment_kg = db.Column(db.Float, default=2.5)
    # Ce qu'affiche la machine : « lb » pour une pile graduée en livres, et
    # l'écart entre deux crans, dans cette unité. Les charges restent
    # stockées en kilos pour que les statistiques comparent ce qui est
    # comparable ; seuls la saisie et l'affichage parlent la langue de la
    # machine. Sans ça l'app demandait 32,5 kg sur une pile qui va de 70 à
    # 80 livres (31,8 ou 36,3 kg). Voir services/charges.py.
    load_unit = db.Column(db.String(2), default="kg")
    load_step = db.Column(db.Float)
    # Le poids d'appoint qui s'ajoute à n'importe quel cran (7,5 lb sur la
    # presse triceps), dans la même unité ; 0 si la machine n'en a pas.
    load_extra = db.Column(db.Float, default=0)
    rest_sec = db.Column(db.Integer, default=60)
    # Un exercice retiré du programme n'est pas supprimé : ses séries passées
    # restent rattachées et continuent d'alimenter les statistiques. Il
    # disparaît simplement des séances et de la page Programme.
    active = db.Column(db.Boolean, default=True)
    # Pourquoi la charge ne doit plus monter toute seule (blessure, technique
    # à reprendre), affiché en salle comme une consigne. Vide : rien ne la
    # retient. Voir progression.retenir.
    blocage = db.Column(db.String(200))
    notes = db.Column(db.String(200))
    sets_logged = db.relationship("ExerciseSet", backref="program_exercise")


class MissedSession(db.Model):
    """Un jour d'entraînement planifié qui n'a pas eu lieu, et POURQUOI.

    Rater une séance et ne pas pouvoir y aller ne se valent pas : un été en
    vacances n'est pas un relâchement, et un coach qui confond les deux
    reproche une négligence qui n'existe pas.

    Seuls les jours QUALIFIÉS ont une ligne ici. La liste des jours manqués
    se déduit de TRAINING_WEEKDAYS et des séances faites : la matérialiser
    créerait une ligne pour chaque lundi de l'histoire, dont la quasi-totalité
    ne dirait rien. Un jour manqué sans ligne est donc « à qualifier », ce que
    le coach signale sans en tirer de conclusion.
    """
    __tablename__ = "missed_sessions"
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, unique=True)
    # "absent" = je ne pouvais pas y être (vacances, déplacement, maladie).
    # "rate"   = j'aurais pu, je n'y suis pas allé. C'est le seul des deux
    #            que le coach a le droit de compter contre toi.
    kind = db.Column(db.String(8), nullable=False, default="absent")
    note = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class BodyWeight(db.Model):
    """Pesée hebdomadaire.

    Sans elle, impossible de distinguer « le programme ne marche pas » de
    « tu ne manges pas assez » : des charges qui stagnent alors que le poids
    stagne aussi, c'est un problème d'assiette, pas de programmation.
    """
    __tablename__ = "body_weights"
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, unique=True)
    weight_kg = db.Column(db.Float, nullable=False)
    note = db.Column(db.String(200))


class JumpTest(db.Model):
    """Test de détente verticale — la mesure de l'objectif volley.

    La pliométrie s'entraîne pour sauter plus haut ; sans mesure régulière,
    aucune boucle de retour sur ce qu'on cherche réellement à améliorer.
    """
    __tablename__ = "jump_tests"
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    height_cm = db.Column(db.Float, nullable=False)
    note = db.Column(db.String(200))


class DataMigration(db.Model):
    """Les corrections de données déjà passées sur cette base.

    Certaines corrections ne doivent tourner qu'une fois : rejouées à chaque
    démarrage, elles écraseraient ce que l'utilisateur a changé depuis (une
    séance remise à 3 séries reviendrait à 4 au prochain déploiement).
    """
    __tablename__ = "data_migrations"
    name = db.Column(db.String(80), primary_key=True)
    applied_at = db.Column(db.DateTime, default=datetime.now)


class CoachDecision(db.Model):
    """Journal des décisions du coach : quoi, quand, et surtout pourquoi.

    Toute modification automatique de charge est tracée ici pour être
    relisible et contestable — une progression qui change sans explication
    est une progression à laquelle on ne peut pas faire confiance.
    """
    __tablename__ = "coach_decisions"
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    program_exercise_id = db.Column(db.Integer,
                                    db.ForeignKey("program_exercises.id"))
    workout_id = db.Column(db.Integer, db.ForeignKey("workouts.id"))
    # progression / deload / conseil coach : le coach a choisi.
    # ta charge / manuel / recalage : c'est Samuel. Voir services/objectif.py.
    kind = db.Column(db.String(24))
    reason = db.Column(db.String(300))
    old_weight = db.Column(db.Float)
    new_weight = db.Column(db.Float)
    program_exercise = db.relationship("ProgramExercise")


class WeeklyBrief(db.Model):
    """Le bilan du dimanche : Claude relit la semaine et prépare la suivante.

    Un par semaine, repéré par le lundi de la semaine relue. `contenu` garde
    la réponse telle qu'elle a été validée (voir services/coach_hebdo.py) :
    bilan, suivi du bilan précédent, consignes pour la prochaine séance,
    charges proposées, avis sur le cycle. La question de la semaine et la
    réponse de Samuel vivent à part : c'est la seule partie qu'il écrit, et
    le bilan suivant la relit.
    """
    __tablename__ = "weekly_briefs"
    id = db.Column(db.Integer, primary_key=True)
    semaine = db.Column(db.Date, nullable=False, unique=True)
    created_at = db.Column(db.DateTime, default=datetime.now)
    # « claude », ou « regles » quand Claude n'a pas pu répondre : le bilan
    # se replie alors sur les observations du coach à règles.
    source = db.Column(db.String(10), nullable=False, default="claude")
    contenu = db.Column(db.JSON, nullable=False, default=dict)
    question = db.Column(db.Text, default="")
    reponse = db.Column(db.Text)
    repondu_at = db.Column(db.DateTime)
    erreur = db.Column(db.String(300))
