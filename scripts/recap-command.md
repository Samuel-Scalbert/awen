---
description: Recapituler la session en cours et pousser le recap vers Awen
---

Ecris le recap de cette session de travail, puis pousse-le vers Awen.

Le recap sert a suivre l'avancee du projet de loin : la page Projets d'Awen
en garde le fil, session apres session, et PhoneBox affiche l'etat courant.
Ecris-le pour quelqu'un qui suit le projet une fois par semaine sans ouvrir
le code. Il veut savoir ce que le projet sait faire de plus, quelle decision
a ete prise, ce qui reste avant le prochain jalon. Il ne veut pas savoir
quels fichiers ont bouge : ca, git le garde deja.

1. Regarde l'etat du depot : branche, `git status --porcelain`,
   `git log -1 --oneline`, et les commits de la session (`git log --oneline`
   depuis le debut de la conversation). Les sujets de commit aident a
   retrouver le sens. Le diff, lui, ne dit pas pourquoi.
2. Si `.claude/recap/recap.json` existe deja, relis son `objectif` : garde-le
   tel quel, sauf si le cap du projet a change dans cette session.
3. Ecris `.claude/recap/recap.json` (cree le dossier si besoin) avec
   exactement ces cles, en francais :

```json
{
  "project": "<nom du dossier racine du depot>",
  "branch": "<branche courante>",
  "objectif": "le cap du projet en une phrase : a quoi il doit servir, une fois fini",
  "avancee": "une phrase : ce que cette session a fait progresser, vu de loin",
  "stopped_at": "une phrase : ou on s'est arrete, concretement",
  "done": ["les jalons atteints dans cette session, 3 max"],
  "next": ["les prochaines etapes, a l'imperatif, 3 max"],
  "blockers": ["ce qui bloque ou reste incertain, 2 max, [] si rien"],
  "dirty": <nombre de fichiers modifies non commites>,
  "last_commit": "<hash court> <sujet>",
  "host": "<nom de la machine>"
}
```

   Le bon niveau, sur un exemple :
   - avancee : « Le coach fait son bilan de la semaine a la demande, depuis
     le telephone ». Pas « Commit de coach.js et coach_hebdo.py ».
   - done : « Bilan hebdo declenche par un bouton, plus de tache planifiee ».
     Pas « Modifie coach.html », ni « Lance les tests ».
   - next : « Valider le bilan sur un vrai appel a Claude ». Pas « Pousser
     sur main ».

   Pas de nom de fichier, de commit ou de commande dans `objectif`,
   `avancee` et `done`, sauf si c'est le sujet meme du travail. Une
   session d'enquete ou de reflexion avance aussi le projet : dis ce qu'on a
   appris ou decide. Chaque element de liste fait moins de 100 caracteres :
   il s'affiche aussi dans un widget de telephone.

4. Pousse-le : `powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\User\awen\scripts\dev-recap.ps1 -Mode push -Verbose`

Appuie-toi sur ce qu'on a reellement fait dans cette conversation, pas
seulement sur le diff : « next » doit refleter ce qu'on s'etait dit de faire
ensuite. N'invente rien : une liste vide vaut mieux qu'une tache devinee.
