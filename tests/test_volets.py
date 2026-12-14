"""Les trois volets de la veille, et l'onglet bénévolat et freelance.

    python -m unittest tests.test_volets

Depuis le 10/12/2026, la veille range chaque offre dans un volet (PPO /
AMOA, PO, Builder IA) au lieu d'une famille A à F, et propose aussi des
missions freelance. Les anciens comptes rendus doivent rester lisibles :
la famille A y devient le volet PO, F le volet Builder IA.
"""
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path

from app import create_app
from app.config import Config
from app.services import job_watch

NOUVEAU = """# Veille du 14 décembre 2026

Sources utilisées : APEC, recherche web

## Offres retenues

### 1. Proxy Product Owner, Wavestone

- **Entreprise** : Wavestone
- **Volet** : PPO / AMOA
- **Verdict** : Postuler aujourd'hui
- **Publiée le** : 13/12

**Fit** : bon.

### 2. Product Owner, Petite Boîte

- **Entreprise** : Petite Boîte
- **Volet** : PO
- **Verdict** : À considérer

**Fit** : moyen.

### 3. AI Builder, Studio

- **Entreprise** : Studio
- **Volet** : Builder IA
- **Verdict** : Postuler aujourd'hui

**Fit** : fort.

## Missions freelance

### 1. Product Owner data, Banque Exemple

- **Client** : Banque Exemple
- **Intermédiaire** : Free-Work
- **Volet** : PPO / AMOA
- **TJM** : 450 €
- **Durée** : 6 mois
- **Lieu** : Paris 9e, deux jours à distance

**Pourquoi toi** : le recueil des besoins.

**La réserve** : il faut un statut.

**Lien** : https://www.free-work.com/fr/tech-it/jobs/exemple

## Offres examinées et écartées

- Consultant AMOA senior, Alten : « 8 ans minimum ».

## Conclusion

Bonne journée.
« Vues : PPO 4, PO 6, IA 3. Retenues : PPO 1, PO 1, IA 1. »
"""

ANCIEN = """# Veille du 1er décembre 2026

## Offres retenues

### 1. Product Owner technique, Ancienne

- **Entreprise** : Ancienne
- **Famille** : A, cadrage technique de produit
- **Verdict** : Postuler aujourd'hui

### 2. Solutions Engineer, Vente

- **Entreprise** : Vente
- **Famille** : B, avant-vente
- **Verdict** : À considérer

## Missions de bénévolat

### 1. Product Owner bénévole

- **Organisation** : Asso, qui aide
- **Thème** : Product Owner
- **Format** : À distance

**Lien** : https://www.jeveuxaider.gouv.fr/missions-benevolat/1

## Conclusion

Calme.
« Vues : A 12, B 3, F 5. Retenues : A 1, B 1. »
"""


class ConfigTest(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"


class VoletsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dossier = Path(tempfile.mkdtemp(prefix="awen-volets-"))
        for jour, texte in (("2026-12-14", NOUVEAU), ("2026-12-01", ANCIEN)):
            d = cls.dossier / "Veille quotidienne" / jour
            d.mkdir(parents=True)
            (d / "Compte rendu.md").write_text(texte, encoding="utf-8")
        ConfigTest.JOB_SEARCH_DIR = str(cls.dossier)
        cls.app = create_app(ConfigTest)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dossier, ignore_errors=True)

    def setUp(self):
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)
        self.client = self.app.test_client()

    # --- lecture ------------------------------------------------------------

    def test_volets_lus(self):
        r = job_watch.parse_report(NOUVEAU, date(2026, 12, 14), "2026-12-14")
        self.assertEqual([o["volet"]["code"] for o in r["offers"]],
                         ["ppo", "po", "ia"])
        self.assertEqual(r["offers"][0]["volet"]["label"], "PPO / AMOA")

    def test_site_de_l_offre(self):
        """Une pastille par site d'emploi (14/12/2026)."""
        def site(liens):
            return job_watch._site(job_watch._actions(liens, ""))
        self.assertEqual(site("Plateforme : https://www.welcometothejungle.com/fr/companies/x/jobs/y"),
                         {"code": "wttj", "label": "Welcome to the Jungle"})
        self.assertEqual(site("Plateforme : https://www.lesjeudis.com/emploi/123")["code"], "jeudis")
        self.assertEqual(site("Plateforme : https://www.licornesociety.com/jobs/abc")["code"], "licorne")
        self.assertEqual(site("Plateforme : https://candidat.francetravail.fr/offres/1")["code"],
                         "francetravail")
        # Le lien de l'annonce passe avant celui de la candidature.
        self.assertEqual(site("Candidature directe : https://jobs.lever.co/x/1\n"
                              "Plateforme : https://www.hellowork.com/fr-fr/emplois/1.html")["code"],
                         "hellowork")
        self.assertEqual(site("Plateforme : https://jobs.ashbyhq.com/x/1"),
                         {"code": "carriere", "label": "Site carrière"})
        self.assertEqual(site("Plateforme : https://careers.exemple.fr/1"),
                         {"code": "autre", "label": "exemple.fr"})
        self.assertIsNone(job_watch._site([]))

    def test_familles_anciennes(self):
        r = job_watch.parse_report(ANCIEN, date(2026, 12, 1), "2026-12-01")
        self.assertEqual(r["offers"][0]["volet"]["code"], "po")
        self.assertIsNone(r["offers"][1]["volet"])
        self.assertEqual(r["offers"][1]["family"]["letter"], "B")

    def test_freelance(self):
        r = job_watch.parse_report(NOUVEAU, date(2026, 12, 14), "2026-12-14")
        self.assertEqual(len(r["freelance"]), 1)
        m = r["freelance"][0]
        self.assertEqual(m["title"], "Product Owner data")
        self.assertEqual(m["org"], "Banque Exemple")
        self.assertEqual(m["via"], "Free-Work")
        self.assertEqual(m["rate"], "450 €")
        self.assertEqual(m["volet"]["code"], "ppo")
        self.assertEqual(m["host"], "free-work.com")
        self.assertEqual(r["missions"], [])

    def test_repartition(self):
        r = job_watch.parse_report(NOUVEAU, date(2026, 12, 14), "2026-12-14")
        self.assertEqual(r["split"]["seen"], {"PPO": 4, "PO": 6, "IA": 3})
        rows = job_watch.split_rows(r["split"])
        self.assertEqual([(x["cls"], x["seen"], x["kept"]) for x in rows],
                         [("ppo", 4, 1), ("po", 6, 1), ("ia", 3, 1)])
        ancien = job_watch.parse_report(ANCIEN, date(2026, 12, 1), "2026-12-01")
        self.assertEqual(job_watch.split_rows(ancien["split"])[0]["cls"], "a")

    def test_totaux_par_volet_d_abord(self):
        reports = job_watch.get_daily_reports()
        totals = job_watch.family_totals(reports)
        self.assertTrue(totals["by_volet"])
        self.assertEqual(totals["days"], 1)
        self.assertEqual(totals["rows"][1]["seen"], 6)

    # --- pages --------------------------------------------------------------

    def test_onglets(self):
        # Depuis le 14/12/2026, la sélection de midi ouvre la page ; les
        # comptes rendus de l'ancienne veille sont dans « Par jour ».
        page = self.client.get("/jobs/?vue=jour").get_data(as_text=True)
        for libelle in ("Sélection", "Par jour", "PPO / AMOA", "Builder IA",
                        "Bénévolat et freelance"):
            self.assertIn(libelle, page)
        self.assertIn("Missions freelance", page)

    def test_onglet_volet(self):
        page = self.client.get("/jobs/?vue=po").get_data(as_text=True)
        # Le volet PO réunit l'offre du jour et l'ancienne famille A.
        self.assertIn("Petite Boîte", page)
        self.assertIn("Ancienne", page)
        self.assertNotIn("Wavestone", page)
        self.assertNotIn("Solutions Engineer", page)

    def test_onglet_engagements(self):
        page = self.client.get("/jobs/?vue=engagements").get_data(as_text=True)
        self.assertIn("Banque Exemple", page)
        self.assertIn("Product Owner bénévole", page)
        self.assertNotIn("Proxy Product Owner", page)

    def test_vue_inconnue(self):
        self.assertEqual(self.client.get("/jobs/?vue=xyz").status_code, 200)


if __name__ == "__main__":
    unittest.main()
