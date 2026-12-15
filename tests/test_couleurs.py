"""Les couleurs au choix : onze palettes, un cookie, rien d'autre ne change.

    python -m unittest tests.test_couleurs
"""
import re
import unittest

from app import create_app
from app.config import Config
from app.services import couleurs

# Les variables que style.css lit pour ses couleurs : une palette qui en
# oublie une garderait la teinte d'origine à cet endroit.
VARIABLES = {"--bg", "--card", "--bg-sunken", "--card-hover", "--border",
             "--border-strong", "--text", "--muted", "--muted-strong",
             "--accent", "--on-accent", "--accent-soft", "--accent-ring",
             "--danger", "--danger-soft", "--warn", "--info"}


def _luminance(hexa):
    def canal(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    h = hexa.lstrip("#")
    r, g, b = (canal(h[i:i + 2]) for i in (0, 2, 4))
    return .2126 * r + .7152 * g + .0722 * b


def contraste(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + .05) / (lb + .05)


class PalettesTest(unittest.TestCase):
    def test_l_origine_et_dix_ambiances(self):
        self.assertEqual(len(couleurs.PALETTES), 11)
        self.assertIn(couleurs.DEFAUT, couleurs.PALETTES)

    def test_chaque_palette_pose_toutes_les_variables(self):
        for cle, p in couleurs.PALETTES.items():
            with self.subTest(cle):
                self.assertEqual(set(p["variables"]), VARIABLES)

    def test_l_origine_reprend_style_css(self):
        with open("app/static/css/style.css", encoding="utf-8") as f:
            css = f.read()
        racine = css[css.index(":root {"):css.index("}", css.index(":root {"))]
        for k, v in couleurs.PALETTES["origine"]["variables"].items():
            with self.subTest(k):
                self.assertRegex(racine, re.escape(k) + r":\s*" + re.escape(v) + ";")

    def test_les_textes_restent_lisibles(self):
        # 4,5:1 pour le texte et les liens, 3:1 pour les textes secondaires.
        for cle, p in couleurs.PALETTES.items():
            v = p["variables"]
            with self.subTest(cle):
                self.assertGreaterEqual(contraste(v["--text"], v["--card"]), 7)
                self.assertGreaterEqual(contraste(v["--accent"], v["--card"]), 4.5)
                self.assertGreaterEqual(contraste(v["--on-accent"], v["--accent"]), 4.5)
                self.assertGreaterEqual(contraste(v["--muted"], v["--card"]), 3)


class ConfigTest(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"


class PageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(ConfigTest)

    def setUp(self):
        self.client = self.app.test_client()

    def test_sans_choix_c_est_l_origine(self):
        page = self.client.get("/couleurs/").get_data(as_text=True)
        self.assertIn('data-couleurs="origine"', page)
        self.assertNotIn("<style>:root{", page)
        for p in couleurs.PALETTES.values():
            self.assertIn(p["nom"], page)

    def test_choisir_pose_le_cookie_et_les_couleurs(self):
        r = self.client.post("/couleurs/nord")
        self.assertEqual(r.status_code, 302)
        self.assertIn("awen_couleurs=nord", r.headers["Set-Cookie"])
        page = self.client.get("/couleurs/").get_data(as_text=True)
        self.assertIn('data-couleurs="nord"', page)
        self.assertIn("<style>:root{--bg:#2e3440;", page)
        self.assertIn('content="#2e3440"', page)       # la barre du téléphone

    def test_une_palette_claire_le_dit_au_navigateur(self):
        self.client.post("/couleurs/japandi")
        page = self.client.get("/couleurs/").get_data(as_text=True)
        self.assertIn('data-schema="clair"', page)
        self.assertIn('name="color-scheme" content="light"', page)

    def test_une_palette_inconnue(self):
        self.assertEqual(self.client.post("/couleurs/inconnue").status_code, 404)
        self.client.set_cookie("awen_couleurs", "inconnue")
        page = self.client.get("/couleurs/").get_data(as_text=True)
        self.assertIn('data-couleurs="origine"', page)


if __name__ == "__main__":
    unittest.main()
