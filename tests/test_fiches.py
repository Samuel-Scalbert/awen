"""Fiches techniques et tractions chargées.

    python -m unittest tests.test_fiches
"""
import unittest

from app import create_app
from app.config import Config
from app.models import ProgramExercise, db
from app.services import fiches
from app.services.charges import to_kg


class ConfigTest(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SAMSUNG_CALENDAR_ICS_URL = ""
    JOB_SEARCH_DIR = ""


class FichesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(ConfigTest)

    def setUp(self):
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)

    def test_chaque_fiche_est_complete(self):
        for slug, f in fiches.FICHES.items():
            self.assertTrue(f.get("astuces"), slug)
            self.assertTrue(set(f) <= {"reglage", "placement", "astuces",
                                       "erreur"}, slug)
            for cle, _ in fiches.PARTIES:
                for ligne in f.get(cle, []):
                    self.assertIsInstance(ligne, str, slug)

    def test_tout_le_programme_a_sa_fiche(self):
        sans = [pe.slug for pe in ProgramExercise.query.filter_by(active=True)
                if fiches.fiche(pe.slug) is None]
        self.assertEqual(sans, [])

    def test_pages(self):
        client = self.app.test_client()
        page = client.get("/workouts/reglages").get_data(as_text=True)
        self.assertIn("Réglages et astuces", page)
        self.assertIn("Cuissards réglés", page)
        self.assertIn("/workouts/reglages",
                      client.get("/workouts/programme").get_data(as_text=True))

    def test_les_tractions_sont_chargees(self):
        pe = ProgramExercise.query.filter_by(slug="tractions",
                                             session_type="pull").first()
        self.assertGreater(pe.increment_kg, 0)
        self.assertNotIn("assist", pe.name.lower())


if __name__ == "__main__":
    unittest.main()
