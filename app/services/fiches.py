"""Fiches techniques : régler la machine, se placer, bien exécuter.

Une fiche par exercice, repérée par le slug du programme (le même que les
images de static/img/exercises/). Elle s'ouvre sous chaque exercice de la
séance et se relit en entier sur la page Réglages (/workouts/reglages).

Les machines changent d'une salle à l'autre : les réglages disent à quoi
aligner quoi (l'axe du genou sur l'axe de la machine, les poignées à hauteur
de la poitrine), pas un numéro de cran. Le numéro, Samuel le note dans le
commentaire de séance la première fois.

Quatre parties, toutes facultatives :
- reglage : ce qu'on règle avant de s'asseoir ;
- placement : où mettre le corps ;
- astuces : comment faire la répétition ;
- erreur : la faute la plus courante, en une phrase.
"""

FICHES = {
    # ------------------------------------------------------------------ Push
    "developpe-incline": {
        "reglage": [
            "Siège réglé pour que les poignées partent à hauteur du haut des "
            "pectoraux, sous les clavicules : plus haut que la chest press.",
            "Si la poignée de départ se règle, prends un étirement franc mais "
            "sans tirer sur l'avant de l'épaule.",
        ],
        "placement": [
            "Omoplates serrées et basses, collées au dossier, poitrine sortie.",
            "Pieds à plat au sol, fesses au fond du siège.",
        ],
        "astuces": [
            "Coudes à 45-60° du buste, pas à l'horizontale : les épaules "
            "restent à l'abri.",
            "Pousse vers le haut et l'avant, arrête juste avant de verrouiller "
            "les coudes.",
            "Retour en 2 secondes, sans laisser la pile toucher.",
        ],
        "erreur": "Les épaules qui roulent vers l'avant en fin de poussée : "
                  "les omoplates restent collées au dossier jusqu'au bout.",
    },
    "chest-press": {
        "reglage": [
            "Siège réglé pour que les poignées soient au milieu de la poitrine, "
            "à la ligne des tétons.",
            "Poignées verticales (prise neutre) si les épaules sont sensibles.",
        ],
        "placement": [
            "Dos collé au dossier, omoplates serrées vers l'arrière et le bas.",
            "Pieds à plat, poignets droits dans l'alignement des avant-bras.",
        ],
        "astuces": [
            "Expire en poussant, inspire en revenant.",
            "Pense à rapprocher les coudes l'un de l'autre plutôt qu'à pousser "
            "les mains : les pectoraux travaillent mieux.",
            "Garde un léger fléchi des coudes en fin de poussée.",
        ],
        "erreur": "Le siège trop bas, poignées au niveau des épaules : ce sont "
                  "les épaules qui poussent, plus les pectoraux.",
    },
    "developpe-epaules": {
        "reglage": [
            "Siège réglé pour que les poignées partent à hauteur du menton ou "
            "juste au-dessus des épaules.",
        ],
        "placement": [
            "Dos plaqué au dossier, tête contre le dossier, ventre gainé.",
            "Coudes légèrement devant le buste, pas écartés à 180°.",
        ],
        "astuces": [
            "Pousse à la verticale sans verrouiller les coudes en haut.",
            "Redescends jusqu'au niveau des oreilles ou du menton, en contrôle.",
        ],
        "erreur": "Se cambrer pour finir la poussée : ça charge les lombaires "
                  "et transforme le mouvement en développé incliné.",
    },
    "triceps-press": {
        "reglage": [
            "Siège réglé pour que les poignées soient au niveau des côtes, "
            "coudes pliés à 90° en position haute.",
            "Cuissard ou ceinture serré s'il y en a un : tu ne dois pas "
            "décoller.",
            "Pense à l'appoint de 7,5 lb quand le cran ne suffit plus.",
        ],
        "placement": [
            "Buste droit, épaules basses, loin des oreilles.",
            "Coudes près du corps, dirigés vers l'arrière.",
        ],
        "astuces": [
            "Pousse vers le bas jusqu'à bras tendus et marque 1 seconde.",
            "Remonte lentement jusqu'à 90° seulement : plus haut, l'épaule "
            "prend le relais.",
        ],
        "erreur": "Se pencher en avant pour pousser avec les pectoraux et le "
                  "poids du corps.",
    },
    "triceps-poulie": {
        "reglage": [
            "Poulie en position haute.",
            "Corde de préférence : en l'écartant en bas, la contraction est "
            "plus complète qu'avec la barre.",
        ],
        "placement": [
            "Debout près de la poulie, un pied un peu devant, buste légèrement "
            "penché.",
            "Coudes collés aux flancs, et ils ne bougent plus.",
        ],
        "astuces": [
            "Seuls les avant-bras bougent : tends complètement, écarte la corde "
            "en bas, 1 seconde.",
            "Remonte jusqu'à 90° environ, sans laisser les coudes monter.",
        ],
        "erreur": "Les coudes qui partent devant et le buste qui pèse sur la "
                  "corde : c'est le dos qui tire, plus les triceps.",
    },

    "extension-nuque": {
        "reglage": [
            "Poulie en position basse, avec la corde ; ou un haltère tenu à "
            "deux mains.",
        ],
        "placement": [
            "Dos à la poulie, un pied devant, ventre gainé.",
            "Coudes au-dessus de la tête, pointés vers l'avant, près des "
            "oreilles.",
        ],
        "astuces": [
            "Descends les mains derrière la tête jusqu'à un bon étirement du "
            "triceps.",
            "Tends les bras vers le haut sans bouger les coudes.",
        ],
        "erreur": "Les coudes qui s'écartent sur les côtés : l'épaule prend le "
                  "relais.",
    },
    "pompes": {
        "placement": [
            "Mains un peu plus larges que les épaules, sous la poitrine.",
            "Corps gainé en planche, des talons à la tête.",
        ],
        "astuces": [
            "Coudes à 45° du buste, pas écartés à l'horizontale.",
            "La poitrine frôle le sol, puis pousse jusqu'aux bras tendus.",
        ],
        "erreur": "Les hanches qui s'affaissent ou qui montent en pointe.",
    },

    # ------------------------------------------------------------------ Pull
    "tirage-rapproche": {
        "reglage": [
            "Poulie haute avec la poignée triangle (prise serrée).",
            "Cuissards réglés pour bloquer le haut des cuisses.",
        ],
        "placement": [
            "Buste très légèrement incliné vers l'arrière, poitrine sortie.",
        ],
        "astuces": [
            "Abaisse d'abord les épaules, puis tire la poignée vers le haut de "
            "la poitrine, coudes le long du corps.",
            "Remontée lente jusqu'aux bras tendus.",
        ],
        "erreur": "Se balancer vers l'arrière pour descendre la charge.",
    },
    "pec-fly-rear-delt": {
        "reglage": [
            "En séance Pull, c'est la version arrière d'épaule : assis face au "
            "dossier, la poitrine contre le coussin.",
            "Bras de la machine ramenés tout à l'avant (réglage de départ des "
            "poignées), poignées à hauteur des épaules.",
            "Siège réglé pour que tes bras soient à l'horizontale en tenant "
            "les poignées.",
        ],
        "placement": [
            "Poitrine collée au coussin du début à la fin.",
            "Bras presque tendus, coudes légèrement fléchis et figés.",
        ],
        "astuces": [
            "Pense « écarter les coudes vers les murs » plutôt que « tirer ».",
            "Arrête-toi quand les bras sont dans l'alignement du corps, pas "
            "plus loin.",
            "Ne serre pas fort les omoplates : sinon c'est le haut du dos qui "
            "travaille à la place de l'arrière d'épaule.",
        ],
        "erreur": "Une charge trop lourde, qui oblige à donner des à-coups : ce "
                  "muscle est petit, il progresse avec du contrôle.",
    },
    "low-row": {
        "reglage": [
            "Siège réglé pour que les poignées arrivent à hauteur du bas des "
            "pectoraux.",
            "Coussin de poitrine réglé pour que, bras tendus, tu attrapes juste "
            "les poignées avec un léger étirement du dos.",
        ],
        "placement": [
            "Poitrine contre le coussin, buste droit, pieds bien calés.",
        ],
        "astuces": [
            "Démarre en tirant les épaules en arrière, puis amène les coudes "
            "vers l'arrière le long du corps.",
            "Serre les omoplates 1 seconde en fin de mouvement.",
            "Retour lent : laisse les omoplates s'écarter, c'est l'étirement "
            "qui fait travailler.",
        ],
        "erreur": "Tirer avec les bras et reculer le buste : le dos ne fait "
                  "presque rien, et les épaules montent vers les oreilles.",
    },
    "tractions": {
        "reglage": [
            "Cuissards réglés pour bloquer le haut des cuisses, pieds à plat : "
            "sans eux, la charge te soulève du siège.",
            "Siège réglé pour attraper les poignées bras tendus, avec un léger "
            "étirement des dorsaux.",
        ],
        "placement": [
            "Prise un peu plus large que les épaules, buste droit ou très "
            "légèrement incliné vers l'arrière.",
            "Poitrine sortie, regard vers le haut des poignées.",
        ],
        "astuces": [
            "Commence chaque répétition en abaissant les épaules, puis tire les "
            "coudes vers tes poches arrière.",
            "Amène les poignées vers le haut de la poitrine, pas derrière la "
            "nuque.",
            "Remontée en 2-3 secondes jusqu'à bras tendus.",
        ],
        "erreur": "Se balancer en arrière pour faire descendre la charge, ou "
                  "s'arrêter à mi-hauteur en remontant.",
    },
    "curl-marteau": {
        "reglage": [
            "Poulie en position basse, avec la corde.",
        ],
        "placement": [
            "Debout face à la poulie, à un petit pas, genoux souples.",
            "Coudes collés au corps, ils restent fixes.",
        ],
        "astuces": [
            "Paumes face à face tout du long (prise neutre).",
            "Monte jusqu'à ce que les avant-bras touchent presque les biceps, "
            "redescends en 2 secondes jusqu'à bras tendus.",
        ],
        "erreur": "Balancer le buste ou avancer les coudes pour monter la "
                  "charge.",
    },
    "curl-inverse": {
        "reglage": [
            "Poulie en position basse.",
            "Barre EZ (coudée) si elle est là : elle soulage les poignets mieux "
            "que la barre droite.",
        ],
        "placement": [
            "Prise en pronation (paumes vers le bas), largeur des épaules.",
            "Poignets droits, dans l'alignement des avant-bras, jamais cassés.",
        ],
        "astuces": [
            "Tempo lent et sans élan : ce sont les avant-bras qui travaillent.",
            "Au-delà de 18 kg le poignet fait mal : on progresse en "
            "répétitions, pas en charge.",
        ],
        "erreur": "Les poignets qui plient vers le bas en fin de montée : c'est "
                  "là que la douleur arrive.",
    },

    # ------------------------------------------------------------------ Legs
    "squat": {
        "reglage": [
            "Crochets du rack à hauteur du haut du sternum : tu sors la barre "
            "en tendant juste les jambes, sans te mettre sur la pointe des "
            "pieds.",
            "Barres de sécurité quelques centimètres sous la position basse : "
            "si une répétition échoue, tu poses la barre dessus.",
        ],
        "placement": [
            "Barre sur les trapèzes, pas sur la nuque ; mains un peu plus "
            "larges que les épaules, coudes sous la barre.",
            "Pieds largeur d'épaules, pointes ouvertes de 15 à 30°.",
        ],
        "astuces": [
            "Inspire et gaine le ventre avant chaque descente, souffle en haut.",
            "Genoux dans l'axe des pointes de pied, poids sur le milieu du pied.",
            "Descends aussi bas que tu restes le dos droit, et remonte en "
            "poussant le sol.",
        ],
        "erreur": "Les genoux qui rentrent vers l'intérieur à la remontée, ou "
                  "les talons qui décollent.",
    },
    "leg-extension": {
        "reglage": [
            "Dossier réglé pour que ton genou soit en face de l'axe de rotation "
            "de la machine (souvent un point de couleur).",
            "Coussin de cheville en bas du tibia, juste au-dessus du pied.",
            "Butée de départ à environ 90° de flexion du genou.",
        ],
        "placement": [
            "Dos et fesses collés au dossier.",
            "Mains sur les poignées pour rester assis.",
        ],
        "astuces": [
            "Monte jusqu'aux jambes tendues et marque 1 seconde de "
            "contraction.",
            "Redescends en 2-3 secondes sans laisser retomber la pile.",
        ],
        "erreur": "Décoller les fesses ou donner un coup de hanches pour lancer "
                  "la charge.",
    },
    "leg-curl": {
        "reglage": [
            "Genou en face de l'axe de rotation de la machine.",
            "Coussin des jambes juste au-dessus des talons, sur le bas des "
            "mollets, pas sur le tendon d'Achille.",
            "Machine assise : coussin de cuisse serré juste au-dessus des "
            "genoux, il t'empêche de décoller.",
        ],
        "placement": [
            "Assis : dos plaqué au dossier. Allongé : hanches collées au banc.",
        ],
        "astuces": [
            "Pointes de pied tirées vers les tibias : les ischios tirent plus "
            "fort.",
            "Plie au maximum, marque 1 seconde, et contrôle la remontée.",
        ],
        "erreur": "Les hanches qui se soulèvent (allongé) ou le dos qui se "
                  "cambre pour finir la répétition.",
    },
    "mollets": {
        "reglage": [
            "Machine debout : épaulières réglées pour que tu sois jambes "
            "tendues, talons libres de descendre sous la marche.",
            "À la presse : avant des pieds en bas du plateau, talons dans le "
            "vide, sécurités en place.",
        ],
        "placement": [
            "La boule du pied (sous les orteils) sur le bord, pieds parallèles "
            "largeur de hanches.",
            "Genoux tendus mais pas verrouillés.",
        ],
        "astuces": [
            "Descends le talon le plus bas possible et tiens l'étirement 1-2 "
            "secondes.",
            "Monte sur la pointe au maximum, 1 seconde en haut.",
            "Pas de rebond : le mollet travaille surtout en étirement.",
        ],
        "erreur": "Des petits rebonds rapides en amplitude courte : beaucoup "
                  "de répétitions pour presque rien.",
    },

    # ------------------------------------------------------------------ Plyo
    "plyo-saut-vertical": {
        "reglage": [
            "Sol ferme et non glissant, près d'un mur.",
            "Un repère au mur (ruban, craie) pour voir ta hauteur.",
        ],
        "placement": [
            "Pieds largeur de hanches, bras le long du corps.",
        ],
        "astuces": [
            "Descente rapide en quart ou demi-squat, et rebondis aussitôt.",
            "Lance les bras de l'arrière vers le haut en même temps que tu "
            "pousses.",
            "Réception sur l'avant des pieds, genoux fléchis dans l'axe.",
            "Repos complet entre les sauts : chaque saut doit être maximal.",
        ],
        "erreur": "Les genoux qui rentrent vers l'intérieur à la réception.",
    },
    "plyo-approche": {
        "reglage": [
            "Trois ou quatre mètres d'élan, sol ferme.",
        ],
        "placement": [
            "Droitier : appuis gauche, droite, gauche (l'inverse si tu es "
            "gaucher).",
        ],
        "astuces": [
            "Accélère : le dernier pas est le plus long et le plus rapide.",
            "Pose les deux derniers appuis talon puis pointe, presque ensemble, "
            "pour transformer la vitesse en hauteur.",
            "Bras lancés loin derrière sur l'avant-dernier appui, puis vers le "
            "haut.",
            "Réception sur les deux pieds, genoux fléchis.",
        ],
        "erreur": "Ralentir avant de sauter : toute la vitesse de l'élan est "
                  "perdue.",
    },
    "plyo-tuck": {
        "placement": [
            "Pieds largeur de hanches, buste droit.",
        ],
        "astuces": [
            "Monte les genoux vers la poitrine, ne descends pas le buste vers "
            "les genoux.",
            "Contact au sol le plus court possible, comme un ressort.",
            "Arrête la série dès que les genoux ne montent plus aussi haut.",
        ],
        "erreur": "S'enrouler vers l'avant pour aller chercher les genoux.",
    },
    "plyo-corde": {
        "reglage": [
            "Corde à la bonne longueur : un pied dessus, les poignées "
            "arrivent sous les aisselles.",
        ],
        "placement": [
            "Jambes quasi tendues, sur l'avant des pieds, talons qui ne "
            "touchent jamais.",
        ],
        "astuces": [
            "Tout vient de la cheville : c'est le ressort du saut.",
            "Petits sauts rapides, quelques centimètres suffisent.",
            "Poignets qui tournent, coudes près du corps.",
        ],
        "erreur": "Plier les genoux à chaque saut : la cheville ne travaille "
                  "plus.",
    },
    "plyo-box-jump": {
        "reglage": [
            "Box stable et non glissante. Hauteur : celle où tu atterris sans "
            "descendre plus bas qu'un quart de squat.",
        ],
        "placement": [
            "Debout à 30 cm de la box, pieds largeur de hanches.",
        ],
        "astuces": [
            "Bras lancés vers le haut, saute vers le haut plus que vers "
            "l'avant.",
            "Atterris en douceur, au centre de la box, genoux dans l'axe.",
            "Redescends en marchant, jamais en sautant en arrière.",
        ],
        "erreur": "Une box trop haute où l'on atterrit en squat complet : on "
                  "entraîne la souplesse des hanches, pas la détente.",
    },
    "plyo-lateral": {
        "placement": [
            "Sur une jambe, genou fléchi, buste légèrement penché vers l'avant.",
        ],
        "astuces": [
            "Pousse fort sur le côté et réceptionne-toi sur l'autre pied.",
            "Tiens la réception une seconde avant de repartir : c'est la "
            "stabilité qui compte.",
            "8 par côté.",
        ],
        "erreur": "Le genou qui part vers l'intérieur à la réception.",
    },
    "plyo-longueur": {
        "reglage": [
            "Un repère au sol pour le départ, et de quoi mesurer de temps en "
            "temps.",
        ],
        "placement": [
            "Pieds largeur de hanches, pointes derrière la ligne.",
        ],
        "astuces": [
            "Grand balancement de bras vers l'arrière, puis lance-les vers "
            "l'avant en sautant.",
            "Ramène les genoux devant en l'air, réception sur les deux pieds, "
            "genoux fléchis.",
            "La distance est ton indicateur de puissance : note-la.",
        ],
        "erreur": "Tomber en arrière à la réception : la distance ne compte "
                  "pas.",
    },
    "plyo-depth": {
        "reglage": [
            "Box de 30 à 40 cm, pas plus : plus haut, le choc dépasse ce que "
            "les tendons absorbent.",
        ],
        "placement": [
            "Debout au bord de la box.",
        ],
        "astuces": [
            "Fais un pas dans le vide : on descend, on ne saute pas de la box.",
            "Touche le sol sur les deux pieds et renvoie immédiatement, le plus "
            "haut possible.",
            "4 répétitions parfaites, repos complet entre chaque.",
        ],
        "erreur": "Rester au sol trop longtemps : sans rebond immédiat, "
                  "l'exercice perd tout son intérêt.",
    },
    "plyo-squat-jump": {
        "placement": [
            "Pieds largeur d'épaules, mains derrière la tête ou bras libres.",
        ],
        "astuces": [
            "Descends à mi-cuisse, puis explose jusqu'à l'extension complète.",
            "Réception souple, genoux dans l'axe, et enchaîne.",
            "Avant le squat lourd, jamais après.",
        ],
        "erreur": "Descendre trop bas : le saut devient lent.",
    },
    "plyo-fentes": {
        "placement": [
            "En fente, genou avant au-dessus de la cheville, buste droit.",
        ],
        "astuces": [
            "Saute et inverse les jambes en l'air.",
            "Réception souple dans la même fente, de l'autre côté.",
            "6 par jambe.",
        ],
        "erreur": "Le genou arrière qui tape le sol à la réception.",
    },
}

PARTIES = (("reglage", "⚙️ Réglage"), ("placement", "🧍 Placement"),
           ("astuces", "💡 Astuces"))


def fiche(slug):
    """La fiche d'un exercice, ou None s'il n'en a pas."""
    return FICHES.get(slug)
