"""L'objectif du coach, l'historique des poids, le blocage, l'onglet Coach.

    python -m unittest tests.test_objectif
"""
import unittest
from datetime import date, datetime, timedelta

from app import create_app
from app.config import Config
from app.models import (CoachDecision, DataMigration, ExerciseNote, ExerciseSet,
                        ProgramExercise, WeeklyBrief, Workout, db)
from app.seed import apply_feedback_02dec
from app.services import charges, charts, coach, coach_hebdo, objectif
from app.services.progression import apply_progression


class ConfigTest(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SAMSUNG_CALENDAR_ICS_URL = ""
    JOB_SEARCH_DIR = ""


def lb(v):
    return charges.to_kg(v, "lb")


class ObjectifTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(ConfigTest)

    def setUp(self):
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)
        for m in (CoachDecision, WeeklyBrief, ExerciseNote, ExerciseSet, Workout):
            m.query.delete()
        self.squat = ProgramExercise.query.filter_by(slug="squat").first()
        self.squat.sets, self.squat.rep_min, self.squat.rep_max = 4, 8, 12
        self.squat.weight_kg, self.squat.increment_kg = lb(140), lb(20)
        self.squat.load_unit, self.squat.load_step = "lb", 20
        self.squat.blocage = None
        db.session.commit()
        self.client = self.app.test_client()

    def seance(self, jours, livres, reps, focus="Legs", note=None, pe=None,
               termine=True, ident=None):
        """Une séance d'il y a `jours` jours ; la progression n'est pas jouée."""
        pe = pe or self.squat
        w = Workout(id=ident, focus=focus, completed=termine,
                    date=datetime.now() - timedelta(days=jours))
        db.session.add(w)
        db.session.flush()
        for i, r in enumerate(reps, 1):
            db.session.add(ExerciseSet(
                workout_id=w.id, program_exercise_id=pe.id, exercise=pe.name,
                set_number=i, reps=r, weight_kg=lb(livres)))
        if note:
            db.session.add(ExerciseNote(workout_id=w.id, text=note,
                                        program_exercise_id=pe.id))
        db.session.commit()
        return w

    # --- le journal et le blocage ---------------------------------------------

    def test_progression_journalisee(self):
        w = self.seance(0, 140, [12] * 4)
        apply_progression(w)
        d = CoachDecision.query.one()
        self.assertEqual((d.kind, d.workout_id), ("progression", w.id))
        self.assertIn("12-12-12-12", d.reason)
        self.assertAlmostEqual(d.new_weight, lb(160), 3)

    def test_charge_choisie_par_samuel(self):
        apply_progression(self.seance(0, 60, [10, 12, 14, 16]))
        self.assertEqual(CoachDecision.query.one().kind, "ta charge")
        self.assertAlmostEqual(self.squat.weight_kg, lb(60), 3)

    def test_blocage_retient_la_hausse(self):
        self.squat.weight_kg, self.squat.blocage = lb(60), "technique"
        for livres, reps in ((60, [12] * 4), (60, [16] * 4), (100, [10] * 4)):
            changes = apply_progression(self.seance(0, livres, reps))
            self.assertAlmostEqual(self.squat.weight_kg, lb(60), 3)
            self.assertIn("bloquée", changes[0])
        self.assertEqual(CoachDecision.query.count(), 0)

    def test_blocage_laisse_descendre(self):
        self.squat.weight_kg, self.squat.blocage = lb(60), "technique"
        apply_progression(self.seance(0, 60, [5] * 4))
        self.assertAlmostEqual(self.squat.weight_kg, lb(40), 3)

    def test_blocage_sur_assistance(self):
        """Plus dur y veut dire moins d'assistance."""
        # Plus aucun exercice du programme n'est assisté (les tractions sont
        # chargées depuis le 06/12) : on en fait un, le temps du test.
        pe = ProgramExercise.query.filter_by(slug="tractions").first()
        avant = (pe.increment_kg, pe.weight_kg, pe.blocage)

        def remet():
            pe.increment_kg, pe.weight_kg, pe.blocage = avant
            db.session.commit()
        self.addCleanup(remet)
        pe.increment_kg = -abs(pe.increment_kg)
        pe.weight_kg, pe.blocage = lb(110), "technique"
        apply_progression(self.seance(0, 110, [pe.rep_max] * pe.sets,
                                      focus="Pull", pe=pe))
        self.assertAlmostEqual(pe.weight_kg, lb(110), 3)
        pe.blocage = None
        apply_progression(self.seance(0, 110, [pe.rep_max] * pe.sets,
                                      focus="Pull", pe=pe))
        self.assertLess(pe.weight_kg, lb(110))

    def test_coach_ne_pousse_pas_un_exercice_bloque(self):
        for j in (9, 6, 3):
            self.seance(j, 140, [16] * 4)
        self.assertTrue(coach.conseils(self.squat))
        self.squat.blocage = "technique"
        self.assertEqual(coach.conseils(self.squat), [])
        self.assertIsNone(coach.apply_advice(self.squat.id, lb(160), "x"))
        self.assertEqual(coach_hebdo._charges_valides(
            [{"exercice_id": self.squat.id, "charge": charges.shown(lb(160), self.squat),
              "raison": "x"}]), [])

    def test_bloquer_et_lever_depuis_la_salle(self):
        url = "/workouts/programme/{}/blocage".format(self.squat.id)
        self.client.post(url, data={"blocage": " technique "})
        self.assertEqual(self.squat.blocage, "technique")
        self.client.post(url)
        self.assertIsNone(self.squat.blocage)

    def test_migration_du_02_12(self):
        mollets = ProgramExercise.query.filter_by(slug="mollets").first()
        mollets.sets = 3
        w = self.seance(0, 60, [10] * 4, ident=48)
        for jour, series, bloque in ((date(2026, 12, 1), 3, False),
                                     (date(2026, 12, 2), 4, True)):
            w.date = datetime.combine(jour, datetime.min.time())
            DataMigration.query.filter_by(name="2026-12-02-retours").delete()
            db.session.commit()
            apply_feedback_02dec()
            self.assertEqual(mollets.sets, series)
            self.assertEqual(bool(self.squat.blocage), bloque)
        self.assertAlmostEqual(self.squat.weight_kg, lb(60), 3)
        # Jamais rejouée : un blocage levé ne revient pas au démarrage suivant.
        self.squat.blocage = None
        db.session.commit()
        apply_feedback_02dec()
        self.assertIsNone(self.squat.blocage)

    # --- l'historique ----------------------------------------------------------

    def test_baisse_expliquee_par_une_note(self):
        self.seance(9, 140, [10] * 4)
        self.seance(2, 60, [10, 12, 14, 16], note="technique à reprendre")
        p = objectif.points(self.squat)[-1]
        self.assertEqual((p["sens"], p["qui"]), ("baisse", "toi"))
        marques = objectif.graphique(self.squat)["marks"]
        self.assertEqual([m["kind"] for m in marques], ["seance", "baisse"])
        self.assertIn("technique à reprendre", marques[-1]["detail"])

    def test_baisse_sans_explication_reste_ordinaire(self):
        self.seance(9, 140, [10] * 4)
        self.seance(2, 120, [10] * 4)
        self.assertEqual(objectif.graphique(self.squat)["kinds"], ["seance"])

    def test_note_generale_n_explique_rien(self):
        self.seance(9, 140, [10] * 4)
        self.seance(2, 120, [10] * 4).notes = "Pourquoi les charges baissent ?"
        db.session.commit()
        self.assertEqual(objectif.graphique(self.squat)["kinds"], ["seance"])

    def test_douleur_notee_la_fois_d_avant(self):
        self.seance(9, 140, [10] * 4, note="ça fait mal, on va descendre")
        self.seance(2, 120, [10] * 4)
        self.assertIn("on va descendre", objectif.points(self.squat)[-1]["raisons"][0])

    def test_note_sans_baisse_reste_ordinaire(self):
        self.seance(9, 140, [10] * 4)
        self.seance(2, 140, [10] * 4, note="bonnes sensations")
        self.assertEqual(objectif.graphique(self.squat)["kinds"], ["seance"])

    def test_choix_du_coach_retrouve(self):
        self.seance(9, 140, [12] * 4)
        self.seance(2, 160, [8] * 4)
        p = objectif.points(self.squat)[-1]
        self.assertEqual((p["qui"], p["deduit"]), ("coach", True))

    def test_choix_de_samuel(self):
        self.seance(9, 140, [10] * 4)              # rien ne montait
        self.seance(2, 160, [8] * 4)
        self.assertEqual(objectif.points(self.squat)[-1]["qui"], "toi")

    def test_choix_du_coach_journalise(self):
        self.seance(9, 140, [10] * 4)
        db.session.add(CoachDecision(
            program_exercise_id=self.squat.id, kind="conseil coach",
            reason="deload", old_weight=lb(140), new_weight=lb(120),
            created_at=datetime.utcnow() - timedelta(days=5)))
        self.seance(2, 120, [10] * 4)
        p = objectif.points(self.squat)[-1]
        self.assertEqual((p["qui"], p["deduit"], p["raisons"]),
                         ("coach", False, ["deload"]))

    def test_une_reprise_ne_sert_pas_de_reference(self):
        self.seance(9, 140, [10] * 4)
        self.seance(5, 60, [10] * 4, focus="Reprise")
        self.seance(2, 140, [10] * 4)
        pts = objectif.points(self.squat)
        self.assertEqual([p["sens"] for p in pts], ["", "baisse", ""])

    def test_graphique_a_l_echelle_du_calendrier(self):
        e = [{"date": date(2026, 9, d), "value": v, "kind": "seance", "text": "",
              "label": "", "detail": ""} for d, v in ((1, 30), (2, 30), (30, 30))]
        c = charts.time_chart(e)
        x = [m["x"] for m in c["marks"]]
        self.assertGreater(x[2] - x[1], 20 * (x[1] - x[0]))
        self.assertEqual(charts.time_chart(e[:1])["marks"][0]["kind"], "seance")
        self.assertIsNone(charts.time_chart([]))

    def test_pages(self):
        self.seance(40, 140, [12] * 4)
        self.seance(9, 160, [8] * 4)
        self.seance(2, 60, [10] * 4, note="<b>technique</b>")
        html = self.client.get("/stats/poids").get_data(as_text=True)
        self.assertIn("Baisse expliquée", html)
        self.assertIn("Choix du coach", html)
        self.assertNotIn("<b>technique</b>", html)
        r = self.client.get("/stats/exercice/{}".format(self.squat.id))
        self.assertEqual(r.status_code, 200)

    # --- l'encadré de la salle --------------------------------------------------

    def test_objectif_du_coach(self):
        apply_progression(self.seance(2, 140, [12] * 4))
        o = objectif.objectif(self.squat, objectif.points(self.squat))
        self.assertEqual((o["qui"], o["titre"]), ("coach", "Objectif du coach"))
        self.assertIn("Plus dur", o["ecart"])
        self.assertIn("12-12-12-12", o["pourquoi"])

    def test_objectif_ta_charge_et_blocage(self):
        apply_progression(self.seance(2, 60, [10, 12, 14, 16]))
        self.squat.blocage = "Descente contrôlée."
        o = objectif.objectif(self.squat, objectif.points(self.squat))
        self.assertEqual(o["qui"], "toi")
        self.assertIn("ne monte pas", o["suite"])
        self.assertIsNone(o["proposition"])

    def test_salle_montre_l_encadre(self):
        apply_progression(self.seance(2, 140, [12] * 4))
        self.seance(0, 140, [], termine=False)
        html = self.client.get("/workouts/session").get_data(as_text=True)
        self.assertIn('class="objectif coach"', html)
        self.assertIn("Historique des poids", html)

    # --- le chiffre à battre ----------------------------------------------------

    def test_a_battre_une_rep_de_plus(self):
        """Retour du 14/12/2026 : 9-9-9-9 à 41 kg, l'objectif est 10 partout."""
        avant = [{"v": 41, "reps": r} for r in (9, 9, 9, 12)]
        jour = datetime(2026, 12, 4)
        g = objectif.a_battre(self.squat, avant, 41, jour)
        self.assertEqual([x["reps"] for x in g], [10, 10, 10, 12])
        self.assertEqual(g[0]["pourquoi"], "Le 04/12 : 9, donc 9 + 1.")
        self.assertIn("haut de la fourchette", g[3]["pourquoi"])

    def test_a_battre_rattrape_la_meilleure_serie(self):
        """Retour du 16/12/2026 au pec fly : 13-12-12-12, l'objectif est 13
        sur les quatre séries, pas 14 sur la première."""
        jour = datetime(2026, 12, 2)
        avant = [{"v": 41, "reps": r} for r in (11, 10, 10, 10)]
        g = objectif.a_battre(self.squat, avant, 41, jour)
        self.assertEqual([x["reps"] for x in g], [11] * 4)
        self.assertIn("ta meilleure série. Garde-la", g[0]["pourquoi"])
        self.assertIn("ta meilleure série ce jour-là", g[1]["pourquoi"])
        # Toutes égales : une de plus partout.
        g = objectif.a_battre(self.squat, [{"v": 41, "reps": 10}] * 4, 41, jour)
        self.assertEqual([x["reps"] for x in g], [11] * 4)
        self.assertIn("10 partout", g[0]["pourquoi"])
        # Loin derrière : jamais plus d'une rep de plus qu'une série a faite.
        avant = [{"v": 41, "reps": r} for r in (11, 8, 10, 10)]
        g = objectif.a_battre(self.squat, avant, 41, jour)
        self.assertEqual([x["reps"] for x in g], [11, 9, 11, 11])

    def test_graphique_montre_les_reps(self):
        """Retour du 16/12/2026 : le poids seul ne dit pas si ça progresse."""
        self.seance(2, 140, [12, 11, 10, 10])
        m = objectif.graphique(self.squat)["marks"][-1]
        self.assertTrue(m["text"].endswith(" · 12-11-10-10 reps"), m["text"])

    def test_a_battre_apres_une_hausse_ou_sans_repere(self):
        avant = [{"v": 36, "reps": 12}] * 4
        g = objectif.a_battre(self.squat, avant, 41, datetime(2026, 11, 12))
        self.assertEqual([x["reps"] for x in g], [8] * 4)
        self.assertIn("Autre charge", g[0]["pourquoi"])
        self.assertEqual([x["reps"] for x in objectif.a_battre(self.squat, [], 41)], [8] * 4)
        # Moins de séries la dernière fois : la dernière sert de repère.
        g = objectif.a_battre(self.squat, [{"v": 41, "reps": 9}] * 2, 41)
        self.assertEqual([x["reps"] for x in g], [10] * 4)
        # Bien en dessous de la fourchette : on vise son bas.
        g = objectif.a_battre(self.squat, [{"v": 41, "reps": 5}] * 4, 41)
        self.assertEqual(g[0]["reps"], 8)

    def test_a_battre_dans_la_salle(self):
        self.seance(3, 140, [9, 9, 9, 9])
        self.seance(0, 140, [], termine=False)
        html = self.client.get("/workouts/session").get_data(as_text=True)
        self.assertIn('class="a-battre"', html)
        self.assertIn("&#34;goals&#34;: [{&#34;pourquoi&#34;", html)
        self.assertIn("Historique des poids", html)
        self.assertNotIn('<details class="poids-box"', html)

    def test_ni_objectif_en_reprise_ni_en_plyo(self):
        for focus in ("Reprise", "Plyo"):
            w = self.seance(0, 140, [], focus=focus, termine=False)
            html = self.client.get("/workouts/session").get_data(as_text=True)
            self.assertNotIn('class="objectif', html)
            db.session.delete(w)
            db.session.commit()

    def test_proposition_appliquee_depuis_la_salle(self):
        for j in (9, 6, 3):
            self.seance(j, 140, [16] * 4)
        self.seance(0, 140, [], termine=False)
        html = self.client.get("/workouts/session").get_data(as_text=True)
        self.assertIn("Le coach propose", html)
        r = self.client.post("/coach/appliquer", data={
            "exercise_id": self.squat.id, "new_weight": lb(160), "reason": "x",
            "retour": "seance"})
        self.assertIn("/workouts/session", r.location)

    # --- l'onglet Coach ---------------------------------------------------------

    def test_conseil_applique_disparait(self):
        for j in (9, 6, 3):
            self.seance(j, 140, [16] * 4)
        a = coach.conseils(self.squat)[0]
        coach.apply_advice(self.squat.id, a["new_weight"], a["title"])
        self.assertEqual(coach.conseils(self.squat), [])
        # Une séance à la nouvelle charge, et le coach peut reparler.
        self.seance(-1, 160, [16] * 4)
        self.assertTrue(coach.conseils(self.squat))

    def test_proposition_du_bilan_appliquee_disparait(self):
        b = WeeklyBrief(semaine=date.today() - timedelta(days=7), source="claude",
                        created_at=datetime.now(), question="Et le repos ?",
                        contenu={"bilan": "x", "cycle": {"decharge": False, "pourquoi": ""},
                                 "charges": [{"exercice_id": self.squat.id,
                                              "charge_kg": lb(120), "raison": "repose-toi"}]})
        db.session.add(b)
        db.session.commit()
        html = self.client.get("/coach/").get_data(as_text=True)
        self.assertIn("repose-toi", html)
        self.assertIn(datetime.now().strftime("Question du %d/%m/%Y"), html)
        coach.apply_advice(self.squat.id, lb(120), "Bilan")
        # Même si la charge a bougé depuis, elle n'est pas reproposée.
        self.squat.weight_kg = lb(140)
        db.session.commit()
        html = self.client.get("/coach/").get_data(as_text=True)
        self.assertNotIn("repose-toi", html)

    def test_ni_poids_ni_detente(self):
        html = self.client.get("/coach/").get_data(as_text=True)
        for mot in ("Poids de corps", "Détente", "pesée"):
            self.assertNotIn(mot, html)
        self.assertEqual(self.client.post("/coach/poids").status_code, 404)
        self.assertNotIn("poids_de_corps", coach_hebdo.dossier(
            coach_hebdo.semaine_relue()))

    def test_qualifier_rend_la_ligne(self):
        """Le script remplace la ligne en place : il la retrouve par sa date."""
        self.seance(30, 140, [10] * 4)
        html = self.client.get("/coach/").get_data(as_text=True)
        self.assertIn('id="assiduite-chiffres"', html)
        self.assertIn('data-sur-place="assiduite"', html)
        self.assertIn('data-jour="', html)


if __name__ == "__main__":
    unittest.main()
