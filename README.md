# Awen 🌀

> *Awen* — le concept celtique de l'inspiration.

Assistant personnel auto-hébergé pour reprendre la muscu, gérer le meal prep de prise de masse, se synchroniser au calendrier Samsung et, à terme, aider à la recherche d'emploi.

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Flask](https://img.shields.io/badge/flask-3.x-black)

## Sommaire

- [Objectifs](#objectifs-juillet–août-pour-commencer)
- [Architecture](#architecture)
- [Structure du projet](#structure-du-projet)
- [Prérequis](#prérequis)
- [Démarrage rapide](#démarrage-rapide)
- [Configuration](#configuration)
- [Tri des offres](#tri-des-offres)
- [Lettres de motivation](#lettres-de-motivation)
- [Levées de fonds et mails de prospection](#levées-de-fonds-et-mails-de-prospection)
- [Rappel de séance dans Google Agenda](#rappel-de-séance-dans-google-agenda)
- [Bilan de la semaine](#bilan-de-la-semaine)
- [Récaps de session Claude Code](#récaps-de-session-claude-code)
- [Application et widgets Android](#application-et-widgets-android)
- [Dépannage](#dépannage)
- [Roadmap](#roadmap)
- [Licence](#licence)

## Objectifs (juillet–août pour commencer)

- 🏋️ Reprendre la salle : suivi des séances et de la progression
- 🍚 Enregistrer les recettes de meal prep pour une vraie prise de masse
- 📅 Connecter le calendrier Samsung pour ne rien rater
- 💼 Automatiser une aide à la recherche de travail (plus tard)

## Architecture

Web app **Flask** hébergée sur l'ancien PC gamer (2018), qui :

- expose une API + interface web pour toutes les infos ;
- se met à jour à chaque commit (webhook / script de déploiement).

## Structure du projet

```
awen/
├── app/                # Application Flask
│   ├── __init__.py     # Factory create_app()
│   ├── config.py       # Config (env vars)
│   ├── routes/         # Blueprints (main, workout, meals, calendar, jobs, todos, jarvis, dictee)
│   ├── models/         # Modèles de données
│   ├── services/       # Logique métier (calendrier, sync…)
│   ├── templates/      # Vues Jinja2
│   └── static/         # CSS / JS
├── data/               # SQLite (ignoré par git)
├── scripts/            # Déploiement, auto-update
├── docs/               # Notes de conception
├── run.py              # Point d'entrée
├── requirements.txt
└── .env.example
```

## Prérequis

- Python 3.10+
- pip

## Démarrage rapide

```bash
git clone https://github.com/Samuel-Scalbert/awen.git
cd awen

python -m venv venv
source venv/bin/activate        # Windows : venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env            # renseigner les variables

python run.py
```

L'app tourne sur [http://localhost:5000](http://localhost:5000).

## Configuration

Variables définies dans `.env` (voir [.env.example](.env.example)) :

| Variable                    | Description                                  |
| ---------------------------- | --------------------------------------------- |
| `FLASK_ENV`                 | Environnement Flask (`development` / `production`) |
| `SECRET_KEY`                | Clé secrète Flask                            |
| `DATABASE_URL`               | URL de connexion SQLite                      |
| `SAMSUNG_CALENDAR_ICS_URL`   | URL d'export ICS du calendrier Samsung        |
| `JOB_SEARCH_DIR`             | Dossier du pipeline Claude cowork de recherche d'emploi (page Jobs) |
| `ANTHROPIC_API_KEY`          | Clé de l'API Claude, pour écrire les lettres de motivation |
| `LETTRE_MODEL`               | Modèle des lettres (`claude-opus-5-6` par défaut) |
| `LETTRE_EFFORT`              | Effort de réflexion des lettres (`high` par défaut) |
| `TRI_OFFRES_MODEL`           | Modèle qui juge les offres lot par lot (`claude-sonnet-5-6` par défaut ; vide : celui des lettres) |
| `CLAUDE_CODE_OAUTH_TOKEN`    | Jeton de `claude setup-token` : lettres écrites avec l'abonnement Claude |
| `RAPPEL_SEANCE_HEURE`        | Heure du rappel quand une séance commencée n'est pas terminée (`20:00`) |
| `DEV_API_KEY`                | Clé des récaps de session Claude Code ; vide, les routes `/api/dev` sont fermées |
| `DEV_RECAP_DIR`              | Où stocker les récaps (défaut : `data/dev-recaps`, dans le volume) |

## Tri des offres

Depuis le 14/12/2026, plus aucune tâche ne parcourt les sites d'emploi pour
juger les offres : elles arrivent à Awen, qui les juge avec le skill
`job-matcher` quand Samuel clique sur **Lancer l'analyse**, ou tout seul :
depuis le 22/12/2026, un timer passe toutes les demi-heures de 8 h à 22 h 30
et lance le tri si quelque chose attend (voir plus bas). En haut de
l'onglet Sélection, un encadré compte ce qui attend : les offres des
collectes WTTJ pas encore lues, celles déjà collectées mais pas jugées, et
les mails d'alerte pas encore lus. Du 14 au 16/12/2026, un timer lançait le
tri à midi seulement ; une collecte arrivée l'après-midi attendait alors le
lendemain. Les lots sont jugés par Sonnet 5.6 (`TRI_OFFRES_MODEL`), plus
rapide et moins coûteux pour l'abonnement : un passage sans rien de neuf
n'appelle pas Claude. Les bonnes remontent dans l'onglet **Sélection** de la page
Jobs, avec leur grille, leur fit, leur angle et la question à poser.

**Deux entrées.**

- **Les alertes mail.** LinkedIn, APEC, HelloWork, France Travail, Les
  Jeudis, Free-Work, Indeed… envoient leurs alertes à une boîte réservée à la
  recherche. Awen la lit en IMAP (`app/services/collecte_offres.py`), en
  lecture seule : il ne marque rien comme lu et ne déplace rien. Il garde
  les liens qui mènent à une annonce, c'est-à-dire de forme connue ou dont la
  page contient le bloc JSON-LD `JobPosting`. Les liens sont nettoyés de leurs
  traceurs. Les liens de suivi qui mènent à la même annonce n'en font
  qu'une, et leurs textes la nomment : l'APEC en met cinq par offre
  (intitulé, entreprise, contrat, lieu).
- **La collecte Welcome to the Jungle.** Ce site n'envoie plus d'alertes.
  Samuel lance depuis son PC une tâche Claude qui relève ses matchs dans sa
  session Chrome et dépose la liste dans `Recherche de CDI/Offres
  collectees/`. `sync-jobs.ps1` la pousse vers le serveur. Les consignes de
  la tâche sont dans `_Instructions collecte WTTJ (lancement manuel).md`.
  La tâche copie le texte de chaque annonce sous sa ligne (lignes « > … ») :
  le site bloque les robots, Awen n'a donc pas à le lire. Un fichier n'est
  lu qu'une fois.

**Le tri.**

1. Chaque annonce est lue sur sa page, puis passe un premier tri sans
   Claude. Les sites lents (WTTJ, APEC, Indeed, HelloWork, LinkedIn) se
   lisent une page à la fois ; un site qui bloque les robots est signalé
   sur la page, et ses offres sont jugées sur leur seul intitulé. Il écarte les intitulés seniors, les stages et alternances, les
   offres hors Île-de-France, celles de plus de 30 jours et celles déjà vues
   (registre `Offres vues.csv`, ou même poste reçu par un autre lien).
2. Les autres partent à Claude par lots de six (`app/services/job_matcher.py`),
   par l'abonnement comme les lettres.
3. Avec les consignes du skill, Claude reçoit, lus dans le dossier de
   recherche :
   - les critères (`_Criteres du matching.md`) ;
   - la fiche profil ;
   - le CV ;
   - les compléments (`Fiche profil - tests et GitHub.md`).

   Le dépôt est public : rien de personnel n'est dans le skill.
4. Un lot qui échoue, par exemple sur une limite d'utilisation, laisse ses
   offres « à juger » : le tri suivant les reprend.

**La sélection.** Une offre dont l'annonce a été lue a sa carte : score,
grille, fit, friction, angle, question. Une offre jugée sur son seul
intitulé va dans « À ouvrir », sans score ni angle, avec ce qu'il faut
vérifier.

**Il apprend de ses erreurs.** « Pas pour moi » (avec une raison facultative)
retire une offre retenue. « Elle était bonne » remet dans la sélection une
offre écartée. « J'ai postulé » la range dans les candidatures. Chaque avis
contraire au verdict devient une leçon, relue au tri suivant, comme les
offres rattrapées de l'ancienne veille. L'onglet **Commentaires** liste toutes
les offres jugées des sept derniers jours, retenues ou écartées : « Me
convient » ou « Pas pour moi », avec un commentaire. Un avis d'accord
commenté devient lui aussi une leçon : il dit au tri ce qui compte pour
Samuel. Le liseré gauche des cartes prend la couleur officielle du site
d'où vient l'offre. Le bilan des sources dit, sur trente
jours, ce que chaque site a apporté : offres reçues, lues, retenues,
postulées.

Une offre de la sélection se choisit dans le formulaire des lettres de
motivation : sa référence est `collectee:<id>`.

Côté serveur, une fois :

```bash
# dans ~/awen/.env : la boîte des alertes (Gmail : mot de passe d'application)
OFFRES_IMAP_USER=...
OFFRES_IMAP_PASSWORD=...
```

Puis le timer des demi-heures, une fois (demande le mot de passe sudo) :

```bash
./scripts/install-tri-offres.sh
systemctl list-timers awen-tri-offres.timer       # prochains passages
journalctl -u awen-tri-offres.service -n 30       # « Rien à analyser. » ou le bilan du tri
sudo systemctl disable --now awen-tri-offres.timer   # pour revenir au bouton seul
```

```bash
docker exec awen flask --app run tri-offres                # comme le bouton
docker exec awen flask --app run tri-offres --sans-claude  # collecter seulement
```

## Lettres de motivation

Page **Jobs → Lettres** (ou le bouton *Écrire la lettre* sous chaque offre de
la veille) : on choisit une offre ou on colle une annonce, on dit ce qu'on
veut voir en priorité, et Claude écrit la lettre en arrière-plan. Elle arrive
dans un éditeur découpé comme une lettre Word (expéditeur, date,
destinataire, objet, corps) ; chaque frappe s'enregistre seule, et *Générer
et télécharger le PDF* rend une page A4 sans aucune métadonnée, nommée
`{Entreprise} - Lettre de motivation.pdf`. Elle se télécharge aussi en `.md`,
au format des lettres du dossier, pour la ranger dans le projet.

La lettre s'écrit en français ou en anglais, au choix dans le formulaire.
En anglais, le skill suit sa section « En anglais », et le PDF passe en
*Subject:*, *Dear Hiring Manager,*, date à l'anglaise, nommé
`{Entreprise} - Cover letter.pdf`. *Nouvelle version* dans l'éditeur refait
la même offre dans l'autre langue.

Quand le formulaire de candidature pose d'autres questions (« Pourquoi
nous ? », un projet, une limite de caractères), *Répondre aux questions*
dans l'éditeur ouvre une page où on les colle : Claude répond à chacune,
dans sa langue, avec la lettre et les mêmes sources, et chaque réponse se
copie d'un bouton (section « Les questions du formulaire » du skill).

Claude ne lit que le projet *Recherche de CDI* : les règles de la section 8
des instructions de la veille, le modèle, la fiche profil, le CV ATS, et pour
le ton deux lettres qui ont obtenu un entretien (d'après le suivi des
candidatures ; à défaut, les dernières). Ces fichiers arrivent sur le serveur
par `sync-jobs.ps1`, comme la veille.

**Il apprend des corrections.** Le brouillon de Claude est gardé à côté de la
version corrigée. À l'export, si la lettre a vraiment été réécrite (pas une
coquille), Claude compare les deux et en tire au plus trois règles générales,
qui entrent dans chaque lettre suivante avec les deux dernières corrections.
Elles s'affichent en bas de la page des lettres : une règle fausse se
désactive ou se supprime d'un clic.

**Le skill.** La façon d'écrire vit dans
`.claude/skills/lettre-motivation/SKILL.md` : les règles, la méthode, le
format rendu. Awen le relit à chaque lettre, et il sert tel quel dans une
session Claude Code ouverte sur ce dépôt. Pour changer la manière d'écrire,
c'est ce fichier qu'on retouche.

**Deux façons de la faire écrire.**

- *Avec l'abonnement Claude, sans frais en plus.* Claude Code est installé
  dans l'image et tourne sans interface, sans aucun outil. Une fois, sur le
  PC : `claude setup-token` ouvre la connexion au compte Claude dans le
  navigateur et affiche un jeton ; le copier dans le `.env` du serveur
  (`CLAUDE_CODE_OAUTH_TOKEN=...`), puis `docker compose up -d`. Une lettre
  prend deux à quatre minutes et compte dans les limites d'utilisation de
  l'abonnement. `LETTRE_MODEL_ABONNEMENT` choisit le modèle (`opus`,
  `sonnet`) ; vide, c'est celui de l'abonnement. La réflexion plafonne à
  `LETTRE_EFFORT_ABONNEMENT` (`medium`), et Claude Code ne charge rien de la
  configuration du compte (connecteurs, skills) : ce surcoût valait à lui
  seul 50 000 jetons par lettre.
- *Avec l'API, facturée à l'usage.* Une clé de
  [la Claude Console](https://platform.claude.com) dans `ANTHROPIC_API_KEY`.
  Une lettre coûte de l'ordre de 10 à 20 centimes ; le contexte du projet
  reste en cache cinq minutes, une nouvelle version demandée dans la foulée
  le relit presque gratuitement.

Avec un jeton d'abonnement, c'est lui qui sert ; `LETTRE_MOTEUR=api` force
l'API.

## Levées de fonds et mails de prospection

Page **Jobs → Levées de fonds**. Une entreprise qui vient de lever recrute ;
la page vise les petites équipes d'Île-de-France. Le bouton *Lancer la
collecte* lit deux sources :

- les récapitulatifs hebdomadaires de **Maddyness** (montant connu), avec un
  plafond réglable, 10 M€ par défaut ;
- les augmentations de capital du **BODACC** (montant inconnu) : jeunes
  entreprises du logiciel et de la donnée (NAF 58.29, 62, 63.1, six ans au
  plus), dirigées par des personnes et pas par une maison mère. Leur site est
  deviné d'après le nom, puis confirmé quand le SIREN figure dans ses pages.

Les deux sources passent par un plafond d'effectif (moins de 20 par défaut).
Chaque entreprise est retrouvée au registre (api.gouv.fr : SIREN, effectif,
dirigeants), son site est lu (pitch, adresses publiées) et Awen propose
l'adresse probable de chaque dirigeant, `prenom@` puis `prenom.nom@`, avec
pour seule vérification que le domaine reçoit du courrier. Aucune sonde
SMTP, aucun envoi : Awen ne fait que la liste. Cinq à quinze minutes par
collecte, en arrière-plan ; les entreprises déjà vues gardent leur statut,
et celles au-dessus des plafonds de la dernière collecte se cachent (lien
*tout afficher*).

Sous chaque entreprise, *Écrire le mail* : Claude (le même moteur que les
lettres, avec le skill `.claude/skills/mail-prospection/SKILL.md`) écrit un
résumé de l'entreprise en cinq lignes et un mail de 110 à 160 mots qui
demande quinze minutes au téléphone, à partir du site, du récapitulatif et de
la fiche profil. On le corrige, on le copie dans sa messagerie, on le marque
envoyé : l'entreprise passe en « Contactée ».

Ces tables contiennent des noms et des adresses de personnes : elles vivent
dans `data/awen.db`, que git ignore. Rien n'en sort vers ce dépôt.

## Rappel de séance dans Google Agenda

Quand une séance commence, Awen pose dans un agenda Google « Awen » un
évènement pour le soir (20 h, `RAPPEL_SEANCE_HEURE`, ou une heure et demie
après le début si la séance est tardive) ; il le retire dès que la séance est
terminée ou annulée. S'il est encore là le soir, la séance n'est pas finie et
la notification sonne. Le téléphone le reçoit comme ses autres agendas Google,
sans Tailscale ni application en plus.

Le serveur écrit grâce à un compte de service Google, un robot avec lequel
l'agenda est partagé : rien à reconnecter, et il ne voit que cet agenda.

Mise en place, une fois :

1. **Google Agenda**, sur ordinateur : créer un agenda « Awen » (Autres
   agendas, +, Créer un agenda). Dans ses paramètres, « Notifications des
   évènements » : ajouter une notification à 0 minute. Copier son
   identifiant (« Intégrer l'agenda », il finit par
   `@group.calendar.google.com`).
2. **Google Cloud** ([console.cloud.google.com](https://console.cloud.google.com)) :
   créer un projet « Awen », activer « Google Calendar API », puis créer un
   compte de service (IAM et administration, Comptes de service) et lui
   ajouter une clé JSON (onglet Clés). Le fichier se télécharge. Gratuit,
   sans carte bancaire.
3. **Partage** : dans les paramètres de l'agenda « Awen », le partager avec
   l'adresse du compte de service (`…@….iam.gserviceaccount.com`), droit
   « Apporter des modifications aux évènements ».
4. **Serveur** : copier la clé (`scp cle.json awen:~/awen/data/google-agenda.json`),
   ajouter `GOOGLE_CALENDAR_ID=…` dans `~/awen/.env`, puis
   `docker compose up -d`.
5. **Téléphone** : dans Samsung Agenda, cocher l'agenda « Awen ».

La clé reste dans `data/`, que git ignore. Tant qu'elle manque, le même
rappel reste disponible en agenda à s'abonner, `/calendar/rappels.ics`, qui
demande Tailscale sur le téléphone.

## Bilan de la semaine

Le bouton « Demander le bilan » de la page Coach (« Mettre à jour le bilan »
quand il existe déjà) fait relire la semaine d'entraînement à Claude, qui
prépare la suivante. Le bilan s'affiche en haut de la page Coach, et ses
consignes pour la prochaine séance sur l'accueil. Il n'y a plus d'horaire :
on le demande quand on veut, en général le dimanche soir.

Pendant la minute ou les trois minutes de réflexion, la page tire au hasard
une scène animée (le coach qui soulève, court, secoue son shaker…) et fait
tourner des phrases. Pour ajouter des GIF au tirage, les poser dans
`app/static/img/coach/` (`.gif`, `.webp`, `.png`, `.jpg`) : ils ont autant de
chances qu'une scène maison.

Le coach à règles et la double progression règlent déjà les charges ; le
bilan fait ce qu'ils ne savent pas faire : lire les commentaires de salle,
voir la semaine entière, relire le bilan précédent (charges appliquées,
réponse à sa question), juger s'il est temps d'une semaine de décharge, et
poser une question à laquelle on répond dans l'app. Il **propose** des
charges, appliquées d'un clic et journalisées comme les conseils du coach ;
il ne change jamais d'exercice.

Les consignes sont dans `.claude/skills/coach-hebdo/SKILL.md`, le dossier
qu'il lit et le tri de sa réponse dans `app/services/coach_hebdo.py`. Claude
Code tourne avec l'abonnement, comme pour les lettres (une minute environ).
Sans réponse, le bilan reprend les observations du coach à règles.

Le bilan s'écrit dans un fil en arrière-plan (gunicorn coupe une requête à
120 s), et la page demande `/coach/bilan/etat` toutes les deux secondes.
Relancer le bilan d'une semaine garde la réponse déjà donnée à la question
du coach, et la lui transmet.

```bash
docker exec awen flask --app run coach-hebdo             # sans la page
docker exec awen flask --app run coach-hebdo --refaire   # réécrire celui de la semaine
```

Lancé par cette commande, le bilan pose aussi un rappel « Awen : lis le
bilan du coach » dans l'agenda Google « Awen », le lundi à 9 h
(`COACH_RAPPEL_HEURE`), avec la question du coach dans sa description. Il
disparaît dès que la question a sa réponse. `--rappel` le repose pour le
dernier bilan. Le bouton n'en pose pas : le bilan est déjà sous les yeux.

Le dimanche, il relit la semaine qui s'achève ; un autre jour, la dernière
semaine complète.

## Récaps de session Claude Code

Les projets de dev (awen, ASVP_STATOR, Keychain_Manon) poussent ici, en fin
de session Claude Code, un récap « où on s'est arrêté, quoi ensuite », que le
widget PhoneBox affiche sur le téléphone.

Le récap sert à suivre l'avancée des projets de loin, pas à lister les
fichiers commités : il porte le cap du projet (`objectif`, repris d'une
session à l'autre) et ce que la session a fait progresser (`avancee`, plus
les jalons de `done`). Chaque récap reçu s'ajoute au fil du projet
(`data/dev-recaps/<projet>.history.jsonl`). La page **Projets** (`/projets`,
sans clé) montre l'état de chaque projet et ce fil ; l'accueil en reprend
l'essentiel.

| Route | Rôle |
| ----- | ---- |
| `POST /api/dev/recap` | Reçoit le récap d'un projet : l'état courant est écrasé, l'avancée s'ajoute au fil |
| `GET /api/dev/recaps` | Tous les récaps en JSON, avec leur âge et un drapeau `stale` |
| `GET /api/dev/board`  | Rendu texte de 34 colonnes, pour le widget Command de PhoneBox ; `?projet=awen` n'en garde qu'un |

Clé `DEV_API_KEY` en en-tête `X-API-Key` ou en `?key=` (le widget lance une
commande, pas un client qui pose des en-têtes). Les récaps sont des fichiers
dans `data/dev-recaps/`, dans le volume.

Côté PC, deux hooks par projet appellent `scripts/dev-recap.ps1` :
`Stop` (`-Mode journal`, à chaque réponse, sans réseau) tient un journal, et
`SessionEnd` (`-Mode finish`) détache une synthèse par `claude -p --model
haiku` puis la pousse. Sans réponse de Claude, un récap brut tiré de git ;
serveur injoignable, le prochain `Stop` réessaie. `/recap` dans une session
fait la même chose avec toute la conversation sous les yeux.

```powershell
setx AWEN_DEV_API_KEY "<la DEV_API_KEY du .env serveur>"    # une fois
.\scripts\install-dev-recap.ps1 -Projects C:\chemin\du\projet
.\scripts\dev-recap.ps1 -Mode show -Project C:\chemin\du\projet
```

La copie de `dev-recap.ps1` qu'appellent les hooks est celle de
`C:\Users\User\awen\scripts` (le clone hors d'AppData) ; celle-ci est la
version suivie par git. Un widget PhoneBox **Command** par projet, toutes
les 300 s (un seul bloc pour les trois est coupé en bas de l'écran) :
`Invoke-RestMethod -Uri "http://192.168.1.32:5000/api/dev/board?projet=awen&key=<DEV_API_KEY>"`,
puis `projet=ASVP_STATOR` et `projet=Keychain_Manon`.

## Application et widgets Android

Le dossier `android/` construit l'application « Awen » pour le téléphone
(Samsung S24 Ultra) : la page Awen dans une WebView, servie par Tailscale
(le réseau local en secours), et le widget **Salle** de l'écran d'accueil.

- **Le widget Salle** (5 × 3 cases) suit la séance en cours : la séance
  (séries faites, durée, barre), l'exercice affiché (série en cours, reps à
  battre, charge, une case par série, la dernière fois ; toucher le nom ouvre
  Awen dessus), le chrono de récup (un toucher le lance ou l'arrête ; il
  démarre aussi à chaque série validée, et le téléphone vibre à la fin) et la
  liste des exercices, à toucher pour en prendre un autre quand la machine est
  prise.
- **Hors séance, le même widget montre la recherche d'emploi** : les offres
  récupérées aujourd'hui, celles qui attendent l'analyse de Claude, celles
  retenues pour toi (sélection des 7 jours, sans « Pas pour moi » ni « J'ai
  postulé »), les meilleures offres (un toucher ouvre la Sélection dessus) et
  le bouton « Lancer l'analyse ». `GET /api/widget/emploi`,
  `POST /api/widget/analyser` ; toucher l'en-tête relit les chiffres.
- **Comment il suit.** La page de séance, ouverte dans l'application, appelle
  `window.AwenWidget` à chaque série (`static/js/seance.js`). Sinon, le widget
  lit `GET /api/widget/salle`, protégée par `WIDGET_API_KEY`.

Construire et installer, téléphone branché en USB (débogage activé) :

```bash
cd android
cp local.properties.example local.properties   # puis remplir : SDK, adresses, clé
JAVA_HOME="C:/Program Files/Android/Android Studio/jbr" ./gradlew.bat assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

`local.properties` reste hors git : il porte la clé des widgets, la même que
`WIDGET_API_KEY` dans le `.env` du serveur.

## Déploiement serveur (Docker)

Sur le serveur Debian, une fois Docker installé :

```bash
git clone https://github.com/Samuel-Scalbert/awen.git
cd awen
cp .env.example .env && nano .env      # SECRET_KEY réel
mkdir -p data
docker compose up -d --build
```

L'app écoute sur le port 5000. `docker compose logs -f` pour suivre,
`docker compose up -d --build` après un `git pull` pour mettre à jour.

### Mise à jour automatique

```bash
chmod +x scripts/*.sh
./scripts/install-updater.sh
```

Un timer systemd interroge GitHub toutes les 5 minutes et ne reconstruit que
si `origin/main` a bougé.

> Si les `git fetch` échouent par intermittence avec
> `expected flush after ref listing` / `could not read Username`, c'est HTTP/2
> qui déraille entre git et GitHub. Sur le serveur :
> `git config --global http.version HTTP/1.1`. Le serveur n'expose donc rien sur Internet : pas de
webhook, pas de port ouvert sur la box.

```bash
systemctl list-timers awen-update.timer     # prochain passage
journalctl -u awen-update.service -f        # journal des déploiements
./scripts/deploy.sh                         # déployer tout de suite
```

Depuis le poste de développement, pour ne pas attendre le prochain cycle :

```powershell
ssh awen "cd awen && ./scripts/deploy.sh"
```

### Sauvegarde automatique

```bash
./scripts/install-backup.sh
```

Sauvegarde quotidienne à 4h, les **7 dernières conservées** dans
`data/backups/`. La copie passe par `sqlite3 .backup`, qui reste cohérente
même si l'app écrit au même moment — contrairement à un `cp`. Le timer est
`Persistent` : si le serveur est éteint à 4h, la sauvegarde est rattrapée au
démarrage suivant.

```bash
ls -lt data/backups/                     # les sauvegardes
./scripts/backup.sh                      # sauvegarder maintenant
# restaurer :
docker compose down
cp data/backups/awen-2026-08-19-0400.db data/awen.db
docker compose up -d
```

Points à connaître :

- **La base vit dans `./data`**, monté en volume : reconstruire l'image ne
  touche pas à l'historique d'entraînement. Pour reprendre une base existante,
  copie `awen.db` dans ce dossier avant le premier démarrage.
- **`DATABASE_URL` est imposé par compose** (`/app/data/awen.db`) et prime sur
  le `.env` — le laisser commenté dans le `.env` est le bon réflexe.
- **Servi par gunicorn**, un seul worker et plusieurs threads : SQLite supporte
  mal plusieurs processus écrivains.
- **`JOB_SEARCH_DIR`** pointe vers le dossier du pipeline Claude cowork
  (voir ci-dessous). Sans lui, la page Jobs affiche simplement qu'aucun
  dossier n'est configuré : le reste de l'app fonctionne normalement.

### Veille emploi : du PC Windows vers le serveur

Le pipeline Claude cowork tourne à 9h sur le PC Windows, mais le serveur ne
voit pas ce disque. On lui **pousse** donc les données, plutôt que de monter un
partage réseau qui casserait dès que le PC dort.

Côté serveur, une fois :

```bash
sudo mkdir -p /srv/recherche-cdi
sudo chown "$USER:$USER" /srv/recherche-cdi
echo 'JOB_SEARCH_DIR=/srv/recherche-cdi' >> ~/awen/.env
```

Côté Windows, une fois :

```powershell
.\scripts\install-jobs-sync.ps1
```

Le script ne copie que `Veille quotidienne/` et `Lettres de motivation/`, lus
par `app/services/job_watch.py`, et trois fichiers texte dont les lettres
écrites avec Claude ont besoin : la fiche profil, la source du CV ATS et les
instructions de la veille. Les CV en PDF et les notes d'entretien restent sur
le PC.

**Pourquoi toutes les 30 minutes plutôt qu'une fois le matin :** le pipeline
finit quand il finit — un jour à 9h05, un autre à 12h47. Une synchronisation à
heure fixe rate tout ce qui arrive après, et le compte rendu attend le
lendemain. `sync-jobs.ps1` compare une empreinte du dossier (nombre de
fichiers, taille, date la plus récente) et n'ouvre le réseau que si quelque
chose a bougé : une exécution à vide coûte quelques millisecondes, donc la
répéter est gratuit.

La tâche est réglée sur *rattraper une exécution manquée* : si le PC dormait
au créneau, elle part au réveil au lieu de sauter le tour. L'empreinte n'est
enregistrée qu'après un envoi réussi — serveur éteint, on réessaie.

```powershell
.\scripts\sync-jobs.ps1 -Verbose     # a la main, pour voir ce qu'il fait
.\scripts\sync-jobs.ps1 -Force       # transferer meme sans changement
.\scripts\install-jobs-sync.ps1 -Uninstall
```

La tâche suppose un alias SSH `awen` dans `~/.ssh/config` :

```
Host awen
    HostName 192.168.1.32
    User sscalbert
    IdentityFile ~/.ssh/id_ed25519
```

## Dépannage

**`python` ne se lance pas / erreur `No pyvenv.cfg file`**
Sur Windows, `python` peut pointer vers l'alias Microsoft Store (`AppData\Local\Microsoft\WindowsApps\python.exe`), qui ne fonctionne pas comme un vrai interpréteur. Utilise le chemin complet de ta vraie installation Python pour créer le venv :

```powershell
& "C:\chemin\vers\ta\vraie\installation\python.exe" -m venv venv
.\venv\Scripts\activate
```

**`sqlalchemy.exc.OperationalError: unable to open database file` au rechargement à chaud**
Si `DATABASE_URL` est défini dans `.env` avec un chemin **relatif** (`sqlite:///data/awen.db`), le sous-processus de rechargement à chaud (`debug=True`) de Flask échoue à le résoudre sur Windows. Laisse `DATABASE_URL` commenté dans `.env` pour utiliser le chemin absolu par défaut (calculé dans [app/config.py](app/config.py)), ou renseigne toi-même un chemin absolu.

## Roadmap

- [x] Scaffold Flask + structure repo
- [x] Séances de muscu guidées (suivi par série, progression auto, photos)
- [x] Écran de la salle : cinq séances au choix (Push, Pull, Legs, Plyo, Reprise), charges en kilos sur les crans des machines (piles graduées en livres), dernière séance en regard de chaque série
- [x] Rappel dans l'agenda Google quand une séance commencée dans la journée n'est pas terminée (voir ci-dessous)
- [x] Recettes / meal prep + liste de courses en portions
- [x] Calendrier (séances + planning + événements Samsung ICS)
- [x] Module recherche d'emploi (veille quotidienne du pipeline Claude cowork)
- [x] Lettres de motivation écrites par Claude, corrigées dans Awen, exportées en PDF
- [x] Statistiques (tableau de bord, page par exercice, graphiques SVG)
- [x] Déploiement Docker + auto-update et sauvegardes sur le serveur maison
- [x] Coach à base de règles (RIR, stagnation, deload, pesées, tests de détente)
- [x] Endpoint JSON ESP32 et afficheur à trois pages : archivés le 23/11/2026 (tag `esp32-v1`), un nouveau projet d'écran repart de zéro
- [x] Liste de tâches (module web)
- [x] Poste de commande Jarvis : pavé numérique à l'écran, conversation, tâches, parole
- [ ] Assistant local sur le GPU du serveur
      — conception des trois lignes ci-dessus : [docs/jarvis.md](docs/jarvis.md)

## Licence

MIT — voir [LICENSE](LICENSE).

Photos de démonstration des exercices : [free-exercise-db](https://github.com/yuhonas/free-exercise-db) (domaine public).
