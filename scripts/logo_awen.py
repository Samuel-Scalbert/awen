"""Les images du logo Awen, tirées d'un seul dessin.

Le logo (choisi le 16/12/2026) est le symbole celte « awen » : trois points,
trois rayons, dans un cercle bordé d'un anneau de points. Dessin PixelLab
(proposition C11), recoloré au bleu #7aa2f7. Il est gardé tel quel dans
app/static/img/logo/awen-source.png (64 × 64) ; ce script en tire le reste :

- le favicon et l'icône d'écran d'accueil du site ;
- les deux calques du bandeau : l'anneau de points, qui tourne lentement,
  et tout le reste, immobile ;
- l'avant-plan de l'icône Android, sans cadre (le lanceur pose sa forme),
  et sa version monochrome pour les icônes à thème.

    python scripts/logo_awen.py
"""
import math
from pathlib import Path

from PIL import Image

RACINE = Path(__file__).resolve().parent.parent
SOURCE = RACINE / "app/static/img/logo/awen-source.png"
SITE = RACINE / "app/static/img/logo"
ANDROID = RACINE / "android/app/src/main/res"

FOND = (15, 17, 21)
FONDS = {FOND, (18, 21, 28)}
# Les rayons qui séparent les trois parties du dessin, comptés du centre.
# Au-delà de CADRE, le carré arrondi ; entre ANNEAU et CADRE, les points.
ANNEAU, CADRE = 22.0, 28.5


def partie(im, garder):
    """Une copie où seuls les pixels gardés restent ; le reste est transparent."""
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    src, dst = im.load(), out.load()
    c = (im.width - 1) / 2
    for y in range(im.height):
        for x in range(im.width):
            if garder(math.hypot(x - c, y - c), src[x, y][:3]):
                dst[x, y] = src[x, y]
    return out


def agrandir(im, cote):
    """Pixels nets, puis lissés à la taille voulue : ni flou ni escalier."""
    k = max(1, -(-cote // im.width)) * 2
    return im.resize((im.width * k, im.height * k), Image.NEAREST).resize((cote, cote), Image.LANCZOS)


def main():
    im = Image.open(SOURCE).convert("RGBA")

    # Le site : l'icône entière, puis les deux calques du bandeau.
    agrandir(im, 64).save(SITE / "awen-64.png")
    agrandir(im, 192).save(SITE / "awen-192.png")
    anneau = partie(im, lambda r, p: ANNEAU < r <= CADRE and p not in FONDS)
    fixe = partie(im, lambda r, p: not (ANNEAU < r <= CADRE) or p in FONDS)
    agrandir(anneau, 128).save(SITE / "awen-anneau.png")
    agrandir(fixe, 128).save(SITE / "awen-fixe.png")

    # Android : 108 dp à 4 px le dp, le dessin tenu dans les 66 dp centraux.
    symbole = partie(im, lambda r, p: r <= CADRE and p not in FONDS)
    toile, dessin = 432, 264
    fg = Image.new("RGBA", (toile, toile), (0, 0, 0, 0))
    fg.alpha_composite(agrandir(symbole, dessin), ((toile - dessin) // 2,) * 2)
    dossier = ANDROID / "drawable-nodpi"
    dossier.mkdir(exist_ok=True)
    fg.save(dossier / "ic_launcher_fg.png")
    mono = Image.new("RGBA", fg.size, (255, 255, 255, 0))
    mono.putalpha(fg.getchannel("A"))
    mono.save(dossier / "ic_launcher_mono.png")


if __name__ == "__main__":
    main()
