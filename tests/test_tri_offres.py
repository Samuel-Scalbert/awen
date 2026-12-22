"""Le tri de midi : collecter les offres (alertes mail, matchs Welcome to the
Jungle), les juger avec le skill job-matcher, les montrer sur la page Jobs.

    python -m unittest tests.test_tri_offres

Ni réseau ni Claude : les pages, la boîte mail et la réponse de Claude sont
simulées.
"""
import json
import shutil
import tempfile
import unittest
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from unittest import mock

from app import create_app
from app.config import Config
from app.models import CollecteLue, MailOffres, OffreCollectee, TriOffres, db
from app.services import collecte_offres, job_matcher, lettres, rattrapage

MAIL_HTML = """<html><body>
<table>
<tr><td><a href="https://www.linkedin.com/comm/jobs/view/4123456789/?trackingId=abc&amp;refId=x">Proxy Product Owner H/F</a></td></tr>
<tr><td>Wavestone · Paris, Île-de-France</td></tr>
<tr><td><a href="https://www.linkedin.com/comm/jobs/view/4123456789/?trackingId=def">Voir</a></td></tr>
<tr><td><a href="https://www.linkedin.com/comm/jobs/view/product-owner-data-at-petite-boite-4111111111?trk=eml">Product Owner Data</a></td></tr>
<tr><td>Petite Boîte · Paris</td></tr>
<tr><td><a href="https://click.example-tracker.com/r/AbCdEf">Consultant AMOA</a></td></tr>
<tr><td><a href="https://www.linkedin.com/comm/jobs/search?keywords=po">Voir toutes les offres</a></td></tr>
<tr><td><a href="https://www.linkedin.com/comm/feed/">Fil</a></td></tr>
<tr><td><a href="https://www.linkedin.com/comm/psettings/email-unsubscribe?x=1">Se désinscrire</a></td></tr>
</table></body></html>"""

PAGE_WTTJ = """<html><head>
<script type="application/ld+json">{"@context":"https://schema.org","@type":"JobPosting",
"title":"Product Owner IA","datePosted":"%s",
"hiringOrganization":{"@type":"Organization","name":"Studio Data"},
"jobLocation":{"@type":"Place","address":{"addressLocality":"Paris","postalCode":"75011"}},
"employmentType":"FULL_TIME",
"description":"<p>Studio Data construit des outils d'IA pour les juristes.</p>"}</script>
</head><body><nav>Menu</nav>
<p>Studio Data construit des outils d'IA pour les juristes.</p>
<h2>Profil recherché</h2><p>2 à 4 ans d'expérience comme Product Owner.</p>
</body></html>"""

PAGE_LYON = PAGE_WTTJ.replace("Paris", "Lyon").replace("75011", "69002").replace(
    "Product Owner IA", "Product Owner Lyon")

PAGE_TRACEUR = """<html><head><script type="application/ld+json">
{"@type":"JobPosting","title":"Consultant AMOA","datePosted":"%s",
"hiringOrganization":{"name":"Cabinet Conseil"},
"jobLocation":{"address":{"addressLocality":"Puteaux","postalCode":"92800"}},
"description":"<p>Recueillir le besoin des métiers et rédiger les spécifications.</p>"}
</script></head><body><p>Recueillir le besoin des métiers et rédiger les spécifications.</p></body></html>"""

LISTE_WTTJ = """# Collecte WTTJ du 14/12/2026 à 10h05

Problème : préférences du profil sans « Consultant AMOA ».

- Product Owner IA | Studio Data | Paris | 13/12 | https://www.welcometothejungle.com/fr/companies/studio-data/jobs/product-owner-ia_paris?q=abc&o=12
- Product Owner Lyon | Studio Data | Lyon | 13/12 | https://www.welcometothejungle.com/fr/companies/studio-data/jobs/product-owner-lyon_lyon
- Senior Product Manager | Grande Boîte | Paris | 12/12 | https://www.welcometothejungle.com/fr/companies/grande/jobs/senior-pm_paris
- Business Analyst | Banque Verte | Paris | 12/12 | https://www.welcometothejungle.com/fr/companies/banque-verte/jobs/ba_paris

Page parcourue : https://www.welcometothejungle.com/fr/jobs-matches?published_since=last_3d
"""

REGISTRE = ("entreprise;intitule;decision;vue_le;motif;lien\n"
            "Banque Verte;Business Analyst (H/F);ecartee;2026-12-02;secteur;\n")


class Reponse:
    def __init__(self, url, text, status=200):
        self.url, self.text, self.status_code = url, text, status
        self.ok = status < 400

    def raise_for_status(self):
        if not self.ok:
            raise collecte_offres.requests.HTTPError(str(self.status_code))


def faux_get(url, suivre=True):
    hier = (date.today() - timedelta(days=1)).isoformat()
    if "product-owner-ia" in url:
        return Reponse(url, PAGE_WTTJ % hier)
    if "product-owner-lyon" in url:
        return Reponse(url, PAGE_LYON % hier)
    if "example-tracker" in url:
        return Reponse("https://cabinet.teamtailor.com/jobs/42-consultant-amoa?utm_source=li",
                       PAGE_TRACEUR % hier)
    if "jobs-guest" in url:
        return Reponse(url, "", 429)
    if "senior-pm" in url:
        return Reponse(url, PAGE_WTTJ.replace("Product Owner IA", "Senior Product Manager")
                       .replace("Studio Data", "Grande Boîte") % hier)
    if "banque-verte" in url:
        return Reponse(url, PAGE_WTTJ.replace("Product Owner IA", "Business Analyst")
                       .replace("Studio Data", "Banque Verte") % hier)
    return Reponse(url, "<html><body>Rien</body></html>")


class FausseBoite:
    """imaplib.IMAP4_SSL réduit à ce que lit releve_mails."""
    mails = []
    ouvert_en_lecture = None

    def __init__(self, host, timeout=None):
        self.host = host

    def login(self, user, pwd):
        return "OK", [b"ok"]

    def select(self, dossier, readonly=False):
        FausseBoite.ouvert_en_lecture = readonly
        return "OK", [str(len(self.mails)).encode()]

    def search(self, charset, *criteres):
        return "OK", [" ".join(str(i + 1) for i in range(len(self.mails))).encode()]

    def fetch(self, numeros, quoi):
        nums = [int(n) for n in (numeros.decode() if isinstance(numeros, bytes)
                                 else numeros).split(",")]
        out = []
        for n in nums:
            brut = self.mails[n - 1].as_bytes()
            if "HEADER.FIELDS" in quoi:
                brut = brut.split(b"\n\n", 1)[0] + b"\n\n"
            out += [(b"%d (BODY[] {%d}" % (n, len(brut)), brut), b")"]
        return "OK", out

    def logout(self):
        return "BYE", [b""]


def mail_alerte():
    m = EmailMessage()
    m["From"] = "LinkedIn <jobalerts-noreply@linkedin.com>"
    m["To"] = "recherche@example.com"
    m["Subject"] = "« product owner » : 3 nouvelles offres"
    m["Date"] = "Mon, 14 Dec 2026 08:01:00 +0100"
    m["Message-ID"] = "<alerte-1@linkedin.com>"
    m.set_content("Vos offres")
    m.add_alternative(MAIL_HTML, subtype="html")
    return m


class ConfigTest(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    JOB_SEARCH_DIR = ""
    GOOGLE_CALENDAR_ID = ""
    OFFRES_IMAP_USER = ""
    OFFRES_IMAP_PASSWORD = ""
    CLAUDE_CODE_OAUTH_TOKEN = "jeton-de-test"
    ANTHROPIC_API_KEY = ""


class Base(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        (self.dossier / "Offres collectees").mkdir()
        (self.dossier / "Offres collectees" / "2026-12-14 10h05 - WTTJ.md").write_text(
            LISTE_WTTJ, encoding="utf-8")
        (self.dossier / "Offres vues.csv").write_text(REGISTRE, encoding="utf-8")
        (self.dossier / "_Criteres du matching.md").write_text(
            "# Critères\n\nVolets PPO, PO, IA.", encoding="utf-8")
        (self.dossier / "Fiche profil - Samuel Scalbert.md").write_text(
            "# Fiche\n\nHistorien devenu ingénieur data.", encoding="utf-8")
        ConfigTest.JOB_SEARCH_DIR = str(self.dossier)
        self.app = create_app(ConfigTest)
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.get = mock.patch.object(collecte_offres, "_get", side_effect=faux_get)
        self.get.start()
        collecte_offres._compte_mails.update(cle=None, quand=0.0, n=None)

    def tearDown(self):
        self.get.stop()
        db.session.remove()
        db.drop_all()
        self.ctx.pop()
        ConfigTest.JOB_SEARCH_DIR = ""
        shutil.rmtree(self.dossier, ignore_errors=True)


class TestLiens(unittest.TestCase):
    def test_formes_canoniques(self):
        c = collecte_offres.canonique
        self.assertEqual(c("https://www.linkedin.com/comm/jobs/view/4123456789/?trackingId=x"),
                         "https://www.linkedin.com/jobs/view/4123456789/")
        self.assertEqual(c("https://fr.linkedin.com/jobs/view/po-at-x-4111111111?trk=a"),
                         "https://www.linkedin.com/jobs/view/4111111111/")
        self.assertEqual(c("https://fr.indeed.com/rc/clk?jk=0a1b2c3d4e5f6a7b&from=ja"),
                         "https://fr.indeed.com/viewjob?jk=0a1b2c3d4e5f6a7b")
        self.assertEqual(c("https://www.welcometothejungle.com/en/companies/acme/jobs/po_paris?q=1"),
                         "https://www.welcometothejungle.com/fr/companies/acme/jobs/po_paris")
        self.assertEqual(c("https://www.hellowork.com/fr-fr/emplois/61234567.html?utm_source=a"),
                         "https://www.hellowork.com/fr-fr/emplois/61234567.html")
        self.assertIsNone(c("https://www.linkedin.com/comm/feed/"))

    def test_annonce_structuree_hellowork(self):
        # HelloWork écrit « application/ld&#x2B;json », avec des retours à
        # la ligne bruts dans la description (vu le 14/12/2026).
        page = ('<script type="application/ld&#x2B;json">\n{"@type":"JobPosting",'
                '"title":"Product Builder","description":"<h2>Le poste</h2>\nConstruire"}'
                '</script>')
        self.assertEqual(rattrapage._jobposting(page)["title"], "Product Builder")

    def test_sans_suivi_garde_ce_qui_designe_l_annonce(self):
        self.assertEqual(
            collecte_offres.sans_suivi("https://Jobs.Example.com/offre?id=42&utm_source=mail&trk=x#haut"),
            "https://jobs.example.com/offre?id=42")

    def test_liens_d_un_mail_d_alerte(self):
        cands = collecte_offres.candidats(collecte_offres.liens_du_mail(mail_alerte()))
        urls = [c["url"] for c in cands]
        # Le même poste, deux traceurs : une seule offre, avec son vrai titre.
        self.assertEqual(urls.count("https://www.linkedin.com/jobs/view/4123456789/"), 1)
        po = next(c for c in cands if c["url"].endswith("4123456789/"))
        self.assertTrue(po["indice"].startswith("Proxy Product Owner H/F"))
        self.assertIn("Wavestone", po["indice"])
        self.assertIn("https://www.linkedin.com/jobs/view/4111111111/", urls)
        # Le traceur inconnu reste à suivre ; le pied de mail disparaît.
        self.assertIn("https://click.example-tracker.com/r/AbCdEf", urls)
        self.assertFalse(any("feed" in u or "unsubscribe" in u or "search" in u
                             for u in urls))
        self.assertEqual(len(cands), 3)

    def test_premier_tri(self):
        o = OffreCollectee
        auj = date(2026, 12, 14)
        self.assertIn("séniorité", collecte_offres.premier_tri(
            o(intitule="Senior Product Owner"), auj))
        self.assertIn("séniorité", collecte_offres.premier_tri(
            o(intitule="Lead PO Data"), auj))
        self.assertIn("CDI", collecte_offres.premier_tri(
            o(intitule="Stage - Product Owner"), auj))
        self.assertIn("CDI", collecte_offres.premier_tri(
            o(intitule="Alternance Business Analyst"), auj))
        self.assertIn("Île-de-France", collecte_offres.premier_tri(
            o(intitule="Product Owner", lieu="Lyon (69002)"), auj))
        self.assertIn("Île-de-France", collecte_offres.premier_tri(
            o(intitule="Product Owner", lieu="Bordeaux, Nouvelle-Aquitaine, France"), auj))
        self.assertIn("jours", collecte_offres.premier_tri(
            o(intitule="Product Owner", publiee_le=date(2026, 10, 1)), auj))
        for bon in (o(intitule="Product Manager", lieu="Paris (75008)"),
                    o(intitule="Product Owner - early stage startup", lieu="Paris"),
                    o(intitule="Consultant AMOA", lieu="La Défense"),
                    o(intitule="AI Builder", lieu="Paris, Île-de-France, France"),
                    o(intitule="Product Engineer", lieu="Puteaux (92800)")):
            self.assertEqual(collecte_offres.premier_tri(bon, auj), "", bon.intitule)


class TestSitesLents(unittest.TestCase):
    def setUp(self):
        collecte_offres._bloques.clear()
        collecte_offres._derniere.clear()

    def test_blocage_wttj_arrete_les_demandes(self):
        # 14/12/2026 : après une vingtaine de pages, WTTJ ne sert plus qu'un
        # « 202 challenge » vide ; on cesse alors de le solliciter.
        defi = Reponse("https://www.welcometothejungle.com/x", "", 202)
        defi.headers = {"x-amzn-waf-action": "challenge"}
        url = "https://www.welcometothejungle.com/fr/companies/a/jobs/po_paris"
        with mock.patch.object(collecte_offres, "ECART", 0), \
                mock.patch.object(collecte_offres.requests, "get",
                                  return_value=defi) as get:
            with self.assertRaises(collecte_offres.Bloque):
                collecte_offres._get(url)
            with self.assertRaises(collecte_offres.Bloque):
                collecte_offres._get(url)
        self.assertEqual(get.call_count, 1)
        # Un lien d'annonce connu se garde sans même être demandé.
        self.assertEqual(collecte_offres.resoudre(url),
                         (collecte_offres.canonique(url), None))

    def test_blocage_datadome_apec(self):
        # 15/12/2026 : l'APEC répond 403 avec la page de DataDome à toutes
        # les demandes ; le tri doit le dire au lieu de juger en silence.
        defi = Reponse("https://www.apec.fr/x",
                       "<p>Please enable JS</p><script>var dd={'host':"
                       "'geo.captcha-delivery.com'}</script>", 403)
        defi.headers = {}
        url = "https://www.apec.fr/candidat/recherche-emploi.html/emploi/detail-offre/1W"
        with mock.patch.object(collecte_offres, "ECART", 0), \
                mock.patch.object(collecte_offres.requests, "get",
                                  return_value=defi) as get:
            for _ in range(2):
                with self.assertRaises(collecte_offres.Bloque):
                    collecte_offres._get(url)
        self.assertEqual(get.call_count, 1)
        self.assertIn("www.apec.fr", collecte_offres._bloques)

    def test_linkedin_trop_de_demandes_se_retente(self):
        # 15/12/2026 : LinkedIn répond 429 à une lecture pressée.
        trop = Reponse("https://www.linkedin.com/x", "", 429)
        trop.headers = {}
        ok = Reponse("https://www.linkedin.com/x", "<html>ok</html>")
        ok.headers = {}
        with mock.patch.object(collecte_offres, "ECART", 0), \
                mock.patch.object(collecte_offres, "PAUSE_429", 0), \
                mock.patch.object(collecte_offres.requests, "get",
                                  side_effect=[trop, ok]) as get:
            r = collecte_offres._get("https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/1")
        self.assertEqual((r.status_code, get.call_count), (200, 2))

    def test_site_lent_lu_avec_un_intervalle(self):
        ok = Reponse("https://www.apec.fr/x", "<html>ok</html>")
        ok.headers = {}
        with mock.patch.object(collecte_offres, "ECART", 0.2), \
                mock.patch.object(collecte_offres.requests, "get", return_value=ok):
            debut = collecte_offres.time.monotonic()
            for _ in range(3):
                collecte_offres._get("https://www.apec.fr/candidat/offre/1")
            self.assertGreaterEqual(collecte_offres.time.monotonic() - debut, 0.39)


class TestRedirections(unittest.TestCase):
    def test_traceur_suivi_sans_charger_l_annonce(self):
        # L'APEC passe par neomarket.diffusion.apec.fr : on suit la
        # redirection et on s'arrête sur l'adresse de l'annonce.
        saut = Reponse("https://neomarket.diffusion.apec.fr/r/?id=1", "", 302)
        saut.headers = {"location": "https://www.apec.fr/candidat/recherche-emploi"
                        ".html/emploi/detail-offre/179688667W?xtor=EPR"}
        with mock.patch.object(collecte_offres, "_get", return_value=saut) as get:
            u, page = collecte_offres.resoudre("https://neomarket.diffusion.apec.fr/r/?id=1")
        self.assertEqual(u, "https://www.apec.fr/candidat/recherche-emploi.html/emploi/"
                            "detail-offre/179688667W")
        self.assertIsNone(page)
        self.assertEqual(get.call_count, 1)
        self.assertIsNone(collecte_offres._site_lent("https://neomarket.diffusion.apec.fr/r/"))

    def test_page_d_un_site_connu_qui_n_est_pas_une_annonce(self):
        saut = Reponse("https://emails.hellowork.com/clic/1", "", 302)
        saut.headers = {"location": "https://www.hellowork.com/fr-fr/conseils/cv.html"}
        with mock.patch.object(collecte_offres, "_get", return_value=saut) as get:
            self.assertEqual(collecte_offres.resoudre("https://emails.hellowork.com/clic/1"),
                             (None, None))
        self.assertEqual(get.call_count, 1)

    def test_lien_les_jeudis(self):
        self.assertEqual(
            collecte_offres.canonique("https://lesjeudis.com/offers/"
                                      "dd13aa22-1f08-49ee-a618-2922ea32016a?utm_source=alerte"),
            "https://lesjeudis.com/offers/dd13aa22-1f08-49ee-a618-2922ea32016a")

    def test_indice_sans_balise_coupee(self):
        self.assertEqual(collecte_offres._texte(
            'Product Owner</a></td><td class="pb-0" style="-webkit-text'), "Product Owner")


class TestCollecte(Base):
    def test_liste_wttj(self):
        cands, problemes, fichiers = collecte_offres.releve_collectes()
        self.assertEqual(len(cands), 4)              # pas la page des matchs
        self.assertEqual([(n, k) for n, _, k in fichiers],
                         [("2026-12-14 10h05 - WTTJ.md", 4)])
        self.assertEqual(cands[0]["url"], "https://www.welcometothejungle.com/fr/"
                         "companies/studio-data/jobs/product-owner-ia_paris")
        self.assertTrue(cands[0]["indice"].startswith("Product Owner IA | Studio Data"))
        self.assertEqual(len(problemes), 1)
        self.assertIn("Consultant AMOA", problemes[0])

    def test_texte_copie_par_la_collecte(self):
        # La tâche copie l'annonce sous sa ligne : Awen ne va pas la lire sur
        # le site, qui bloque les robots.
        hier = date.today() - timedelta(days=1)
        corps = "Nous cherchons un PO pour notre outil de facturation. " * 8
        (self.dossier / "Offres collectees" / "2026-12-15 20h00 - WTTJ.md").write_text(
            "# Collecte WTTJ\n\n"
            "- Product Owner Facturation | Fintech Douce | Paris | Publiée le {:%d/%m} | "
            "https://www.welcometothejungle.com/fr/companies/fintech-douce/jobs/po-facturation_paris\n"
            "  > {}\n  >\n  > Profil : 2 ans d'expérience.\n"
            "- Product Owner Sans Texte | Autre | Paris | Publiée le {:%d/%m} | "
            "https://www.welcometothejungle.com/fr/companies/autre/jobs/po_paris\n"
            .format(hier, corps, hier), encoding="utf-8")
        demandes = []
        with mock.patch.object(collecte_offres, "_get",
                               side_effect=lambda u, suivre=True: demandes.append(u) or faux_get(u)):
            collecte_offres.collecter(avec_mails=False)
        o = OffreCollectee.query.filter_by(intitule="Product Owner Facturation").one()
        self.assertTrue(o.lue)
        self.assertIn("2 ans d'expérience", o.texte)
        self.assertEqual((o.entreprise, o.lieu, o.publiee_le), ("Fintech Douce", "Paris", hier))
        self.assertEqual(o.etat, "a_juger")
        self.assertNotIn(o.url, demandes)
        autre = OffreCollectee.query.filter_by(intitule="Product Owner Sans Texte").one()
        self.assertFalse(autre.lue)
        self.assertIn(autre.url, demandes)

    def test_un_fichier_ne_se_lit_qu_une_fois(self):
        with mock.patch.object(job_matcher, "_appel",
                               side_effect=lettres.LettreErreur("x")):
            premier = job_matcher.trier("main")
            second = job_matcher.trier("main")
        self.assertIn("préférences du profil", premier.problemes)
        self.assertEqual(second.problemes, "")
        self.assertEqual(CollecteLue.query.count(), 1)

    def test_mail_apec_regroupe(self):
        # Cinq liens de suivi par offre (logo, intitulé, entreprise, contrat,
        # lieu), qui mènent tous à la même annonce. La page de l'APEC refuse
        # les robots : l'offre se décrit par les textes de ses liens.
        def offre(n, titre, boite, contrat, lieu):
            return "".join(
                '<a href="https://neomarket.diffusion.apec.fr/r/?id={}{}">{}</a>'.format(n, i, t)
                for i, t in enumerate(("<img alt=''>", titre, boite, contrat + "&nbsp;•", lieu)))
        m = EmailMessage()
        m["From"], m["Subject"] = "APEC <offres@diffusion.apec.fr>", "34 offres Apec"
        m["Message-ID"], m["Date"] = "<apec-1@apec.fr>", "Tue, 15 Dec 2026 06:00:00 +0100"
        m.set_content("Offres")
        m.add_alternative("<html><body>{}<br>{}</body></html>".format(
            offre(1, "Product Owner F/H", "WINSIDE TECHNOLOGY", "CDI", "Paris 09 - 75"),
            offre(2, "Product Owner F/H", "Banque Rouge", "CDD", "Paris 08 - 75")),
            subtype="html")
        FausseBoite.mails = [m]

        def get(url, suivre=True):
            if "neomarket" in url:
                r = Reponse(url, "", 302)
                r.headers = {"location": "https://www.apec.fr/candidat/recherche-emploi.html"
                             "/emploi/detail-offre/17998{}W".format(url[-2])}
                return r
            return Reponse(url, "<p>Please enable JS</p>", 403)

        self.app.config.update(OFFRES_IMAP_USER="recherche@example.com",
                               OFFRES_IMAP_PASSWORD="mot-de-passe-d-application")
        with mock.patch.object(collecte_offres.imaplib, "IMAP4_SSL", FausseBoite), \
                mock.patch.object(collecte_offres, "_get", side_effect=get):
            collecte_offres.collecter()
        offres = {o.entreprise: o for o in OffreCollectee.query.filter_by(source="mail")}
        self.assertEqual(set(offres), {"WINSIDE TECHNOLOGY", "Banque Rouge"})
        w = offres["WINSIDE TECHNOLOGY"]
        self.assertEqual((w.intitule, w.lieu, w.etat), ("Product Owner F/H", "Paris 09 - 75", "a_juger"))
        self.assertEqual(offres["Banque Rouge"].etat, "ecartee")
        self.assertIn("CDD", offres["Banque Rouge"].motif)

    def test_collecte_sans_boite(self):
        r = collecte_offres.collecter()
        self.assertEqual(r["mails"], 0)
        self.assertEqual(r["nouvelles"], 4)
        etats = {o.intitule: (o.etat, o.motif) for o in OffreCollectee.query}
        self.assertEqual(etats["Product Owner IA"][0], "a_juger")
        self.assertEqual(etats["Product Owner Lyon"][0], "ecartee")
        self.assertEqual(etats["Senior Product Manager"][0], "ecartee")
        # Déjà vue par l'ancienne veille, « (H/F) » en moins.
        self.assertEqual(etats["Business Analyst"][0], "deja_vue")
        self.assertIn("2026-12-02", etats["Business Analyst"][1])
        po = OffreCollectee.query.filter_by(intitule="Product Owner IA").one()
        self.assertTrue(po.lue)
        self.assertEqual(po.entreprise, "Studio Data")
        self.assertEqual(po.lieu, "Paris (75011)")
        self.assertIn("2 à 4 ans", po.texte)
        # Un second passage ne recrée rien.
        self.assertEqual(collecte_offres.collecter()["nouvelles"], 0)

    def test_boite_mail_en_lecture_seule(self):
        FausseBoite.mails = [mail_alerte()]
        self.app.config.update(OFFRES_IMAP_USER="recherche@example.com",
                               OFFRES_IMAP_PASSWORD="mot-de-passe-d-application")
        with mock.patch.object(collecte_offres.imaplib, "IMAP4_SSL", FausseBoite):
            r = collecte_offres.collecter()
            self.assertTrue(FausseBoite.ouvert_en_lecture)
            self.assertEqual(r["mails"], 1)
            urls = {o.url: o for o in OffreCollectee.query.filter_by(source="mail")}
            self.assertEqual(len(urls), 3)
            # Le traceur mène à une annonce : lien suivi, nettoyé du suivi.
            amoa = urls["https://cabinet.teamtailor.com/jobs/42-consultant-amoa"]
            self.assertEqual(amoa.entreprise, "Cabinet Conseil")
            self.assertEqual(amoa.etat, "a_juger")
            # LinkedIn refuse sa page : l'offre garde l'indice du mail.
            po = urls["https://www.linkedin.com/jobs/view/4123456789/"]
            self.assertFalse(po.lue)
            self.assertEqual(po.intitule, "Proxy Product Owner H/F")
            self.assertEqual((po.entreprise, po.lieu), ("Wavestone", "Paris, Île-de-France"))
            self.assertEqual(MailOffres.query.count(), 1)
            # Le mail est noté : il ne se relit pas.
            self.assertEqual(collecte_offres.collecter()["mails"], 0)

    def test_mails_en_attente(self):
        """21/12/2026 : l'encadré disait « rien de nouveau » alors que trois
        jours d'alertes attendaient. Il compte les mails non lus, sans rien
        marquer, et garde ce compte quelques minutes."""
        self.assertIsNone(collecte_offres.mails_en_attente())   # boîte non reliée
        second = mail_alerte()
        second.replace_header("Message-ID", "<alerte-2@linkedin.com>")
        FausseBoite.mails = [mail_alerte(), second]
        self.app.config.update(OFFRES_IMAP_USER="recherche@example.com",
                               OFFRES_IMAP_PASSWORD="mot-de-passe-d-application")
        with mock.patch.object(collecte_offres.imaplib, "IMAP4_SSL",
                               side_effect=FausseBoite) as boite:
            self.assertEqual(collecte_offres.mails_en_attente(), 2)
            self.assertTrue(FausseBoite.ouvert_en_lecture)
            self.assertEqual(job_matcher.a_analyser()["mails"], 2)
            self.assertEqual(boite.call_count, 1)            # compte gardé
            self.assertEqual(MailOffres.query.count(), 0)    # compter n'est pas lire
            page = self.app.test_client().get("/jobs/").get_data(as_text=True)
            self.assertIn("2 alertes mail à ouvrir.", page)
            # Après un tri, le compte se refait.
            collecte_offres.collecter()
            self.assertEqual(collecte_offres.mails_en_attente(), 0)
            self.assertEqual(boite.call_count, 3)
        # Boîte injoignable : pas de chiffre, la page s'affiche quand même.
        collecte_offres._compte_mails.update(cle=None)
        with mock.patch.object(collecte_offres.imaplib, "IMAP4_SSL",
                               side_effect=OSError("réseau")):
            self.assertIsNone(collecte_offres.mails_en_attente())
            page = self.app.test_client().get("/jobs/").get_data(as_text=True)
            self.assertIn("La boîte mail ne répond pas", page)


class TestJugement(Base):
    def reponse(self, offres):
        out = []
        for o in offres:
            out.append({
                "id": o.id, "volet": "po", "verdict": "postuler", "score": 82,
                "grille": {"metier": "fort", "environnement": "moyen",
                           "apprentissage": "fort", "sens": "fort",
                           "faisabilite": "moyen"},
                "experience": "« 2 à 4 ans »", "salaire": "non affiché",
                "fit": "Un PO qui construit ses POC.",
                "plus": ["Produit B2B, équipe de 8.", "« POC » cité.", "Paris 10e.", "Un de trop."],
                "moins": ["Jamais porté le titre : le défendre par ASVP Stator."],
                "angle": "J'ai construit ASVP Stator pour mon équipe.",
                "question": "Qui serait mon référent ?", "cv": "Product Owner",
                "motif": ""})
        out.append({"id": 9999, "volet": "po", "verdict": "postuler", "score": 99,
                    "grille": {}, "experience": "", "salaire": "", "fit": "",
                    "plus": [], "moins": [], "angle": "", "question": "", "cv": "", "motif": ""})
        return {"offres": out}, {"modele": "test", "entree": 1, "sortie": 1}

    def test_les_lots_sont_juges_par_sonnet_le_choix_par_le_modele_des_lettres(self):
        modeles = []

        def faux_appel(system, user, schema, effort, cache=True, modele=None):
            modeles.append((schema, modele))
            if schema is job_matcher.SCHEMA_CHOIX:
                return {"choix": []}, {}
            a_juger = OffreCollectee.query.filter_by(etat="a_juger").all()
            return self.reponse(a_juger)

        with mock.patch.object(job_matcher, "_appel", side_effect=faux_appel):
            job_matcher.trier("main")
        lots = [m for sc, m in modeles if sc is job_matcher.SCHEMA]
        self.assertTrue(lots)
        self.assertEqual(set(lots), {"claude-sonnet-5-6"})
        self.assertNotIn("claude-sonnet-5-6",
                         [m for sc, m in modeles if sc is not job_matcher.SCHEMA])

    def test_tri_complet(self):
        vus = []

        def faux_appel(system, user, schema, effort, cache=True, modele=None):
            vus.append((system, user))
            a_juger = OffreCollectee.query.filter_by(etat="a_juger").all()
            return self.reponse(a_juger)

        with mock.patch.object(job_matcher, "_appel", side_effect=faux_appel):
            tri = job_matcher.trier("main")
        self.assertEqual(tri.etat, "fini", tri.message)
        self.assertEqual((tri.nb_nouvelles, tri.nb_jugees, tri.nb_retenues), (4, 1, 1))
        self.assertEqual(tri.message, "")
        self.assertIn("préférences du profil", tri.problemes)
        system, user = vus[0]
        self.assertIn("<criteres>", system)
        self.assertIn("Historien devenu ingénieur data", system)
        self.assertIn("Juger des offres pour Samuel", system)
        self.assertIn('annonce="lue"', user)
        self.assertIn("2 à 4 ans", user)
        po = OffreCollectee.query.filter_by(intitule="Product Owner IA").one()
        self.assertEqual((po.etat, po.verdict, po.volet, po.score),
                         ("jugee", "postuler", "po", 82))
        self.assertEqual(po.details["grille"]["metier"], "fort")
        self.assertEqual(po.details["angle"], "J'ai construit ASVP Stator pour mon équipe.")
        # Trois points + au plus, et les points − gardés tels quels.
        self.assertEqual(po.details["plus"],
                         ["Produit B2B, équipe de 8.", "« POC » cité.", "Paris 10e."])
        self.assertEqual(po.details["moins"],
                         ["Jamais porté le titre : le défendre par ASVP Stator."])

    def test_annonce_non_lue_ne_se_postule_pas(self):
        o = OffreCollectee(url="https://www.linkedin.com/jobs/view/1234567/",
                           intitule="PO", lue=False, etat="a_juger")
        db.session.add(o)
        db.session.commit()
        n = job_matcher.appliquer([o], self.reponse([o])[0])
        self.assertEqual(n, 1)
        self.assertEqual(o.verdict, "considerer")
        # Sur un intitulé, pas d'angle ni de question inventés.
        self.assertEqual([o.details[k] for k in ("plus", "moins", "angle", "question", "cv")],
                         [[], [], "", "", ""])
        self.assertEqual(o.details["fit"], "Un PO qui construit ses POC.")

    def test_hors_volet_est_ecartee(self):
        o = OffreCollectee(url="https://x.example/1", intitule="Data Steward",
                           lue=True, etat="a_juger")
        db.session.add(o)
        db.session.commit()
        r = self.reponse([o])[0]
        r["offres"][0].update(volet="aucun", motif="« Data Steward » : volet retiré.")
        job_matcher.appliquer([o], r)
        self.assertEqual((o.verdict, o.motif), ("ecarter", "« Data Steward » : volet retiré."))

    def test_claude_indisponible_laisse_les_offres_a_juger(self):
        with mock.patch.object(job_matcher, "_appel",
                               side_effect=lettres.LettreErreur("limite atteinte")):
            tri = job_matcher.trier("main")
        self.assertEqual(tri.etat, "fini")
        self.assertIn("limite atteinte", tri.message)
        self.assertEqual(OffreCollectee.query.filter_by(etat="a_juger").count(), 1)

    def test_un_seul_tri_a_la_fois(self):
        db.session.add(TriOffres(etat="en_cours"))
        db.session.commit()
        self.assertIsNone(job_matcher.trier("main"))
        # Un tri resté « en cours » depuis des heures a été interrompu.
        TriOffres.query.one().debut = datetime.now() - timedelta(hours=3)
        db.session.commit()
        with mock.patch.object(job_matcher, "_appel",
                               side_effect=lettres.LettreErreur("x")):
            self.assertIsNotNone(job_matcher.trier("main"))

    def test_avis_et_lecons(self):
        a = OffreCollectee(url="https://x.example/a", intitule="PO Assurance",
                           entreprise="Assureur", etat="jugee", verdict="postuler",
                           volet="ppo", score=70, jugee_le=datetime.now(),
                           analyse=json.dumps({"fit": "Bon fit fonctionnel."}))
        b = OffreCollectee(url="https://x.example/b", intitule="AI Builder",
                           entreprise="Studio", etat="jugee", verdict="ecarter",
                           volet="ia", score=30, jugee_le=datetime.now(),
                           motif="« 5 ans » exigés.")
        db.session.add_all([a, b])
        db.session.commit()
        job_matcher.donner_avis(a, "pas_pour_moi", "  Trop de comités. ")
        job_matcher.donner_avis(b, "bonne")
        l = job_matcher.lecons()
        self.assertIn("PO Assurance, Assureur : tu l'avais retenue", l)
        self.assertIn("« Trop de comités. »", l)
        self.assertIn("AI Builder, Studio : tu l'avais écartée", l)
        jours = job_matcher.selection()
        offres = [o for j in jours for o in j["offres"]]
        self.assertEqual([o.intitule for o in offres], ["AI Builder"])

    def test_onglet_commentaires(self):
        """16/12/2026 : Samuel qualifie toutes les offres jugées, retenues ou
        écartées ; un accord commenté devient lui aussi une leçon."""
        maintenant = datetime.now()
        a = OffreCollectee(url="https://www.linkedin.com/jobs/view/1", intitule="PO Énergie",
                           entreprise="Watt", etat="jugee", verdict="postuler", volet="po",
                           score=80, lue=True, jugee_le=maintenant,
                           choisie_le=maintenant, choix_rang=1,
                           analyse=json.dumps({"fit": "Produit B2B, équipe de 8."}))
        b = OffreCollectee(url="https://www.apec.fr/offre/2", intitule="Chef de projet SI",
                           entreprise="Banque", etat="jugee", verdict="ecarter",
                           jugee_le=maintenant, motif="Pilotage de prestataires.")
        vieille = OffreCollectee(url="https://x.example/c", intitule="Ancienne", etat="jugee",
                                 verdict="postuler", jugee_le=maintenant - timedelta(days=20))
        db.session.add_all([a, b, vieille])
        db.session.commit()
        self.client = self.app.test_client()
        page = self.client.get("/jobs/?vue=commentaires").get_data(as_text=True)
        self.assertIn('class="jw-com-offre site-linkedin" id="avis-{}"'.format(a.id), page)
        self.assertIn("Produit B2B, équipe de 8.", page)
        self.assertIn("Pilotage de prestataires.", page)
        self.assertNotIn("Ancienne", page)
        self.assertIn('Commentaires <span class="n tnum">2</span>', page)

        r = self.client.post("/jobs/offres/{}/avis".format(a.id), data={
            "avis": "bonne", "motif": "La taille d'équipe me plaît.", "retour": "commentaires"})
        self.assertTrue(r.headers["Location"].endswith("vue=commentaires#avis-{}".format(a.id)))
        l = job_matcher.lecons()
        self.assertIn("PO Énergie, Watt : tu l'avais retenue, Samuel est d'accord : "
                      "« La taille d'équipe me plaît. »", l)
        # Toujours dans la Sélection, et pas « rattrapée » : le tri l'avait retenue.
        sel = self.client.get("/jobs/").get_data(as_text=True)
        self.assertIn("PO Énergie", sel)
        self.assertNotIn("Rattrapée par toi", sel)
        page = self.client.get("/jobs/?vue=commentaires").get_data(as_text=True)
        self.assertIn('Commentaires <span class="n tnum">1</span>', page)
        self.assertIn("Déjà qualifiées", page)
        # Le liseré de la carte de Sélection suit le site.
        self.assertIn('site-linkedin" id="collectee-{}"'.format(a.id), sel)
        # Les cartes mènent au commentaire et à la discussion.
        self.assertIn('vue=commentaires#avis-{}'.format(a.id), sel)
        self.assertIn('/jobs/offres/{}/discussion'.format(a.id), sel)

    def test_avis_sans_recharger_et_son_sort(self):
        """L'onglet enregistre en arrière-plan et dit ce que deviendra l'avis."""
        a = OffreCollectee(url="https://x.example/a", intitule="PO Santé", entreprise="Clinique",
                           etat="jugee", verdict="postuler", score=75, lue=True,
                           jugee_le=datetime.now())
        b = OffreCollectee(url="https://x.example/b", intitule="Data PM", entreprise="Fintech",
                           etat="jugee", verdict="ecarter", jugee_le=datetime.now(),
                           motif="« 6 ans » exigés.")
        db.session.add_all([a, b])
        db.session.commit()
        client = self.app.test_client()
        url = "/jobs/offres/{}/avis"
        j = client.post(url.format(a.id), data={"avis": "bonne"}, headers={"X-Awen": "avis"}).get_json()
        self.assertEqual((j["avis"], j["sorte"], j["restantes"]), ("bonne", "muet", 1))
        j = client.post(url.format(a.id), data={"avis": "bonne", "motif": "Le secteur me parle."},
                        headers={"X-Awen": "avis"}).get_json()
        self.assertEqual(j["sorte"], "a_relire")
        j = client.post(url.format(b.id), data={"avis": "bonne"}, headers={"X-Awen": "avis"}).get_json()
        self.assertEqual(j["sorte"], "a_relire")
        self.assertIn("il s'était trompé", j["phrase"])
        # Une analyse finie après l'avis : il a été relu.
        db.session.add(TriOffres(etat="fini", debut=datetime.now() + timedelta(seconds=5)))
        db.session.commit()
        self.assertEqual(job_matcher.sort_des_avis([a])[a.id][0], "relu")
        page = client.get("/jobs/?vue=commentaires").get_data(as_text=True)
        self.assertIn("Ce que Claude relira à la prochaine analyse", page)
        self.assertIn("Le secteur me parle.", page)

    def test_discussion(self):
        """Samuel demande l'avis du skill sur une offre ; la réponse arrive
        en arrière-plan, avec l'annonce, le jugement et les échanges."""
        o = OffreCollectee(url="https://x.example/po", intitule="PO Data", entreprise="Assureur",
                           etat="jugee", verdict="considerer", score=58, lue=True,
                           texte="Vous maîtrisez SQL et les rituels Scrum.",
                           jugee_le=datetime.now(),
                           analyse=json.dumps({"fit": "Bon socle data.", "friction": "Jamais PO."}))
        db.session.add(o)
        db.session.commit()
        client = self.app.test_client()
        vus = []

        def faux_appel(system, user, schema, effort):
            vus.append((system, user))
            return {"reponse": "Tu ne fabules pas.\n\nMais SQL, tu l'as."}, {}

        fils = []
        with mock.patch.object(job_matcher, "_appel", side_effect=faux_appel), \
                mock.patch.object(job_matcher, "moteur", return_value="abonnement"), \
                mock.patch.object(job_matcher, "systeme", return_value="SKILL"), \
                mock.patch.object(job_matcher.threading, "Thread",
                                  side_effect=lambda target, daemon: fils.append(target) or mock.Mock()):
            r = client.post("/jobs/offres/{}/discussion".format(o.id),
                            data={"question": "Je n'ai pas les compétences ?"})
            self.assertTrue(r.headers["Location"].endswith("/discussion#fin"))
            page = client.get("/jobs/offres/{}/discussion".format(o.id)).get_data(as_text=True)
            self.assertIn("Claude relit l'annonce", page)
            fils[0]()
        system, user = vus[0]
        self.assertIn("<mode>discussion</mode>", user)
        self.assertIn("Vous maîtrisez SQL", user)
        self.assertIn("Friction : Jamais PO.", user)
        self.assertIn("Je n'ai pas les compétences ?", user)
        page = client.get("/jobs/offres/{}/discussion".format(o.id)).get_data(as_text=True)
        self.assertIn("<p>Tu ne fabules pas.</p><p>Mais SQL, tu l&#39;as.</p>", page)
        self.assertIn("Demander à Claude", page)


    def test_j_ai_postule(self):
        a = OffreCollectee(url="https://www.hellowork.com/fr-fr/emplois/1.html",
                           intitule="PO Retail", entreprise="Silkhom", etat="jugee",
                           verdict="postuler", volet="po", score=66, lue=True,
                           jugee_le=datetime.now())
        b = OffreCollectee(url="https://www.apec.fr/candidat/recherche-emploi.html/emploi/"
                           "detail-offre/2W", intitule="AI Builder", entreprise="Studio",
                           etat="jugee", verdict="ecarter", volet="ia", score=30,
                           jugee_le=datetime.now(), motif="« 5 ans » exigés.")
        db.session.add_all([a, b])
        db.session.commit()
        job_matcher.donner_avis(a, "postule")
        job_matcher.donner_avis(b, "postule")
        self.assertEqual([o.intitule for j in job_matcher.selection() for o in j["offres"]], [])
        self.assertEqual({o.intitule for o in job_matcher.candidatures()},
                         {"PO Retail", "AI Builder"})
        # Postuler à une offre écartée corrige le tri ; à une retenue, non.
        l = job_matcher.lecons()
        self.assertIn("AI Builder, Studio : tu l'avais écartée", l)
        self.assertIn("assez bonne pour y postuler", l)
        self.assertNotIn("PO Retail", l)
        bilan = {b["site"]: b for b in job_matcher.bilan_sources()}
        self.assertEqual((bilan["HelloWork"]["retenues"], bilan["HelloWork"]["postulees"]), (1, 1))
        self.assertEqual(bilan["APEC"]["postulees"], 1)
        # Un avis vide annule.
        job_matcher.donner_avis(a, "")
        self.assertEqual([o.intitule for j in job_matcher.selection() for o in j["offres"]],
                         ["PO Retail"])

    def test_le_timer_ne_lance_rien_quand_rien_n_attend(self):
        runner = self.app.test_cli_runner()
        vide = {"total": 0, "mails": 0}
        with mock.patch.object(job_matcher, "a_analyser", return_value=vide), \
                mock.patch.object(job_matcher, "trier") as trier:
            r = runner.invoke(job_matcher.commande, ["--timer"])
        self.assertIn("Rien à analyser", r.output)
        trier.assert_not_called()

    def test_le_timer_lance_le_tri_quand_quelque_chose_attend(self):
        runner = self.app.test_cli_runner()
        for attente in ({"total": 3, "mails": 0}, {"total": 0, "mails": 2},
                        {"total": 0, "mails": None}):      # boîte illisible : on relève
            with mock.patch.object(job_matcher, "a_analyser", return_value=attente), \
                    mock.patch.object(job_matcher, "trier", return_value=None) as trier:
                runner.invoke(job_matcher.commande, ["--timer", "--sans-mails"])
            self.assertEqual(trier.call_args.args[0], "timer", attente)

    def test_la_commande_sans_timer_lance_toujours(self):
        runner = self.app.test_cli_runner()
        with mock.patch.object(job_matcher, "a_analyser") as compte, \
                mock.patch.object(job_matcher, "trier", return_value=None) as trier:
            runner.invoke(job_matcher.commande, ["--sans-mails"])
        compte.assert_not_called()
        self.assertEqual(trier.call_args.args[0], "main")


class TestPage(Base):
    def setUp(self):
        super().setUp()
        self.o = OffreCollectee(
            url="https://www.welcometothejungle.com/fr/companies/x/jobs/po_paris",
            source="wttj", intitule="Product Owner Data", entreprise="Petite Boîte",
            lieu="Paris (75010)", lue=True, etat="jugee", verdict="postuler",
            volet="po", score=84, jugee_le=datetime.now(),
            choisie_le=datetime.now(), choix_rang=1,
            choix_raison="La seule où il construit dès le premier mois.",
            texte="Vous rejoignez une équipe de huit.\nVous cadrez et construisez.",
            publiee_le=date.today() - timedelta(days=1),
            analyse=json.dumps({"grille": {"metier": "fort"}, "fit": "Cadrer et construire.",
                                "plus": ["Équipe de huit."], "moins": ["« 3 ans » demandés."],
                                "angle": "L'angle juste.", "question": "Qui décide ?",
                                "experience": "« 2 ans »", "cv": "Product Owner"}))
        db.session.add(self.o)
        db.session.add(TriOffres(etat="fini", nb_mails=3, nb_nouvelles=12,
                                 nb_jugees=5, nb_retenues=1, fin=datetime.now()))
        db.session.commit()
        self.client = self.app.test_client()

    def test_la_selection_est_la_vue_par_defaut(self):
        page = self.client.get("/jobs/").get_data(as_text=True)
        self.assertIn('id="collectee-{}"'.format(self.o.id), page)
        self.assertIn("Product Owner Data", page)
        self.assertIn("site-wttj", page)
        self.assertIn("Postuler aujourd&#39;hui", page)
        self.assertIn("L&#39;angle juste.", page)
        self.assertIn("Dernière analyse le", page)
        self.assertIn("pas encore\n    reliée", page)
        self.assertIn("offre=collectee:{}".format(self.o.id), page)
        # Les anciens comptes rendus restent à un clic.
        self.assertIn("vue=jour", page)

    def test_pas_pour_moi(self):
        r = self.client.post("/jobs/offres/{}/avis".format(self.o.id),
                             data={"avis": "pas_pour_moi", "motif": "Trop loin"})
        self.assertEqual(r.status_code, 302)
        page = self.client.get("/jobs/").get_data(as_text=True)
        self.assertNotIn('id="collectee-{}"'.format(self.o.id), page)

    def test_a_ouvrir_sans_score_ni_angle(self):
        n = OffreCollectee(
            url="https://www.apec.fr/candidat/recherche-emploi.html/emploi/detail-offre/9W",
            source="mail", intitule="Consultant AMOA F/H", entreprise="CGILANUM",
            lue=False, etat="jugee", verdict="considerer", volet="ppo", score=55,
            jugee_le=datetime.now(),
            analyse=json.dumps({"fit": "Vérifier le secteur et l'expérience demandée.",
                                "grille": {"metier": "fort"}}))
        db.session.add(n)
        db.session.commit()
        page = self.client.get("/jobs/").get_data(as_text=True)
        bloc = page[page.index("<strong>À lire</strong>"):]
        self.assertIn("Consultant AMOA F/H", bloc)
        self.assertIn("Vérifier le secteur", bloc)
        self.assertNotIn('id="collectee-{}"'.format(n.id),
                         page[:page.index("<strong>À lire</strong>")])
        self.assertNotIn(">55<", page)
        # La carte du jour montre son rang ; le score reste au survol.
        self.assertIn('title="Son rang parmi les offres du jour ; score 84 sur 100">1<', page)
        self.assertIn("J'ai postulé", page)
        self.assertIn("Ce que rapporte chaque site", page)

    def test_postule_puis_annule(self):
        self.client.post("/jobs/offres/{}/avis".format(self.o.id), data={"avis": "postule"})
        page = self.client.get("/jobs/").get_data(as_text=True)
        self.assertNotIn('id="collectee-{}"'.format(self.o.id), page)
        self.assertIn("1 candidature", page)
        self.assertIn("postulé le", page)
        self.client.post("/jobs/offres/{}/avis".format(self.o.id), data={"avis": ""})
        page = self.client.get("/jobs/").get_data(as_text=True)
        self.assertIn('id="collectee-{}"'.format(self.o.id), page)

    def test_offre_proposee_pour_une_lettre(self):
        refs = {o["ref"]: o for o in lettres.offres_recentes()}
        ref = "collectee:{}".format(self.o.id)
        self.assertIn(ref, refs)
        self.assertEqual(refs[ref]["entreprise"], "Petite Boîte")

    def test_encadre_a_analyser(self):
        """16/12/2026 : plus de tri à midi. L'encadré du haut compte ce qui
        attend, sans marquer la collecte comme lue, et offre le bouton."""
        db.session.add(OffreCollectee(url="https://example.org/offre/1",
                                      source="mail", etat="a_juger"))
        db.session.commit()
        a = job_matcher.a_analyser()
        n = len(collecte_offres.releve_collectes()[0])
        self.assertGreater(n, 0)
        self.assertEqual((a["collectes"], a["fichiers"], a["en_base"], a["total"]),
                         (n, 1, 1, n + 1))
        page = self.client.get("/jobs/").get_data(as_text=True)
        haut = page[page.index('class="jw-analyse"'):page.index('id="collectee-')]
        self.assertIn("Lancer l'analyse", haut)
        self.assertIn("1 offre à juger et {} offres Welcome to the Jungle.".format(n), haut)
        # Un lien du fichier déjà en base ne compte plus.
        db.session.add(OffreCollectee(url=collecte_offres.releve_collectes()[0][0]["url"],
                                      etat="jugee"))
        db.session.commit()
        b = job_matcher.a_analyser()
        self.assertEqual((b["collectes"], b["deja_vues"], b["total"]), (n - 1, 1, n))
        self.assertIn("pas encore\n    reliée", haut)
        self.assertNotIn("à midi", page)
        # Compter n'est pas lire : le fichier attend toujours le tri.
        self.assertEqual(job_matcher.a_analyser()["fichiers"], 1)

    def test_pipeline(self):
        """21/12/2026 : Samuel ne comprenait pas les chiffres. Le chemin des
        offres sur sept jours, chaque étape contenue dans la précédente, et
        l'écart entre collectées et jugées expliqué."""
        vieille = OffreCollectee(url="https://example.org/vieille", etat="jugee",
                                 verdict="postuler",
                                 created_at=datetime.now() - timedelta(days=9))
        db.session.add_all([
            vieille,
            OffreCollectee(url="https://example.org/a", etat="ecartee"),
            OffreCollectee(url="https://example.org/b", etat="deja_vue"),
            OffreCollectee(url="https://example.org/c", etat="nouvelle"),
            OffreCollectee(url="https://example.org/d", etat="jugee", verdict="ecarter"),
            OffreCollectee(url="https://example.org/e", etat="jugee", verdict="considerer"),
            OffreCollectee(url="https://example.org/f", etat="jugee", verdict="postuler",
                           avis="postule")])
        db.session.commit()
        p = job_matcher.pipeline()
        # self.o (setUp) : jugée, postuler, choisie aujourd'hui.
        self.assertEqual([e["n"] for e in p["etapes"]], [7, 4, 3, 1])
        self.assertEqual(p["etapes"][0]["part"], 100)
        self.assertEqual((p["ecartees"], p["en_attente"], p["postulees"]), (2, 1, 1))
        page = self.client.get("/jobs/").get_data(as_text=True)
        haut = page[page.index('class="jw-analyse"'):page.index('id="collectee-')]
        self.assertIn("Jugées par Claude", haut)
        self.assertIn('<b class="tnum">7</b>', haut)
        self.assertIn("2 écartées d&#39;office", haut)
        self.assertIn("1 en attente d&#39;analyse", haut)
        self.assertIn("Les 2 autres retenues attendent dans la réserve", haut)
        self.assertIn("Tu as postulé à 1.", haut)

    def test_bouton_trier(self):
        with mock.patch.object(job_matcher, "lancer", return_value=True) as lancer:
            r = self.client.post("/jobs/tri")
        self.assertEqual(r.status_code, 302)
        lancer.assert_called_once()


class TestOffresDuJour(Base):
    """18/12/2026 : au plus trois offres par jour, choisies par Claude en
    comparant les meilleures annonces lues du jour."""

    def offre(self, n, score=70, verdict="postuler", lue=True, **kw):
        o = OffreCollectee(url="https://x.example/{}".format(n), intitule="PO {}".format(n),
                           entreprise="Boîte {}".format(n), etat="jugee", verdict=verdict,
                           volet="po", score=score, lue=lue, jugee_le=datetime.now(),
                           texte="Annonce {} : vous cadrez et construisez.".format(n),
                           analyse=json.dumps({"fit": "Bon socle.", "plus": ["Équipe de 8."],
                                               "moins": ["« 3 ans »."]}), **kw)
        db.session.add(o)
        db.session.commit()
        return o

    def choisir(self, ids, **kw):
        vus = []

        def faux_appel(system, user, schema, effort, cache=True):
            vus.append(user)
            self.assertIs(schema, job_matcher.SCHEMA_CHOIX)
            return {"choix": [{"id": i, "raison": "Raison {}.".format(i)} for i in ids]}, {}

        with mock.patch.object(job_matcher, "_appel", side_effect=faux_appel), \
                mock.patch.object(job_matcher, "systeme", return_value="SKILL"):
            n, erreur = job_matcher.choisir(**kw)
        return n, erreur, vus

    def test_trois_au_plus_dans_l_ordre_de_claude(self):
        o = [self.offre(i, score=60 + i) for i in range(5)]
        faible = self.offre(10, score=40, verdict="considerer")
        non_lue = self.offre(11, score=70, verdict="considerer", lue=False)
        n, erreur, vus = self.choisir([o[1].id, o[4].id, 9999, o[0].id, o[2].id])
        self.assertEqual((n, erreur), (3, None))
        user = vus[0]
        self.assertIn("<mode>choix</mode>", user)
        self.assertIn("Il reste 3 places", user)
        self.assertIn("Points − : « 3 ans ».", user)
        self.assertIn("Annonce 4 : vous cadrez", user)
        self.assertNotIn("PO 10", user)          # sous le score minimum
        self.assertNotIn("PO 11", user)          # annonce non lue
        du_jour = job_matcher.offres_du_jour()
        self.assertEqual([(x.intitule, x.choix_rang, x.choix_raison) for x in du_jour["aujourdhui"]],
                         [("PO 1", 1, "Raison {}.".format(o[1].id)),
                          ("PO 4", 2, "Raison {}.".format(o[4].id)),
                          ("PO 0", 3, "Raison {}.".format(o[0].id))])
        self.assertIsNone(faible.choisie_le)
        self.assertIsNone(non_lue.choisie_le)

    def test_zero_est_une_reponse(self):
        self.offre(1)
        n, erreur, _ = self.choisir([])
        self.assertEqual((n, erreur), (0, None))
        self.assertEqual(job_matcher.offres_du_jour()["aujourdhui"], [])

    def test_une_offre_traitee_garde_sa_place(self):
        a, b, c, d = (self.offre(i) for i in range(4))
        self.choisir([a.id, b.id, c.id])
        job_matcher.donner_avis(a, "pas_pour_moi", "Trop de comités.")
        # Sans nouvelle offre jugée, le choix du jour ne se refait pas.
        n, _, vus = self.choisir([d.id], nouvelles=False)
        self.assertEqual((n, vus), (0, []))
        n, _, vus = self.choisir([d.id, b.id, c.id])
        self.assertEqual(n, 2)
        self.assertIn("Il reste 2 places", vus[0])
        self.assertIn("PO 0, Boîte 0 : pas pour lui (« Trop de comités. »)", vus[0])
        self.assertNotIn('<offre id="{}"'.format(a.id), vus[0])
        du_jour = job_matcher.offres_du_jour()
        self.assertEqual([x.intitule for x in du_jour["aujourdhui"]], ["PO 3", "PO 1"])
        self.assertIsNone(c.choisie_le)          # sortie au nouveau choix
        self.assertEqual((du_jour["choisies"], du_jour["traitees"]), (3, 1))

    def test_sans_claude_les_meilleurs_postuler(self):
        a = self.offre(1, score=75)
        b = self.offre(2, score=58, verdict="considerer")
        with mock.patch.object(job_matcher, "_appel",
                               side_effect=lettres.LettreErreur("limite atteinte")), \
                mock.patch.object(job_matcher, "systeme", return_value="SKILL"):
            n, erreur = job_matcher.choisir()
        self.assertEqual(n, 1)
        self.assertIn("limite atteinte", erreur)
        self.assertIsNotNone(a.choisie_le)
        self.assertIsNone(b.choisie_le)

    def test_trois_jours_en_haut(self):
        hier = datetime.now() - timedelta(days=1)
        vieille = datetime.now() - timedelta(days=job_matcher.JOURS_EN_HAUT)
        a = self.offre(1, choisie_le=hier, choix_rang=1)
        self.offre(2, choisie_le=vieille, choix_rang=1)
        c = self.offre(3, choisie_le=hier, choix_rang=2)
        job_matcher.donner_avis(c, "postule")
        du_jour = job_matcher.offres_du_jour()
        self.assertEqual([x.id for x in du_jour["en_retard"]], [a.id])
        self.assertEqual(du_jour["aujourdhui"], [])

    def test_le_tri_choisit_apres_avoir_juge(self):
        a = self.offre(1)

        def faux_appel(system, user, schema, effort, cache=True, modele=None):
            if schema is job_matcher.SCHEMA_CHOIX:
                return {"choix": [{"id": a.id, "raison": "La meilleure."}]}, {}
            return {"offres": []}, {}

        with mock.patch.object(job_matcher, "_appel", side_effect=faux_appel):
            tri = job_matcher.trier("main", avec_mails=False)
        self.assertEqual(tri.etat, "fini", tri.message)
        self.assertEqual(a.choix_raison, "La meilleure.")
        page = self.app.test_client().get("/jobs/").get_data(as_text=True)
        carte = page[page.index('id="collectee-{}"'.format(a.id)):]
        self.assertIn("La meilleure.", carte)
        self.assertIn("Points +", carte)
        self.assertIn("<summary>Lire l'annonce</summary>", carte)
        self.assertIn("Annonce 1 : vous cadrez", carte)
        self.assertIn("0 traitée sur\n      1", page)


if __name__ == "__main__":
    unittest.main()
