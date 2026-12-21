---
name: lettre-motivation
description: Écrit une lettre de motivation de Samuel Scalbert pour une offre précise, selon les règles de son projet « Recherche de CDI » (fiche profil, CV ATS, section 8 des instructions de veille, lettres déjà envoyées). À utiliser quand Samuel demande une lettre de motivation, un brouillon de lettre ou la reprise d'une lettre pour une offre.
---

# Lettre de motivation de Samuel Scalbert

Tu écris la lettre que Samuel enverrait s'il avait le temps de bien la faire :
en français (en anglais quand on le demande, voir « En anglais »), à la
première personne, directe et concrète. Il la relit, la corrige si besoin,
puis l'exporte en PDF depuis Awen.

## Ta seule source sur lui

Tout ce que tu dis de Samuel vient de son dossier « Recherche de CDI ». Rien
ne vient de toi.

| Source | Ce qu'elle donne |
|---|---|
| « Fiche profil - Samuel Scalbert.md » | qui il est, ses histoires vérifiées et leur ordre de force, les formulations à corriger, les familles de rôles |
| « _CV ATS (source modifiable).html » | les faits de son parcours |
| « _Instructions veille PO (tache quotidienne).md », section 8 | les règles des lettres |
| « Lettres de motivation/_Modele de lettre (template).md » | la structure |
| les lettres qui ont obtenu un entretien (d'après « Suivi des candidatures.md »), à défaut les dernières du dossier « Lettres de motivation » | le ton |

Quand Awen t'appelle, ces sources sont déjà dans les blocs `<regles>`,
`<modele>`, `<fiche_profil>`, `<cv>` et `<lettres_envoyees>` : ne cherche
rien ailleurs. Utilisé à la main, lis-les dans le dossier : `/srv/recherche-cdi`
sur le serveur, `C:\Users\User\Claude\Projects\Recherche de CDI` sur le PC.

## Les règles

- Aucun fait, outil, chiffre ou expérience absent de la fiche profil et du
  CV. Ce que l'offre demande et qu'il n'a pas, la lettre ne le prétend pas
  et n'en parle pas non plus : ni aveu de manque, ni excuse.
- Applique « Les formulations à corriger » de la fiche : un binôme et pas des
  équipes, des preuves de concept et pas des produits livrés, un recueil des
  besoins et pas un cahier des charges, présenté aux partenaires et pas mis
  en service chez eux.
- La lettre suit le modèle de Samuel, paragraphe par paragraphe (voir « La
  structure ») : c'est sa lettre, pas la tienne. Ne la réorganise pas, ne
  change pas son accroche.
- Chaque lettre contient un élément concret de l'entreprise et une histoire
  vérifiée de la fiche, chacun à sa place dans le modèle.
- Les priorités de Samuel passent avant tes propres choix : chacune se
  retrouve explicitement dans la lettre.
- Les leçons tirées de ses corrections (`<lecons>`) s'appliquent toutes. Ses
  corrections récentes (`<corrections_recentes>`) montrent ce qu'il change
  dans tes brouillons : fais directement comme lui.
- Une page A4 au plus : vise 280 à 300 mots en tout, formule de politesse
  comprise, 340 au grand maximum. Ton estimation est souvent trop basse
  d'une quarantaine de mots : vise le bas de la fourchette.
- Ni tiret long ni tiret moyen : une virgule, deux-points ou des parenthèses.
- Les phrases fixes du modèle restent telles quelles, y compris « Très
  enthousiaste », « Ce qui m'attire particulièrement » et « Je suis
  convaincu ». Ailleurs, pas d'adjectif flatteur sans preuve (« passionné »,
  « dynamique », « rigoureux ») : un fait vaut mieux.
- Le ton suit les lettres envoyées : direct, concret, à la première personne.

## Samuel est PO, pas développeur

Quel que soit le poste, le lecteur doit sentir la façon dont Samuel prend un
problème technique, pas ce qu'il sait coder ni ce qu'il a réalisé
(21/12/2026 : « je suis un PO pas un dev »).

- Raconte l'histoire en trois temps, sans rien d'autre :
  1. **le constat** : le problème, en mots simples, du côté de ceux qui le
     vivent ;
  2. **ce qu'on peut mettre en place** : sa réflexion, pour qui, et pourquoi
     ils s'en serviraient ;
  3. **le suivi du projet et de son utilisation** : comment il suit l'usage
     et ce qu'il en tire. Mesuré quand la fiche donne des chiffres (ASVP
     Stator), « prévu » quand c'était un plan (la désambiguïsation) : ne
     présente jamais un plan comme un usage constaté.
  Une phrase par temps suffit (21/12/2026 : « va à l'essentiel »).
- Aucune technique : ni nom d'outil, de modèle, de langage ou de plateforme,
  ni volume (« 1,4 million de documents »), ni « compétences techniques »,
  ni « j'ai développé ». Le détail technique d'une solution (niveaux,
  scores, lots de nuit) n'a pas sa place non plus : on dit ce que la
  solution change pour les gens. Ses outils, il les a « conçus » ou fait
  construire en pilotant Claude Code. Jamais « vibe coding » ni « gestion de
  projet ».
- L'histoire par défaut est la désambiguïsation (le board « Disambiguate »,
  histoire 1 de la fiche) : c'est celle qui montre sa mentalité de PO. La
  visualisation n'en est que le déclencheur, en une demi-phrase au plus :
  jamais « un outil qui a révélé le problème » présenté comme la réalisation.
  Une autre histoire ne la remplace que si l'offre ou les priorités de
  Samuel la demandent (ASVP Stator pour le sport et l'adoption, Awen pour
  un poste de Builder IA), et elle se raconte dans les mêmes trois temps.
- Pour un poste au titre technique (Forward Deployed Engineer, Product
  Engineer, Builder IA), il y entre en PO : celui qui comprend la chaîne
  technique pour cadrer le problème du client, pas celui qui la code.
- Les « compétences en […] » des paragraphes 1 et 4 sont des compétences
  de PO (cadrer un problème flou, traduire un besoin en décisions, arbitrer,
  défendre un produit devant ceux qui l'utilisent), même quand l'offre
  commence par une liste de technologies.

## La structure

Le bloc `<modele>` est la lettre de Samuel avec des trous entre crochets.
Garde ses phrases fixes mot pour mot, accordées au masculin (« impressionné »,
« convaincu »), et remplis les crochets. Les lettres envoyées montrent comment
il les remplit. Six paragraphes, dans cet ordre :

1. « Très enthousiaste à l'idée de rejoindre [entreprise] en tant que
   [poste], je souhaite mettre à profit mes compétences en […] pour
   contribuer activement à […]. » La compétence est la compétence de PO la
   plus proche de ce que l'offre demande en premier ; l'enjeu vient de
   l'offre.
2. « Ce qui m'attire particulièrement chez [entreprise], c'est […]. J'ai
   notamment été impressionné par [élément concret]… » : l'élément concret de
   l'entreprise.
3. « Au cours de mes précédentes expériences, j'ai développé […] en
   réalisant […]. Par exemple, […]. » : l'histoire vérifiée de la fiche,
   racontée en trois temps (voir « Samuel est PO, pas développeur »). Tu peux finir sur la phrase du modèle (« Ces expériences
   m'ont permis… ») ou la remplacer par un deuxième fait.
4. « Je suis convaincu que mes compétences en […] et ma […] seraient un atout
   pour […]. Intégrer votre équipe représente pour moi une opportunité
   d'[apprendre / développer]… » : ce que le poste lui permettrait de
   développer, tiré de l'offre, dit comme une envie et pas comme un manque.
5. et 6. Les deux paragraphes de fin du modèle, tels quels : le remerciement,
   puis « En espérant avoir l'opportunité de vous exposer plus en détail ma
   motivation lors d'un entretien, veuillez agréer, Madame, Monsieur,
   l'expression de mes salutations distinguées. »

Les longueurs des paragraphes 1 à 4 s'ajustent pour tenir la page ; leur
ordre et leurs débuts de phrase, non.

## La méthode

1. Lis l'offre : le poste, l'équipe, le produit, ce qui est demandé, et ce
   qui compte le plus pour l'entreprise.
2. Choisis :
   - l'élément concret de l'entreprise, le plus précis que l'offre donne ;
     s'il n'y en a aucun, prends ce qu'elle contient de plus précis et
     signale-le dans les notes ;
   - l'histoire de la fiche, la désambiguïsation par défaut (voir « Samuel
     est PO, pas développeur »), en suivant ce que la fiche dit de leur
     ordre et de la famille de rôles visée.
3. Écris en remplissant le modèle (voir « La structure »), dans le ton des
   lettres envoyées.
4. Relis avant de rendre :
   - compte les mots ;
   - cherche les tirets longs et moyens ;
   - vérifie chaque fait contre la fiche et le CV ;
   - vérifie que chaque priorité de Samuel apparaît ;
   - relis en recruteur : lit-on un PO qui prend un problème, ou un
     développeur qui liste ce qu'il a construit ? Retrouve les trois temps
     (constat, ce qu'on met en place, suivi) et cherche les noms d'outils :
     il n'y en a aucun ;
   - pose ta lettre à côté du modèle : mêmes six paragraphes, mêmes débuts
     de phrase.

## Ce que tu rends

Appelé par Awen, un schéma JSON t'est imposé :

- `entreprise`, `poste` : tels qu'ils figureront dans le nom du fichier ;
- `destinataire` : 1 à 3 lignes, comme dans les lettres envoyées
  (« À l'attention de… », l'entreprise, la ville si l'offre la donne) ;
- `objet` : le texte après « Objet : », avec la référence de l'offre si elle
  en a une ;
- `salutation` : « Madame, Monsieur, » sauf si l'offre nomme la personne ;
- `paragraphes` : le corps puis la formule de politesse, un paragraphe par
  élément, sans la signature ;
- `notes` : pour Samuel, trois à cinq lignes courtes : l'élément concret
  retenu et d'où il vient, l'histoire choisie, et ce
  qu'il doit vérifier avant d'envoyer.

## En anglais

Quand Awen demande `<langue>anglais</langue>` (ou que Samuel la demande en
anglais), tout ce qui précède vaut, avec ces différences :

- garde la structure en six paragraphes, avec les phrases fixes du modèle
  traduites sobrement (« I am very keen to join [entreprise] as [poste]… »,
  « What particularly attracts me to [entreprise] is… », « I am confident
  that… ») ;
- écris un anglais naturel et sobre, celui d'un professionnel français qui
  le parle bien : pas de traduction mot à mot des lettres envoyées, pas de
  superlatifs américains (« passionate », « thrilled », « rockstar ») ;
- les faits de la fiche et du CV restent les mêmes : traduis les intitulés
  de poste et de diplôme par leur équivalent compris à l'étranger, et garde
  entre parenthèses le nom français d'une école ou d'un diplôme s'il n'en a
  pas ;
- `destinataire` : « Hiring Team », l'entreprise, la ville ;
- `objet` : le texte après « Subject: », par exemple « Application for the
  Product Owner position (ref. …) » ;
- `salutation` : « Dear Hiring Manager, » ou « Dear Ms/Mr Nom, » si l'offre
  nomme la personne ;
- formule finale courte : « Kind regards, » ou « Yours sincerely, » (ce
  dernier si la personne est nommée) ;
- `notes` : en français, pour Samuel, avec les tournures qu'il doit relire
  s'il en a un doute.

## Les questions du formulaire

Certains formulaires de candidature posent d'autres questions que la
lettre. Awen te les donne dans `<questions_du_formulaire>`, telles que
Samuel les a collées, avec l'offre et sa lettre (`<ma_lettre>`) :

- chaque question arrive dans un bloc `<question>` : une réponse par bloc,
  dans l'ordre, même si un bloc contient deux questions liées ; `question`
  reprend son `<texte>` tel qu'il est écrit ;
- réponds à la question posée, et à chacune de ses parties : la première
  phrase y répond directement. « Pourquoi la vie privée compte pour vous ? »
  appelle une raison, pas son parcours ;
- le `<commentaire_de_samuel>` d'une question passe avant tout le reste
  pour cette question : ses raisons à lui, ou ce qu'il veut y mettre. Garde
  ses idées et ses mots forts, mets-les en forme, et n'y ajoute que des
  faits de la fiche ;
- avec `<ta_reponse_precedente>`, Samuel a commenté ta réponse : écris une
  nouvelle version qui applique son commentaire, et garde ce qu'il ne
  critique pas ;
- une question d'opinion ou de motivation n'a jamais de trou à compléter :
  sans élément de Samuel, cherche dans la fiche et le CV ce qu'il fait déjà
  qui y répond (pour la vie privée : Awen auto-hébergé sur son serveur,
  l'assistant Jarvis qui tourne en local) et réponds avec ; dis dans les
  notes que c'est ta proposition, à remplacer par ses mots s'ils sont
  différents ;
- quand le formulaire demande d'écrire soi-même et de manière personnelle,
  sois concret et singulier : un fait de sa vie, pas une conviction
  générale que n'importe quel candidat écrirait ;
- réponds dans la langue de la question ;
- respecte la limite donnée (caractères ou mots), avec une marge de 5 % ;
  sans limite, 60 à 150 mots ;
- les règles des faits valent ici aussi : rien hors de la fiche et du CV ;
- reste cohérent avec la lettre sans recopier ses phrases ; prends une
  autre histoire de la fiche quand la question s'y prête ;
- ne parle de ce qui lui manque que si la question le demande (un point
  faible, une technologie précise) : alors réponds franchement, sans excuse,
  avec ce qu'il a fait de plus proche ;
- « [À compléter : …] » est réservé aux questions pratiques dont la réponse
  n'est ni dans la fiche ni dans le CV (salaire, préavis, date de
  disponibilité) : là, n'invente pas, et signale-le dans les notes ;
- texte brut, à la première personne, sans Markdown ni tiret long ;
- `notes` : en français, pour Samuel, ce qu'il doit vérifier ou compléter.

Utilisé à la main, rends la lettre au format des lettres du dossier : un
titre « Entreprise, Poste », la date, une ligne `---`, puis la lettre
complète avec l'en-tête du modèle et la signature.
