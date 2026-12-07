"""Le livre de recettes de la prise de masse.

Recettes trouvées sur des sites français (750g surtout, Protéalpes pour la
nutrition sportive) en décembre 2026, choisies pour un budget serré, des
produits de supermarché, le meal prep du dimanche ou les soirs pressés.

Chaque fiche garde sa source : site, auteur, lien, note affichée sur le site
le jour de la lecture, et une page où trouver d'autres recettes de la même
source. Les listes d'ingrédients reprennent celles des fiches ; quand une
quantité a été changée pour la prise de masse, le libellé ou le conseil le
dit. Les étapes sont réécrites en quelques phrases : le détail est sur la
fiche d'origine.

Chaque ingrédient porte son poids en grammes et sa clé dans
services/nutrition.ALIMENTS : les macros affichées en sont calculées, par
portion. Une clé None (sel, épices, herbes, bouillon) ne compte pas.

Ajouter une recette ici suffit : elle entre dans la base au prochain
démarrage (seed.sync_recettes), sans toucher à celles qui y sont déjà, ni
aux notes que tu leur as mises.
"""

CATEGORIES = [
    ("pates", "Pâtes"),
    ("riz", "Riz & bowls"),
    ("plats", "Plats du quotidien"),
    ("oeufs-poisson", "Œufs & poisson"),
    ("legumineuses", "Légumineuses"),
    ("petit-dej", "Petit-déj"),
    ("sucre", "Sucré & snacks"),
    ("shakes", "Shakes"),
]

TAGS = {
    "meal-prep": "Meal prep",
    "rapide": "Rapide",
    "four": "Four / airfryer",
    "budget": "Petit budget",
}


def _src(site, auteur, url, autres, note):
    return {"source_name": site, "source_author": auteur, "source_url": url,
            "source_more_url": autres, "source_rating": note}


def _750(auteur, slug, autres, note):
    return _src("750g", auteur, f"https://www.750g.com/{slug}.htm", autres, note)


PROTEALPES = "https://protealpes.com/recettes/prise-de-masse/"
PROTEALPES_PDJ = "https://protealpes.com/recettes/prise-de-masse/petit-dejeuner/"
PROTEALPES_NOTE = "pas de note (site de nutrition sportive)"


RECETTES = [
    # ------------------------------------------------------------------ Pâtes
    dict(
        name="Pâtes carbonara", category="pates", servings=4, prep_minutes=30,
        tags=("rapide", "budget"),
        **_750("Rosset Marlène", "pates-carbonara-r7084",
               "https://www.750g.com/recettes-plats/pates/carbonara/", "3,9/5 · 365 avis"),
        ingredients=[
            ("400 g de spaghetti (200 g dans la fiche)", 400, "pates"),
            ("200 g de lardons fumés", 200, "lardons"),
            ("1 oignon", 100, "oignon"),
            ("4 œufs (2 dans la fiche)", 220, "oeuf"),
            ("80 g de parmesan râpé", 80, "parmesan"),
            ("20 cl de crème légère (facultatif)", 200, "creme_15"),
            ("Ciboulette, sel, poivre", None, None),
        ],
        steps=[
            "Faire revenir l'oignon émincé et les lardons à sec, 5 min.",
            "Battre les œufs avec le parmesan, beaucoup de poivre, et la crème si tu en mets.",
            "Cuire les pâtes al dente ; garder une louche d'eau de cuisson.",
            "Hors du feu, mélanger pâtes, lardons et œufs avec un peu d'eau de cuisson, "
            "en remuant vite : la chaleur des pâtes lie la sauce sans faire d'omelette.",
            "Ciboulette, poivre et parmesan en plus au service.",
        ],
        conseil="La fiche prévoit 50 g de pâtes par personne : ici 100 g, et 4 œufs au lieu "
                "de 2 pour les protéines. Sans crème c'est la version italienne ; avec, elle "
                "est plus facile à réussir et ajoute 80 kcal par assiette.",
        notes="Se mange tout de suite : réchauffée, la sauce graine.",
    ),
    dict(
        name="Spaghetti au thon à l'italienne", category="pates", servings=4, prep_minutes=35,
        tags=("meal-prep", "budget"),
        **_750("Pauline (La p'tite cuisine de Pauline)", "spaghetti-au-thon-a-litalienne-r73931",
               "https://www.750g.com/recettes-plats/pates/spaghetti/", "4,2/5 · 124 avis"),
        ingredients=[
            ("400 g de spaghetti", 400, "pates"),
            ("2 grosses boîtes de thon au naturel (environ 300 g égoutté)", 300, "thon_naturel"),
            ("100 g de concentré de tomates", 100, "concentre_tomate"),
            ("80 g d'olives noires", 80, "olives"),
            ("50 g de câpres", None, None),
            ("1 gros oignon", 150, "oignon"),
            ("2 gousses d'ail", None, None),
            ("15 cl de vin blanc ou de bouillon de légumes", None, None),
            ("3 c. à s. d'huile d'olive (2 dans la fiche)", 30, "huile"),
            ("80 g de parmesan râpé", 80, "parmesan"),
        ],
        steps=[
            "Faire revenir l'oignon émincé dans l'huile, ajouter le thon égoutté et l'ail, 5 min.",
            "Ajouter le concentré, déglacer au vin blanc ou au bouillon, poivrer, saler peu.",
            "Olives et câpres, puis 15 min à feu doux.",
            "Cuire les pâtes 1 min de moins que le paquet et les finir dans la sauce avec un peu "
            "d'eau de cuisson.",
            "Parmesan au service.",
        ],
        conseil="Le thon en boîte est l'une des protéines les moins chères. Une cuillère d'huile "
                "de plus que la fiche : c'est la façon la plus simple de rendre un plat maigre "
                "plus calorique.",
        notes="3 jours au frigo : bon candidat au meal prep.",
    ),
    dict(
        name="Lasagnes à la bolognaise", category="pates", servings=6, prep_minutes=60,
        tags=("meal-prep", "four"),
        **_750("Chef Christophe", "lasagnes-gourmandes-a-la-bolognaise-r96904",
               "https://www.750g.com/auteur/665", "4,4/5 · 144 avis"),
        ingredients=[
            ("12 feuilles de lasagnes (environ 250 g)", 250, "pates"),
            ("100 g de fromage râpé", 100, "fromage_rape"),
            ("Bolognaise : 600 g de bœuf haché 15 % (450 g dans la fiche)", 600, "boeuf_hache_15"),
            ("1,2 kg de pulpe de tomate", 1200, "tomates_conserve"),
            ("1 oignon", 100, "oignon"),
            ("1 carotte", 80, "carotte"),
            ("4 c. à s. de concentré de tomates", 60, "concentre_tomate"),
            ("2 c. à s. d'huile d'olive", 20, "huile"),
            ("Thym, piment d'Espelette, sel, poivre", None, None),
            ("Béchamel : 1 l de lait entier", 1000, "lait_entier"),
            ("50 g de farine", 50, "farine"),
            ("50 g de beurre", 50, "beurre"),
            ("Noix de muscade", None, None),
        ],
        steps=[
            "Dorer le bœuf dans l'huile, ajouter oignon et carotte hachés et le thym, puis la "
            "pulpe et le concentré ; mijoter 20 min.",
            "Béchamel : fondre le beurre, ajouter la farine, cuire 1 min, verser le lait chaud "
            "petit à petit en fouettant, 4-5 min. Pas trop épaisse, sinon les feuilles cuisent mal.",
            "Monter en couches : feuilles, bolognaise, béchamel ; finir par béchamel et fromage.",
            "40 min au four à 180 °C.",
        ],
        conseil="Le plat de meal prep par excellence : 6 parts d'un coup, meilleur le lendemain. "
                "Plus de bœuf que la fiche et du lait entier dans la béchamel, pour les protéines "
                "et les calories.",
        notes="4 jours au frigo, se congèle en parts.",
    ),
    dict(
        name="Gratin de pâtes au jambon", category="pates", servings=4, prep_minutes=35,
        tags=("meal-prep", "four", "budget"),
        **_750("Lacoste", "gratin-de-pates-au-jambon-r14843",
               "https://www.750g.com/recettes-plats/traditionnels/gratin/pates/", "4,3/5 · 890 avis"),
        ingredients=[
            ("400 g de pâtes courtes (300 g dans la fiche)", 400, "pates"),
            ("20 cl de crème fraîche épaisse", 200, "creme_30"),
            ("6 tranches de jambon (4 dans la fiche)", 270, "jambon"),
            ("100 g de gruyère râpé", 100, "fromage_rape"),
            ("1 œuf", 55, "oeuf"),
            ("20 g de beurre", 20, "beurre"),
            ("Sel, poivre, muscade", None, None),
        ],
        steps=[
            "Cuire les pâtes al dente dans beaucoup d'eau salée, égoutter.",
            "Mélanger avec la crème, l'œuf battu et le jambon en dés.",
            "Verser dans un plat beurré, couvrir de gruyère.",
            "10 à 15 min à 180 °C, avec une feuille d'alu si ça dore trop vite.",
        ],
        conseil="La fiche la plus commentée de la sélection (890 avis). Plus de pâtes et de jambon "
                "pour en faire un vrai repas. Version plus protéinée : la moitié de la crème "
                "remplacée par du fromage blanc, comme le propose la fiche. Avec 150 à 200 g de légumes surgelés à côté (haricots verts, brocoli, poêlée) : la recette n'en a pas.",
        notes="3 jours au frigo ; réchauffer avec un trait de lait.",
    ),
    dict(
        name="Gratin de pâtes au poulet et champignons", category="pates", servings=4,
        prep_minutes=45, tags=("meal-prep", "four"),
        **_750("Garbolino7", "gratin-de-pates-au-poulet-et-champignons-r52314",
               "https://www.750g.com/recettes-plats/traditionnels/gratin/pates/", "4,1/5 · 54 avis"),
        ingredients=[
            ("500 g de pâtes", 500, "pates"),
            ("4 escalopes de poulet (environ 520 g)", 520, "blanc_poulet"),
            ("250 g de champignons émincés", 250, "champignons"),
            ("25 cl de crème fraîche", 250, "creme_30"),
            ("40 g de parmesan", 40, "parmesan"),
            ("1 sachet de gruyère râpé (100 g)", 100, "fromage_rape"),
            ("1 c. à s. d'huile", 10, "huile"),
            ("Sel, poivre", None, None),
        ],
        steps=[
            "Cuire les pâtes al dente.",
            "Dorer le poulet en dés dans l'huile, ajouter les champignons.",
            "Crème, parmesan, sel, poivre ; laisser réduire un peu.",
            "Mélanger avec les pâtes dans un plat, couvrir de gruyère, gratiner 15 min à 200 °C "
            "(la fiche ne donne pas la cuisson).",
        ],
        conseil="Le plus complet des plats de pâtes : plus de 50 g de protéines par part. Idéal "
                "pour le dimanche.",
        notes="3-4 jours au frigo.",
    ),
    dict(
        name="One pot pasta au poulet", category="pates", servings=2, prep_minutes=25,
        tags=("rapide",),
        **_750("Pascale Weeks", "one-pot-pasta-r99002",
               "https://www.750g.com/auteur/193744", "4,3/5 · 71 avis"),
        ingredients=[
            ("250 g de spaghetti (180 g dans la fiche)", 250, "pates"),
            ("250 g de blanc de poulet en dés (ajout)", 250, "blanc_poulet"),
            ("60 cl de bouillon de volaille", None, None),
            ("12 tomates cerise", 180, "tomate"),
            ("1 courgette", 200, "courgette"),
            ("1 oignon nouveau", 50, "oignon"),
            ("1 carotte", 80, "carotte"),
            ("1 c. à s. de concentré de tomates", 15, "concentre_tomate"),
            ("75 g de parmesan", 75, "parmesan"),
            ("1 c. à s. d'huile d'olive", 10, "huile"),
        ],
        steps=[
            "Tout mettre cru dans une grande sauteuse : pâtes, poulet, légumes coupés, concentré.",
            "Couvrir de bouillon, saler peu.",
            "Cuire à feu moyen 10 à 12 min en remuant de temps en temps : les pâtes boivent le "
            "bouillon, rien à égoutter.",
            "Parmesan et filet d'huile au service.",
        ],
        conseil="Une casserole, 25 min : la recette des soirs sans courage. Le poulet vient des "
                "commentaires de la fiche ; sans lui, le plat manque de protéines.",
        notes="Meilleure tout de suite ; 2 jours au frigo.",
    ),
    dict(
        name="Tagliatelles au chorizo et parmesan", category="pates", servings=4, prep_minutes=25,
        tags=("rapide",),
        **_750("La cuillère aux mille délices", "tagliatelles-au-chorizo-parmesan-r93946",
               "https://www.750g.com/recettes-plats/pates/tagliatelle/", "4,8/5 · 16 avis"),
        ingredients=[
            ("400 g de tagliatelles (300 g dans la fiche)", 400, "pates"),
            ("150 g de chorizo doux (100 g dans la fiche)", 150, "chorizo"),
            ("20 cl de crème fraîche", 200, "creme_30"),
            ("100 g de parmesan râpé", 100, "parmesan"),
            ("1 oignon", 100, "oignon"),
            ("1 c. à s. d'huile d'olive", 10, "huile"),
        ],
        steps=[
            "Cuire les tagliatelles.",
            "Faire revenir l'oignon haché dans l'huile, puis le chorizo en fines tranches jusqu'à "
            "ce qu'il colore.",
            "Crème, 2 à 3 min de frémissement.",
            "Mélanger avec les pâtes égouttées et le parmesan.",
        ],
        conseil="Très dense en calories pour peu de volume : la recette des jours sans appétit. "
                "Un poivron ou une courgette pour les légumes.",
        notes="2 jours au frigo.",
    ),
    dict(
        name="Pâtes à la saucisse et petits pois", category="pates", servings=4, prep_minutes=50,
        tags=("meal-prep", "budget"),
        **_750("Sophie (La Conque d'or)", "pates-a-la-saucisse-r77356",
               "https://www.750g.com/recettes-plats/pates/", "4,8/5 · 16 avis"),
        ingredients=[
            ("400 g de pâtes courtes", 400, "pates"),
            ("400 g de saucisses de Toulouse (200-300 g dans la fiche)", 400, "saucisse"),
            ("300 g de petits pois surgelés", 300, "petits_pois"),
            ("1 boîte de tomates pelées (400 g)", 400, "tomates_conserve"),
            ("1 oignon", 100, "oignon"),
            ("1 c. à s. d'huile d'olive", 10, "huile"),
            ("40 g de parmesan", 40, "parmesan"),
        ],
        steps=[
            "Dorer l'oignon dans l'huile, ajouter les saucisses en morceaux et bien les colorer.",
            "Tomates écrasées et un verre d'eau, 10 min.",
            "Petits pois, sel, poivre, encore 20 min.",
            "Mélanger aux pâtes al dente, parmesan au service.",
        ],
        conseil="La saucisse de Toulouse est l'une des viandes les moins chères du rayon, et "
                "grasse, donc calorique. Les petits pois ajoutent des protéines végétales.",
        notes="3 jours au frigo.",
    ),

    # --------------------------------------------------------- Riz & bowls
    dict(
        name="Curry de poulet au lait de coco", category="riz", servings=4, prep_minutes=50,
        tags=("meal-prep",),
        **_750("Pascale Weeks", "curry-facile-de-poulet-a-l-indienne-r202643",
               "https://www.750g.com/recettes_cuisine_indienne.htm", "4,7/5 · 18 avis"),
        ingredients=[
            ("4 filets de poulet (environ 600 g)", 600, "blanc_poulet"),
            ("1 c. à c. bombée de concentré de tomates", 10, "concentre_tomate"),
            ("400 g de tomates pelées concassées", 400, "tomates_conserve"),
            ("30 cl de lait de coco", 300, "lait_coco"),
            ("1 oignon", 100, "oignon"),
            ("1 gousse d'ail, 1 morceau de gingembre", None, None),
            ("3 c. à s. d'huile", 30, "huile"),
            ("2 c. à s. de curry, 1 c. à s. de jus de citron vert, 3 pincées de sucre", None, None),
            ("400 g de riz basmati (350 g dans la fiche)", 400, "riz"),
            ("½ bouquet de coriandre", None, None),
        ],
        steps=[
            "Mariner le poulet en gros morceaux avec le concentré et 1 c. à s. d'huile.",
            "Faire revenir l'oignon, puis l'ail et le gingembre râpés, puis le curry jusqu'à ce "
            "qu'il embaume.",
            "Un peu d'eau, les tomates, le lait de coco, sel et citron ; 5 min.",
            "Dorer le poulet 1 min par face, le mettre dans la sauce, 15 à 20 min.",
            "Servir avec le riz et la coriandre.",
        ],
        conseil="Le lait de coco apporte des calories sans volume. Sans lait de coco, la fiche "
                "propose du yaourt ou de la crème en fin de cuisson.",
        notes="4 jours au frigo, se congèle.",
    ),
    dict(
        name="Chili con carne", category="riz", servings=6, prep_minutes=60,
        tags=("meal-prep", "budget"),
        **_750("Dominique Guibourg", "chili-con-carne-r48663",
               "https://www.750g.com/recettes_cuisine_mexicaine.htm", "4,2/5 · 274 avis"),
        ingredients=[
            ("800 g de bœuf haché 15 % (600 g dans la fiche)", 800, "boeuf_hache_15"),
            ("2 boîtes de haricots rouges (environ 500 g égouttés)", 500, "haricots_rouges_cuits"),
            ("1 petite boîte de maïs (140 g)", 140, "mais"),
            ("2 grandes boîtes de tomates pelées (1,6 kg)", 1600, "tomates_conserve"),
            ("5 oignons", 500, "oignon"),
            ("2 poivrons rouges", 300, "poivron"),
            ("2 c. à s. de concentré de tomates", 30, "concentre_tomate"),
            ("2 c. à s. d'huile", 20, "huile"),
            ("Cumin, cacao amer, piment, sucre, bouquet garni ou cube", None, None),
            ("480 g de riz, pour servir (ajout)", 480, "riz"),
        ],
        steps=[
            "Faire suer oignons, poivrons et ail dans l'huile.",
            "Ajouter le bœuf et le dorer en l'émiettant.",
            "Tomates, concentré, bouquet garni, épices, cacao, sel : 30 min à petit feu.",
            "Haricots et maïs égouttés, encore 15 min.",
            "Servir sur le riz, avec une cuillère de crème si tu veux.",
        ],
        conseil="Le roi du meal prep : 6 parts, meilleur réchauffé, et les haricots complètent la "
                "viande en protéines et en fibres. Le riz en fait un repas complet.",
        notes="4 jours au frigo, se congèle très bien.",
    ),
    dict(
        name="Riz cantonais", category="riz", servings=4, prep_minutes=40,
        tags=("rapide", "budget", "meal-prep"),
        **_750("Maxou", "riz-cantonais-r37518",
               "https://www.750g.com/recettes-plats/riz/cantonais/", "4,3/5 · 63 avis"),
        ingredients=[
            ("400 g de riz", 400, "riz"),
            ("4 œufs (2 dans la fiche)", 220, "oeuf"),
            ("200 g de dés de jambon (100 g dans la fiche)", 200, "jambon"),
            ("200 g de petits pois (100 g dans la fiche)", 200, "petits_pois"),
            ("1 gros oignon", 150, "oignon"),
            ("3 gousses d'ail, persil", None, None),
            ("3 c. à s. d'huile", 30, "huile"),
            ("2 c. à s. de sauce soja ou de Maggi", 30, "sauce_soja"),
        ],
        steps=[
            "Cuire le riz, idéalement la veille : froid, il saute sans coller.",
            "Omelette très fine avec les œufs battus, sel, poivre, persil ; la couper en lanières.",
            "Au wok, revenir oignon et ail dans l'huile, ajouter jambon et petits pois.",
            "Ajouter le riz, faire sauter, colorer à la sauce soja.",
            "Omelette par-dessus, rectifier l'assaisonnement.",
        ],
        conseil="Le meilleur recyclage du riz de la veille. Œufs et jambon doublés par rapport à "
                "la fiche. Un commentaire y ajoute des crevettes.",
        notes="3 jours au frigo.",
    ),
    dict(
        name="Bobun au bœuf", category="riz", servings=4, prep_minutes=25, tags=("rapide",),
        **_750("Suzi Wan (fiche de marque)", "bobun-au-boeuf-r203458",
               "https://www.750g.com/recettes-plats/riz/bo-bun/", "4,8/5 · 74 avis"),
        ingredients=[
            ("500 g de bœuf à griller (400 g dans la fiche)", 500, "steak_boeuf"),
            ("300 g de vermicelles de riz (200 g dans la fiche)", 300, "vermicelles_riz"),
            ("1 laitue", 200, "salade"),
            ("2 carottes râpées", 160, "carotte"),
            ("1 concombre", 300, "concombre"),
            ("80 g de cacahuètes grillées (50 g dans la fiche)", 80, "cacahuetes"),
            ("50 g de pousses de soja", 50, "pousses_soja"),
            ("1 gousse d'ail, menthe, coriandre, 1 citron", None, None),
            ("2 c. à s. d'huile", 20, "huile"),
            ("1 c. à s. de nuoc-mâm", 15, "nuoc_mam"),
            ("1 c. à c. de sucre", 5, "sucre"),
        ],
        steps=[
            "Saisir le bœuf en lamelles dans l'huile avec l'ail.",
            "Cuire les vermicelles selon le paquet, les rincer à l'eau froide.",
            "Sauce : nuoc-mâm, un peu d'eau, sucre, jus de citron.",
            "Couper salade, concombre et carottes en fines lanières.",
            "Dans chaque bol : vermicelles, crudités, bœuf, pousses de soja, sauce, cacahuètes "
            "concassées et herbes.",
        ],
        conseil="Frais en bouche mais copieux grâce aux vermicelles et aux cacahuètes. En meal "
                "prep, la sauce reste à part.",
        notes="2 jours au frigo, sauce à part.",
    ),
    dict(
        name="Poulet teriyaki", category="riz", servings=4, prep_minutes=30,
        tags=("rapide", "budget"),
        **_750("Bonneau", "poulet-a-la-sauce-glacee-teriyaki-r11702",
               "https://www.750g.com/recettes-plats/viandes/blanches/poulet/", "4,8/5 · 15 avis"),
        ingredients=[
            ("4 cuisses de poulet désossées (environ 700 g)", 700, "cuisse_poulet"),
            ("3 c. à s. d'huile", 30, "huile"),
            ("1 c. à c. de jus de gingembre frais", None, None),
            ("2 c. à s. de mirin", 30, "mirin"),
            ("1 c. à s. de saké (facultatif)", None, None),
            ("3 c. à s. de sauce soja", 45, "sauce_soja"),
            ("1 c. à s. de sucre", 12, "sucre"),
            ("320 g de riz, pour servir (ajout)", 320, "riz"),
        ],
        steps=[
            "Désosser les cuisses, les aplatir, piquer la peau.",
            "Mariner 20 à 30 min dans l'huile, le gingembre, 1 c. à s. de mirin, le saké et la soja.",
            "Dorer côté peau à feu moyen, retourner, couvrir : 8 min à feu doux.",
            "Retirer le poulet, réduire la marinade avec le sucre et le reste du mirin jusqu'à "
            "ce qu'elle nappe, y rouler le poulet.",
            "Trancher, servir sur le riz.",
        ],
        conseil="Les cuisses coûtent moitié moins cher que les filets et restent moelleuses. Sans "
                "mirin : 1 c. à s. de vinaigre de riz et 1 c. à c. de sucre. À l'airfryer : "
                "18 min à 200 °C, puis laquer à la poêle. Avec 150 à 200 g de légumes surgelés à côté (haricots verts, brocoli, poêlée) : la recette n'en a pas.",
        notes="3 jours au frigo.",
    ),
    dict(
        name="Bœuf aux oignons", category="riz", servings=2, prep_minutes=45, tags=("rapide",),
        **_750("Elisah (Aux plaisirs Culin'air de Marie)", "boeuf-aux-oignons-r38176",
               "https://www.750g.com/recettes-plats/viandes/rouges/boeuf/", "4,1/5 · 58 avis"),
        ingredients=[
            ("400 g de bœuf (3 steaks)", 400, "steak_boeuf"),
            ("2 gros oignons", 300, "oignon"),
            ("½ cube de bouillon de bœuf", None, None),
            ("1 c. à s. d'huile", 10, "huile"),
            ("3 c. à s. de sauce soja", 45, "sauce_soja"),
            ("1 c. à c. de Maïzena", 4, "fecule"),
            ("200 g de riz, pour servir (ajout)", 200, "riz"),
        ],
        steps=[
            "Couper le bœuf en fines lamelles, le saisir, réserver.",
            "Cuire les oignons émincés 5 min dans l'huile.",
            "Remettre le bœuf, la soja, le bouillon, couvrir d'eau : 20 min.",
            "Épaissir avec la Maïzena délayée dans un peu d'eau, 5 min.",
            "Servir sur le riz.",
        ],
        conseil="Ne pas saler, la soja suffit. Un commentaire ajoute poivron et carottes : bonne "
                "idée pour les légumes.",
        notes="3 jours au frigo.",
    ),
    dict(
        name="Riz sauté aux épinards, œufs et jambon", category="riz", servings=4,
        prep_minutes=40, tags=("rapide", "budget"),
        **_750("Nadia Paprikas", "riz-saute-aux-epinards-et-oeuf-r205196",
               "https://www.750g.com/auteur/86212", "4,6/5 · 14 avis"),
        ingredients=[
            ("320 g de riz basmati (250 g dans la fiche)", 320, "riz"),
            ("150 g de pousses d'épinards", 150, "epinards"),
            ("5 c. à s. de sauce tomate", 75, "sauce_tomate"),
            ("4 c. à s. d'huile d'olive", 40, "huile"),
            ("6 œufs (4 dans la fiche)", 330, "oeuf"),
            ("150 g de dés de jambon (variante de la fiche)", 150, "jambon"),
            ("Sel, poivre", None, None),
        ],
        steps=[
            "Cuire le riz, ou prendre celui de la veille.",
            "Le faire sauter dans l'huile avec le jambon, la sauce tomate et les épinards, 5 min.",
            "Creuser des puits, y casser les œufs, couvrir : 5 min à feu doux.",
            "Servir aussitôt.",
        ],
        conseil="La fiche propose les œufs ou le jambon ; les deux ensemble montent la part à "
                "25 g de protéines. Pour un vrai repas de prise de masse, partager en 3 (≈ 730 kcal, "
                "34 g de protéines) et ajouter 100 g de petits pois surgelés.",
        notes="À manger tout de suite, à cause des œufs.",
    ),
    dict(
        name="Bowl poulet, riz et patate douce rôtie", category="riz", servings=1,
        prep_minutes=35, tags=("meal-prep", "four"),
        **_src("Protéalpes", "Aymeric et Guillaume", PROTEALPES,
               "https://protealpes.com/recettes/", PROTEALPES_NOTE),
        ingredients=[
            ("180 g de filet de poulet", 180, "blanc_poulet"),
            ("100 g de riz basmati", 100, "riz"),
            ("150 g de patate douce", 150, "patate_douce"),
            ("125 g de yaourt nature", 125, "yaourt_nature"),
            ("10 g d'huile d'olive", 10, "huile"),
            ("Paprika, curry, ail, herbes", None, None),
            ("Dessert : 1 petite pomme", 120, "pomme"),
            ("10 g de beurre de cacahuète", 10, "beurre_cacahuete"),
            ("20 g de chocolat noir", 20, "chocolat_noir"),
        ],
        steps=[
            "Rôtir la patate douce en cubes avec la moitié de l'huile : 25 min à 200 °C (18 min "
            "à l'airfryer).",
            "Cuire le riz.",
            "Dorer le poulet en morceaux au curry dans le reste d'huile.",
            "Sauce : yaourt, ail, sel, poivre, herbes.",
            "Dessert : la pomme en quartiers trempés dans le beurre de cacahuète, et le chocolat.",
        ],
        conseil="Fiche d'un site de nutrition sportive, macros annoncées à ~1 040 kcal et 59 g "
                "de protéines avec le dessert. Multiplier par 4 pour le meal prep, sauce à part.",
        notes="4 jours au frigo, sauce à part.",
    ),
    dict(
        name="Buddha bowl riz, lentilles, feta et avocat", category="riz", servings=1,
        prep_minutes=35, tags=("meal-prep",),
        **_src("Protéalpes", "Aymeric et Guillaume", PROTEALPES,
               "https://protealpes.com/recettes/", PROTEALPES_NOTE),
        ingredients=[
            ("100 g de riz basmati", 100, "riz"),
            ("150 g de patate douce", 150, "patate_douce"),
            ("120 g de lentilles vertes cuites", 120, "lentilles_cuites"),
            ("60 g de feta", 60, "feta"),
            ("80 g d'avocat", 80, "avocat"),
            ("1 c. à s. d'huile d'olive", 10, "huile"),
            ("20 g de noix", 20, "noix"),
            ("1 petite pomme", 120, "pomme"),
            ("120 g de salade ou d'épinards frais", 120, "salade"),
            ("Paprika, cumin, herbes fraîches", None, None),
        ],
        steps=[
            "Cuire le riz 10 à 12 min.",
            "Rôtir la patate douce au paprika avec un filet d'huile.",
            "Réchauffer les lentilles avec cumin et poivre.",
            "Dresser : riz, lentilles, patate douce, salade, avocat, feta, noix, pomme ; filet "
            "d'huile et herbes.",
        ],
        conseil="Végétarien et copieux, mais léger en protéines (~35 g) : ajouter 2 œufs durs ou "
                "100 g de poulet.",
        notes="3 jours au frigo, avocat coupé au dernier moment.",
    ),

    # ------------------------------------------------------- Plats du quotidien
    dict(
        name="Hachis parmentier", category="plats", servings=4, prep_minutes=60,
        tags=("meal-prep", "four", "budget"),
        **_750("Stéph031", "hachis-parmentier-traditionnel-r52027",
               "https://www.750g.com/recettes-plats/traditionnels/hachis/", "4,6/5 · 9 avis"),
        ingredients=[
            ("1,2 kg de pommes de terre", 1200, "pomme_de_terre"),
            ("400 g de bœuf haché 15 % (200 g dans la fiche)", 400, "boeuf_hache_15"),
            ("100 g de chair à saucisse (50 g dans la fiche)", 100, "chair_saucisse"),
            ("1 oignon", 100, "oignon"),
            ("20 g de beurre", 20, "beurre"),
            ("15 cl de lait entier (ajout)", 150, "lait_entier"),
            ("60 g d'emmental râpé", 60, "fromage_rape"),
            ("Herbes de Provence, persil, muscade, sel, poivre", None, None),
        ],
        steps=[
            "Cuire les pommes de terre à l'eau salée, les écraser avec le beurre, le lait chaud, "
            "sel, poivre et muscade.",
            "Revenir à feu vif bœuf, chair à saucisse et oignon émincé avec les herbes.",
            "Viande au fond du plat, purée par-dessus, emmental.",
            "20 min à 180 °C.",
        ],
        conseil="Viande doublée par rapport à la fiche (un commentaire le conseille) : la version "
                "d'origine fait 50 g de viande par personne.",
        notes="4 jours au frigo, se congèle.",
    ),
    dict(
        name="Poulet basquaise", category="plats", servings=4, prep_minutes=60,
        tags=("meal-prep", "budget"),
        **_750("750g Le Guide", "la-meilleure-facon-de-faire-un-poulet-basquaise-r208444",
               "https://www.750g.com/recettes-plats/viandes/blanches/poulet/basquaise/",
               "5/5 · 278 avis"),
        ingredients=[
            ("1 poulet coupé en morceaux (environ 1,4 kg, 850 g de chair)", 850, "poulet_entier"),
            ("1 kg de tomates", 1000, "tomate"),
            ("100 g d'oignons", 100, "oignon"),
            ("2 gousses d'ail", None, None),
            ("100 g de piment doux des Landes ou de poivron vert", 100, "poivron"),
            ("100 g de poivron rouge", 100, "poivron"),
            ("1 c. à c. de piment d'Espelette", None, None),
            ("4 cl d'huile d'olive", 36, "huile"),
            ("10 cl de vin blanc", None, None),
            ("30 g de farine", 30, "farine"),
            ("Thym, laurier, sel, poivre", None, None),
            ("320 g de riz, pour servir (ajout)", 320, "riz"),
        ],
        steps=[
            "Peler et épépiner tomates et poivrons, les couper en lanières ; ciseler l'oignon.",
            "Fariner le poulet, le dorer dans l'huile, réserver.",
            "Faire suer oignon et poivrons, ajouter tomates, ail, thym, laurier : 15 min.",
            "Remettre le poulet avec le vin et l'Espelette, couvrir : 35 min.",
            "Retirer le poulet, réduire la sauce jusqu'à ce qu'elle nappe. Riz ou pommes de terre.",
        ],
        conseil="Un poulet entier coûte bien moins cher au kilo que des filets. La farine lie la "
                "sauce. Encore meilleur le lendemain.",
        notes="4 jours au frigo, se congèle.",
    ),
    dict(
        name="Boulettes de viande à la sauce tomate (polpette)", category="plats", servings=4,
        prep_minutes=45, tags=("meal-prep",),
        **_750("Lise (PetitPotBebe)", "polpette-boulettes-de-viande-a-la-sauce-tomate-r61706",
               "https://www.750g.com/recettes-plats/viandes/rouges/boeuf/boulettes/",
               "4,1/5 · 57 avis"),
        ingredients=[
            ("500 g de bœuf haché 15 % (300 g pour 3 dans la fiche)", 500, "boeuf_hache_15"),
            ("1 grande boîte de tomates pelées (800 g)", 800, "tomates_conserve"),
            ("2 œufs", 110, "oeuf"),
            ("60 g de chapelure", 60, "chapelure"),
            ("3 gousses d'ail, persil plat, basilic", None, None),
            ("40 g de parmesan (à la place du pecorino)", 40, "parmesan"),
            ("3 c. à s. d'huile d'olive", 30, "huile"),
            ("400 g de spaghetti, pour servir (ajout)", 400, "pates"),
        ],
        steps=[
            "Sauce : cuire doucement une gousse d'ail dans un filet d'huile, ajouter les tomates "
            "écrasées, le basilic et un verre d'eau.",
            "Mélanger la viande, le persil, la chapelure, l'ail haché, le parmesan et les œufs "
            "battus ; former des boulettes.",
            "Les dorer à feu vif dans l'huile, égoutter.",
            "Les plonger dans la sauce : 30 min à couvert.",
            "Servir sur les spaghetti.",
        ],
        conseil="Se prépare 48 h à l'avance, dit la fiche : parfait pour le dimanche. Elle met "
                "4 œufs pour 300 g de viande ; 2 suffisent à lier.",
        notes="3-4 jours au frigo, se congèle.",
    ),
    dict(
        name="Cuisses de poulet et pommes de terre à l'airfryer", category="plats", servings=4,
        prep_minutes=45, tags=("four", "budget"),
        **_750("Nadia Paprikas", "cuisse-de-poulet-au-air-fryer-r209257",
               "https://www.750g.com/recettes-plats/viandes/blanches/poulet/cuisse/",
               "5/5 · 4 avis"),
        ingredients=[
            ("4 cuisses de poulet (environ 700 g de chair)", 700, "cuisse_poulet"),
            ("40 g de beurre mou", 40, "beurre"),
            ("½ c. à c. d'ail en poudre, 1 c. à c. de thym séché", None, None),
            ("1 kg de pommes de terre (ajout)", 1000, "pomme_de_terre"),
            ("2 c. à s. d'huile", 20, "huile"),
            ("Paprika, sel, poivre", None, None),
        ],
        steps=[
            "Mélanger beurre mou, ail, thym, sel et poivre ; en badigeonner les cuisses.",
            "Airfryer à 190 °C, 30 min (au four : 200 °C, 45 min).",
            "Pommes de terre en quartiers avec l'huile et le paprika : 20 à 25 min à 200 °C, en "
            "secouant à mi-cuisson (en deux fournées si le panier est petit).",
        ],
        conseil="Peu d'avis sur la fiche, mais la recette est infaillible et c'est l'un des "
                "repas les moins chers de la liste.",
        notes="3 jours au frigo.",
    ),
    dict(
        name="Tartiflette", category="plats", servings=4, prep_minutes=75,
        tags=("four", "meal-prep"),
        **_750("Amora (fiche de marque)", "tartiflette-r49998",
               "https://www.750g.com/recettes-plats/fromages/tartiflette/", "4,8/5 · 465 avis"),
        ingredients=[
            ("1 kg de pommes de terre", 1000, "pomme_de_terre"),
            ("1 reblochon (450 g)", 450, "reblochon"),
            ("200 g de lardons", 200, "lardons"),
            ("1 oignon", 100, "oignon"),
            ("2 c. à s. de crème fraîche", 30, "creme_30"),
            ("2 c. à s. d'huile", 20, "huile"),
            ("1 gousse d'ail (conseil de la fiche)", None, None),
        ],
        steps=[
            "Cuire les pommes de terre à l'eau, les laisser tiédir, les couper en rondelles.",
            "Faire fondre l'oignon dans l'huile, ajouter les lardons.",
            "Dans un plat beurré : la moitié des pommes de terre, la moitié des oignons-lardons, "
            "puis le reste.",
            "Crème par-dessus, reblochon coupé en deux dans l'épaisseur, croûte vers le haut.",
            "Au four à 200 °C jusqu'à ce que ça gratine, 20 à 25 min.",
        ],
        conseil="La bombe calorique de la liste, près de 800 kcal la part en 4 (plus de 1 000 "
                "en 3), mais très riche en graisses saturées : de temps en temps, pour les semaines "
                "où le poids stagne, avec une grosse salade verte.",
        notes="3 jours au frigo.",
    ),
    dict(
        name="Gratin dauphinois", category="plats", servings=6, prep_minutes=75,
        tags=("four", "meal-prep", "budget"),
        **_750("DARDENNE", "gratin-dauphinois-r17144",
               "https://www.750g.com/recettes-plats/traditionnels/gratin/dauphinois/",
               "4,7/5 · 679 avis"),
        ingredients=[
            ("1 kg de pommes de terre à chair ferme", 1000, "pomme_de_terre"),
            ("2 gousses d'ail", None, None),
            ("120 g de gruyère râpé", 120, "fromage_rape"),
            ("30 cl de crème liquide", 300, "creme_30"),
            ("25 g de beurre", 25, "beurre"),
            ("50 cl de lait entier", 500, "lait_entier"),
            ("Muscade, bouquet garni, sel, poivre", None, None),
        ],
        steps=[
            "Porter le lait à ébullition avec le beurre, le bouquet garni, la muscade, sel et "
            "poivre ; 10 min à feu doux.",
            "Ajouter les pommes de terre en tranches fines, non lavées (leur amidon lie le "
            "gratin), et une gousse d'ail hachée.",
            "Frotter le plat avec l'autre gousse, y ranger les pommes de terre, verser crème et lait.",
            "35 min à 180 °C, gruyère, encore 10 min.",
        ],
        conseil="Un accompagnement, pas un repas : peu de protéines. Avec des cuisses de poulet, "
                "des saucisses ou un steak. Meilleur réchauffé, dit la fiche.",
        notes="4 jours au frigo.",
    ),
    dict(
        name="Croque-monsieur", category="plats", servings=2, prep_minutes=25,
        tags=("rapide", "four"),
        **_750("Pascale Weeks", "le-vrai-croque-monsieur-r99595",
               "https://www.750g.com/recettes-plats/restauration-rapide/croques/monsieur/",
               "4,5/5 · 340 avis"),
        ingredients=[
            ("8 tranches de pain de mie complet", 200, "pain_de_mie"),
            ("200 g de jambon blanc", 200, "jambon"),
            ("100 g de comté râpé", 100, "comte"),
            ("Béchamel : 30 g de beurre", 30, "beurre"),
            ("30 g de farine", 30, "farine"),
            ("30 cl de lait entier", 300, "lait_entier"),
            ("Muscade, sel", None, None),
        ],
        steps=[
            "Béchamel : beurre fondu, farine, puis le lait froid petit à petit en fouettant ; "
            "laisser refroidir.",
            "Tartiner 4 tranches d'une fine couche de béchamel, fromage, jambon, refermer.",
            "Le reste de béchamel et de fromage sur le dessus.",
            "12 min au four à 180-190 °C, jusqu'à ce que ce soit bien doré.",
        ],
        conseil="La fiche compte un croque par personne ; pour un repas de prise de masse, c'est "
                "deux. Avec une salade. Avec 150 à 200 g de légumes surgelés à côté (haricots verts, brocoli, poêlée) : la recette n'en a pas.",
        notes="Se mange chaud.",
    ),
    dict(
        name="Burger maison au cantal et bleu", category="plats", servings=2, prep_minutes=45,
        tags=(),
        **_750("Céline Teiten (Les Plateaux du Dimanche)", "burger-auvergnat-et-son-ketchup-maison-r95561",
               "https://www.750g.com/recettes-plats/restauration-rapide/hamburgers/",
               "4,8/5 · 16 avis"),
        ingredients=[
            ("2 pains à burger", 150, "pain_burger"),
            ("2 steaks hachés (250 g)", 250, "boeuf_hache_15"),
            ("100 g de bleu d'Auvergne", 100, "bleu"),
            ("100 g de cantal", 100, "cantal"),
            ("2 oignons rouges", 200, "oignon"),
            ("3 tomates", 300, "tomate"),
            ("Ketchup maison : 3 c. à c. de concentré de tomates", 15, "concentre_tomate"),
            ("1 c. à c. de sucre", 5, "sucre"),
            ("2 c. à c. de vinaigre de xérès, tabasco, ½ branche de céleri, 1 gousse d'ail",
             None, None),
            ("Jeunes pousses, sel", None, None),
        ],
        steps=[
            "Ketchup : cuire 30 min un oignon rouge en petits dés avec 2 tomates, le sucre, sel, "
            "tabasco, vinaigre, ail, céleri, concentré et un fond d'eau ; mixer.",
            "Griller le second oignon en lamelles et la dernière tomate en tranches.",
            "Cuire les steaks rosés, 2 min de repos.",
            "Pain grillé, ketchup, steak, fromages, oignons ; 5 min au four pour fondre le fromage.",
        ],
        conseil="Fait maison, il bat le fast-food en protéines. Pressé : ketchup du commerce, "
                "prêt en 15 min.",
        notes="Se mange tout de suite.",
    ),

    # --------------------------------------------------------- Œufs & poisson
    dict(
        name="Quiche lorraine", category="oeufs-poisson", servings=4, prep_minutes=60,
        tags=("four", "meal-prep", "budget"),
        **_750("Julien Bastien", "quiche-lorraine-simple-r13402",
               "https://www.750g.com/recettes-plats/traditionnels/quiches/lorraine/",
               "4,7/5 · 607 avis"),
        ingredients=[
            ("1 disque de pâte feuilletée (230 g)", 230, "pate_feuilletee"),
            ("200 g de lardons", 200, "lardons"),
            ("150 g de gruyère râpé", 150, "fromage_rape"),
            ("4 œufs", 220, "oeuf"),
            ("40 cl de crème liquide entière", 400, "creme_30"),
            ("Sel, poivre", None, None),
        ],
        steps=[
            "Rissoler les lardons à sec, les égoutter sur du papier absorbant.",
            "Fouetter œufs, crème, fromage, sel et poivre.",
            "Foncer le moule, piquer le fond, répartir les lardons, verser l'appareil.",
            "35 min à 180 °C ; laisser tiédir avant de démouler.",
        ],
        conseil="Coupée en 4 et non en 6 comme sur la fiche, c'est un vrai repas, avec une "
                "salade. Se mange froide : le déjeuner à emporter. Très grasse (près des trois "
                "quarts des calories) : une fois par semaine au plus. Plus légère : la moitié de la "
                "crème remplacée par du lait et un œuf de plus. Avec 150 à 200 g de légumes surgelés à côté (haricots verts, brocoli, poêlée) : la recette n'en a pas.",
        notes="3 jours au frigo.",
    ),
    dict(
        name="Tortilla espagnole", category="oeufs-poisson", servings=2, prep_minutes=50,
        tags=("budget",),
        **_750("Birouchka", "la-tortilla-espagnole-r83321",
               "https://www.750g.com/recettes-plats/traditionnels/omelettes/tortillas/",
               "4,8/5 · 16 avis"),
        ingredients=[
            ("6 pommes de terre moyennes (environ 900 g)", 900, "pomme_de_terre"),
            ("2 oignons", 200, "oignon"),
            ("½ verre d'huile d'olive (environ 4 c. à s. absorbées)", 40, "huile"),
            ("6 œufs (4 dans la fiche)", 330, "oeuf"),
            ("Sel", None, None),
        ],
        steps=[
            "Émincer finement pommes de terre et oignons, saler.",
            "Les cuire à couvert dans l'huile 20 à 25 min, jusqu'à ce qu'ils dorent et s'écrasent.",
            "Battre les œufs, y plonger les pommes de terre égouttées, laisser imbiber quelques "
            "minutes.",
            "Reverser dans la poêle chaude (20 cm), 7 min à feu vif, retourner sur une assiette, "
            "5 min de l'autre côté.",
        ],
        conseil="Œufs, pommes de terre, huile : le repas complet le moins cher qui soit. 6 œufs au "
                "lieu de 4 pour les protéines. Froide, en tranches, elle s'emporte.",
        notes="2 jours au frigo.",
    ),
    dict(
        name="Chakchouka", category="oeufs-poisson", servings=4, prep_minutes=60,
        tags=("budget",),
        **_750("Pascale Weeks", "chakchouka-ou-tchakchouka-poelee-de-poivrons-grilles-et-tomates-a-l-oeuf-r207740",
               "https://www.750g.com/recettes-plats/traditionnels/chakchouka/", "4,7/5 · 9 avis"),
        ingredients=[
            ("4 tomates", 480, "tomate"),
            ("4 poivrons", 600, "poivron"),
            ("8 œufs (4 dans la fiche)", 440, "oeuf"),
            ("3 gousses d'ail, 3 branches de persil plat", None, None),
            ("2 c. à s. de concentré de tomates", 30, "concentre_tomate"),
            ("3 c. à s. d'huile d'olive", 30, "huile"),
            ("1 c. à c. de cumin, 1 c. à c. de paprika, piment de Cayenne", None, None),
            ("400 g de pain, pour saucer (ajout)", 400, "baguette"),
        ],
        steps=[
            "Griller les poivrons 40 min au four à 200 °C, les peler et les couper en lanières "
            "(pressé : poivrons crus émincés, 15 min à la poêle).",
            "Peler les tomates et les couper en dés.",
            "Revenir ail et épices dans l'huile, tomates 5 min, puis poivrons, concentré, sel ; "
            "compoter 20 min.",
            "Creuser 8 puits, y casser les œufs, couvrir quelques minutes.",
            "Persil, et le pain pour saucer.",
        ],
        conseil="Deux œufs par personne au lieu d'un, et le pain fait partie du plat. Version "
                "express : tomates en boîte et poivrons poêlés.",
        notes="La sauce se garde 3 jours ; les œufs se cuisent au moment.",
    ),
    dict(
        name="Saumon teriyaki", category="oeufs-poisson", servings=4, prep_minutes=20,
        tags=("rapide",),
        **_750("Durieux", "saumon-teriyaki-r44352",
               "https://www.750g.com/recettes-plats/produits-mer/poissons/saumon/",
               "4,8/5 · 17 avis"),
        ingredients=[
            ("4 pavés de saumon (environ 500 g)", 500, "saumon"),
            ("1 c. à s. de sucre", 12, "sucre"),
            ("2 c. à s. d'huile de sésame", 20, "huile"),
            ("4 c. à s. de sauce soja", 60, "sauce_soja"),
            ("320 g de riz, pour servir (ajout)", 320, "riz"),
            ("200 g de petits pois (suggestion de la fiche)", 200, "petits_pois"),
        ],
        steps=[
            "Faire fondre le sucre dans la soja et l'huile de sésame à feu doux.",
            "Couper le saumon en cubes, 1 h de marinade au frais.",
            "Dorer les cubes égouttés à la poêle, ajouter la marinade : 1 à 2 min.",
            "Sur le riz, avec les petits pois.",
        ],
        conseil="Le saumon apporte des oméga-3. Pour le budget, les pavés surgelés coûtent deux "
                "fois moins cher. À l'airfryer : 10 min à 200 °C, marinade réduite à part.",
        notes="2 jours au frigo.",
    ),
    dict(
        name="Cake au thon", category="oeufs-poisson", servings=6, prep_minutes=55,
        tags=("four", "budget", "meal-prep"),
        **_750("Solange", "cake-au-thon-r3515",
               "https://www.750g.com/recettes-aperitifs/cakes/thon/", "4,5/5 · 567 avis"),
        ingredients=[
            ("250 g de thon au naturel égoutté", 250, "thon_naturel"),
            ("3 œufs", 165, "oeuf"),
            ("10 cl d'huile", 92, "huile"),
            ("10 cl de lait entier", 100, "lait_entier"),
            ("100 g de gruyère râpé", 100, "fromage_rape"),
            ("100 g de farine", 100, "farine"),
            ("1 sachet de levure chimique, sel, poivre", None, None),
        ],
        steps=[
            "Four à 200 °C ; égoutter et émietter le thon.",
            "Mélanger farine et œufs, puis huile et lait.",
            "Levure, thon, gruyère, sel, poivre.",
            "Moule à cake beurré, 40 min ; vérifier à la lame (un commentaire a dû prolonger).",
        ],
        conseil="Le snack salé idéal, qui se mange froid. Deux tranches et une salade font un "
                "déjeuner. Avec 150 à 200 g de légumes surgelés à côté (haricots verts, brocoli, poêlée) : la recette n'en a pas.",
        notes="4 jours au frigo.",
    ),
    dict(
        name="Cabillaud à la moutarde et riz beurré", category="oeufs-poisson", servings=4,
        prep_minutes=20, tags=("rapide", "four"),
        **_750("La malle à recettes", "dos-de-cabillaud-au-four-a-la-moutarde-et-estragon-r203477",
               "https://www.750g.com/recettes-plats/produits-mer/poissons/cabillaud/dos/",
               "4,8/5 · 129 avis"),
        ingredients=[
            ("4 pavés de cabillaud (environ 560 g)", 560, "cabillaud"),
            ("2 c. à s. de moutarde à l'ancienne", 30, "moutarde"),
            ("1 citron, estragon, piment d'Espelette, sel, poivre", None, None),
            ("3 c. à s. d'huile d'olive (2 dans la fiche)", 30, "huile"),
            ("360 g de riz basmati (300 g dans la fiche)", 360, "riz"),
            ("30 g de beurre pour le riz (ajout)", 30, "beurre"),
        ],
        steps=[
            "Four à 180 °C ; cuire le riz.",
            "Le poisson dans un plat huilé, moutarde sur une seule face (les commentaires la "
            "trouvent forte sur les deux), sel, poivre, piment.",
            "Jus de citron, huile, estragon.",
            "15 min au four ; riz beurré à côté.",
        ],
        conseil="Le cabillaud est très maigre : ce sont le riz beurré et l'huile qui font les "
                "calories. Pavés surgelés pour le budget. Avec 150 à 200 g de légumes surgelés à côté (haricots verts, brocoli, poêlée) : la recette n'en a pas.",
        notes="2 jours au frigo.",
    ),

    # ------------------------------------------------------------ Légumineuses
    dict(
        name="Dahl de lentilles corail", category="legumineuses", servings=4, prep_minutes=45,
        tags=("meal-prep", "budget"),
        **_750("Pascale Weeks", "dahl-de-lentilles-corail-r202235",
               "https://www.750g.com/recettes-plats/legumes/lentille/", "4,7/5 · 48 avis"),
        ingredients=[
            ("300 g de lentilles corail (250 g dans la fiche)", 300, "lentilles_corail"),
            ("40 cl de lait de coco (20 cl dans la fiche)", 400, "lait_coco"),
            ("1 oignon rouge", 100, "oignon"),
            ("2 c. à s. de curry", None, None),
            ("2 c. à c. bombées de concentré de tomates", 20, "concentre_tomate"),
            ("1 gousse d'ail, 2 cm de gingembre, coriandre", None, None),
            ("2 c. à s. d'huile", 20, "huile"),
            ("300 g de riz basmati", 300, "riz"),
            ("4 œufs durs (ajout)", 220, "oeuf"),
        ],
        steps=[
            "Cuire les lentilles à l'eau (10 à 12 min), égoutter ; cuire le riz.",
            "Revenir oignon, ail et gingembre dans l'huile, puis curry et concentré.",
            "Lait de coco, sel : 5 min.",
            "Les lentilles, un peu d'eau si c'est trop épais.",
            "Coriandre, jus de citron, riz et œufs durs coupés en deux.",
        ],
        conseil="Lentilles et riz ensemble apportent toutes les protéines utiles, pour presque "
                "rien. Lait de coco doublé et œufs durs ajoutés : sans eux, le dahl plafonne vers "
                "25 g de protéines.",
        notes="4 jours au frigo, se congèle.",
    ),
    dict(
        name="Salade de lentilles, œufs et feta", category="legumineuses", servings=4,
        prep_minutes=35, tags=("meal-prep", "budget"),
        **_750("Vincent - 750g", "salade-de-lentilles-r12441",
               "https://www.750g.com/recettes-salades/composees/lentilles/", "4,9/5 · 96 avis"),
        ingredients=[
            ("300 g de lentilles vertes", 300, "lentilles_vertes"),
            ("2 tomates", 240, "tomate"),
            ("2 échalotes", 60, "oignon"),
            ("1 piment rouge", None, None),
            ("4 c. à s. d'huile", 40, "huile"),
            ("3 c. à s. de vinaigre, sel, poivre", None, None),
            ("4 œufs durs (ajout)", 220, "oeuf"),
            ("100 g de feta (ajout)", 100, "feta"),
        ],
        steps=[
            "Cuire les lentilles à l'eau salée (20 à 25 min), laisser refroidir.",
            "Tomates en dés, échalotes et piment émincés.",
            "Mélanger, vinaigrette huile-vinaigre, sel, poivre.",
            "Œufs durs et feta par-dessus.",
        ],
        conseil="Fiche ramenée de 12 à 4 personnes. Œufs et feta ajoutés pour en faire un plat "
                "complet, à emporter dans une boîte.",
        notes="3 jours au frigo.",
    ),
    dict(
        name="Quinoa aux pois chiches, épinards et sauce yaourt", category="legumineuses",
        servings=1, prep_minutes=20, tags=("rapide",),
        **_src("Protéalpes", "Aymeric et Guillaume", PROTEALPES,
               "https://protealpes.com/recettes/", PROTEALPES_NOTE),
        ingredients=[
            ("100 g de quinoa", 100, "quinoa"),
            ("150 g de pois chiches cuits", 150, "pois_chiches_cuits"),
            ("100 g d'épinards frais", 100, "epinards"),
            ("150 g de yaourt grec 2 %", 150, "yaourt_grec_2"),
            ("20 g de whey nature (facultatif)", 20, "whey"),
            ("1 c. à s. d'huile d'olive", 10, "huile"),
            ("30 g d'amandes ou de noisettes", 30, "amandes"),
            ("1 petite banane, en dessert", 100, "banane"),
            ("Curcuma, paprika, poivre, citron", None, None),
        ],
        steps=[
            "Cuire le quinoa 12 min dans deux fois son volume d'eau.",
            "Réchauffer pois chiches, épinards et épices dans l'huile, mélanger au quinoa.",
            "Sauce : yaourt, whey, citron.",
            "Sauce, amandes concassées ; la banane en dessert.",
        ],
        conseil="Végétarien et très copieux. Sans whey, prends du skyr à la place du yaourt grec.",
        notes="2 jours au frigo.",
    ),

    # --------------------------------------------------------------- Petit-déj
    dict(
        name="Pancakes", category="petit-dej", servings=4, prep_minutes=50, tags=("budget",),
        **_750("Jenna", "pancakes-r12530",
               "https://www.750g.com/recettes-pdg/pancakes/", "4,7/5 · 1 479 avis"),
        ingredients=[
            ("300 g de farine", 300, "farine"),
            ("90 g de sucre, 1 sachet de sucre vanillé", 98, "sucre"),
            ("30 g de beurre", 30, "beurre"),
            ("30 cl de lait entier", 300, "lait_entier"),
            ("3 œufs", 165, "oeuf"),
            ("½ sachet de levure chimique, 1 pincée de sel", None, None),
            ("Rhum ou kirsch (facultatif)", None, None),
            ("Pour servir : 4 bananes", 480, "banane"),
            ("80 g de beurre de cacahuète", 80, "beurre_cacahuete"),
        ],
        steps=[
            "Mélanger farine, sucres, sel et levure.",
            "Monter les blancs en neige.",
            "Incorporer la moitié du lait, les jaunes, le reste du lait, le beurre fondu tiède, "
            "puis les blancs délicatement.",
            "30 min de repos au frais.",
            "Petites louches dans une poêle graissée, retourner aux premières bulles. Banane et "
            "beurre de cacahuète.",
        ],
        conseil="La recette la plus notée de la sélection (1 479 avis). Partagée en 4 au lieu de "
                "8, avec banane et beurre de cacahuète. Les pancakes se congèlent : un passage au "
                "grille-pain le matin suffit.",
        notes="3 jours au frigo, 2 mois au congélateur.",
    ),
    dict(
        name="Crêpes", category="petit-dej", servings=4, prep_minutes=30,
        tags=("budget", "rapide"),
        **_750("Chef Damien", "pate-a-crepes-r1370",
               "https://www.750g.com/recettes-desserts/crepes/", "4,7/5 · 1 314 avis"),
        ingredients=[
            ("250 g de farine", 250, "farine"),
            ("4 œufs", 220, "oeuf"),
            ("50 cl de lait entier", 500, "lait_entier"),
            ("50 g de sucre", 50, "sucre"),
            ("25 g de beurre", 25, "beurre"),
            ("1 pincée de sel", None, None),
            ("Pour garnir : 80 g de beurre de cacahuète", 80, "beurre_cacahuete"),
        ],
        steps=[
            "Farine, sucre, une pincée de sel ; faire un puits.",
            "Ajouter les œufs et délayer avec le lait tiède.",
            "10 min de repos.",
            "Incorporer le beurre fondu (noisette, pour le goût).",
            "Louche par louche dans une poêle beurrée, 2 min 30 par face.",
        ],
        conseil="Garnir de beurre de cacahuète, de banane, ou en salé : jambon, fromage, œuf. "
                "Se réchauffent à la poêle.",
        notes="3 jours au frigo, filmées.",
    ),
    dict(
        name="Porridge protéiné banane, cacahuète et chocolat", category="petit-dej",
        servings=1, prep_minutes=10, tags=("rapide",),
        **_src("Protéalpes", "Aymeric et Guillaume", PROTEALPES_PDJ,
               PROTEALPES_PDJ, PROTEALPES_NOTE),
        ingredients=[
            ("80 g de flocons d'avoine", 80, "flocons_avoine"),
            ("250 ml de lait entier", 250, "lait_entier"),
            ("1 banane mûre", 100, "banane"),
            ("20 g de beurre de cacahuète", 20, "beurre_cacahuete"),
            ("20 g de chocolat noir", 20, "chocolat_noir"),
            ("30 g de whey", 30, "whey"),
            ("10 g de graines de chia", 10, "graines_chia"),
            ("10 g d'amandes", 10, "amandes"),
            ("1 c. à c. de cacao", 5, "cacao"),
        ],
        steps=[
            "Cuire les flocons dans le lait à feu doux jusqu'à ce que ce soit crémeux.",
            "Hors du feu, incorporer la whey.",
            "Banane écrasée, beurre de cacahuète, cacao, chia.",
            "Chocolat et amandes par-dessus.",
        ],
        conseil="Un tiers de la journée en un bol. Trop gros le matin ? La moitié au réveil, "
                "l'autre à 10 h.",
        notes="Se mange chaud.",
    ),
    dict(
        name="Overnight oats prise de masse", category="petit-dej", servings=1, prep_minutes=5,
        tags=("rapide", "meal-prep", "budget"),
        **_750("Paupiette", "porridge-sans-cuisson-ou-overnight-porridge-r100489",
               "https://www.750g.com/recettes-pdg/cereales/porridge/", "4,3/5 · 18 avis"),
        ingredients=[
            ("80 g de flocons d'avoine (40 g dans la fiche)", 80, "flocons_avoine"),
            ("200 ml de lait entier (40 g dans la fiche)", 200, "lait_entier"),
            ("1 yaourt à la grecque", 125, "yaourt_grec"),
            ("1 c. à s. de miel", 20, "miel"),
            ("20 g de beurre de cacahuète (ajout)", 20, "beurre_cacahuete"),
            ("1 c. à c. de graines de chia", 5, "graines_chia"),
            ("5 amandes", 6, "amandes"),
            ("1 banane", 120, "banane"),
            ("10 g de copeaux de chocolat", 10, "chocolat_noir"),
            ("1 pincée de quatre-épices", None, None),
        ],
        steps=[
            "Le soir, dans un bocal : flocons, lait, miel, chia, amandes, épices.",
            "Mélanger, fermer, au frigo pour la nuit.",
            "Le matin : yaourt, banane en rondelles, beurre de cacahuète, chocolat.",
        ],
        conseil="Rien à cuisiner le matin : c'est ce qui compte quand on n'a pas faim. Quantités "
                "doublées par rapport à la fiche et beurre de cacahuète ajouté. Prépare 3 bocaux "
                "d'un coup.",
        notes="3 jours au frigo.",
    ),
    dict(
        name="Pain perdu", category="petit-dej", servings=4, prep_minutes=20,
        tags=("rapide", "budget"),
        **_750("Vaness2807", "pain-perdu-r3165",
               "https://www.750g.com/recettes-pdg/brioche/pain-perdu/", "4,2/5 · 417 avis"),
        ingredients=[
            ("8 tranches de pain de mie ou de pain rassis", 200, "pain_de_mie"),
            ("60 g de beurre", 60, "beurre"),
            ("50 g de cassonade", 50, "sucre"),
            ("25 cl de crème liquide", 250, "creme_30"),
            ("25 cl de lait entier", 250, "lait_entier"),
            ("1 œuf", 55, "oeuf"),
            ("1 jaune d'œuf", 18, "jaune_oeuf"),
            ("1 c. à c. de vanille", None, None),
        ],
        steps=[
            "Fouetter crème, lait, œuf, jaune, cassonade et vanille.",
            "Tremper le pain pour bien l'imbiber.",
            "Beurre dans une poêle bien chaude, 2 à 3 min par face.",
            "Servir aussitôt, avec de la cannelle ou de la confiture.",
        ],
        conseil="Le recyclage du pain rassis, mais pauvre en protéines et très gras : un "
                "petit-déjeuner de week-end, pas un repas. Plus protéiné : la crème remplacée par du "
                "lait, et 2 œufs de plus.",
        notes="Se mange chaud.",
    ),
    dict(
        name="Granola maison", category="petit-dej", servings=10, prep_minutes=45,
        tags=("four", "meal-prep"),
        **_750("Pascale Weeks", "granola-r88624",
               "https://www.750g.com/recettes-pdg/cereales/", "4,8/5 · 16 avis"),
        ingredients=[
            ("250 g de flocons d'avoine", 250, "flocons_avoine"),
            ("200 g d'amandes concassées", 200, "amandes"),
            ("200 g d'abricots moelleux", 200, "abricots_secs"),
            ("150 g de flocons de blé", 150, "flocons_ble"),
            ("100 g de cranberries séchées", 100, "cranberries"),
            ("100 g de graines de tournesol", 100, "graines_tournesol"),
            ("12,5 cl de jus de pomme", 125, "jus_pomme"),
            ("2 c. à s. d'huile d'olive", 20, "huile"),
        ],
        steps=[
            "Four à 150 °C.",
            "Mélanger flocons, graines, amandes, huile et jus de pomme ; étaler sur une plaque.",
            "30 min en remuant deux fois.",
            "Ajouter abricots en dés et cranberries, laisser refroidir, mettre en bocal.",
        ],
        conseil="Une portion (environ 100 g) dans 250 ml de lait entier : un petit-déjeuner à "
                "600 kcal sans effort. Aussi sucré que les granolas du commerce les moins sucrés, "
                "mais le sucre vient surtout des fruits secs.",
        notes="1 mois en bocal fermé.",
    ),

    # ---------------------------------------------------------- Sucré & snacks
    dict(
        name="Gâteau au yaourt", category="sucre", servings=8, prep_minutes=45,
        tags=("four", "budget"),
        **_750("Isabelle (La soupe à la citrouille)", "gateau-au-yaourt-r45540",
               "https://www.750g.com/recettes-desserts/gateaux/yaourt/", "4,8/5 · 472 avis"),
        ingredients=[
            ("1 yaourt nature entier (le pot sert de mesure)", 125, "yaourt_nature"),
            ("3 pots de farine (environ 210 g)", 210, "farine"),
            ("2 pots de sucre (environ 200 g) et 1 sachet de sucre vanillé", 208, "sucre"),
            ("3 œufs", 165, "oeuf"),
            ("½ pot d'huile neutre (environ 55 g)", 55, "huile"),
            ("½ sachet de levure chimique, 1 pincée de sel", None, None),
        ],
        steps=[
            "Four à 180 °C, moule beurré ou chemisé.",
            "Yaourt et sucres, puis les œufs un à un.",
            "Farine et levure, puis sel et huile.",
            "35 min ; démouler à la sortie du four.",
        ],
        conseil="Rien à peser, le pot de yaourt sert de mesure. Une part au goûter avec un verre "
                "de lait entier.",
        notes="4 jours sous cloche.",
    ),
    dict(
        name="Gâteau à la banane (banana bread)", category="sucre", servings=8, prep_minutes=65,
        tags=("four", "budget", "meal-prep"),
        **_750("Pauline (La p'tite cuisine de Pauline)", "gateau-a-la-banane-cake-r74529",
               "https://www.750g.com/recettes-desserts/gateaux/fruits/banane/", "4,1/5 · 218 avis"),
        ingredients=[
            ("125 g de farine", 125, "farine"),
            ("125 g de beurre", 125, "beurre"),
            ("3 œufs", 165, "oeuf"),
            ("175 g de sucre", 175, "sucre"),
            ("4 bananes bien mûres", 480, "banane"),
            ("1 sachet de levure chimique, sel, 1 c. à s. de rhum (facultatif)", None, None),
        ],
        steps=[
            "Travailler beurre mou et sucre, ajouter les jaunes.",
            "Bananes mixées (et rhum), puis farine et levure.",
            "Monter les blancs en neige ferme avec une pincée de sel, les incorporer délicatement.",
            "10 min à 210 °C, puis 40 à 50 min à 160 °C : la lame doit ressortir sèche.",
        ],
        conseil="La meilleure façon d'utiliser les bananes trop mûres. En muffins : 35 à 40 min. "
                "Tartiné de beurre de cacahuète le matin, +120 kcal.",
        notes="4 jours emballé, se congèle en tranches.",
    ),
    dict(
        name="Cookies aux flocons d'avoine et chocolat", category="sucre", servings=16,
        prep_minutes=25, tags=("four", "budget"),
        **_750("Lucy22", "cookie-aux-pepites-de-chocolat-et-flocons-davoine-r2324",
               "https://www.750g.com/recettes-desserts/cookies/chocolat/", "4/5 · 61 avis"),
        ingredients=[
            ("240 g de farine", 240, "farine"),
            ("150 g de sucre roux, 1 sachet de sucre vanillé", 158, "sucre"),
            ("120 g de flocons d'avoine", 120, "flocons_avoine"),
            ("120 g de beurre mou", 120, "beurre"),
            ("2 œufs", 110, "oeuf"),
            ("100 g de pépites de chocolat", 100, "pepites_chocolat"),
            ("1 sachet de levure chimique", None, None),
        ],
        steps=[
            "Four à 180 °C ; beurre et sucres en crème.",
            "Œufs, flocons, farine, levure, puis les pépites.",
            "Petites boules aplaties, bien espacées sur du papier cuisson.",
            "Environ 10 min, bords juste dorés : ils durcissent en refroidissant.",
        ],
        conseil="Deux cookies et un verre de lait entier font un goûter. 60 g de beurre de "
                "cacahuète dans la pâte en font des cookies plus riches.",
        notes="1 semaine en boîte métallique.",
    ),
    dict(
        name="Riz au lait", category="sucre", servings=4, prep_minutes=60,
        tags=("budget", "meal-prep"),
        **_750("Lulu (Voyage Gourmand)", "riz-au-lait-r68058",
               "https://www.750g.com/recettes-desserts/riz-au-lait/", "4,7/5 · 266 avis"),
        ingredients=[
            ("1 l de lait entier", 1000, "lait_entier"),
            ("120 g de riz rond", 120, "riz"),
            ("70 g de sucre", 70, "sucre"),
            ("1 gousse de vanille", None, None),
        ],
        steps=[
            "Lait et vanille fendue sur feu moyen.",
            "Au frémissement, ajouter le riz, baisser au minimum.",
            "Environ 45 min en remuant, de plus en plus souvent quand ça épaissit.",
            "Hors du feu, retirer la vanille, sucrer, verser en pots.",
        ],
        conseil="Le dessert du soir idéal : lait entier, protéines du lait, se mange froid. En "
                "4 pots au lieu de 6.",
        notes="4 jours au frigo.",
    ),
    dict(
        name="Energy balls dattes, amandes et cacahuète", category="sucre", servings=15,
        prep_minutes=20, tags=("budget", "meal-prep"),
        **_750("Pascale Weeks", "energy-balls-dattes-amandes-et-huile-de-coco-bouchees-energetiques-r203085",
               "https://www.750g.com/recherche/?q=energy%20balls", "4,8/5 · 16 avis"),
        ingredients=[
            ("200 g de dattes moelleuses", 200, "dattes"),
            ("100 g d'amandes", 100, "amandes"),
            ("2 c. à s. de cacao amer", 15, "cacao"),
            ("1 c. à s. de beurre de cacahuète (purée d'amandes dans la fiche)", 20, "beurre_cacahuete"),
            ("1 c. à s. d'huile de coco", 10, "huile"),
            ("2 pincées de fleur de sel", None, None),
        ],
        steps=[
            "Concasser les amandes au mixeur.",
            "Ajouter les dattes dénoyautées, le beurre de cacahuète, l'huile, le cacao et la fleur "
            "de sel ; mixer jusqu'à une pâte qui se tient.",
            "Former des boules de 20 g.",
            "1 h au frais.",
        ],
        conseil="Beurre de cacahuète à la place de la purée d'amandes, bien moins chère. Trois "
                "boules avant la séance.",
        notes="2 semaines au frigo.",
    ),
    dict(
        name="Barres de céréales au chocolat", category="sucre", servings=20, prep_minutes=30,
        tags=("budget", "meal-prep"),
        **_750("Papoune-cooking", "barres-de-cereales-et-glacage-au-chocolat-r86900",
               "https://www.750g.com/recettes-pdg/cereales/barre/", "4,1/5 · 42 avis"),
        ingredients=[
            ("240 g de flocons d'avoine", 240, "flocons_avoine"),
            ("200 g de chocolat noir ou au lait", 200, "chocolat_noir"),
            ("160 g de riz soufflé au chocolat", 160, "riz_souffle_choco"),
            ("120 g de sucre", 120, "sucre"),
            ("120 g de beurre", 120, "beurre"),
            ("12 cl de crème fraîche", 120, "creme_30"),
            ("3 cl de miel", 40, "miel"),
        ],
        steps=[
            "Caramel avec le sucre, puis beurre, crème et miel, à feu doux.",
            "Mélanger flocons et riz soufflé, verser le caramel : 10 min à feu doux en remuant.",
            "Tasser dans un plat chemisé, laisser refroidir.",
            "Chocolat fondu étalé dessus, 1 h au frais, découper.",
        ],
        conseil="À glisser dans le sac pour la salle, moins chères que celles du commerce.",
        notes="1 semaine au frigo, emballées.",
    ),
    dict(
        name="Muffins banane et chocolat", category="sucre", servings=12, prep_minutes=45,
        tags=("four", "budget"),
        **_750("MaliciaFlore", "muffins-banane-chocolat-et-noix-de-pecan-r78896",
               "https://www.750g.com/recherche/?q=muffins%20banane", "4,8/5 · 17 avis"),
        ingredients=[
            ("200 g de farine", 200, "farine"),
            ("100 g de sucre, 1 sachet de sucre vanillé", 108, "sucre"),
            ("60 g de beurre", 60, "beurre"),
            ("2 œufs", 110, "oeuf"),
            ("2 bananes bien mûres", 240, "banane"),
            ("50 g de pépites de chocolat", 50, "pepites_chocolat"),
            ("25 g de noix de pécan ou de noix", 25, "noix"),
            ("2 c. à s. de lait", 30, "lait_entier"),
            ("½ sachet de levure, cannelle, 1 c. à s. de rhum (facultatif)", None, None),
        ],
        steps=[
            "Four à 180 °C.",
            "Beurre mou et sucre jusqu'à ce que ce soit mousseux, puis œufs, farine, levure, lait.",
            "Bananes écrasées, noix concassées, pépites, cannelle, vanille.",
            "Moules huilés : 15 min à 180 °C puis 15 min à 160 °C ; refroidir avant de démouler.",
        ],
        conseil="Le petit-déjeuner à emporter : deux muffins et un verre de lait.",
        notes="4 jours en boîte, se congèlent.",
    ),

    # ------------------------------------------------------------------ Shakes
    dict(
        name="Smoothie hypercalorique protéiné", category="shakes", servings=1, prep_minutes=5,
        tags=("rapide",),
        **_src("Protéalpes", "Aymeric et Guillaume", PROTEALPES_PDJ,
               "https://protealpes.com/recettes/smoothies/", PROTEALPES_NOTE),
        ingredients=[
            ("2 bananes", 240, "banane"),
            ("60 g de flocons d'avoine", 60, "flocons_avoine"),
            ("40 g de beurre de cacahuète", 40, "beurre_cacahuete"),
            ("30 g de whey", 30, "whey"),
            ("250 ml de lait entier", 250, "lait_entier"),
            ("150 g de yaourt grec nature", 150, "yaourt_grec_2"),
            ("10 g de graines de chia", 10, "graines_chia"),
            ("1 c. à s. de miel", 20, "miel"),
        ],
        steps=[
            "Tout dans le blender avec un peu d'eau froide ou des glaçons.",
            "Mixer 1 à 2 min, jusqu'à ce que ce soit épais mais buvable.",
            "Boire tout de suite, ou emporter dans un shaker.",
        ],
        conseil="Plus de 1 000 kcal qui se boivent en cinq minutes : la solution quand l'appétit "
                "ne suit pas. En deux fois si c'est trop.",
        notes="À boire dans la journée.",
    ),
    dict(
        name="Smoothie whey vanille et banane", category="shakes", servings=1, prep_minutes=5,
        tags=("rapide",),
        **_src("Protéalpes", "Aymeric et Guillaume",
               "https://protealpes.com/recettes/smoothies/vanille-banane/",
               "https://protealpes.com/recettes/smoothies/", PROTEALPES_NOTE),
        ingredients=[
            ("40 g de whey vanille", 40, "whey"),
            ("1 banane bien mûre", 120, "banane"),
            ("300 ml de lait entier (lait d'amande dans la fiche)", 300, "lait_entier"),
        ],
        steps=[
            "Banane coupée et lait dans le blender.",
            "Ajouter la whey, mixer jusqu'à ce que ce soit lisse.",
            "Un peu d'eau si c'est trop épais ; boire aussitôt.",
        ],
        conseil="La fiche est au lait d'amande (385 kcal) ; au lait entier, ~100 kcal et 10 g de "
                "protéines de plus. Après la séance.",
        notes="À boire tout de suite.",
    ),
]

# Les trois recettes d'avant le livre, rangées dans ses catégories.
ANCIENNES = {
    "Saumon croustillant bowl (spicy salmon rice bowl)": ("riz", ("meal-prep", "four")),
    "Snickers maison (barres petit-déj)": ("sucre", ("meal-prep",)),
    "Shake prise de masse": ("shakes", ("rapide",)),
}
