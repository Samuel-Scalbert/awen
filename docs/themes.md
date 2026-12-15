# Thèmes et couleurs d'Awen

Projet annexe du 15 décembre 2026. Point de départ : se lasser des couleurs
d'Awen et vouloir choisir son ambiance. Règle fixée dès le début : **on ne
change aucune information**, seulement le ressenti général de l'application.

Le projet s'est fait en deux temps : un labo pour explorer (douze thèmes
complets, avec polices, mises en page et pixel art), puis une première
version en service, plus simple, où l'on ne change que les couleurs.

## En service : les couleurs au choix

Page **Couleurs** (`/couleurs/`), accessible en bas de l'accueil, dans
« Aussi dans Awen ». Onze palettes : celle d'origine et les dix ambiances du
catalogue ci-dessous. Chaque tuile est peinte avec sa propre palette, on voit
donc le résultat avant de choisir. Le choix est gardé un an dans un cookie
(`awen_couleurs`) et vaut pour un seul appareil : le téléphone et le PC
peuvent avoir des couleurs différentes.

Fonctionnement :

- `app/services/couleurs.py` contient les palettes. Chacune définit les
  17 variables de couleur de `style.css` (`--bg`, `--card`, `--text`,
  `--accent`, etc.). Les teintes douces (`--accent-soft`, `--accent-ring`,
  `--danger-soft`) sont calculées à partir des couleurs de base.
- `base.html` insère un petit `<style>` qui redéfinit ces variables. Il n'y en
  a pas pour l'origine, que `style.css` porte déjà. `theme-color` et
  `color-scheme` suivent la palette, la barre du téléphone change donc aussi.
- L'en-tête, la barre d'onglets, le halo du haut de page et les survols de
  tableau calculaient leur couleur à partir de valeurs écrites en dur. Ils
  partent maintenant des variables, via `color-mix()`. Avec la palette
  d'origine, le rendu est identique.
- Les deux palettes claires (Cottagecore, Japandi) posent
  `data-schema="clair"`. À la fin de `style.css`, ce réglage allège les
  ombres et fonce les teintes fixes pour qu'elles restent lisibles : familles
  de rôles, pastilles des sites d'offres, volets, marqueurs du coach, lien
  Jarvis.
- `tests/test_couleurs.py` vérifie quatre choses :
  - chaque palette définit toutes les variables ;
  - la palette d'origine reprend exactement `style.css` ;
  - les contrastes restent suffisants (texte 7:1, accent et texte sur accent
    4,5:1, texte secondaire 3:1) ;
  - le cookie fonctionne.

Pour **ajouter une palette** : une entrée dans `PALETTES`, puis
`python -m unittest tests.test_couleurs`. Le test des contrastes signale une
couleur trop pâle.

## Le catalogue des dix ambiances

Six palettes d'éditeurs de code, parmi les plus téléchargées, et quatre
esthétiques nées sur les réseaux :

| Ambiance | Famille | L'idée |
|---|---|---|
| Catppuccin | palette | Pastels doux sur un fond sombre velouté |
| Dracula | palette | Nuit violette et néons rose et vert |
| Nord | palette | Arctique : gris-bleu, givre, calme scandinave |
| Tokyo Night | palette | Les néons de Tokyo la nuit, bleu et violet |
| Gruvbox | palette | Rétro chaud, un salon des années 70 |
| Rosé Pine | palette | Rose fané et vert sapin, élégant sans briller |
| Dark academia | esthétique | Vieille bibliothèque : bois, cuir, parchemin, bougie |
| Cottagecore | esthétique | La campagne : lin, sauge, fleurs séchées (claire) |
| Synthwave | esthétique | Coucher de soleil néon des années 80 |
| Japandi | esthétique | Japon et Scandinavie : bois clair, pierre, sobriété (claire) |

## Le labo : douze thèmes complets

Le labo est une copie de travail séparée : le worktree
`awen-themes-lab`, branche `lab/themes`, qui reste locale. Il tourne sur le
port 5001 avec une copie en lecture seule de la base. On y change aussi les
polices, la mise en page de l'accueil et les décors. La page `/themes/`
montre les aperçus côte à côte.

### Première version

Cinq ambiances demandées au départ : cozy, work, épuré, fancy et gamified.
Retour : « ils manquent tous de quelque chose qui les différencie ». Il fallait
des sites lisibles et agréables, avec un ressenti professionnel, chacun
reconnaissable au premier coup d'œil.

### Deuxième version : une signature par thème

Les quatre ambiances :

- **Cozy, « bureau du soir »** : des fiches de papier tenues par du scotch
  de couleur, sur un bureau en noyer éclairé par une lampe. La date est écrite
  à la main (Caveat), le coach est un post-it et la courbe est sur papier
  quadrillé.
- **Work, « cockpit »** : sur grand écran, le menu devient un rail bleu nuit
  à gauche. L'accueil devient un tableau de bord sur 12 colonnes, avec
  progression et coach côte à côte (IBM Plex Sans).
- **Épuré, « la page »** : du blanc et de l'encre, aucune boîte. Une grille
  suisse met chaque intitulé dans une colonne à gauche, et la date est très
  grande (Hanken Grotesk).
- **Fancy, « palace »** : émeraude et or champagne, art déco. Un éventail
  doré derrière la date et des coins dorés sur chaque bloc (Poiret One,
  Jost).

Les sept mondes de jeu, en pixel art, avec une loutre comme mascotte :

- **Quête** : palette Sweetie 16, ciel étoilé, cadres à rivets.
- **Médiéval** : planches de bois, blocs en parchemin, date sur une bannière
  fendue (Jacquard 12).
- **Forêt** : nuit dans les bois, lucioles, cadres de bois moussu, sapins à
  l'horizon (Jersey 10).
- **Cyberpunk** : néon rose et cyan, lignes de balayage, titres dédoublés,
  boutons à coins coupés (Sixtyfour, VT323).
- **Neige** : ciel pâle, flocons qui tombent doucement, cadres enneigés,
  montagnes (Tiny5).
- **Dracula** : la palette Dracula, une lune de sang, un manoir gothique
  (Jacquarda Bastarda 9).
- **Grimdark** : métal sombre, bandes de danger, chiffres en vert phosphore,
  forteresse à l'horizon (Handjet, VT323). C'est le « space marine 40k »
  demandé, dans le même esprit mais sans aucun nom ni emblème de Warhammer
  40k, pour ne pas toucher à ses droits.

Chaque monde a sa loutre animée (5 images), un cadre 9-slice, dix icônes de
menu et un horizon. Tout a été dessiné avec PixelLab, pour environ
160 générations en tout. Dans le labo, `jeux.css` est produit par
`scripts/themes_jeux.py`, qui contient les identifiants PixelLab et les
variables de chaque monde : c'est le script qu'il faut modifier, pas le
fichier CSS.

### Ce que le labo a appris

- **Un fond clair global casse les autres pages.** Cozy et Médiéval mettaient
  du papier comme fond de toutes les cartes ; ailleurs que sur l'accueil, le
  texte restait clair sur clair. Le papier est donc réservé aux blocs de
  l'accueil, qui reçoivent leur propre encre foncée.
- **Les polices gothiques ont des chiffres anciens** : « 15 » s'y lit « ış ».
  Les chiffres viennent d'une autre police (Jersey 10) grâce à
  `unicode-range`. Pixelify Sans a aussi un « 5 » qui ressemble à un « S ».
- **Pas de lettre gothique en petit** : les intitulés, étiquettes et boutons
  passent dans une police pixel lisible.
- **Ne pas styler `button` en bloc** : les choix de séance de la page Muscu
  sont des boutons, et ils prenaient l'allure des boutons d'action.
- **Sur téléphone, les cadres dessinés mangent la largeur** : sous 52 rem,
  ils sont réduits d'un tiers.
- `create_font` de PixelLab ne dessine pas les accents : inutilisable en
  français. Les polices viennent de Google Fonts.

### Avant de mettre un thème complet en service

- Télécharger les images PixelLab dans `static/img/` au lieu de les charger
  depuis les serveurs de PixelLab.
- Héberger les polices au lieu de passer par Google Fonts.
- Choisir les thèmes à garder.
