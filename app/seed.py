"""Données de départ (recettes, programme PPL), chargées si les tables sont vides."""
import re

from sqlalchemy import text as sqltext

from .models import DataMigration, db, ExerciseSet, ProgramExercise, Recipe
from .services.charges import set_machine, to_kg

DEFAULT_RECIPES = [
    dict(
        name="Saumon croustillant bowl (spicy salmon rice bowl)",
        ingredients=(
            "Saumon : 600 g de saumon, ail en poudre, paprika, huile d'olive, 40 g de panko\n"
            "Salade concombre : 400 g de concombre, vinaigre de riz, 50 ml de sauce soja, "
            "10 g de miel, 10 g de purée de piment, gingembre\n"
            "Sauce spicy : 50 g de sriracha, 50 g de mayonnaise light, 100 g de fromage blanc 0 %, "
            "20 ml de jus de citron vert\n"
            "Base : 600 g de riz cuit"
        ),
        steps=(
            "1. Couper le saumon en cubes. Assaisonner avec ail en poudre, paprika et un filet d'huile d'olive.\n"
            "2. Enrober les cubes de panko.\n"
            "3. Cuire au four sur une plaque avec papier cuisson jusqu'à ce que le saumon soit doré "
            "et cuit à cœur (~200 °C, 12-15 min).\n"
            "4. Salade concombre : trancher les concombres dans un contenant, ajouter vinaigre de riz, "
            "sauce soja, miel, purée de piment et gingembre. Fermer et secouer.\n"
            "5. Sauce spicy : mélanger mayo light, sriracha, jus de citron vert et fromage blanc.\n"
            "6. Assembler 4 boîtes : riz, salade de concombre, cubes de saumon, filet de sauce spicy."
        ),
        calories=650, protein_g=39, carbs_g=60, fat_g=25, is_favorite=True,
        servings=4,
        notes=(
            "Portions : 4 · Cuisine : japonisant · Cuisson : four\n"
            "Conservation : 3-4 jours au frigo. Réchauffer riz + saumon, garder concombre et sauce à part."
        ),
    ),
    dict(
        name="Snickers maison (barres petit-déj)",
        ingredients=(
            "6 galettes de riz (fleur de sel), 100 g de beurre de cacahuète sans sucre, 35-40 g de miel, "
            "40-50 g de cacahuètes, 70 g de chocolat noir sans sucre, une pincée de fleur de sel."
        ),
        steps=(
            "1. Écraser les 6 galettes de riz dans un saladier.\n"
            "2. Mélanger le beurre de cacahuète et le miel jusqu'à consistance lisse.\n"
            "3. Ajouter le mélange et les cacahuètes aux galettes écrasées, bien mélanger jusqu'à "
            "obtenir une pâte cohésive.\n"
            "4. Presser fermement sur du papier cuisson en une plaque plate et régulière.\n"
            "5. Faire fondre le chocolat noir et le répartir sur le dessus.\n"
            "6. Saupoudrer de fleur de sel.\n"
            "7. 10 min au frigo pour figer le chocolat.\n"
            "8. Couper en 8 barres."
        ),
        calories=190, protein_g=6, carbs_g=16, fat_g=13, is_favorite=True,
        servings=8,
        notes=(
            "Portions : 8 barres · Sans cuisson\n"
            "Rôle : 2 barres + un verre de lait entier = le petit-déjeuner des matins sans appétit (~570 kcal).\n"
            "Conservation : 1 semaine au frigo dans une boîte hermétique."
        ),
    ),
    dict(
        name="Shake prise de masse",
        ingredients=(
            "400 ml de lait entier, 1 banane (120 g), 60 g d'avoine, 20 g de beurre de cacahuète.\n"
            "Option jours d'entraînement : +30 g de whey."
        ),
        steps="Tout au blender.",
        calories=710, protein_g=27, carbs_g=91, fat_g=29, is_favorite=True,
        servings=1,
        notes=(
            "Portions : 1\n"
            "Option jours d'entraînement : +30 g de whey (+120 kcal, +24 g prot)."
        ),
    ),
]


def ensure_recipe_servings():
    """Migration légère : ajoute la colonne servings aux bases existantes.

    Backfill depuis la mention « Portions : N » des notes quand elle existe.
    """
    cols = [row[1] for row in
            db.session.execute(sqltext("PRAGMA table_info(recipes)"))]
    if "servings" not in cols:
        db.session.execute(
            sqltext("ALTER TABLE recipes ADD COLUMN servings INTEGER"))
        db.session.commit()
    for r in Recipe.query.filter(Recipe.servings.is_(None)):
        m = re.search(r"Portions\s*:\s*(\d+)", r.notes or "")
        r.servings = int(m.group(1)) if m else 1
    db.session.commit()


RECIPE_BOOK_COLUMNS = {
    "category": "VARCHAR(30)", "tags": "VARCHAR(120)", "prep_minutes": "INTEGER",
    "conseil": "TEXT", "source_name": "VARCHAR(80)", "source_author": "VARCHAR(120)",
    "source_url": "VARCHAR(300)", "source_more_url": "VARCHAR(300)",
    "source_rating": "VARCHAR(60)", "rating": "INTEGER", "avis": "TEXT",
}


def ensure_recipe_book_columns():
    """Migration légère : les colonnes du livre de recettes (catégorie,
    source, note) sur les bases d'avant décembre 2026."""
    cols = {row[1] for row in
            db.session.execute(sqltext("PRAGMA table_info(recipes)"))}
    for name, kind in RECIPE_BOOK_COLUMNS.items():
        if name not in cols:
            db.session.execute(sqltext(f"ALTER TABLE recipes ADD COLUMN {name} {kind}"))
    db.session.commit()


def sync_recettes():
    """Aligne la base sur le livre de recettes (app/recettes.py), recette par
    recette, repérée par son nom.

    Une recette absente est ajoutée. Une recette présente reprend le contenu
    du catalogue (ingrédients, étapes, macros, conseil, source) : une
    correction du livre arrive ainsi jusqu'au serveur. Ta note, ton avis et
    tes favoris ne sont jamais touchés : ils n'existent que dans la base.
    Les trois recettes d'avant le livre reçoivent seulement leur catégorie.
    """
    from .recettes import ANCIENNES, RECETTES
    from .services.nutrition import macros

    present = {r.name: r for r in Recipe.query.all()}
    for name, (category, tags) in ANCIENNES.items():
        r = present.get(name)
        if r is not None and not r.category:
            r.category = category
            r.tags = ",".join(tags)
            r.source_name = r.source_name or "Recette perso"
    for data in RECETTES:
        fields = {k: v for k, v in data.items() if k not in ("ingredients", "steps", "tags")}
        fields.update(macros(data["ingredients"], data["servings"]))
        fields["ingredients"] = "\n".join(label for label, _g, _k in data["ingredients"])
        fields["steps"] = "\n".join(f"{i}. {s}" for i, s in enumerate(data["steps"], 1))
        fields["tags"] = ",".join(data["tags"])
        r = present.get(data["name"])
        if r is None:
            db.session.add(Recipe(**fields))
            continue
        for key, value in fields.items():
            if getattr(r, key) != value:
                setattr(r, key, value)
    db.session.commit()


def seed_default_recipes():
    if Recipe.query.count() > 0:
        return
    for data in DEFAULT_RECIPES:
        db.session.add(Recipe(**data))
    db.session.commit()


# Programme PPL — charges de reprise (~70 % des anciens maxes).
# (session_type, position, name, slug, sets, rep_min, rep_max,
#  weight_kg, increment_kg, notes)
PPL_PROGRAM = [
    ("push", 1, "Développé incliné machine", "developpe-incline",
     4, 8, 12, 27.5, 2.5, "Ancien max : 5×11 @ 37,5 kg"),
    ("push", 2, "Chest press (machine)", "chest-press",
     4, 8, 12, 27.5, 2.5, "Machine — même gamme que le développé incliné"),
    ("push", 3, "Développé épaules", "developpe-epaules",
     4, 10, 15, 17.5, 2.5, "Ancien max : 5×15 @ 25 kg"),
    ("push", 4, "Extension triceps poulie", "triceps-poulie",
     4, 8, 12, 9, 2.5,
     "Échelle de la machine de ta salle. Ancien max ancienne salle : 5×8 @ 55 kg"),
    ("push", 5, "Extension nuque (overhead)", "extension-nuque",
     3, 12, 16, 5, 2.5, "Ancien max : 5×16 @ 7,5 kg"),
    ("pull", 1, "Low row", "low-row",
     4, 10, 15, 40, 2.5, "Ancien max : 5×15 @ 55 kg"),
    ("pull", 2, "Tractions (machine)", "tractions",
     4, 6, 10, 45, 2.5,
     "Charge soulevée, pas d'assistance : elle monte quand le haut de la "
     "fourchette passe."),
    ("pull", 3, "Tirage dos prise rapprochée", "tirage-rapproche",
     4, 10, 15, 22.5, 2.5, "Ancien max : 5×15-16 @ 30 kg"),
    ("pull", 4, "Curl marteau", "curl-marteau",
     3, 8, 12, 12.5, 2.5, "Ancien max : 5×12 @ 17,5 kg"),
    ("pull", 5, "Curl inversé (avant-bras)", "curl-inverse",
     3, 12, 15, 15, 2.5, "Ancien max : 5×15 @ 20 kg"),
    ("legs", 1, "Squat", "squat",
     4, 8, 12, 55, 5, "Ancien max : 5×14 @ 80 kg"),
    ("legs", 2, "Leg extension", "leg-extension",
     4, 12, 16, 32.5, 5, "Ancien max : 5×16 @ 45 kg"),
    ("legs", 3, "Leg curl", "leg-curl",
     4, 12, 16, 32.5, 5, "Ancien max : 5×16 @ 45 kg"),
    ("legs", 4, "Mollets debout ou presse", "mollets",
     3, 12, 20, 0, 0, "Au feeling — note quand même la charge utilisée"),
    ("legs", 5, "Pompes (rappel push)", "pompes",
     3, 8, 25, 0, 0, "Au max de reps à chaque série (ancien repère : 5×12)"),
]


def seed_program():
    if ProgramExercise.query.count() > 0:
        return
    for (stype, pos, name, slug, sets, rmin, rmax, weight, inc, notes) in PPL_PROGRAM:
        db.session.add(ProgramExercise(
            session_type=stype, position=pos, name=name, slug=slug,
            block="force", sets=sets, rep_min=rmin, rep_max=rmax,
            weight_kg=weight, increment_kg=inc, rest_sec=60, notes=notes,
        ))
    db.session.commit()


# Bloc pliométrique ~20 min, placé en DÉBUT de séance : un saut se travaille
# nerveux et frais, jamais sur des jambes déjà cuites (qualité d'appui et
# sécurité). Aucune charge et increment 0 : la plyométrie progresse en hauteur
# de box, en explosivité et en temps de contact au sol — pas en kilos.
# (session_type, position, name, slug, sets, reps, rest_sec, notes)
PLYO_BLOCK = [
    ("push", 1, "Saut vertical max", "plyo-saut-vertical", 4, 5, 90,
     "Bras lancés vers le haut, amorti souple. Vise la même hauteur à chaque saut."),
    ("push", 2, "Approche volley + saut", "plyo-approche", 4, 3, 90,
     "Course d'élan 3 appuis comme au filet, saut maximal, réception équilibrée."),
    ("push", 3, "Sauts groupés (tuck jumps)", "plyo-tuck", 3, 8, 60,
     "Genoux à la poitrine, contact au sol le plus court possible."),
    ("push", 4, "Rebonds chevilles (corde)", "plyo-corde", 3, 45, 60,
     "Jambes quasi tendues, tout dans la cheville — c'est le ressort du saut. "
     "Série tenue au chrono."),

    ("pull", 1, "Box jumps", "plyo-box-jump", 4, 5, 90,
     "Monte sur la box, redescends en marchant. Augmente la hauteur quand 5 sauts passent nets."),
    ("pull", 2, "Bondissements latéraux", "plyo-lateral", 3, 8, 90,
     "8 par côté. Stabilité à la réception : utile en défense au volley."),
    ("pull", 3, "Saut en longueur départ arrêté", "plyo-longueur", 3, 5, 90,
     "Mesure la distance de temps en temps : c'est ton indicateur de puissance."),
    ("pull", 4, "Rebonds chevilles (corde)", "plyo-corde", 3, 45, 60,
     "Jambes quasi tendues, tout dans la cheville. Série tenue au chrono."),

    ("legs", 1, "Sauts en contrebas (depth jumps)", "plyo-depth", 4, 4, 90,
     "Box 30-40 cm : descends, touche le sol et renvoie immédiatement. "
     "Le plus efficace pour la détente — et le plus exigeant, d'où 4 reps."),
    ("legs", 2, "Squat jumps", "plyo-squat-jump", 3, 5, 90,
     "Descente à mi-cuisse, extension complète. Avant le squat lourd, jamais après."),
    ("legs", 3, "Fentes sautées", "plyo-fentes", 3, 6, 90,
     "6 par jambe, alternées en l'air."),
    ("legs", 4, "Rebonds chevilles (corde)", "plyo-corde", 3, 45, 60,
     "Jambes quasi tendues, tout dans la cheville. Série tenue au chrono."),
]


# Exercices tenus au chrono plutôt que comptés en répétitions. Une seule
# source de vérité, utilisée par le seed comme par la migration — sinon une
# base neuve et une base migrée finiraient avec des réglages différents.
DURATION_SLUGS = {"plyo-corde"}


def ensure_set_rir():
    """Migration douce : ajoute la colonne `rir` aux séries existantes."""
    cols = [row[1] for row in
            db.session.execute(sqltext("PRAGMA table_info(exercise_sets)"))]
    if "rir" not in cols:
        db.session.execute(sqltext(
            "ALTER TABLE exercise_sets ADD COLUMN rir INTEGER"))
        db.session.commit()


def ensure_lettre_langue():
    """Migration douce (16/12/2026) : les lettres en anglais. Les lettres
    déjà écrites l'ont toutes été en français."""
    cols = [row[1] for row in
            db.session.execute(sqltext("PRAGMA table_info(cover_letters)"))]
    if cols and "langue" not in cols:
        db.session.execute(sqltext(
            "ALTER TABLE cover_letters ADD COLUMN langue VARCHAR(2) DEFAULT 'fr'"))
        db.session.commit()
    # Le même jour : ce que Samuel veut dire en réponse aux questions.
    cols = [row[1] for row in
            db.session.execute(sqltext("PRAGMA table_info(questions_candidature)"))]
    if cols and "elements" not in cols:
        db.session.execute(sqltext(
            "ALTER TABLE questions_candidature ADD COLUMN elements TEXT DEFAULT ''"))
        db.session.commit()


def ensure_offres_choix():
    """Migration douce (18/12/2026) : les trois offres du jour. Aucune offre
    déjà jugée n'a été choisie."""
    cols = [row[1] for row in
            db.session.execute(sqltext("PRAGMA table_info(offres_collectees)"))]
    for nom, type_ in (("choisie_le", "DATETIME"), ("choix_rang", "INTEGER DEFAULT 0"),
                       ("choix_raison", "TEXT DEFAULT ''")):
        if cols and nom not in cols:
            db.session.execute(sqltext(
                "ALTER TABLE offres_collectees ADD COLUMN {} {}".format(nom, type_)))
    db.session.commit()


def ensure_levees_petites_equipes():
    """Migration douce (25/11/2026) : la source BODACC et les réglages de
    collecte. Les levées déjà enregistrées viennent toutes de Maddyness."""
    ajouts = {
        "levees": (("source", "VARCHAR(10) DEFAULT 'maddyness'"), ("capital", "VARCHAR(30) DEFAULT ''"),
                   ("annonce", "VARCHAR(300) DEFAULT ''")),
        "collectes_levees": (("montant_max", "INTEGER"), ("equipe_max", "INTEGER"),
                             ("sources", "VARCHAR(40) DEFAULT 'maddyness'")),
    }
    for table, colonnes in ajouts.items():
        cols = [row[1] for row in db.session.execute(sqltext("PRAGMA table_info({})".format(table)))]
        for nom, type_ in colonnes:
            if nom not in cols:
                db.session.execute(sqltext("ALTER TABLE {} ADD COLUMN {} {}".format(table, nom, type_)))
    db.session.commit()


def ensure_program_block():
    """Migration douce : ajoute les colonnes `block`, `unit`, `active` et
    celles de la machine (`load_unit`, `load_step`)."""
    cols = [row[1] for row in
            db.session.execute(sqltext("PRAGMA table_info(program_exercises)"))]
    if "block" not in cols:
        db.session.execute(sqltext(
            "ALTER TABLE program_exercises ADD COLUMN block VARCHAR(10)"))
    if "unit" not in cols:
        db.session.execute(sqltext(
            "ALTER TABLE program_exercises ADD COLUMN unit VARCHAR(6)"))
    if "active" not in cols:
        db.session.execute(sqltext(
            "ALTER TABLE program_exercises ADD COLUMN active BOOLEAN"))
    if "load_unit" not in cols:
        db.session.execute(sqltext(
            "ALTER TABLE program_exercises ADD COLUMN load_unit VARCHAR(2)"))
    if "load_step" not in cols:
        db.session.execute(sqltext(
            "ALTER TABLE program_exercises ADD COLUMN load_step FLOAT"))
    if "load_extra" not in cols:
        db.session.execute(sqltext(
            "ALTER TABLE program_exercises ADD COLUMN load_extra FLOAT DEFAULT 0"))
    if "blocage" not in cols:
        db.session.execute(sqltext(
            "ALTER TABLE program_exercises ADD COLUMN blocage VARCHAR(200)"))
    db.session.commit()
    ProgramExercise.query.filter(ProgramExercise.block.is_(None)).update(
        {"block": "force"}, synchronize_session=False)
    ProgramExercise.query.filter(ProgramExercise.unit.is_(None)).update(
        {"unit": "reps"}, synchronize_session=False)
    ProgramExercise.query.filter(ProgramExercise.active.is_(None)).update(
        {"active": True}, synchronize_session=False)
    db.session.commit()

    # Les rebonds de chevilles se tiennent au chrono : compter 30 sauts en
    # sautant à la corde est impraticable (retour du terrain, 13/08).
    for pe in ProgramExercise.query.filter(
            ProgramExercise.slug.in_(DURATION_SLUGS)):
        if pe.unit != "sec":
            pe.unit = "sec"
            pe.rep_min = pe.rep_max = 45
    db.session.commit()


def seed_plyo_block():
    if ProgramExercise.query.filter_by(block="plyo").count() > 0:
        return
    for (stype, pos, name, slug, sets, reps, rest, notes) in PLYO_BLOCK:
        db.session.add(ProgramExercise(
            session_type=stype, block="plyo", position=pos, name=name,
            slug=slug, sets=sets, rep_min=reps, rep_max=reps, weight_kg=0,
            increment_kg=0, rest_sec=rest, notes=notes,
            unit="sec" if slug in DURATION_SLUGS else "reps",
        ))
    db.session.commit()


def apply_pull_feedback():
    """Ajustements de la séance Pull, issus des commentaires du 17/08.

    Idempotent : chaque changement n'est appliqué que s'il ne l'est pas déjà,
    la fonction peut donc tourner à chaque démarrage sans rien casser.

    Le principe pour les remplacements : « seated row » est le même mouvement
    que l'ancien « low row », on renomme donc l'exercice existant pour qu'il
    garde son historique et sa charge. Le « pec fly rear delt » est un
    mouvement nouveau : il reçoit une fiche neuve, et le tirage qu'il remplace
    est désactivé plutôt que supprimé — ses séries passées restent dans les
    statistiques.
    """
    # « Remplace par seated row donc réutilise les stats du low row »
    low = ProgramExercise.query.filter_by(slug="low-row").first()
    if low and low.name != "Seated row":
        low.name = "Seated row"
        low.notes = ("Anciennement « low row » : même mouvement, l'historique "
                     "et la charge sont conservés.")
        low.position = 2

    # « Remplace par un pec fly rear delt, c'est le premier exercice que je fais »
    tirage = ProgramExercise.query.filter_by(slug="tirage-rapproche").first()
    if tirage and tirage.active:
        tirage.active = False
    if not ProgramExercise.query.filter_by(slug="pec-fly-rear-delt").first():
        db.session.add(ProgramExercise(
            session_type="pull", block="force", position=1,
            name="Pec fly / rear delt", slug="pec-fly-rear-delt",
            sets=4, rep_min=10, rep_max=15, weight_kg=0, increment_kg=2.5,
            rest_sec=60, unit="reps", active=True,
            notes="Premier exercice de la séance. Charge à régler à la première "
                  "séance, la progression prendra le relais ensuite.",
        ))

    # « Passe à 4 sets et écris bien que c'est au dependant curl »
    marteau = ProgramExercise.query.filter_by(slug="curl-marteau").first()
    if marteau and marteau.sets != 4:
        marteau.sets = 4
        marteau.notes = "Machine dependant arm curl."

    # « Les curl sont à la poulie »
    inverse = ProgramExercise.query.filter_by(slug="curl-inverse").first()
    if inverse and "poulie" not in (inverse.notes or ""):
        inverse.name = "Curl inversé (poulie)"
        inverse.notes = "À la poulie, pas à la barre."

    # « 60 sec pour la plyo repos »
    ProgramExercise.query.filter_by(block="plyo").update(
        {"rest_sec": 60}, synchronize_session=False)

    db.session.flush()

    # Renumérotation : les remplacements ci-dessus laissent deux exercices sur
    # la même position, ce qui rendrait les flèches ↑↓ de la page Programme
    # imprévisibles. On repart de 1 pour chaque bloc, en conservant l'ordre
    # actuellement affiché.
    for stype in ("push", "pull", "legs"):
        for block in ("force", "plyo"):
            _renumber(stype, block)

    db.session.commit()


def _renumber(stype, block):
    """Positions 1, 2, 3… dans l'ordre affiché, pour que ↑↓ restent nets."""
    rows = (ProgramExercise.query
            .filter_by(session_type=stype, block=block)
            .filter(ProgramExercise.active.is_(True))
            .order_by(ProgramExercise.position, ProgramExercise.id).all())
    for i, pe in enumerate(rows, 1):
        pe.position = i


def _once(name):
    """Vrai la première fois seulement, et la correction est alors notée.

    Pour ce qui ne doit jamais être rejoué : une séance remise à 3 séries à
    la main ne doit pas revenir à 4 au déploiement suivant.
    """
    if db.session.get(DataMigration, name) is not None:
        return False
    db.session.add(DataMigration(name=name))
    return True


SESSION_ORDER = ("push", "pull", "legs", "plyo")


def plyo_as_session():
    """La plyométrie devient une séance à part entière (19/10/2026).

    « Plutôt que de m'imposer les séances, fais-moi un écran avec le choix
    entre les 5 séances : push, pull, legs, plyo, reprise. » Ses exercices
    étaient répartis en trois variantes rattachées à Push, Pull et Legs ; ils
    forment désormais une seule séance. Les rebonds de chevilles, présents
    dans les trois variantes, n'y figurent qu'une fois : les doublons sont
    désactivés, pas supprimés, pour garder leurs séries passées.
    """
    if not _once("2026-10-19-plyo-seance"):
        return
    rows = ProgramExercise.query.filter_by(block="plyo").all()
    rows.sort(key=lambda pe: (not pe.active,
                              SESSION_ORDER.index(pe.session_type)
                              if pe.session_type in SESSION_ORDER else 9,
                              pe.position or 0, pe.id))
    vus = set()
    for i, pe in enumerate(rows, 1):
        pe.session_type = "plyo"
        pe.position = i
        if pe.active and pe.slug in vus:
            pe.active = False
        vus.add(pe.slug)
    db.session.flush()
    _renumber("plyo", "plyo")
    db.session.commit()


def gym_in_pounds():
    """La salle est graduée en livres, par crans de 10 (19/10/2026).

    « Les poids de ma salle sont en pound, 10, 20, 30… » Toutes les machines
    passent en livres ; la charge du programme est ramenée sur le cran le
    plus proche et la progression avance désormais d'un cran. Une machine en
    kilos se corrige sur la page Programme ou depuis la séance.
    """
    if not _once("2026-10-19-salle-en-livres"):
        return
    for pe in ProgramExercise.query.filter_by(block="force"):
        set_machine(pe, "lb", 10)
    db.session.commit()


def apply_october_feedback():
    """Retours du 16 et du 19/10/2026, appliqués une seule fois.

    - « Enlève les pompes de la séance legs » : désactivées, leurs séries
      passées restent dans les statistiques.
    - « On monte à 4 sets », noté sur l'extension triceps à la poulie le 16/10.
    """
    if not _once("2026-10-19-retours"):
        return
    pompes = ProgramExercise.query.filter_by(slug="pompes",
                                             session_type="legs").first()
    if pompes is not None:
        pompes.active = False
    poulie = ProgramExercise.query.filter_by(slug="triceps-poulie").first()
    if poulie is not None and (poulie.sets or 0) < 4:
        poulie.sets = 4
    db.session.flush()
    _renumber("legs", "force")
    db.session.commit()


POULIES = ("curl-marteau", "curl-inverse", "triceps-poulie")


def apply_feedback_20oct():
    """Retours de la séance Pull du 20/10/2026, appliqués une seule fois.

    - « C'est la poulie donc 5 lb par 5 lb » (curl marteau), et « tous les
      exos à la poulie sont sur une base de 5 lb » : crans de 5 lb pour les
      trois exercices à la poulie.
    - Curl marteau : la charge du jour, 35 lb (15,8 sur la poulie), devient
      la cible.
    - Curl inversé : « monte à 4 sets ; une charge trop lourde me fait mal au
      poignet, donc on va descendre à 18 mais augmenter les répétitions ».
      Quatre séries de 15 à 20, à 18 kg (40 lb), et plus de montée de charge
      automatique : il progresse en répétitions.
    """
    if not _once("2026-10-20-retours"):
        return
    for slug in POULIES:
        pe = ProgramExercise.query.filter_by(slug=slug).first()
        if pe is not None:
            set_machine(pe, "lb", 5)
    marteau = ProgramExercise.query.filter_by(slug="curl-marteau").first()
    if marteau is not None:
        marteau.weight_kg = to_kg(35, "lb")
        marteau.notes = "À la poulie, crans de 5 lb."
    inverse = ProgramExercise.query.filter_by(slug="curl-inverse").first()
    if inverse is not None:
        inverse.sets = 4
        inverse.rep_min, inverse.rep_max = 15, 20
        inverse.weight_kg = to_kg(40, "lb")
        inverse.increment_kg = 0
        inverse.notes = ("À la poulie. Au-delà de 18 kg le poignet fait mal : "
                         "on progresse en répétitions, pas en charge.")
    db.session.commit()


def apply_feedback_21oct():
    """Retour de la séance Push du 21/10/2026, appliqué une seule fois.

    - Presse triceps : « il y avait du poids en plus du cran sur la machine,
      3,4 kg ». C'est un appoint de 7,5 lb (étiqueté 3,4) qui s'ajoute au
      cran. Trois séries sur quatre ont été faites avec, à 57,4 (54 + 3,4) :
      c'est la nouvelle cible.
    - Extension triceps à la poulie : la séance s'est terminée sur l'ancien
      réglage, qui montait de 10 lb ; après 4 × 18 à 13,5 (30 lb), la
      progression a sauté à 40 lb. La poulie avance de 5 lb : 35 lb, soit
      15,8. On ne corrige que si la charge est bien celle de ce saut.
    """
    if not _once("2026-10-21-retours"):
        return
    presse = ProgramExercise.query.filter_by(slug="triceps-press").first()
    if presse is not None:
        set_machine(presse, "lb", 10, 7.5)
        presse.weight_kg = to_kg(120 + 7.5, "lb")
        presse.notes = ("Appoint de 3,4 (7,5 lb) en plus du cran : "
                        "54 + 3,4 = 57,4.")
    poulie = ProgramExercise.query.filter_by(slug="triceps-poulie").first()
    if poulie is not None and abs((poulie.weight_kg or 0) - to_kg(40, "lb")) < 0.01:
        poulie.weight_kg = to_kg(35, "lb")
    db.session.commit()


def merge_push_29oct():
    """La séance Push du 29/10/2026, recollée en une seule (02/11/2026).

    Elle s'est fermée deux fois sous le pouce en pleine salle, et a fini en
    trois morceaux, chacun « terminé » :
    - n° 33 : développé incliné 4 x 8, puis 2 séries de chest press ;
    - n° 34 : tout repris depuis le début (incliné, chest press, épaules),
      puis 1 série de triceps à la poulie. Sa note : « la dernière séance
      s'est fermée en plein workout donc supprime-la » ;
    - n° 35 : la suite, triceps à la poulie 4 x 18 et presse triceps.

    La séance propre est la n° 34 complétée par la n° 35 : la n° 33 est
    supprimée, comme demandé, et la série de poulie de la n° 34 aussi, puisque
    la n° 35 en compte quatre. Elle garde l'heure de début de la n° 33.

    Les charges du programme ne bougent pas : chaque morceau a déjà déclenché
    la progression, et ces séries isolées n'en ont produit aucune autre que
    celle que la séance entière aurait produite (poulie à 35 lb).

    Ne fait rien si la base ne ressemble pas à celle du 29/10 : trois Push ce
    jour-là, de 6, 13 et 8 séries.
    """
    if not _once("2026-11-02-push-du-29-10"):
        return
    from datetime import date
    from .models import Workout

    morceaux = [db.session.get(Workout, i) for i in (33, 34, 35)]
    attendu = (6, 13, 8)
    if any(w is None or w.focus != "Push" or w.date.date() != date(2026, 10, 29)
           or len(w.sets) != n for w, n in zip(morceaux, attendu)):
        db.session.commit()
        return
    w33, w34, w35 = morceaux

    def slug(s):
        return s.program_exercise.slug if s.program_exercise else ""

    debut = w33.date
    if sum(1 for s in w35.sets if slug(s) == "triceps-poulie") >= 4:
        for s in [s for s in w34.sets if slug(s) == "triceps-poulie"]:
            w34.sets.remove(s)               # orphelin : supprimé
    for s in sorted(w35.sets, key=lambda s: s.id):
        w34.sets.append(s)                   # quitte la n° 35 avant sa suppression
    db.session.flush()

    numeros = {}
    for s in sorted(w34.sets, key=lambda s: s.id):
        numeros[s.program_exercise_id] = numeros.get(s.program_exercise_id, 0) + 1
        s.set_number = numeros[s.program_exercise_id]
    w34.date = debut
    w34.notes = ("Séance reconstituée le 02/11 : elle s'était fermée deux fois "
                 "en cours de route, ses morceaux sont réunis ici.")
    db.session.delete(w33)
    db.session.delete(w35)
    db.session.commit()


def apply_feedback_04nov():
    """Retours de la séance Pull du 04/11/2026, appliqués une seule fois.

    - La séance s'est encore fermée sous le pouce, après la première série
      de curl inversé (20 x 18). « J'ai bien fait la poulie » : les trois
      séries suivantes, identiques, sont ajoutées.
    - « Pourquoi les sets annoncés sont parfois plus petits que ce que j'ai
      fait la séance d'avant ? » La cible suit désormais la charge soulevée
      (voir progression.nouvelle_cible). Les cibles restées en arrière sont
      recalées une fois, d'après la dernière séance où l'exercice a été
      fait : squat, leg extension, pec fly, tractions.
    """
    if not _once("2026-11-04-retours"):
        return
    from datetime import date
    from .models import Workout
    from .services.progression import PLYO, REPRISE, nouvelle_cible

    w = db.session.get(Workout, 37)
    inverse = ProgramExercise.query.filter_by(slug="curl-inverse").first()
    if (w is not None and inverse is not None and w.focus == "Pull"
            and w.date.date() == date(2026, 11, 4)):
        faites = [s for s in w.sets if s.program_exercise_id == inverse.id]
        if len(faites) == 1:
            modele = faites[0]
            for n in (2, 3, 4):
                w.sets.append(ExerciseSet(
                    program_exercise_id=inverse.id, exercise=inverse.name,
                    set_number=n, reps=modele.reps, weight_kg=modele.weight_kg))
            db.session.flush()

    terminees = (Workout.query.filter_by(completed=True)
                 .filter(Workout.focus.notin_((REPRISE, PLYO)))
                 .order_by(Workout.date.desc(), Workout.id.desc()).all())
    for pe in ProgramExercise.query.filter_by(active=True, block="force"):
        if not pe.increment_kg:
            continue
        for seance in terminees:
            series = [s for s in seance.sets if s.program_exercise_id == pe.id]
            if not series:
                continue
            cible, raison = nouvelle_cible(pe, series)
            # Seul le cas « dans la fourchette » est rattrapé : les montées et
            # les deloads ont été appliqués à la fin de chaque séance.
            if cible is not None and raison == "la charge que tu as prise":
                pe.weight_kg = cible
            break
    db.session.commit()


def apply_feedback_02dec():
    """Retours de la séance Legs du 02/12/2026, appliqués une seule fois.

    - Mollets : « ajoute un set sur cet exercice ».
    - Squat : descente contrôlée et amplitude complète avant la charge. La
      hausse automatique est bloquée à la charge du jour (60 lb), jusqu'à ce
      que le blocage soit levé depuis la salle ou la page Programme.

    Ne fait rien sur une base où cette séance n'existe pas.
    """
    if not _once("2026-12-02-retours"):
        return
    from datetime import date
    from .models import Workout

    w = db.session.get(Workout, 48)
    if w is not None and w.focus == "Legs" and w.date.date() == date(2026, 12, 2):
        mollets = ProgramExercise.query.filter_by(
            slug="mollets", session_type="legs").first()
        if mollets is not None and (mollets.sets or 0) < 4:
            mollets.sets = 4
        squat = ProgramExercise.query.filter_by(
            slug="squat", session_type="legs").first()
        if squat is not None:
            squat.blocage = "Descente contrôlée, amplitude complète."
            # La cible doit être celle du jour avant d'être bloquée.
            if (squat.weight_kg or 0) > to_kg(60, "lb"):
                squat.weight_kg = to_kg(60, "lb")
    db.session.commit()


def apply_feedback_06dec():
    """Retour du 06/12/2026 : les tractions ne sont pas assistées.

    « Le coach pense que c'est de l'assistance mais non je soulève 45 kg. »
    La machine se tire vers le bas : la charge affichée est soulevée, et
    elle doit monter quand le haut de la fourchette passe. Avec un cran
    négatif, chaque réussite la faisait baisser : 4×10 à 120 lb le 23/11
    puis 4×10 à 110 lb le 02/12 l'avaient ramenée à 100 lb.

    Le cran repasse en positif (10 lb), et la cible devient celle que la
    double progression aurait donnée après le 4×10 à 110 lb du 02/12 :
    120 lb, déjà tenue le 23/11. Appliqué une seule fois ; ne touche pas un
    cran déjà positif.
    """
    if not _once("2026-12-06-tractions-chargees"):
        return
    pe = ProgramExercise.query.filter_by(slug="tractions",
                                         session_type="pull").first()
    if pe is not None and (pe.increment_kg or 0) < 0:
        pe.increment_kg = abs(pe.increment_kg)
        pe.name = "Tractions (machine)"
        pe.notes = ("Charge soulevée, pas d'assistance : elle monte quand le "
                    "haut de la fourchette passe.")
        if pe.load_unit == "lb" and (pe.weight_kg or 0) < to_kg(120, "lb"):
            pe.weight_kg = to_kg(120, "lb")
    db.session.commit()
