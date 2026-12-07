"""Nutrition : macros des recettes, cibles de la prise de masse, pesées.

Les macros des recettes sont calculées depuis leurs ingrédients pesés, pas
recopiées des sites : les fiches n'en donnent presque jamais, et quand elles
en donnent, on ne sait pas pour quelle portion. Les valeurs ci-dessous sont
celles des tables Ciqual (Anses) arrondies, pour 100 g de produit tel qu'on
le pèse en cuisine (cru, sec, égoutté pour les conserves). À ±10 % près :
assez pour piloter une prise de masse, pas pour une étiquette.
"""
from datetime import date, timedelta

# kcal, protéines, glucides, lipides pour 100 g.
ALIMENTS = {
    # Féculents (secs ou crus)
    "pates": (357, 12.5, 71, 1.6),
    "riz": (351, 7.5, 78, 0.7),
    "vermicelles_riz": (360, 6, 81, 0.6),
    "quinoa": (368, 14, 64, 6),
    "pomme_de_terre": (80, 2, 17, 0.1),
    "patate_douce": (86, 1.6, 20, 0.1),
    "farine": (350, 10, 73, 1.2),
    "fecule": (350, 0.3, 87, 0.1),
    "pain_de_mie": (255, 8.5, 45, 4),
    "pain_burger": (280, 9, 50, 5),
    "baguette": (270, 9, 56, 1.5),
    "chapelure": (380, 12, 72, 4),
    "pate_feuilletee": (400, 5.5, 37, 25),
    "flocons_avoine": (370, 13, 59, 7),
    "flocons_ble": (340, 11, 68, 2),
    "riz_souffle_choco": (400, 6, 85, 3),
    # Légumineuses
    "lentilles_corail": (340, 24, 50, 1.5),
    "lentilles_vertes": (330, 24, 48, 1.5),
    "lentilles_cuites": (116, 9, 17, 0.4),
    "pois_chiches_cuits": (130, 7, 16, 2.5),
    "haricots_rouges_cuits": (105, 8, 13, 0.6),
    # Viandes, poissons, œufs (crus)
    "blanc_poulet": (115, 23, 0, 2),
    "haut_cuisse": (145, 18, 0, 8),
    "cuisse_poulet": (200, 17.5, 0, 14.5),     # partie comestible, avec la peau
    "poulet_entier": (190, 18.5, 0, 13),       # chair et peau
    "boeuf_hache_15": (215, 17.5, 0, 15),
    "steak_boeuf": (140, 21, 0, 6),
    "chair_saucisse": (300, 13, 1, 27),
    "saucisse": (280, 15, 1, 24),
    "chorizo": (450, 24, 2, 38),
    "lardons": (270, 15, 0.5, 23),
    "jambon": (115, 20, 1, 3.5),
    "thon_naturel": (115, 26, 0, 1),
    "saumon": (205, 20, 0, 13.5),
    "cabillaud": (75, 17, 0, 0.7),
    "oeuf": (140, 12.5, 0.7, 9.8),             # un œuf moyen ≈ 55 g sans coquille
    "jaune_oeuf": (320, 16, 0.5, 27),
    # Produits laitiers
    "lait_entier": (64, 3.3, 4.8, 3.6),
    "lait_demi": (46, 3.3, 4.8, 1.6),
    "creme_30": (300, 2.4, 3, 30),
    "creme_15": (160, 2.7, 4, 15),
    "yaourt_nature": (70, 3.8, 5, 3.5),
    "yaourt_grec_2": (75, 10, 3.5, 2),
    "yaourt_grec": (120, 3.6, 4.5, 9.5),
    "fromage_blanc": (75, 7, 4, 3.2),
    "parmesan": (400, 33, 0, 29),
    "fromage_rape": (380, 28, 0, 29),           # emmental, gruyère
    "comte": (410, 27, 0, 34),
    "cantal": (375, 23, 0, 31),
    "bleu": (350, 20, 0, 29),
    "reblochon": (330, 20, 0, 27),
    "feta": (260, 15, 1, 22),
    "beurre": (745, 0.7, 0.6, 82),
    "whey": (380, 75, 8, 6),
    "lait_coco": (190, 1.8, 3, 19),
    # Matières grasses, oléagineux, sucré
    "huile": (900, 0, 0, 100),
    "cacahuetes": (600, 25, 13, 49),
    "amandes": (600, 21, 7, 52),
    "noix": (680, 15, 7, 65),
    "graines_tournesol": (590, 21, 14, 50),
    "graines_chia": (490, 17, 8, 31),
    "beurre_cacahuete": (610, 25, 13, 50),
    "chocolat_noir": (560, 8, 35, 42),
    "chocolat_lait": (540, 7, 57, 31),
    "pepites_chocolat": (500, 5, 60, 27),
    "cacao": (355, 20, 12, 21),
    "sucre": (400, 0, 100, 0),
    "miel": (320, 0.4, 80, 0),
    "dattes": (290, 2.5, 66, 0.4),
    "abricots_secs": (240, 3.5, 55, 0.5),
    "cranberries": (330, 0.2, 80, 1),
    "jus_pomme": (45, 0.1, 11, 0),
    "mirin": (240, 0.2, 43, 0),
    # Fruits et légumes
    "banane": (90, 1.1, 20, 0.3),
    "pomme": (52, 0.3, 12, 0.2),
    "avocat": (160, 2, 2, 15),
    "tomate": (18, 0.9, 3, 0.2),
    "tomates_conserve": (24, 1.2, 4, 0.2),
    "sauce_tomate": (50, 1.6, 7, 1.5),
    "concentre_tomate": (85, 4.5, 14, 0.5),
    "oignon": (40, 1.2, 8, 0.1),
    "poivron": (30, 1, 5, 0.3),
    "courgette": (17, 1.2, 2.5, 0.3),
    "champignons": (25, 3, 1.5, 0.3),
    "carotte": (40, 0.8, 8, 0.2),
    "epinards": (25, 2.8, 1.5, 0.4),
    "salade": (15, 1.3, 2, 0.2),
    "concombre": (13, 0.6, 2, 0.1),
    "pousses_soja": (30, 3, 4, 0.2),
    "petits_pois": (80, 5.5, 11, 0.4),
    "mais": (100, 3, 17, 1.5),
    "olives": (200, 1.6, 3, 20),
    # Condiments qui comptent
    "sauce_soja": (60, 8, 6, 0),
    "nuoc_mam": (40, 6, 4, 0),
    "moutarde": (150, 7, 4, 11),
}


def macros(ingredients, servings=1):
    """Macros par portion d'une recette.

    `ingredients` : des (libellé, grammes, clé) ; une clé None (sel, épices,
    herbes) ne compte pas. Renvoie kcal, protéines, glucides, lipides, arrondis
    comme on les lit : au kcal et au gramme.
    """
    total = [0.0, 0.0, 0.0, 0.0]
    for _label, grams, key in ingredients:
        if key is None or not grams:
            continue
        for i, v in enumerate(ALIMENTS[key]):
            total[i] += v * grams / 100
    n = servings or 1
    kcal, p, g, l = (t / n for t in total)
    return {"calories": int(round(kcal / 5) * 5), "protein_g": round(p),
            "carbs_g": round(g), "fat_g": round(l)}


# --- Cibles -----------------------------------------------------------------

TAILLE_CM = 186
POIDS_DEPART = 65.5          # pesée annoncée le 07/12/2026 : « 65-66 kg »
POIDS_CIBLE = 70.0
# Prise de masse sèche : +0,25 à 0,5 % du poids par semaine. À 65 kg, viser
# ~0,3 kg/semaine : assez pour construire, pas au point de stocker surtout du
# gras. 4,5 kg à prendre : environ quatre mois.
GAIN_HEBDO_KG = 0.3
MAINTENANCE_KCAL = 2600      # Mifflin-St Jeor × 1,55 (3-4 séances, bureau)

CIBLES = {
    "kcal": 2950,            # maintenance + ~350
    "proteines": (130, 150),  # 2 à 2,3 g/kg
    "lipides": (80, 95),      # ~25-28 % des calories, jamais sous 0,8 g/kg
    "glucides": (380, 420),   # le reste : le carburant des séances
}


DATE_DEPART = date(2026, 12, 7)


def reperes():
    """Les étapes de la reprise, datées au rythme visé depuis le départ."""
    etapes = [("Départ de la reprise", POIDS_DEPART), ("Cap 1", 67.0),
              ("Cap 2", 68.5), ("Objectif", POIDS_CIBLE)]
    return [(nom, kg, DATE_DEPART + timedelta(weeks=(kg - POIDS_DEPART) / GAIN_HEBDO_KG))
            for nom, kg in etapes]


def echeance(poids_actuel=POIDS_DEPART, depuis=None):
    """La date où les 70 kg tombent au rythme visé."""
    depuis = depuis or date.today()
    reste = max(0.0, POIDS_CIBLE - poids_actuel)
    return depuis + timedelta(weeks=reste / GAIN_HEBDO_KG)


def bilan_pesees(pesees, aujourdhui=None):
    """Lit les pesées et dit quoi faire.

    `pesees` : des (date, kg). On compare des moyennes de 7 jours plutôt que
    deux pesées isolées : un repas salé ou une séance de jambes font varier
    le poids d'un kilo d'un jour à l'autre. Renvoie None sans pesée.
    """
    if not pesees:
        return None
    aujourdhui = aujourdhui or date.today()
    pesees = sorted(pesees)
    dernier = pesees[-1][1]

    def moyenne(debut, fin):
        vals = [kg for d, kg in pesees if debut < d <= fin]
        return sum(vals) / len(vals) if vals else None

    cette_semaine = moyenne(aujourdhui - timedelta(days=7), aujourdhui)
    il_y_a_2 = moyenne(aujourdhui - timedelta(days=21), aujourdhui - timedelta(days=14))
    out = {
        "dernier": dernier,
        "moyenne": round(cette_semaine, 1) if cette_semaine else None,
        "reste": round(max(0.0, POIDS_CIBLE - (cette_semaine or dernier)), 1),
        "echeance": echeance(cette_semaine or dernier, aujourdhui),
        "rythme": None, "conseil": None, "niveau": "info",
    }
    if cette_semaine is None:
        out["conseil"] = "Pas de pesée cette semaine : pèse-toi 3 matins pour avoir une moyenne."
        return out
    if il_y_a_2 is None:
        out["conseil"] = ("Continue : 3 pesées par semaine, le matin à jeun. Le rythme se lit "
                          "après deux semaines de mesures.")
        return out
    rythme = (cette_semaine - il_y_a_2) / 2
    out["rythme"] = round(rythme, 2)
    if rythme < 0.1:
        out["conseil"] = ("Le poids stagne depuis deux semaines : ajoute 200 kcal par jour. "
                          "Le plus simple : 20 g de beurre de cacahuète dans le shake, "
                          "ou une cuillère d'huile d'olive de plus au déjeuner et au dîner.")
        out["niveau"] = "warn"
    elif rythme > 0.6:
        out["conseil"] = ("Tu prends plus de 0,6 kg par semaine : c'est surtout du gras. "
                          "Retire 200 kcal par jour (le dessert du soir, ou le pain).")
        out["niveau"] = "warn"
    else:
        out["conseil"] = "Bon rythme. Ne change rien."
        out["niveau"] = "ok"
    return out
