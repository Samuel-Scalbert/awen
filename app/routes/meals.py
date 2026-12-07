import re
from collections import Counter
from datetime import date, datetime

from flask import Blueprint, abort, flash, render_template, request, redirect, url_for

from ..models import BodyWeight, db, Recipe
from ..recettes import CATEGORIES, TAGS
from ..services import charts, nutrition

bp = Blueprint("meals", __name__, url_prefix="/meals")

# Base hebdo hors recettes (journée type du plan nutrition) : petits-déjs,
# collations du soir et dîners. Les ingrédients des recettes s'y ajoutent.
WEEKLY_STAPLES = [
    "Lait entier — 2,1 L (300 ml × 7 petits-déjs)",
    "Fromage blanc — 1,4 kg (200 g × 7 soirs)",
    "Miel — ~150 g (20 g × 7 soirs)",
    "Noix — 250 g (une poignée par soir)",
    "Viande / poisson pour les dîners — ~1,2 kg (150-200 g × 7)",
    "Féculents pour les dîners (riz, pâtes, pommes de terre…)",
    "Légumes pour les dîners",
    "Huile d'olive (généreuse sur les dîners)",
    "Whey — 120 g (optionnel : 30 g × 4 jours d'entraînement)",
]


def parse_ingredients(text):
    """Découpe le texte libre d'ingrédients en items de liste de courses.

    Une ligne par composant, préfixe « Composant : » ignoré, items séparés
    par des virgules ou des « + ».
    """
    items = []
    for line in (text or "").splitlines():
        line = line.strip().rstrip(".")
        if not line:
            continue
        if " : " in line:
            line = line.split(" : ", 1)[1]
        for part in re.split(r",|\s\+\s", line):
            part = part.strip().lstrip("+").strip()
            if part:
                items.append(part)
    return items


_QTY_RE = re.compile(
    r"(?P<lo>\d+(?:[.,]\d+)?)"
    r"(?:\s*-\s*(?P<hi>\d+(?:[.,]\d+)?))?"
    r"\s*(?P<unit>g|kg|ml|cl|l)?"
    r"(?!\s*%)(?=[\s,.)]|$)", re.IGNORECASE)


def _fmt_qty(value):
    return f"{round(value, 1):g}".replace(".", ",")


def scale_item(text, factor):
    """Multiplie les quantités d'un ingrédient par le facteur de portions.

    « 400 ml de lait » ×7 → « 2,8 L de lait » ; « 35-40 g de miel » ×2 →
    « 70-80 g de miel ». Les items sans nombre restent tels quels.
    """
    if abs(factor - 1) < 1e-9:
        return text

    def repl(m):
        values = [float(m.group("lo").replace(",", ".")) * factor]
        if m.group("hi"):
            values.append(float(m.group("hi").replace(",", ".")) * factor)
        unit = (m.group("unit") or "")
        if unit.lower() in ("g", "ml") and min(values) >= 1000:
            values = [v / 1000 for v in values]
            unit = "kg" if unit.lower() == "g" else "L"
        out = "-".join(_fmt_qty(v) for v in values)
        return out + (f" {unit}" if unit else "")

    return _QTY_RE.sub(repl, text)


CATEGORY_LABELS = dict(CATEGORIES)

# Tri du livre : « mieux notées » d'abord par défaut, puis celles pas encore
# essayées. Une recette notée 2 descend : on la garde pour s'en souvenir.
TRIS = {
    "note": ("Mes notes", lambda r: (-(r.rating or 0), not r.is_favorite, r.name)),
    "proteines": ("Protéines", lambda r: (-(r.protein_g or 0), r.name)),
    "kcal": ("Calories", lambda r: (-(r.calories or 0), r.name)),
    "temps": ("Plus rapides", lambda r: ((r.prep_minutes or 999), r.name)),
}


def lien(**changes):
    """L'URL de la liste avec les filtres en cours, modifiés par `changes`
    (une valeur vide retire le filtre)."""
    args = request.args.to_dict()
    args.update(changes)
    return url_for("meals.list_meals", **{k: v for k, v in args.items() if v})


@bp.route("/")
def list_meals():
    """Le livre de recettes : une envie de pâtes, on filtre sur les pâtes.

    ?cat= une catégorie, ?tag= meal-prep / rapide / four / budget, ?source=
    un site, ?tri= note / proteines / kcal / temps, ?pas_essayees=1.
    """
    recipes = Recipe.query.all()
    counts = Counter(r.category or "autres" for r in recipes)
    cat = request.args.get("cat") or ""
    tag = request.args.get("tag") or ""
    source = request.args.get("source") or ""
    tri = request.args.get("tri") if request.args.get("tri") in TRIS else "note"
    pas_essayees = bool(request.args.get("pas_essayees"))

    shown = [r for r in recipes
             if (not cat or (r.category or "autres") == cat)
             and (not tag or tag in r.tag_list)
             and (not source or (r.source_name or "") == source)
             and (not pas_essayees or not r.rating)]
    shown.sort(key=TRIS[tri][1])
    return render_template(
        "meals.html", recipes=shown, total=len(recipes), counts=counts,
        categories=CATEGORIES, category_labels=CATEGORY_LABELS, tags=TAGS, tris=TRIS,
        cat=cat, tag=tag, source=source, tri=tri, pas_essayees=pas_essayees, lien=lien,
        notees=sum(1 for r in recipes if r.rating))


@bp.route("/recette/<int:recipe_id>")
def recipe(recipe_id):
    r = db.session.get(Recipe, recipe_id) or abort(404)
    meme_source = []
    if r.source_name:
        meme_source = (Recipe.query.filter(Recipe.source_name == r.source_name,
                                           Recipe.id != r.id)
                       .order_by(Recipe.rating.desc().nullslast(), Recipe.name).limit(6).all())
    return render_template("recette.html", r=r, category_labels=CATEGORY_LABELS,
                           tags=TAGS, meme_source=meme_source)


@bp.route("/recette/<int:recipe_id>/note", methods=["POST"])
def rate_recipe(recipe_id):
    """Ta note (1 à 5, 0 pour l'effacer) et ton avis sur une recette."""
    r = db.session.get(Recipe, recipe_id) or abort(404)
    if "rating" in request.form:
        note = request.form.get("rating", type=int)
        r.rating = note if note in (1, 2, 3, 4, 5) else None
    if "avis" in request.form:
        r.avis = (request.form.get("avis") or "").strip()[:2000] or None
    db.session.commit()
    retour = request.form.get("next")
    # Retour à la liste filtrée quand on note depuis la liste ; seulement un
    # chemin local, jamais une URL fournie qui sortirait d'Awen.
    if retour and retour.startswith("/") and not retour.startswith("//"):
        return redirect(retour)
    return redirect(url_for("meals.recipe", recipe_id=r.id))


@bp.route("/sources")
def sources():
    """Les sites d'où viennent les recettes, avec ta note moyenne : si une
    source te plaît, son lien « d'autres recettes » mène à la suite."""
    groupes = {}
    for r in Recipe.query.order_by(Recipe.name).all():
        nom = r.source_name or "Sans source"
        g = groupes.setdefault(nom, {"nom": nom, "recettes": [], "auteurs": Counter(),
                                     "liens": {}})
        g["recettes"].append(r)
        if r.source_author:
            g["auteurs"][r.source_author] += 1
            if r.source_more_url:
                g["liens"].setdefault(r.source_author, r.source_more_url)
    out = []
    for g in groupes.values():
        notes = [r.rating for r in g["recettes"] if r.rating]
        g["moyenne"] = round(sum(notes) / len(notes), 1) if notes else None
        g["notees"] = len(notes)
        out.append(g)
    out.sort(key=lambda g: (-(g["moyenne"] or 0), -len(g["recettes"])))
    return render_template("sources.html", sources=out)


@bp.route("/nutrition")
def nutrition_plan():
    """Le plan de la prise de masse et le suivi du poids de corps."""
    pesees = BodyWeight.query.order_by(BodyWeight.date).all()
    points = [(w.date, w.weight_kg) for w in pesees]
    chart = None
    if len(points) >= 2:
        chart = charts.line_chart([(d.strftime("%d/%m"), kg) for d, kg in points[-30:]],
                                  fmt=lambda v: f"{v:.1f} kg".replace(".", ","))
    bilan = nutrition.bilan_pesees(points)
    # Les recettes citées par le plan, par nom : un lien vers chacune.
    ids = {r.name: r.id for r in Recipe.query.with_entities(Recipe.name, Recipe.id)}
    return render_template(
        "nutrition.html", n=nutrition, bilan=bilan, chart=chart,
        pesees=list(reversed(pesees[-8:])), today=date.today(),
        echeance=nutrition.echeance(bilan["moyenne"] or bilan["dernier"]) if bilan
        else nutrition.echeance(), ids=ids)


@bp.route("/pesee", methods=["POST"])
def add_weight():
    kg = request.form.get("kg", type=lambda v: float(v.replace(",", ".")))
    if not kg or not 30 <= kg <= 200:
        flash("Poids illisible : écris-le en kilos, par exemple 65,8.")
        return redirect(url_for("meals.nutrition_plan", _anchor="pesee"))
    try:
        jour = datetime.strptime(request.form.get("date") or "", "%Y-%m-%d").date()
    except ValueError:
        jour = date.today()
    # Une pesée par jour : la seconde remplace la première (faute de frappe).
    w = BodyWeight.query.filter_by(date=jour).first() or BodyWeight(date=jour)
    w.weight_kg = round(kg, 1)
    db.session.add(w)
    db.session.commit()
    flash(f"Pesée du {jour.strftime('%d/%m')} : {w.weight_kg:g} kg.".replace(".", ","))
    return redirect(url_for("meals.nutrition_plan", _anchor="pesee"))


@bp.route("/pesee/<int:weight_id>/supprimer", methods=["POST"])
def delete_weight(weight_id):
    w = db.session.get(BodyWeight, weight_id) or abort(404)
    db.session.delete(w)
    db.session.commit()
    return redirect(url_for("meals.nutrition_plan", _anchor="pesee"))


@bp.route("/courses")
def shopping_list():
    """Liste de courses générée depuis les recettes + la base hebdo.

    ?p<id>=N choisit le nombre de portions voulues par recette (0 = exclue) ;
    les quantités sont recalculées depuis les portions de la recette. Le tri
    frigo (« j'ai déjà ») se fait côté client, rien n'est persisté.
    """
    recipes = Recipe.query.order_by(Recipe.name).all()
    portions = {}
    for r in recipes:
        default = 7 if "shake" in (r.name or "").lower() else (r.servings or 1)
        portions[r.id] = max(0, request.args.get(f"p{r.id}",
                                                 default=default, type=int))
    sections = []
    for r in recipes:
        if portions[r.id] <= 0:
            continue
        factor = portions[r.id] / (r.servings or 1)
        sections.append({
            "name": r.name,
            "portions": portions[r.id],
            "lines": [scale_item(i, factor)
                      for i in parse_ingredients(r.ingredients)],
        })
    return render_template("courses.html", recipes=recipes, portions=portions,
                           sections=sections, staples=WEEKLY_STAPLES)


@bp.route("/add", methods=["POST"])
def add_recipe():
    """Une recette à toi, ou trouvée ailleurs : avec sa source, pour pouvoir
    y retourner."""
    category = request.form.get("category")
    r = Recipe(
        name=request.form.get("name"),
        ingredients=request.form.get("ingredients"),
        steps=request.form.get("steps"),
        calories=request.form.get("calories") or None,
        protein_g=request.form.get("protein_g") or None,
        carbs_g=request.form.get("carbs_g") or None,
        fat_g=request.form.get("fat_g") or None,
        is_favorite=bool(request.form.get("is_favorite")),
        servings=int(request.form.get("servings") or 1),
        category=category if category in CATEGORY_LABELS else None,
        tags=",".join(t for t in request.form.getlist("tags") if t in TAGS),
        source_name=(request.form.get("source_name") or "").strip() or "Recette perso",
        source_url=(request.form.get("source_url") or "").strip() or None,
    )
    db.session.add(r)
    db.session.commit()
    return redirect(url_for("meals.recipe", recipe_id=r.id))
