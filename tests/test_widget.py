"""L'API des widgets Android : la séance en cours, pour le widget « Salle ».

    python -m unittest tests.test_widget
"""
import unittest
from datetime import datetime
from unittest import mock

from app import create_app
from app.config import Config
from app.models import (ExerciseNote, ExerciseSet, OffreCollectee, ProgramExercise,
                        Workout, db)
from app.routes.workout import session_exercises
from app.services import job_matcher


class ConfigTest(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SAMSUNG_CALENDAR_ICS_URL = ""
    JOB_SEARCH_DIR = ""
    WIDGET_API_KEY = "cle-de-test"


class WidgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(ConfigTest)

    def setUp(self):
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)
        for m in (ExerciseNote, ExerciseSet, Workout, OffreCollectee):
            m.query.delete()
        db.session.commit()
        self.client = self.app.test_client()

    def lire(self, **kw):
        return self.client.get("/api/widget/salle", **kw)

    def test_cle(self):
        self.assertEqual(self.lire().status_code, 401)
        self.assertEqual(self.lire(headers={"X-API-Key": "faux"}).status_code, 401)
        self.assertEqual(self.lire(query_string={"key": "cle-de-test"}).status_code, 200)
        ConfigTest.WIDGET_API_KEY = ""
        try:
            sans = create_app(ConfigTest).test_client()
            self.assertEqual(sans.get("/api/widget/salle").status_code, 503)
        finally:
            ConfigTest.WIDGET_API_KEY = "cle-de-test"

    def test_sans_seance(self):
        j = self.lire(headers={"X-API-Key": "cle-de-test"}).get_json()
        self.assertIsNone(j["seance"])
        self.assertEqual(j["url"], "/workouts/")

    def test_seance_en_cours(self):
        w = Workout(focus="Pull", completed=False, date=datetime.now())
        db.session.add(w)
        db.session.flush()
        exos = session_exercises("Pull")
        premier = exos[0]
        # Une série de plus que prévu : elle ne remplit pas la barre.
        for i in range((premier.sets or 0) + 1):
            db.session.add(ExerciseSet(workout_id=w.id, program_exercise_id=premier.id,
                                       exercise=premier.name, set_number=i + 1, reps=10))
        db.session.commit()
        j = self.lire(headers={"X-API-Key": "cle-de-test"}).get_json()
        s = j["seance"]
        self.assertEqual((s["id"], s["seance"], s["mode"]), (w.id, "Pull", "force"))
        self.assertEqual([e["id"] for e in s["exercices"]], [pe.id for pe in exos])
        e = s["exercices"][0]
        self.assertEqual((e["nom"], e["faites"], e["prevues"]),
                         (premier.name, premier.sets + 1, premier.sets))
        self.assertEqual(s["faites"], premier.sets)
        self.assertEqual(s["prevues"], sum(pe.sets or 0 for pe in exos))
        self.assertEqual(j["url"], "/workouts/session")
        # Ce que le widget affiche de l'exercice : séries, objectif, début.
        self.assertEqual([x["reps"] for x in e["series"]], [10] * (premier.sets + 1))
        self.assertEqual(len(e["objectifs"]), premier.sets)
        self.assertEqual((e["avant"], e["avant_le"]), ([], ""))
        self.assertEqual(s["debut"], int(w.date.timestamp() * 1000))

    def test_emploi(self):
        cle = {"X-API-Key": "cle-de-test"}
        self.assertEqual(self.client.get("/api/widget/emploi").status_code, 401)
        retenue = OffreCollectee(url="https://example.org/po", intitule="Product Owner",
                                 entreprise="Petite Boîte", lue=True, etat="jugee",
                                 verdict="postuler", score=84, jugee_le=datetime.now(),
                                 choisie_le=datetime.now(), choix_rang=1)
        ecartee = OffreCollectee(url="https://example.org/x", etat="jugee",
                                 verdict="ecarter", jugee_le=datetime.now())
        attente = OffreCollectee(url="https://example.org/y", etat="a_juger")
        db.session.add_all([retenue, ecartee, attente])
        db.session.commit()
        j = self.client.get("/api/widget/emploi", headers=cle).get_json()
        self.assertEqual((j["recuperees"], j["pour_claude"], j["pour_toi"]), (3, 1, 1))
        self.assertEqual(j["offres"][0]["intitule"], "Product Owner")
        self.assertEqual(j["offres"][0]["score"], 84)
        with mock.patch.object(job_matcher, "lancer", return_value=True) as lancer:
            r = self.client.post("/api/widget/analyser", headers=cle)
        self.assertTrue(r.get_json()["lancee"])
        lancer.assert_called_once()

    def test_la_page_porte_le_pont(self):
        w = Workout(focus="Pull", completed=False, date=datetime.now())
        db.session.add(w)
        db.session.commit()
        html = self.client.get("/workouts/session").get_data(as_text=True)
        self.assertIn('data-focus="Pull"', html)


if __name__ == "__main__":
    unittest.main()
