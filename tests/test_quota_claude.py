"""Le quota de l'abonnement Claude, relevé dans le flux de Claude Code et
montré dans la barre du haut (21/12/2026).

    python -m unittest tests.test_quota_claude
"""
import json
import subprocess
import unittest
from datetime import datetime, timedelta
from unittest import mock

from app import create_app
from app.config import Config
from app.models import QuotaClaude, db
from app.services import lettres, quota_claude


class ConfigTest(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SAMSUNG_CALENDAR_ICS_URL = ""
    JOB_SEARCH_DIR = ""
    LETTRE_MOTEUR = "abonnement"
    CLAUDE_CODE_OAUTH_TOKEN = "jeton-de-test"


def evenement(cinq=0.16, sept=0.47, statut="allowed", dans_h=3, dans_j=2):
    maintenant = datetime.now().timestamp()
    return {"type": "rate_limit_event", "rate_limit_info": {
        "status": statut, "rateLimitType": "five_hour",
        "unifiedWindows": {
            "five_hour": {"utilization": cinq, "resetsAt": maintenant + dans_h * 3600,
                          "status": statut},
            "seven_day": {"utilization": sept, "resetsAt": maintenant + dans_j * 86400,
                          "status": "allowed"}}}}


def flux(*evts):
    return "\n".join(json.dumps(e) for e in evts) + "\n"


RESULTAT = {"type": "result", "subtype": "success", "is_error": False, "result": "ok"}


class QuotaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(ConfigTest)

    def setUp(self):
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)
        QuotaClaude.query.delete()
        db.session.commit()
        self.client = self.app.test_client()

    def test_le_flux_donne_le_resultat_et_le_quota(self):
        sortie = lettres.lire_flux(flux({"type": "system", "subtype": "init"},
                                        evenement(), RESULTAT))
        self.assertEqual(sortie["result"], "ok")
        q = db.session.get(QuotaClaude, 1)
        self.assertEqual((q.cinq_heures, q.semaine, q.statut), (0.16, 0.47, "allowed"))
        # Un second relevé remplace le premier : une seule ligne.
        lettres.lire_flux(flux(evenement(cinq=0.3), RESULTAT))
        self.assertEqual(QuotaClaude.query.count(), 1)
        self.assertEqual(db.session.get(QuotaClaude, 1).cinq_heures, 0.3)
        self.assertIsNone(lettres.lire_flux("pas du json"))

    def test_un_relevé_illisible_ne_casse_rien(self):
        quota_claude.noter({"unifiedWindows": {"five_hour": {"utilization": "?"}}})
        quota_claude.noter("n'importe quoi")
        q = db.session.get(QuotaClaude, 1)
        self.assertIsNone(q.cinq_heures)

    def pastille(self, url="/"):
        page = self.client.get(url).get_data(as_text=True)
        debut = page.index('class="quota-mini')
        return page[debut:page.index("</form>", debut)]

    def test_la_pastille_sur_chaque_page(self):
        self.assertIn("pas encore de relevé", self.pastille())
        lettres.lire_flux(flux(evenement(cinq=0.85), RESULTAT))
        for url in ("/", "/jobs/", "/taches/"):
            p = self.pastille(url)
            self.assertIn('5h <b class="tnum">85%</b>', p)
            self.assertIn('7j <b class="tnum">47%</b>', p)
        self.assertIn('class="q proche"', p)               # au-delà de 80 %
        self.assertIn("relevé à l'instant", p)
        self.assertNotIn("limite atteinte", p)

    def test_limite_atteinte_puis_remise_a_zero(self):
        lettres.lire_flux(flux(evenement(cinq=1.0, statut="rejected", dans_h=1)))
        e = quota_claude.etat()
        self.assertTrue(e["bloque"])
        self.assertEqual(e["cinq_heures"]["pct"], 100)
        self.assertIn("limite atteinte", self.pastille())
        self.assertIn('quota-mini bloque', self.client.get("/").get_data(as_text=True))
        # Deux heures plus tard, la fenêtre de cinq heures est repartie.
        plus_tard = quota_claude.etat(datetime.now() + timedelta(hours=2))
        self.assertEqual(plus_tard["cinq_heures"]["pct"], 0)
        self.assertTrue(plus_tard["cinq_heures"]["remise"])
        self.assertFalse(plus_tard["bloque"])

    def test_quand(self):
        m = datetime(2026, 12, 21, 14, 0)
        self.assertEqual(quota_claude.quand(datetime(2026, 12, 21, 19, 0), m), "à 19h00")
        self.assertEqual(quota_claude.quand(datetime(2026, 12, 22, 9, 5), m), "demain à 9h05")
        self.assertEqual(quota_claude.quand(datetime(2026, 12, 24, 23, 0), m), "jeudi à 23h00")

    def test_avec_l_api_pas_d_encadre(self):
        self.app.config.update(LETTRE_MOTEUR="api")
        self.addCleanup(self.app.config.update, LETTRE_MOTEUR="abonnement")
        self.assertIsNone(quota_claude.etat())
        self.assertNotIn('quota-mini', self.client.get("/").get_data(as_text=True))

    def test_actualiser(self):
        vu = {}

        def faux_run(cmd, **kw):
            vu.update(cmd=cmd, env=kw["env"])
            return subprocess.CompletedProcess(cmd, 0, stdout=flux(evenement(cinq=0.2), RESULTAT),
                                               stderr="")

        with mock.patch.object(quota_claude.subprocess, "run", faux_run):
            r = self.client.post("/quota-claude", headers={"Referer": "http://localhost/jobs/"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith("/jobs/"))   # retour à la page
        cmd = vu["cmd"]
        self.assertEqual(cmd[cmd.index("--model") + 1], "haiku")     # le moins cher
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
        self.assertEqual(cmd[cmd.index("--output-format") + 1], "stream-json")
        self.assertEqual(vu["env"]["CLAUDE_CODE_OAUTH_TOKEN"], "jeton-de-test")
        self.assertEqual(db.session.get(QuotaClaude, 1).cinq_heures, 0.2)

    def test_actualiser_sans_releve(self):
        def faux_run(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 1, stdout="",
                                               stderr="API Error: 401 OAuth token has expired")

        with mock.patch.object(quota_claude.subprocess, "run", faux_run):
            erreur = quota_claude.actualiser()
        self.assertIn("claude setup-token", erreur)


if __name__ == "__main__":
    unittest.main()
