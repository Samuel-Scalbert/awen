# Awen — memoire projet

Assistant personnel auto-heberge (Flask) : muscu, meal prep, calendrier, aide
a la recherche d'emploi. Tourne sur l'ancien PC gamer de 2018, joignable depuis
le telephone sur le reseau local.

## Lancer

```bash
venv\Scripts\activate          # Windows
python run.py                  # http://0.0.0.0:5000
pytest                         # tests
```

`.env` se remplit depuis `.env.example`. La base SQLite vit dans `data/`, hors git.

## Structure

- `app/__init__.py` — factory `create_app()` ; `app/config.py` lit les variables d'env
- `app/routes/` — un blueprint par domaine (workout, meals, calendar, jobs, todos, jarvis, dictee)
- `app/models/`, `app/services/` — donnees et logique metier
- `app/templates/`, `app/static/` — Jinja2 et CSS/JS
- `esp32/awen_ui/` — client embarque
- `android/` — application Android (WebView + widget Salle) ; construire : README, « Application et widgets Android »
- `scripts/` — deploiement, sauvegardes, GPU, et les outils partages ci-dessous

## Ce depot heberge les outils des autres projets

`scripts/dev-recap.ps1` sert les trois projets (awen, ASVP_STATOR,
Keychain_Manon) : ils pointent tous vers cette copie, une correction ici
profite aux trois. `scripts/install-dev-recap.ps1` pose les hooks.
Ne pas recopier le script dans un projet.

## Ou chercher

- Conception generale : `docs/architecture.md`
- Assistant vocal : `docs/jarvis.md`
- Nutrition et seances : `docs/plan-nutrition-prise-de-masse.md`, `docs/programme-ppl-3-seances.md`
- Deploiement : `scripts/deploy.sh`
- Couleurs au choix et labo des themes : `docs/themes.md`
- Le README (21 ko) couvre lettres de motivation, prospection, agenda Google, bilan du dimanche

## Fin de session

Lancer `/recap` avant de fermer : le recap est relu automatiquement au
prochain demarrage (hook SessionStart, `dev-recap.ps1 -Mode prime`). Inutile
de faire `claude --resume` pour retrouver le contexte.
