"""Le livre de recettes, les notes, les sources et la pesée.

    python -m unittest tests.test_recettes
"""
import unittest
from datetime import date, timedelta

from app import create_app
from app.config import Config
from app.models import BodyWeight, Recipe, db
from app.recettes import CATEGORIES, RECETTES, TAGS
from app.services import nutrition


class ConfigTest(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"


class CatalogueTest(unittest.TestCase):
    """Le catalogue lui-même, sans base."""

    def test_chaque_recette_est_complete(self):
        cats = {c for c, _ in CATEGORIES}
        noms = [r["name"] for r in RECETTES]
        self.assertEqual(len(noms), len(set(noms)), "deux recettes portent le même nom")
        for r in RECETTES:
            self.assertIn(r["category"], cats, r["name"])
            self.assertTrue(set(r["tags"]) <= set(TAGS), r["name"])
            self.assertTrue(r["source_name"] and r["source_url"].startswith("https://"), r["name"])
            self.assertTrue(r["source_more_url"], r["name"])
            self.assertTrue(r["steps"] and r["conseil"], r["name"])
            for label, g, key in r["ingredients"]:
                self.assertEqual(g is None, key is None, (r["name"], label))
                if key:
                    self.assertIn(key, nutrition.ALIMENTS, (r["name"], key))

    def test_les_macros_sont_plausibles(self):
        for r in RECETTES:
            m = nutrition.macros(r["ingredients"], r["servings"])
            # Calories ≈ 4P + 4G + 9L, à l'arrondi et aux fibres près.
            calcul = 4 * m["protein_g"] + 4 * m["carbs_g"] + 9 * m["fat_g"]
            self.assertLess(abs(calcul - m["calories"]), 0.08 * m["calories"] + 15, r["name"])
            self.assertTrue(50 <= m["calories"] <= 1400, (r["name"], m))

    def test_macros(self):
        m = nutrition.macros([("100 g de pâtes", 100, "pates"), ("Sel", None, None)], 1)
        self.assertEqual((m["calories"], m["protein_g"]), (355, 12))
        self.assertEqual(nutrition.macros([("200 g de riz", 200, "riz")], 2)["carbs_g"], 78)


class LivreTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(ConfigTest)
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)

    def test_le_livre_est_charge_et_le_rechargement_ne_touche_a_rien(self):
        from app.seed import sync_recettes
        n = Recipe.query.count()
        self.assertEqual(n, len(RECETTES) + 3)  # + les trois recettes d'avant
        carbo = Recipe.query.filter_by(name="Pâtes carbonara").one()
        self.assertEqual(carbo.source_name, "750g")
        self.assertTrue(carbo.calories and carbo.protein_g)
        carbo.rating, carbo.avis = 5, "Parfaite"
        db.session.commit()
        sync_recettes()
        self.assertEqual(Recipe.query.count(), n)
        self.assertEqual(Recipe.query.filter_by(name="Pâtes carbonara").one().rating, 5)
        shake = Recipe.query.filter_by(name="Shake prise de masse").one()
        self.assertEqual(shake.category, "shakes")
        # Une correction du livre arrive jusqu'à la base, sans toucher à la note.
        carbo = Recipe.query.filter_by(name="Pâtes carbonara").one()
        carbo.conseil, carbo.calories = "ancien conseil", 1
        db.session.commit()
        sync_recettes()
        carbo = Recipe.query.filter_by(name="Pâtes carbonara").one()
        self.assertNotEqual(carbo.conseil, "ancien conseil")
        self.assertGreater(carbo.calories, 500)
        self.assertEqual((carbo.rating, carbo.avis), (5, "Parfaite"))

    def test_filtrer_une_envie_de_pates(self):
        page = self.client.get("/meals/?cat=pates").get_data(as_text=True)
        self.assertIn("Pâtes carbonara", page)
        self.assertNotIn("Chili con carne", page)
        page = self.client.get("/meals/?tag=rapide&cat=riz").get_data(as_text=True)
        self.assertIn("Poulet teriyaki", page)
        self.assertNotIn("Chili con carne", page)  # meal prep, pas rapide
        page = self.client.get("/meals/?source=Prot%C3%A9alpes").get_data(as_text=True)
        self.assertIn("Smoothie hypercalorique", page)
        self.assertNotIn("Tartiflette", page)

    def test_noter_une_recette(self):
        r = Recipe.query.filter_by(name="Tartiflette").one()
        self.client.post(f"/meals/recette/{r.id}/note", data={"rating": "4"})
        self.assertEqual(db.session.get(Recipe, r.id).rating, 4)
        # Depuis la liste : retour à la liste filtrée.
        rep = self.client.post(f"/meals/recette/{r.id}/note",
                               data={"rating": "0", "next": "/meals/?cat=plats"})
        self.assertEqual(rep.headers["Location"], "/meals/?cat=plats")
        self.assertIsNone(db.session.get(Recipe, r.id).rating)
        # Jamais de redirection hors d'Awen.
        rep = self.client.post(f"/meals/recette/{r.id}/note",
                               data={"rating": "3", "next": "//exemple.com/x"})
        self.assertTrue(rep.headers["Location"].endswith(f"/meals/recette/{r.id}"))
        self.client.post(f"/meals/recette/{r.id}/note", data={"avis": "Moins de reblochon"})
        r = db.session.get(Recipe, r.id)
        self.assertEqual((r.rating, r.avis), (3, "Moins de reblochon"))
        # La mieux notée remonte en tête du livre.
        page = self.client.get("/meals/").get_data(as_text=True)
        self.assertLess(page.index("Tartiflette"), page.index("Pâtes carbonara"))

    def test_fiche_et_sources(self):
        r = Recipe.query.filter_by(name="Quiche lorraine").one()
        page = self.client.get(f"/meals/recette/{r.id}").get_data(as_text=True)
        self.assertIn("Julien Bastien", page)
        self.assertIn("https://www.750g.com/quiche-lorraine-simple-r13402.htm", page)
        self.assertIn("D'autres recettes de cette source", page)
        self.assertEqual(self.client.get("/meals/recette/99999").status_code, 404)
        sources = self.client.get("/meals/sources").get_data(as_text=True)
        self.assertIn("750g", sources)
        self.assertIn("Protéalpes", sources)

    def test_les_pages_existantes_tiennent(self):
        for url in ("/meals/courses", "/meals/nutrition", "/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)


class PeseeTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(ConfigTest)
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)

    def test_enregistrer_une_pesee(self):
        self.client.post("/meals/pesee", data={"kg": "65,8", "date": "2026-12-08"})
        self.client.post("/meals/pesee", data={"kg": "65,9", "date": "2026-12-08"})  # remplace
        self.client.post("/meals/pesee", data={"kg": "abc"})
        self.client.post("/meals/pesee", data={"kg": "6580"})
        pesees = BodyWeight.query.all()
        self.assertEqual([(w.date, w.weight_kg) for w in pesees], [(date(2026, 12, 8), 65.9)])
        page = self.client.get("/meals/nutrition").get_data(as_text=True)
        self.assertIn("65,9", page)

    def test_le_bilan_dit_quoi_faire(self):
        auj = date(2027, 1, 20)
        self.assertIsNone(nutrition.bilan_pesees([], auj))

        def serie(rythme, semaines=3):
            # Trois pesées par semaine, au rythme donné, sur `semaines` semaines.
            jours = semaines * 7
            return [(auj - timedelta(days=j), 66 + rythme * (jours - j) / 7)
                    for j in range(0, jours, 2)]

        stagne = nutrition.bilan_pesees(serie(0.0), auj)
        self.assertEqual(stagne["niveau"], "warn")
        self.assertIn("ajoute 150 à 200 kcal", stagne["conseil"])
        self.assertIn("attends deux semaines", stagne["conseil"])
        self.assertEqual(nutrition.bilan_pesees(serie(0.3), auj)["niveau"], "ok")
        # Le premier mois, une montée rapide est de l'eau : on ne coupe rien.
        debut_rapide = nutrition.bilan_pesees(serie(0.7), auj)
        self.assertEqual(debut_rapide["niveau"], "info")
        self.assertIn("normal le premier mois", debut_rapide["conseil"])
        # Ensuite, au-delà de 0,45 kg par semaine : on retire.
        self.assertIn("Retire", nutrition.bilan_pesees(serie(0.6, semaines=8), auj)["conseil"])
        debut = nutrition.bilan_pesees([(auj - timedelta(days=1), 65.6)], auj)
        self.assertIsNone(debut["rythme"])
        self.assertEqual(debut["reste"], 4.4)

    def test_echeance(self):
        self.assertEqual(nutrition.echeance(70.5, date(2027, 1, 1)), date(2027, 1, 1))
        self.assertEqual(nutrition.echeance(69.4, date(2027, 1, 1)), date(2027, 1, 15))


class MigrationTest(unittest.TestCase):
    def test_une_base_d_avant_le_livre_demarre(self):
        """La base du serveur n'a ni catégorie ni source : l'appli doit les
        ajouter au démarrage au lieu de planter sur la première requête."""
        import os
        import sqlite3
        import tempfile
        fd, chemin = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        # Windows garde le fichier verrouillé tant qu'une connexion vit :
        # on ferme la session et le moteur avant de le supprimer.
        self.addCleanup(lambda: os.path.exists(chemin) and os.remove(chemin))
        con = sqlite3.connect(chemin)
        con.execute("CREATE TABLE recipes (id INTEGER PRIMARY KEY, name VARCHAR(120) NOT NULL, "
                    "ingredients TEXT, steps TEXT, calories INTEGER, protein_g FLOAT, carbs_g FLOAT, "
                    "fat_g FLOAT, is_favorite BOOLEAN, notes TEXT)")
        con.execute("INSERT INTO recipes (name, notes) VALUES ('Shake prise de masse', 'Portions : 1')")
        con.commit()
        con.close()

        class AncienneBase(ConfigTest):
            SQLALCHEMY_DATABASE_URI = f"sqlite:///{chemin}"

        app = create_app(AncienneBase)
        with app.app_context():
            shake = Recipe.query.filter_by(name="Shake prise de masse").one()
            self.assertEqual((shake.category, shake.servings), ("shakes", 1))
            self.assertEqual(Recipe.query.count(), len(RECETTES) + 1)
            db.session.remove()
            db.engine.dispose()
