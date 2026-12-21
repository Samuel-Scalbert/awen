"""Factory de l'application Awen."""
from flask import Flask, request
from dotenv import load_dotenv

from .config import Config
from .models import db


def create_app(config_class=Config):
    load_dotenv()
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)

    # Les charges s'affichent en kilos, sur les crans de la machine :
    # « {{ s.weight_kg|charge(pe) }} » donne « 31,8 kg ».
    from .services import charges
    app.jinja_env.filters["charge"] = (
        lambda kg, pe=None: charges.label(kg, pe) if pe is not None
        else "{} kg".format(charges.number(kg)))
    app.jinja_env.filters["nombre"] = charges.number
    # Pour les champs de saisie : un nombre à point.
    app.jinja_env.filters["valeur"] = lambda kg, pe: "%g" % charges.shown(kg, pe)
    app.jinja_env.filters["cran"] = lambda pe: "%g" % charges.step_of(pe)
    app.jinja_env.filters["machine"] = charges.machine_label
    # Réglages et astuces de chaque exercice : {% set f = fiche(pe.slug) %}.
    from .services import fiches
    app.jinja_env.globals["fiche"] = fiches.fiche
    app.jinja_env.globals["fiche_parties"] = fiches.PARTIES

    from .routes.main import bp as main_bp
    from .routes.workout import bp as workout_bp
    from .routes.meals import bp as meals_bp
    from .routes.calendar import bp as calendar_bp
    from .routes.jobs import bp as jobs_bp
    from .routes.stats import bp as stats_bp
    from .routes.coach import bp as coach_bp
    from .routes.todos import bp as todos_bp
    from .routes.jarvis import bp as jarvis_bp
    from .routes.dictee import bp as dictee_bp
    from .routes.dev import bp as dev_bp
    from .routes.projets import bp as projets_bp
    from .routes.couleurs import bp as couleurs_bp
    from .routes.widget import bp as widget_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(workout_bp)
    app.register_blueprint(meals_bp)
    app.register_blueprint(calendar_bp)
    app.register_blueprint(jobs_bp)
    app.register_blueprint(stats_bp)
    app.register_blueprint(coach_bp)
    app.register_blueprint(todos_bp)
    app.register_blueprint(jarvis_bp)
    app.register_blueprint(dictee_bp)
    app.register_blueprint(dev_bp)
    app.register_blueprint(projets_bp)
    app.register_blueprint(couleurs_bp)
    app.register_blueprint(widget_bp)

    # Les couleurs choisies sur cet appareil (cookie), pour base.html.
    from .services import couleurs

    @app.context_processor
    def couleurs_courantes():
        cle = couleurs.courante(request)
        return {"couleurs": couleurs.PALETTES[cle] | {"cle": cle},
                "couleurs_style": couleurs.style(cle),
                "palettes": couleurs.PALETTES}

    # Le quota de l'abonnement Claude, pour la pastille de la barre du haut.
    from .services import quota_claude

    @app.context_processor
    def quota_courant():
        try:
            return {"quota": quota_claude.etat()}
        except Exception:                       # la pastille ne casse aucune page
            app.logger.exception("pastille du quota Claude")
            return {"quota": None}

    # flask --app run coach-hebdo : le bilan du dimanche, lancé par le timer.
    from .services.coach_hebdo import commande as coach_hebdo
    app.cli.add_command(coach_hebdo)
    # flask --app run tri-offres : le tri des offres depuis un terminal, comme
    # le bouton « Lancer l'analyse » de la page Jobs.
    from .services.job_matcher import commande as tri_offres
    app.cli.add_command(tri_offres)

    with app.app_context():
        db.create_all()
        from .seed import (apply_feedback_20oct, apply_feedback_21oct,
                           merge_push_29oct, apply_feedback_02dec,
                           apply_feedback_06dec,
                           apply_feedback_04nov,
                           apply_october_feedback,
                           apply_pull_feedback,
                           ensure_levees_petites_equipes, ensure_lettre_langue,
                           ensure_offres_choix,
                           ensure_program_block, ensure_recipe_book_columns,
                           ensure_recipe_servings, sync_recettes,
                           ensure_set_rir, gym_in_pounds, plyo_as_session,
                           seed_default_recipes, seed_plyo_block, seed_program)
        # Les migrations de schéma d'abord : les fonctions de seed passent par
        # l'ORM, qui sélectionne toutes les colonnes du modèle — une colonne
        # encore absente de la base ferait échouer le simple comptage.
        # Les colonnes du livre avant ensure_recipe_servings : celle-ci lit
        # les recettes par l'ORM, qui demande déjà toutes les colonnes.
        ensure_recipe_book_columns()
        ensure_recipe_servings()
        ensure_program_block()
        ensure_set_rir()
        ensure_levees_petites_equipes()
        ensure_lettre_langue()
        ensure_offres_choix()
        seed_default_recipes()
        sync_recettes()
        seed_program()
        seed_plyo_block()
        apply_pull_feedback()
        # Retours du 19/10/2026, chacun appliqué une seule fois : voir _once.
        plyo_as_session()
        gym_in_pounds()
        apply_october_feedback()
        apply_feedback_20oct()
        apply_feedback_21oct()
        merge_push_29oct()
        apply_feedback_04nov()
        apply_feedback_02dec()
        apply_feedback_06dec()
        # Rattrapage unique : la base est antérieure à la distinction entre
        # « raté » et « absent », et tous ses trous venaient d'absences. Ne
        # fait rien dès qu'une qualification existe — voir attendance.py.
        from .services.attendance import backfill_absences
        backfill_absences()

    return app
