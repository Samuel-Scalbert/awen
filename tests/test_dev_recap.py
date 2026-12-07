"""Les récaps de fin de session Claude Code : /api/dev.

    python -m unittest tests.test_dev_recap
"""
import json
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app import create_app
from app.config import Config
from app.services import dev_recap

CLE = "cle-de-test"


class ConfigTest(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    DEV_API_KEY = CLE


class DevRecapTest(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp(prefix="awen-recaps-"))
        self.addCleanup(shutil.rmtree, self.dossier, ignore_errors=True)
        ConfigTest.DEV_RECAP_DIR = str(self.dossier)
        self.app = create_app(ConfigTest)
        self.client = self.app.test_client()

    def poster(self, corps, cle=CLE):
        return self.client.post("/api/dev/recap", json=corps, headers={"X-API-Key": cle})

    def test_la_cle(self):
        self.assertEqual(self.poster({"project": "awen"}, cle="mauvaise").status_code, 401)
        self.assertEqual(self.client.get("/api/dev/board").status_code, 401)
        self.assertEqual(self.client.get("/api/dev/board?key=" + CLE).status_code, 200)

    def test_sans_cle_configuree_tout_est_ferme(self):
        for valeur in ("", "change-me"):
            self.app.config["DEV_API_KEY"] = valeur
            r = self.client.get("/api/dev/board?key=change-me")
            self.assertEqual(r.status_code, 503, valeur)

    def test_un_recap_puis_le_tableau(self):
        r = self.poster({"project": "awen", "branch": "main", "dirty": 3,
                         "stopped_at": "plafond des levees pousse",
                         "next": ["  tester la collecte   BODACC sur le serveur ", 42, ""],
                         "blockers": [], "inconnu": "ignore"})
        self.assertEqual(r.status_code, 201)
        recap = r.get_json()
        self.assertEqual(recap["next"], ["tester la collecte BODACC sur le serveur"])
        self.assertNotIn("inconnu", recap)
        self.assertTrue((self.dossier / "awen.json").exists())
        tableau = self.client.get("/api/dev/board?key=" + CLE).get_data(as_text=True)
        self.assertTrue(tableau.startswith("awen · main · 3 fich."))
        self.assertIn("-> tester la collecte BODACC", tableau)
        self.assertTrue(all(len(l) <= 34 for l in tableau.splitlines()))
        # Un second récap du même projet écrase le premier.
        self.poster({"project": "awen", "next": []})
        self.assertEqual(len(self.client.get("/api/dev/recaps?key=" + CLE).get_json()), 1)
        self.assertIn("rien en cours", self.client.get("/api/dev/board?key=" + CLE).get_data(as_text=True))

    def test_un_nom_de_projet_qui_sortirait_du_dossier(self):
        for nom in ("../evil", "a/b", "", None, "x" * 65):
            self.assertEqual(self.poster({"project": nom}).status_code, 422, nom)
        self.assertEqual(list(self.dossier.iterdir()), [])

    def test_perime_et_fichier_casse(self):
        vieux = (datetime.now(timezone.utc) - timedelta(days=20)).isoformat()
        (self.dossier / "asvp.json").write_text(json.dumps({"project": "asvp", "updated": vieux}), encoding="utf-8")
        (self.dossier / "casse.json").write_text("{pas du json", encoding="utf-8")
        with self.app.app_context():
            recaps = dev_recap.load_recaps()
        self.assertEqual([r["project"] for r in recaps], ["asvp"])
        self.assertTrue(recaps[0]["stale"])
        self.assertIn("asvp · perime", self.client.get("/api/dev/board?key=" + CLE).get_data(as_text=True))

    def test_les_taches_reviennent_a_la_ligne(self):
        self.poster({"project": "awen", "branch": "main",
                     "next": ["Mettre a jour le clone de septembre avant de toucher aux hooks"],
                     "blockers": ["Coach et pesees : " + "tres long " * 20]})
        tableau = self.client.get("/api/dev/board?key=" + CLE).get_data(as_text=True)
        lignes = tableau.splitlines()
        self.assertTrue(all(len(l) <= 34 for l in lignes), lignes)
        # La tâche se lit en entier, ses suites alignées sous le texte.
        self.assertEqual(lignes[1:4], ["  -> Mettre a jour le clone de",
                                       "     septembre avant de toucher",
                                       "     aux hooks"])
        # Un point trop long s'arrête à trois lignes.
        blocage = [l for l in lignes if l.startswith("  !! ")]
        self.assertEqual(len(lignes[lignes.index(blocage[0]):]), 3)
        self.assertTrue(lignes[-1].endswith(".."))

    def test_la_largeur(self):
        self.poster({"project": "awen", "next": ["Mettre a jour le clone de septembre avant de toucher aux hooks"]})
        large = self.client.get("/api/dev/board?largeur=80&key=" + CLE).get_data(as_text=True)
        self.assertIn("  -> Mettre a jour le clone de septembre avant de toucher aux hooks", large)
        etroit = self.client.get("/api/dev/board?largeur=5&key=" + CLE).get_data(as_text=True)
        self.assertTrue(all(len(l) <= 20 for l in etroit.splitlines()))      # ramené au minimum
        self.assertEqual(self.client.get("/api/dev/board?largeur=abc&key=" + CLE).status_code, 200)

    def test_un_seul_projet(self):
        for nom in ("awen", "ASVP_STATOR", "Keychain_Manon"):
            self.poster({"project": nom, "next": [f"suite de {nom}"]})
        tableau = self.client.get("/api/dev/board?projet=keychain_manon&key=" + CLE).get_data(as_text=True)
        self.assertTrue(tableau.startswith("Keychain_Manon"))
        self.assertIn("suite de Keychain_Manon", tableau)
        self.assertNotIn("awen", tableau)
        self.assertNotIn("ASVP", tableau)
        inconnu = self.client.get("/api/dev/board?projet=autre&key=" + CLE).get_data(as_text=True)
        self.assertEqual(inconnu, "Pas de recap pour autre.")
        # Sans projet, ou projet vide : tous.
        for url in ("/api/dev/board?key=", "/api/dev/board?projet=&key="):
            tous = self.client.get(url + CLE).get_data(as_text=True)
            self.assertTrue(all(n in tous for n in ("awen", "ASVP_STATOR", "Keychain_Manon")))

    def test_la_carte_html(self):
        self.poster({"project": "awen", "branch": "main", "dirty": 2,
                     "next": ["Relancer <install> pour les deux autres projets"],
                     "blockers": ["Verifier le bilan de dimanche"]})
        self.poster({"project": "ASVP_STATOR", "next": ["autre chose"]})
        self.assertEqual(self.client.get("/api/dev/carte?projet=awen").status_code, 401)
        r = self.client.get("/api/dev/carte?projet=AWEN&key=" + CLE)
        self.assertEqual(r.status_code, 200)
        page = r.get_data(as_text=True)
        self.assertIn("<h1>awen</h1>", page)
        self.assertIn("2 fich. modifiés", page)
        self.assertIn("Relancer &lt;install&gt;", page)          # échappé
        self.assertIn("Verifier le bilan de dimanche", page)
        self.assertIn("instant", page)
        self.assertNotIn("ASVP_STATOR", page)
        self.assertIn("Pas de récap pour autre", self.client.get("/api/dev/carte?projet=autre&key=" + CLE).get_data(as_text=True))
        tous = self.client.get("/api/dev/carte?key=" + CLE).get_data(as_text=True)
        self.assertEqual(tous.count('<section class="projet'), 2)

    def test_aucun_recap(self):
        self.assertIn("Aucun recap", self.client.get("/api/dev/board?key=" + CLE).get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()

    # --- Le fil des avancées et la page Projets ---

    def test_le_fil_garde_chaque_session_et_l_objectif(self):
        self.poster({"project": "awen", "objectif": "Un assistant perso sur le LAN",
                     "avancee": "Le coach fait son bilan à la demande",
                     "done": ["Bilan déclenché par un bouton"], "next": ["Tester un vrai appel"]})
        # Renvoyé tel quel (envoi en attente côté PC) : pas de doublon.
        self.poster({"project": "awen", "objectif": "Un assistant perso sur le LAN",
                     "avancee": "Le coach fait son bilan à la demande",
                     "done": ["Bilan déclenché par un bouton"], "next": ["Tester un vrai appel"]})
        # Une session qui ne redit pas l'objectif le garde.
        r = self.poster({"project": "awen", "avancee": "Awen suit les projets de dev",
                         "done": ["Page Projets"]})
        self.assertEqual(r.get_json()["objectif"], "Un assistant perso sur le LAN")
        with self.app.app_context():
            fil = dev_recap.read_history("awen")
        self.assertEqual([e["avancee"] for e in fil],
                         ["Awen suit les projets de dev", "Le coach fait son bilan à la demande"])

    def test_un_recap_sans_contenu_n_entre_pas_dans_le_fil(self):
        self.poster({"project": "awen", "next": ["x"]})
        with self.app.app_context():
            self.assertEqual(dev_recap.read_history("awen"), [])
            self.assertEqual(dev_recap.read_history("../evil"), [])

    def test_les_pages(self):
        self.assertIn("Aucun récap", self.client.get("/projets/").get_data(as_text=True))
        self.poster({"project": "ASVP_STATOR", "objectif": "Un stator qui tourne",
                     "avancee": "Le bobinage est validé", "done": ["Bobinage"],
                     "blockers": ["Fournisseur des aimants muet"]})
        page = self.client.get("/projets/").get_data(as_text=True)
        self.assertIn("Le bobinage est validé", page)
        self.assertIn("Fournisseur des aimants muet", page)
        detail = self.client.get("/projets/asvp_stator")
        self.assertEqual(detail.status_code, 200)
        self.assertIn("Un stator qui tourne", detail.get_data(as_text=True))
        self.assertEqual(self.client.get("/projets/inconnu").status_code, 404)
        # L'accueil les montre aussi, sans clé.
        self.assertIn("Le bobinage est validé", self.client.get("/").get_data(as_text=True))

    def test_corriger_depuis_awen_se_voit_sur_phonebox(self):
        self.poster({"project": "awen", "avancee": "Commit de deux fichiers",
                     "done": ["Modifie coach.js"], "next": ["Pousser"]})
        avant = self.client.get("/api/dev/recaps?projet=awen&key=" + CLE).get_json()[0]
        r = self.client.post("/projets/awen/modifier", data={
            "objectif": "Un assistant perso", "avancee": "Le coach fait son bilan à la demande",
            "stopped_at": "Bilan en ligne", "done": "Bilan par bouton\n\n",
            "next": "Tester un vrai appel\nPoser des GIF", "blockers": ""})
        self.assertEqual(r.status_code, 302)
        apres = self.client.get("/api/dev/recaps?projet=awen&key=" + CLE).get_json()[0]
        self.assertEqual(apres["next"], ["Tester un vrai appel", "Poser des GIF"])
        self.assertEqual(apres["updated"], avant["updated"])  # pas plus frais pour autant
        self.assertIn("edited", apres)
        # PhoneBox : le widget texte et la carte HTML relisent le même fichier.
        board = self.client.get("/api/dev/board?projet=awen&key=" + CLE).get_data(as_text=True)
        self.assertIn("Tester un vrai appel", board)
        carte = self.client.get("/api/dev/carte?projet=awen&key=" + CLE).get_data(as_text=True)
        self.assertIn("Poser des GIF", carte)
        self.assertIn("Le coach fait son bilan à la demande", carte)  # l'avancée en tête
        # L'entrée du fil de la même session suit.
        with self.app.app_context():
            fil = dev_recap.read_history("awen")
        self.assertEqual(fil[0]["avancee"], "Le coach fait son bilan à la demande")
        self.assertEqual(fil[0]["done"], ["Bilan par bouton"])

    def test_corriger_et_retirer_une_entree_du_fil(self):
        self.poster({"project": "awen", "avancee": "Première", "done": ["a"]})
        self.poster({"project": "awen", "avancee": "Seconde", "done": ["b"]})
        with self.app.app_context():
            ancienne, recente = dev_recap.read_history("awen")[::-1]
        self.client.post("/projets/awen/fil", data={"updated": ancienne["updated"],
                                                    "avancee": "Première, reformulée", "done": "x\ny"})
        with self.app.app_context():
            fil = dev_recap.read_history("awen")
        self.assertIn("Première, reformulée", [e["avancee"] for e in fil])
        self.client.post("/projets/awen/fil", data={"updated": recente["updated"], "action": "supprimer"})
        self.assertEqual(self.client.get("/projets/inconnu/modifier").status_code, 404)
