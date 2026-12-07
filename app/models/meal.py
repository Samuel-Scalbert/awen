from . import db


class Recipe(db.Model):
    __tablename__ = "recipes"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    ingredients = db.Column(db.Text)       # une ligne par ingrédient
    steps = db.Column(db.Text)
    calories = db.Column(db.Integer)       # par portion
    protein_g = db.Column(db.Float)
    carbs_g = db.Column(db.Float)
    fat_g = db.Column(db.Float)
    is_favorite = db.Column(db.Boolean, default=False)
    notes = db.Column(db.Text)  # conservation, contexte...
    servings = db.Column(db.Integer, default=1)  # portions par recette

    # Le livre de recettes (app/recettes.py). Colonnes ajoutées par
    # seed.ensure_recipe_book_columns sur les bases existantes.
    category = db.Column(db.String(30))    # clé de recettes.CATEGORIES
    tags = db.Column(db.String(120))       # clés de recettes.TAGS, séparées par des virgules
    prep_minutes = db.Column(db.Integer)
    conseil = db.Column(db.Text)           # l'avis du nutritionniste
    # D'où vient la recette : pour retrouver la fiche, et d'autres recettes
    # de la même source si on aime celle-ci.
    source_name = db.Column(db.String(80))
    source_author = db.Column(db.String(120))
    source_url = db.Column(db.String(300))
    source_more_url = db.Column(db.String(300))
    source_rating = db.Column(db.String(60))  # la note du site, le jour de la lecture
    # Ta note, après l'avoir cuisinée : 1 à 5, vide tant que pas essayée.
    rating = db.Column(db.Integer)
    avis = db.Column(db.Text)

    @property
    def tag_list(self):
        return [t for t in (self.tags or "").split(",") if t]
