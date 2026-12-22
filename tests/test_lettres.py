"""Les lettres de motivation écrites avec Claude, sans appeler Claude.

    python -m unittest tests.test_lettres

Le client Anthropic est remplacé par un faux qui enregistre ce qu'on lui
envoie et répond ce que le test lui dicte : on vérifie la requête (modèle,
repli, sortie structurée, cache, contexte) et ce que l'app fait de la
réponse, jusqu'au PDF et aux leçons. La génération, qui tourne en
arrière-plan dans l'app, est ici exécutée sur place.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from app import create_app
from app.config import Config
from app.models import CoverLetter, LetterLesson, QuestionsCandidature, db
from app.services import lettres

VRAI_CLIENT = lettres._client

FICHE = """# Fiche profil : Samuel Scalbert

### Les histoires à raconter
- INRIA : suite de trois logiciels SOFTware-Viz/Hub/Sync, du cadrage à la mise en production.

### Les formulations à corriger
- Ne pas écrire « passionné de data ».
"""

CV = """<html><head><style>body{color:red}</style></head><body>
<h1>Samuel Scalbert</h1><p>Product Owner technique</p>
<ul><li>INRIA &amp; Software Heritage</li><li>Python, SQL</li></ul></body></html>"""

INSTRUCTIONS = """# Instructions

### 7. Le CV
Rien ici.

### 8. Lettres de motivation : uniquement sur demande
- Chaque lettre contient un élément concret de l'entreprise et une histoire vérifiée.

### 9. Écriture du compte rendu
Rien ici non plus.
"""

GABARIT = """# Modèle de lettre

---

Samuel Scalbert
56 boulevard de Port-Royal 75005
0600000000 - adresse@exemple.fr

[Date] - Paris
"""

ENVOYEE = """# Exemple SA, Data Analyst

- Date : 01/10/2026

---

Samuel Scalbert

Madame, Monsieur,

Très enthousiaste à l'idée de rejoindre Exemple SA en tant que Data Analyst.
"""


class ConfigTest(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    ANTHROPIC_API_KEY = "cle-de-test"
    LETTRE_MODEL = "claude-opus-5-6"
    LETTRE_EFFORT = "high"
    # Sans jeton d'abonnement, le moteur est l'API ; un jeton présent dans
    # l'environnement de la machine ne doit pas changer le test.
    CLAUDE_CODE_OAUTH_TOKEN = ""
    LETTRE_MOTEUR = "auto"


def reponse(data, stop="end_turn"):
    """Ce que renvoie client.beta.messages.create : une réflexion, puis le JSON."""
    return SimpleNamespace(
        content=[SimpleNamespace(type="thinking", thinking=""),
                 SimpleNamespace(type="text", text=json.dumps(data))],
        stop_reason=stop, model="claude-opus-5-6",
        usage=SimpleNamespace(input_tokens=1200, output_tokens=900,
                              cache_read_input_tokens=9000,
                              cache_creation_input_tokens=0))


LETTRE = {
    "entreprise": "Yavin",
    "poste": "Product Owner Core",
    "destinataire": ["À l'attention de l'équipe recrutement", "Yavin", "Paris"],
    "objet": "Candidature au poste de Product Owner Core",
    "salutation": "Madame, Monsieur,",
    "paragraphes": [
        "Très enthousiaste à l'idée de rejoindre Yavin — en tant que Product Owner Core, je veux mettre à profit mon double profil.",
        "Ce qui m'attire chez Yavin, c'est le paiement simple pour les commerçants.",
        "À l'INRIA, j'ai porté la suite SOFTware-Viz/Hub/Sync du cadrage à la production.",
        "Je n'ai pas encore travaillé dans le paiement : j'apprendrai vite le domaine.",
        "Je vous remercie de l'attention portée à ma candidature.",
    ],
    "notes": "Élément concret : le paiement des commerçants (offre).\nÀ vérifier : la ville.",
}


class FauxClaude:
    def __init__(self):
        self.appels = []
        self.reponses = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.appels.append(kwargs)
        return self.reponses.pop(0)


class LettresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dossier = Path(tempfile.mkdtemp(prefix="awen-lettres-"))
        (cls.dossier / "Lettres de motivation").mkdir()
        (cls.dossier / "Fiche profil - Samuel Scalbert.md").write_text(FICHE, encoding="utf-8")
        (cls.dossier / "_CV ATS (source modifiable).html").write_text(CV, encoding="utf-8")
        (cls.dossier / "_Instructions veille PO (tache quotidienne).md").write_text(
            INSTRUCTIONS, encoding="utf-8")
        (cls.dossier / "Lettres de motivation" / "_Modele de lettre (template).md").write_text(
            GABARIT, encoding="utf-8")
        (cls.dossier / "Lettres de motivation" / "Exemple SA - Data Analyst.md").write_text(
            ENVOYEE, encoding="utf-8")
        ConfigTest.JOB_SEARCH_DIR = str(cls.dossier)
        cls.app = create_app(ConfigTest)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dossier, ignore_errors=True)

    def setUp(self):
        self.ctx = self.app.app_context()
        self.ctx.push()
        LetterLesson.query.delete()
        CoverLetter.query.delete()
        db.session.commit()
        self.claude = FauxClaude()
        self.addCleanup(self.ctx.pop)
        for nom, faux in (("_client", lambda: self.claude),
                          ("lancer", lambda f, i: f(i))):
            p = mock.patch.object(lettres, nom, faux)
            p.start()
            self.addCleanup(p.stop)
        self.client = self.app.test_client()

    def _ecrire(self, priorites="Citer SOFTware-Viz.", data=LETTRE):
        self.claude.reponses.append(reponse(data))
        r = self.client.post("/jobs/lettres/nouvelle", data={
            "offre": "Yavin recrute un Product Owner Core pour son terminal de paiement.",
            "priorites": priorites})
        self.assertEqual(r.status_code, 302)
        lettre_id = int(r.headers["Location"].rstrip("/").rsplit("/", 1)[-1])
        return db.session.get(CoverLetter, lettre_id)

    # --- la requête -----------------------------------------------------------

    def test_la_requete_suit_les_regles_de_l_api(self):
        l = self._ecrire()
        self.assertEqual(l.etat, "prete", l.erreur)
        appel = self.claude.appels[0]
        self.assertEqual(appel["model"], "claude-opus-5-6")
        self.assertEqual(appel["betas"], ["server-side-fallback-2026-07-01"])
        self.assertEqual(appel["fallbacks"], "default")
        self.assertEqual(appel["output_config"]["effort"], "high")
        fmt = appel["output_config"]["format"]
        self.assertEqual(fmt["type"], "json_schema")
        self.assertFalse(fmt["schema"]["additionalProperties"])
        self.assertNotIn("thinking", appel)       # toujours actif sur Opus 5.6
        systeme = appel["system"][0]
        self.assertEqual(systeme["cache_control"], {"type": "ephemeral"})

    def test_le_contexte_vient_du_projet(self):
        self._ecrire()
        systeme = self.claude.appels[0]["system"][0]["text"]
        self.assertIn("SOFTware-Viz/Hub/Sync", systeme)        # fiche profil
        self.assertIn("passionné de data", systeme)            # formulations à corriger
        self.assertIn("INRIA & Software Heritage", systeme)    # CV, balises retirées
        self.assertNotIn("color:red", systeme)
        self.assertIn("élément concret de l'entreprise", systeme)   # section 8
        self.assertNotIn("Écriture du compte rendu", systeme)       # pas la 9
        self.assertIn("Très enthousiaste à l'idée de rejoindre Exemple SA", systeme)
        demande = self.claude.appels[0]["messages"][0]["content"]
        self.assertIn("terminal de paiement", demande)
        self.assertIn("Citer SOFTware-Viz.", demande)

    def test_la_reponse_remplit_la_lettre(self):
        l = self._ecrire()
        self.assertEqual(l.entreprise, "Yavin")
        self.assertEqual(l.destinataire.splitlines()[1], "Yavin")
        self.assertEqual(len(l.corps.split("\n\n")), 5)
        self.assertNotIn("—", l.corps)                    # tiret long retiré
        self.assertIn("Yavin, en tant que", l.corps)
        self.assertTrue(l.expediteur.startswith("Samuel Scalbert"))
        self.assertRegex(l.date_ligne, r"^\d\d/\d\d/\d{4} - Paris$")
        self.assertEqual(json.loads(l.brouillon)["corps"], l.corps)
        self.assertEqual((l.jetons_entree, l.jetons_sortie), (10200, 900))

    # --- les échecs -------------------------------------------------------------

    def test_sans_cle(self):
        self.app.config["ANTHROPIC_API_KEY"] = ""
        try:
            # Le vrai _client, cette fois : c'est lui qui refuse.
            with mock.patch.object(lettres, "_client", VRAI_CLIENT):
                l = self._ecrire_sans_reponse()
                page = self.client.get("/jobs/lettres").get_data(as_text=True)
        finally:
            self.app.config["ANTHROPIC_API_KEY"] = "cle-de-test"
        self.assertEqual(l.etat, "erreur")
        self.assertIn("ANTHROPIC_API_KEY", l.erreur)
        self.assertIn("ANTHROPIC_API_KEY", page)          # prévenu avant de cliquer

    def _ecrire_sans_reponse(self):
        r = self.client.post("/jobs/lettres/nouvelle", data={"offre": "Une offre."})
        return db.session.get(CoverLetter,
                              int(r.headers["Location"].rsplit("/", 1)[-1]))

    def test_refus(self):
        self.claude.reponses.append(reponse({}, stop="refusal"))
        l = self._ecrire_sans_reponse()
        self.assertEqual(l.etat, "erreur")
        self.assertIn("refusé", l.erreur)

    def test_sortie_hors_schema_redemandee_une_fois(self):
        # Opus 5.6 peut finir sans suivre le schéma : la réponse est jetée,
        # la même requête repart, et la lettre arrive au second essai.
        self.claude.reponses.append(reponse({"debut": "inachev"},
                                            stop="schema_enforcement_failed"))
        l = self._ecrire()
        self.assertEqual(l.etat, "prete", l.erreur)
        self.assertEqual(len(self.claude.appels), 2)
        self.assertEqual(l.entreprise, "Yavin")

    def test_sortie_hors_schema_deux_fois(self):
        for _ in range(2):
            self.claude.reponses.append(reponse({}, stop="schema_enforcement_failed"))
        l = self._ecrire_sans_reponse()
        self.assertEqual(l.etat, "erreur")
        self.assertIn("bon format", l.erreur)
        self.assertEqual(len(self.claude.appels), 2)

    def test_le_json_vient_du_dernier_bloc_de_texte(self):
        r = reponse(LETTRE)
        r.content.insert(1, SimpleNamespace(type="text", text='{"entreprise": "Ya'))
        self.claude.reponses.append(r)
        l = self._ecrire_sans_reponse()
        self.assertEqual(l.etat, "prete", l.erreur)
        self.assertEqual(l.entreprise, "Yavin")

    def test_fiche_profil_absente(self):
        fiche = self.dossier / "Fiche profil - Samuel Scalbert.md"
        fiche.rename(fiche.with_suffix(".bak"))
        try:
            l = self._ecrire_sans_reponse()
        finally:
            fiche.with_suffix(".bak").rename(fiche)
        self.assertEqual(l.etat, "erreur")
        self.assertIn("fiche profil", l.erreur)
        self.assertEqual(self.claude.appels, [])      # rien n'est parti

    def test_generation_perdue_au_redemarrage(self):
        recente = CoverLetter(etat="generation")
        perdue = CoverLetter(etat="generation",
                             updated_at=datetime.now() - timedelta(minutes=30))
        db.session.add_all([recente, perdue])
        db.session.commit()
        etat = self.client.get("/jobs/lettres/{}/etat".format(perdue.id)).get_json()
        self.assertEqual(etat["etat"], "erreur")
        self.assertIn("relance", etat["erreur"])
        etat = self.client.get("/jobs/lettres/{}/etat".format(recente.id)).get_json()
        self.assertEqual(etat["etat"], "generation")

    # --- l'éditeur et le PDF -----------------------------------------------------

    # --- avec l'abonnement : Claude Code ----------------------------------------

    def claude_code(self, sortie=None, code=0, stderr=""):
        """Remplace Claude Code par un faux qui note sa commande, son
        environnement, son entrée et son message système, puis répond."""
        vu = {}

        def faux_run(cmd, **kw):
            vu.update(cmd=cmd, env=kw["env"], input=kw["input"], cwd=kw["cwd"])
            fichier = cmd[cmd.index("--system-prompt-file") + 1]
            vu["systeme"] = Path(fichier).read_text(encoding="utf-8")
            corps = sortie if sortie is not None else {
                "type": "result", "subtype": "success", "is_error": False,
                "structured_output": LETTRE, "result": json.dumps(LETTRE),
                "usage": {"input_tokens": 3, "output_tokens": 800,
                          "cache_read_input_tokens": 0,
                          "cache_creation_input_tokens": 12000},
                "modelUsage": {"claude-haiku-5-5": {"outputTokens": 40},
                               "claude-opus-5-5": {"outputTokens": 800}}}
            stdout = json.dumps(corps) if isinstance(corps, dict) else corps
            return subprocess.CompletedProcess(cmd, code, stdout=stdout, stderr=stderr)

        self.app.config.update(CLAUDE_CODE_OAUTH_TOKEN="jeton-de-test")
        self.addCleanup(self.app.config.update, CLAUDE_CODE_OAUTH_TOKEN="")
        p = mock.patch.object(lettres.subprocess, "run", faux_run)
        p.start()
        self.addCleanup(p.stop)
        return vu

    def test_abonnement_par_claude_code(self):
        vu = self.claude_code()
        # Une clé d'API dans l'environnement serait facturée : elle doit rester
        # hors de portée de Claude Code.
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "cle-qui-facturerait"}):
            l = self._ecrire_sans_reponse()
        self.assertEqual(l.etat, "prete", l.erreur)
        self.assertEqual(self.claude.appels, [])                # pas d'API
        cmd = vu["cmd"]
        self.assertEqual(cmd[:2], ["claude", "-p"])
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")       # aucun outil
        # Rien de la configuration du compte : ses connecteurs pesaient
        # 50 000 jetons par lettre.
        self.assertIn("--strict-mcp-config", cmd)
        self.assertIn("--disable-slash-commands", cmd)
        self.assertEqual(cmd[cmd.index("--setting-sources") + 1], "")
        # La lettre demande « high » ; l'abonnement plafonne à « medium ».
        self.assertEqual(cmd[cmd.index("--effort") + 1], "medium")
        self.assertEqual(cmd[cmd.index("--output-format") + 1], "stream-json")
        self.assertFalse(json.loads(cmd[cmd.index("--json-schema") + 1])["additionalProperties"])
        self.assertNotIn("ANTHROPIC_API_KEY", vu["env"])
        self.assertEqual(vu["env"]["CLAUDE_CODE_OAUTH_TOKEN"], "jeton-de-test")
        self.assertIn("# Lettre de motivation de Samuel Scalbert", vu["systeme"])  # le skill
        self.assertNotIn("name: lettre-motivation", vu["systeme"])                   # sans en-tête
        self.assertIn("SOFTware-Viz/Hub/Sync", vu["systeme"])                         # la fiche
        self.assertIn("Une offre.", vu["input"])
        self.assertEqual(l.entreprise, "Yavin")
        self.assertEqual((l.modele, l.jetons_entree, l.jetons_sortie),
                         ("claude-opus-5-5", 12003, 800))
        self.assertNotIn("--model", cmd)          # LETTRE_MODEL_ABONNEMENT vide
        page = self.client.get("/jobs/lettres").get_data(as_text=True)
        self.assertIn("avec ton abonnement", page)

    def test_abonnement_modele_demande_par_l_appel(self):
        # Le tri des offres demande Sonnet pour ses lots, au-dessus du
        # modèle des lettres réglé dans le .env.
        vu = self.claude_code()
        self.app.config["LETTRE_MODEL_ABONNEMENT"] = "opus"
        self.addCleanup(self.app.config.update, LETTRE_MODEL_ABONNEMENT="")
        lettres._appel("système", "demande", {"type": "object"}, "medium",
                       modele="claude-sonnet-5-6")
        self.assertEqual(vu["cmd"][vu["cmd"].index("--model") + 1], "claude-sonnet-5-6")
        lettres._appel("système", "demande", {"type": "object"}, "medium")
        self.assertEqual(vu["cmd"][vu["cmd"].index("--model") + 1], "opus")

    def test_abonnement_a_sa_limite(self):
        self.claude_code(sortie={"type": "result", "subtype": "success", "is_error": True,
                                 "result": "Claude AI usage limit reached|1760900000"})
        l = self._ecrire_sans_reponse()
        self.assertEqual(l.etat, "erreur")
        self.assertIn("limite d'utilisation", l.erreur)

    def test_abonnement_jeton_refuse(self):
        self.claude_code(sortie="", code=1,
                         stderr="API Error: 401 OAuth token has expired")
        l = self._ecrire_sans_reponse()
        self.assertEqual(l.etat, "erreur")
        self.assertIn("claude setup-token", l.erreur)

    def test_les_exemples_sont_les_lettres_qui_ont_marche(self):
        lettres_dir = self.dossier / "Lettres de motivation"
        autre = lettres_dir / "Autre SAS - Product Owner.md"
        autre.write_text("# Autre SAS\n\n---\n\nLettre d'Autre SAS, la plus récente.\n",
                         encoding="utf-8")
        suivi = self.dossier / "Suivi des candidatures.md"
        suivi.write_text(
            "| # | Entreprise | Poste | Date lettre | Langue | Notes |\n"
            "|---|---|---|---|---|---|\n"
            "| 1 | Autre SAS | Product Owner | 15/10/2026 | FR | |\n"
            "| 2 | Exemple SA (Paris) | Data Analyst | 01/10/2026 | FR | **ENTRETIEN obtenu** |\n",
            encoding="utf-8")
        self.addCleanup(autre.unlink)
        self.addCleanup(suivi.unlink)
        self._ecrire()
        systeme = self.claude.appels[0]["system"][0]["text"]
        self.assertIn("rejoindre Exemple SA", systeme)        # a obtenu un entretien
        self.assertNotIn("Lettre d'Autre SAS", systeme)       # plus récente, sans suite

    def test_le_skill(self):
        texte = lettres.SKILL.read_text(encoding="utf-8")
        self.assertTrue(texte.startswith("---\nname: lettre-motivation\ndescription: "))
        corps = lettres.consignes()
        self.assertTrue(corps.startswith("# Lettre de motivation de Samuel Scalbert"))
        self.assertNotIn("—", texte)

    def test_telecharger_le_md(self):
        l = self._ecrire()
        r = self.client.get("/jobs/lettres/{}/md".format(l.id))
        self.assertEqual(r.mimetype, "text/markdown")
        self.assertIn("Yavin - Product Owner Core.md", r.headers["Content-Disposition"])
        texte = r.get_data(as_text=True)
        self.assertTrue(texte.startswith("# Yavin, Product Owner Core\n"))
        self.assertIn("\n---\n", texte)
        self.assertIn("Objet : Candidature au poste de Product Owner Core", texte)
        self.assertNotIn("—", texte)
        self.assertTrue(texte.rstrip().endswith(l.expediteur.splitlines()[0]))

    def test_pages(self):
        l = self._ecrire()
        for url in ("/jobs/lettres", "/jobs/lettres/{}".format(l.id),
                    "/jobs/lettres/{}/etat".format(l.id)):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        page = self.client.get("/jobs/lettres/{}".format(l.id)).get_data(as_text=True)
        self.assertIn("Générer et télécharger le PDF", page)
        self.assertIn("Élément concret", page)

    def test_enregistrer(self):
        l = self._ecrire()
        r = self.client.post("/jobs/lettres/{}/enregistrer".format(l.id),
                             json={"objet": "Candidature : Product Owner Core"})
        self.assertTrue(r.get_json()["ok"])
        self.assertEqual(db.session.get(CoverLetter, l.id).objet,
                         "Candidature : Product Owner Core")

    def test_l_objet_reste_sur_une_ligne(self):
        """Il s'écrit dans une zone qui passe à la ligne sur téléphone ; un
        retour à la ligne collé n'entre pas dans le PDF."""
        l = self._ecrire()
        self.client.post("/jobs/lettres/{}/enregistrer".format(l.id),
                         json={"objet": "Candidature :\r\n Product Owner Core\n",
                               "corps": "Un.\n\nDeux."})
        l = db.session.get(CoverLetter, l.id)
        self.assertEqual(l.objet, "Candidature : Product Owner Core")
        self.assertEqual(l.corps, "Un.\n\nDeux.")

    def test_la_lettre_en_preparation_se_retrouve(self):
        """Commencée sur le PC, reprise depuis le téléphone : elle passe
        avant le formulaire, et l'offre d'où elle vient y mène."""
        l = self._ecrire()
        l.offre_ref = "2026-10-20#2"
        db.session.commit()
        page = self.client.get("/jobs/lettres").get_data(as_text=True)
        self.assertLess(page.index("En préparation"), page.index("Nouvelle lettre"))
        self.assertIn("/jobs/lettres/{}".format(l.id), page)
        # On revient par l'offre : la page propose de reprendre la lettre.
        page = self.client.get("/jobs/lettres?offre=2026-10-20%232").get_data(as_text=True)
        self.assertIn("Tu as déjà une lettre pour cette offre", page)
        # Une fois le PDF téléchargé, elle quitte « En préparation ».
        l.exportee_le = datetime(2026, 10, 20, 18, 0)
        db.session.commit()
        page = self.client.get("/jobs/lettres").get_data(as_text=True)
        self.assertNotIn("En préparation", page)
        self.assertIn("PDF déjà téléchargés", page)

    def _champs(self, l, **changes):
        d = {k: getattr(l, k) for k in ("expediteur", "date_ligne", "destinataire",
                                        "objet", "salutation", "corps", "entreprise")}
        d.update(changes)
        return d

    def test_pdf_une_page_sans_metadonnee(self):
        l = self._ecrire()
        r = self.client.post("/jobs/lettres/{}/pdf".format(l.id), data=self._champs(l))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, "application/pdf")
        self.assertIn("Yavin - Lettre de motivation.pdf",
                      r.headers["Content-Disposition"])
        pdf = r.data
        self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", pdf)), 1)
        for mouchard in (b"ReportLab", b"anonymous", b"CreationDate", b"ModDate",
                         b"/Producer", b"/Author"):
            self.assertNotIn(mouchard, pdf)
        self.assertIsNotNone(db.session.get(CoverLetter, l.id).exportee_le)

        # Les signatures sont effacées sans décaler le fichier : chaque entrée
        # de la table xref pointe toujours sur son objet.
        xref = int(re.search(rb"startxref\s+(\d+)", pdf).group(1))
        self.assertTrue(pdf[xref:].startswith(b"xref"))
        lignes = pdf[xref:].split(b"\n")
        for numero, ligne in enumerate(lignes[3:3 + int(lignes[1].split()[1]) - 1], 1):
            position = int(ligne.split()[0])
            self.assertTrue(pdf[position:].startswith(b"%d 0 obj" % numero), numero)

    def test_trop_long(self):
        l = self._ecrire()
        long = "\n\n".join(["Un paragraphe bien rempli " * 30] * 6)
        r = self.client.post("/jobs/lettres/{}/pdf".format(l.id),
                             data=self._champs(l, corps=long))
        self.assertEqual(r.status_code, 422)
        self.assertIn("dépasse une page", r.get_json()["erreur"])
        # La correction est gardée même si le PDF n'a pas pu se faire.
        self.assertEqual(db.session.get(CoverLetter, l.id).corps, long)

    # --- apprendre ---------------------------------------------------------------

    def test_les_corrections_deviennent_des_lecons(self):
        l = self._ecrire()
        corrige = l.corps.replace("j'apprendrai vite le domaine",
                                  "j'ai lu leur documentation d'API et monté un prototype")
        corrige = corrige.replace("Très enthousiaste à l'idée de rejoindre Yavin, en tant que",
                                  "Je candidate chez Yavin comme")
        self.claude.reponses.append(reponse({"lecons": [
            "Remplace les promesses d'apprentissage par une preuve déjà faite.",
            "Ouvre sans formule d'enthousiasme — entre directement dans le sujet."]}))
        r = self.client.post("/jobs/lettres/{}/pdf".format(l.id),
                             data=self._champs(l, corps=corrige))
        self.assertEqual(r.status_code, 200)
        lecons = LetterLesson.query.order_by(LetterLesson.id).all()
        self.assertEqual(len(lecons), 2)
        self.assertNotIn("—", lecons[1].texte)
        appel = self.claude.appels[1]
        self.assertEqual(appel["output_config"]["effort"], "medium")
        self.assertIn("monté un prototype", appel["messages"][0]["content"])

        # Le même export une seconde fois ne repaie pas l'analyse.
        self.client.post("/jobs/lettres/{}/pdf".format(l.id),
                         data=self._champs(l, corps=corrige))
        self.assertEqual(len(self.claude.appels), 2)

        # La lettre suivante reçoit les leçons et la correction elle-même.
        self._ecrire()
        demande = self.claude.appels[2]["messages"][0]["content"]
        self.assertIn("Remplace les promesses d'apprentissage", demande)
        self.assertIn("<envoye_par_samuel>", demande)
        self.assertIn("monté un prototype", demande)

    def test_une_coquille_ne_coute_pas_d_analyse(self):
        l = self._ecrire()
        r = self.client.post("/jobs/lettres/{}/pdf".format(l.id),
                             data=self._champs(l, corps=l.corps.replace("vite", "vite.")))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(self.claude.appels), 1)

    def test_gerer_les_lecons(self):
        lecon = LetterLesson(texte="Une règle.")
        db.session.add(lecon)
        db.session.commit()
        self.client.post("/jobs/lettres/lecons/{}".format(lecon.id),
                         data={"action": "basculer"})
        self.assertFalse(db.session.get(LetterLesson, lecon.id).active)
        self.client.post("/jobs/lettres/lecons/{}".format(lecon.id),
                         data={"action": "supprimer"})
        self.assertIsNone(db.session.get(LetterLesson, lecon.id))

    def test_lettre_en_anglais(self):
        self.claude.reponses.append(reponse(dict(
            LETTRE, objet="Application for the Product Owner Core position",
            salutation="")))
        r = self.client.post("/jobs/lettres/nouvelle", data={
            "offre": "Yavin is hiring a Product Owner.", "langue": "en"})
        l = db.session.get(CoverLetter, int(r.headers["Location"].rsplit("/", 1)[-1]))
        self.assertEqual((l.langue, l.etat), ("en", "prete"), l.erreur)
        self.assertIn("<langue>anglais</langue>", str(self.claude.appels[0]["messages"]))
        self.assertTrue(l.date_ligne.startswith("Paris, "))
        self.assertEqual(l.salutation, "Dear Hiring Manager,")
        self.assertIn("Subject: Application", lettres.markdown(l))
        self.assertEqual(lettres.nom_fichier(l), "Yavin - Cover letter.pdf")
        page = self.client.get("/jobs/lettres/{}".format(l.id)).get_data(as_text=True)
        self.assertIn("<span>Subject</span>", page)
        # Une version en français de la même offre, depuis l'éditeur.
        self.claude.reponses.append(reponse(LETTRE))
        r = self.client.post("/jobs/lettres/{}/regenerer".format(l.id),
                             data={"priorites": "", "langue": "fr"})
        fr = db.session.get(CoverLetter, int(r.headers["Location"].rsplit("/", 1)[-1]))
        self.assertEqual(fr.langue, "fr")
        self.assertNotIn("<langue>", str(self.claude.appels[1]["messages"]))
        self.assertIn("Objet : ", lettres.markdown(fr))

    def test_questions_du_formulaire(self):
        l = self._ecrire()
        page = self.client.get("/jobs/lettres/{}".format(l.id)).get_data(as_text=True)
        self.assertIn("/jobs/lettres/{}/questions".format(l.id), page)
        self.claude.reponses.append(reponse({
            "reponses": [{"question": "Pourquoi nous ?", "reponse": "Parce que — le paiement.\n\nEt la suite."},
                         {"question": "Why this role?", "reponse": "Because I build products."}],
            "notes": "Vérifie le préavis."}))
        r = self.client.post("/jobs/lettres/{}/questions".format(l.id), data={
            "question": ["Pourquoi nous ?", "Why this role? (500 characters)", "  "],
            "commentaire": ["Mes données restent chez moi.", "", "oublié"]})
        self.assertEqual(r.status_code, 302)
        q = QuestionsCandidature.query.filter_by(lettre_id=l.id).one()
        self.assertEqual(q.etat, "prete", q.erreur)
        appel = str(self.claude.appels[-1]["messages"])
        self.assertIn("Why this role? (500 characters)", appel)
        self.assertIn("<commentaire_de_samuel>", appel)
        self.assertIn("Mes données restent chez moi.", appel)
        self.assertEqual(appel.count("<commentaire_de_samuel>"), 1)   # la question 2 n'en a pas
        self.assertNotIn("oublié", appel)                             # ligne sans question
        self.assertIn("<ma_lettre>", appel)
        page = self.client.get("/jobs/lettres/{}/questions".format(l.id)).get_data(as_text=True)
        self.assertIn("Parce que, le paiement.", page)          # tiret long retiré
        self.assertIn("Because I build products.", page)
        self.assertIn("💬 Mes données restent chez moi.", page)
        self.assertIn("Vérifie le préavis.", page)
        self.assertIn("data-copier", page)

        # Un commentaire sur la réponse 2 : elle seule est refaite.
        self.claude.reponses.append(reponse({
            "reponses": [{"question": "Why this role?", "reponse": "Because privacy is my default."}],
            "notes": ""}))
        url = "/jobs/lettres/{}/questions/{}/2".format(l.id, q.id)
        r = self.client.post(url, data={"commentaire": "Parle d'Awen auto-hébergé."})
        self.assertTrue(r.headers["Location"].endswith("#r-{}-2".format(q.id)))
        appel = str(self.claude.appels[-1]["messages"])
        self.assertIn("<ta_reponse_precedente>", appel)
        self.assertIn("Because I build products.", appel)
        self.assertIn("Awen auto-hébergé.", appel)
        self.assertNotIn("Pourquoi nous ?", appel)
        items = lettres.reponses(db.session.get(QuestionsCandidature, q.id))
        self.assertEqual(items[0]["reponse"], "Parce que, le paiement.\n\nEt la suite.")
        self.assertEqual(items[1]["reponse"], "Because privacy is my default.")
        self.assertEqual(items[1]["commentaire"], "Parle d'Awen auto-hébergé.")
        self.assertEqual(db.session.get(QuestionsCandidature, q.id).etat, "prete")
        # Sans commentaire, ou une autre lettre : rien ne part.
        n = len(self.claude.appels)
        self.client.post(url, data={"commentaire": " "})
        self.assertEqual(self.client.post("/jobs/lettres/999/questions/{}/2".format(q.id),
                                          data={"commentaire": "x"}).status_code, 404)
        self.client.post("/jobs/lettres/{}/questions".format(l.id), data={"question": [" "]})
        self.assertEqual((len(self.claude.appels), QuestionsCandidature.query.count()), (n, 1))

    def test_regenerer_garde_l_ancienne(self):
        l = self._ecrire()
        self.claude.reponses.append(reponse(dict(LETTRE, objet="Autre objet")))
        r = self.client.post("/jobs/lettres/{}/regenerer".format(l.id),
                             data={"priorites": "Parler du télétravail."})
        nouvelle = db.session.get(CoverLetter,
                                  int(r.headers["Location"].rsplit("/", 1)[-1]))
        self.assertNotEqual(nouvelle.id, l.id)
        self.assertEqual(nouvelle.objet, "Autre objet")
        self.assertEqual(nouvelle.priorites, "Parler du télétravail.")
        self.assertIsNotNone(db.session.get(CoverLetter, l.id))


if __name__ == "__main__":
    unittest.main()
