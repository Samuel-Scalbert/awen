"""Stockage des récaps de fin de session Claude Code.

Deux choses par projet :

- `<projet>.json`, l'état courant — « où on s'est arrêté, quoi ensuite » —
  écrasé à chaque fin de session : c'est lui que lisent PhoneBox et le hook
  SessionStart ;
- `<projet>.history.jsonl`, une ligne par session : l'avancée du projet vue
  de loin (« le coach fait son bilan à la demande »), pas la liste des
  fichiers touchés. C'est le fil que suit la page Projets d'Awen. Git garde
  le détail, ce fil garde le sens.

Les récaps vivent dans le volume `data/` plutôt qu'en base : un récap est un
document opaque poussé par le PC, il n'a aucune relation à modéliser, et on
veut pouvoir le lire au `cat` quand quelque chose cloche. Une image
reconstruite ne les emporte pas, le volume est monté hors du conteneur.
"""
import json
import re
import textwrap
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app

# Le nom de projet arrive du réseau et sert de nom de fichier : on le
# contraint plutôt que de l'assainir, c'est le PC qui l'envoie et il n'a
# aucune raison d'être exotique.
_SLUG_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

# Au-delà, le récap décrit un état que le dépôt a sûrement dépassé. On
# l'affiche quand même, marqué périmé : un projet qu'on n'a pas touché depuis
# deux semaines est une information en soi.
STALE_AFTER_DAYS = 14

_LIST_FIELDS = ("done", "next", "blockers")
# `objectif` : le cap du projet en une phrase, stable d'une session à
# l'autre. `avancee` : ce que cette session a fait progresser, à l'échelle du
# projet. Les deux sont facultatifs, les anciens récaps n'en ont pas.
_TEXT_FIELDS = ("branch", "stopped_at", "last_commit", "host", "objectif", "avancee")
# Ce que l'historique retient d'une session : le sens, pas l'état git.
_HISTORY_FIELDS = ("updated", "avancee", "done", "stopped_at", "last_commit")


def recaps_dir():
    base = Path(current_app.config["DEV_RECAP_DIR"])
    base.mkdir(parents=True, exist_ok=True)
    return base


def _clean_list(value, max_items=8, max_len=200):
    if not isinstance(value, list):
        return []
    out = []
    for item in value:
        if not isinstance(item, str):
            continue
        item = " ".join(item.split())
        if item:
            out.append(item[:max_len])
        if len(out) >= max_items:
            break
    return out


def normalise(payload):
    """Garde les seuls champs connus, bornés en taille. None si inexploitable.

    On ne fait pas confiance au corps de la requête pour la taille : un
    journal entier poussé par erreur dans `stopped_at` remplirait le volume.
    """
    if not isinstance(payload, dict):
        return None
    project = payload.get("project")
    if not isinstance(project, str) or not _SLUG_RE.match(project):
        return None

    recap = {"project": project}
    for field in _TEXT_FIELDS:
        value = payload.get(field)
        recap[field] = " ".join(value.split())[:200] if isinstance(value, str) else ""
    for field in _LIST_FIELDS:
        recap[field] = _clean_list(payload.get(field))

    dirty = payload.get("dirty")
    recap["dirty"] = dirty if isinstance(dirty, int) and 0 <= dirty < 10000 else 0

    # L'horodatage est posé par le serveur : l'heure du PC n'est pas
    # forcément juste, et c'est « quand le récap est arrivé » qui compte
    # pour décider s'il est périmé.
    recap["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return recap


def _read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def save_recap(payload):
    """Écrit le récap d'un projet et l'ajoute à son historique.

    Renvoie le récap normalisé, ou None.
    """
    recap = normalise(payload)
    if recap is None:
        return None
    target = recaps_dir() / f"{recap['project']}.json"
    # L'objectif change rarement : un récap qui ne le redit pas garde le
    # précédent plutôt que d'effacer le cap du projet.
    if not recap["objectif"]:
        previous = _read_json(target) or {}
        if isinstance(previous.get("objectif"), str):
            recap["objectif"] = previous["objectif"]
    _write_json(target, recap)
    _append_history(recap)
    return recap


def _write_json(target, data):
    # Écriture par fichier temporaire puis remplacement : PhoneBox relit
    # toutes les N secondes et ne doit jamais tomber sur un JSON à moitié
    # écrit. os.replace est atomique sur le même système de fichiers.
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(target)


# Ce que la page Projets laisse corriger : le contenu du récap, pas l'état
# git (branche, fichiers non commités), qui vient du PC et y retournerait.
EDITABLE_TEXT = ("objectif", "avancee", "stopped_at")
EDITABLE_LISTS = ("done", "next", "blockers")


def _texte(value):
    return " ".join(value.split())[:200] if isinstance(value, str) else ""


def update_recap(project, fields):
    """Corrige le récap courant d'un projet depuis Awen. None si inconnu.

    `updated` ne bouge pas : corriger une phrase ne rend pas le projet plus
    frais. `edited` date la correction ; le PC s'en sert au démarrage de la
    session suivante pour reprendre la version d'Awen plutôt que la sienne.
    L'entrée du fil issue de la même session suit la correction.
    """
    if not isinstance(project, str) or not _SLUG_RE.match(project):
        return None
    target = recaps_dir() / f"{project}.json"
    recap = _read_json(target)
    if recap is None:
        return None
    for field in EDITABLE_TEXT:
        if field in fields:
            recap[field] = _texte(fields[field])
    for field in EDITABLE_LISTS:
        if field in fields:
            recap[field] = _clean_list(fields[field])
    recap["edited"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    _write_json(target, recap)
    update_history_entry(project, recap.get("updated"),
                         {k: recap[k] for k in ("avancee", "done", "stopped_at")})
    return recap


def _rewrite_history(project, transform):
    """Réécrit le fil d'un projet ; `transform(entry)` rend l'entrée, une
    entrée modifiée, ou None pour la retirer. Renvoie True si une entrée a
    changé. Réécriture complète par fichier temporaire : le fil compte
    quelques centaines de lignes au plus."""
    path = _history_path(project)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return False
    out, changed = [], False
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            out.append(line)
            continue
        new = transform(entry)
        if new is not entry:
            changed = True
        if new is not None:
            out.append(json.dumps(new, ensure_ascii=False))
    if changed:
        tmp = path.with_suffix(".jsonl.tmp")
        tmp.write_text("".join(l + "\n" for l in out), encoding="utf-8")
        tmp.replace(path)
    return changed


def update_history_entry(project, updated, fields):
    """Corrige l'entrée du fil datée `updated`."""
    if not updated or not isinstance(project, str) or not _SLUG_RE.match(project):
        return False
    clean = {}
    if "avancee" in fields:
        clean["avancee"] = _texte(fields["avancee"])
    if "stopped_at" in fields:
        clean["stopped_at"] = _texte(fields["stopped_at"])
    if "done" in fields:
        clean["done"] = _clean_list(fields["done"])
    return _rewrite_history(project, lambda e: dict(e, **clean) if e.get("updated") == updated else e)


def delete_history_entry(project, updated):
    """Retire l'entrée du fil datée `updated` (une session sans intérêt)."""
    if not updated or not isinstance(project, str) or not _SLUG_RE.match(project):
        return False
    return _rewrite_history(project, lambda e: None if e.get("updated") == updated else e)


def _history_path(project):
    return recaps_dir() / f"{project}.history.jsonl"


def _append_history(recap):
    """Une ligne par session. Le PC renvoie le même récap tant qu'un envoi
    est en attente : une entrée identique à la dernière n'est pas réécrite,
    sinon le fil afficherait trois fois la même journée."""
    entry = {k: recap.get(k) for k in _HISTORY_FIELDS}
    if not (entry["avancee"] or entry["done"]):
        return
    last = read_history(recap["project"], limit=1)
    if last and all(last[0].get(k) == entry[k] for k in _HISTORY_FIELDS if k != "updated"):
        return
    # Ajout en fin de fichier : jamais de réécriture, deux pushs simultanés
    # ne perdent rien.
    with _history_path(recap["project"]).open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_history(project, limit=None):
    """Les sessions d'un projet, la plus récente d'abord."""
    if not isinstance(project, str) or not _SLUG_RE.match(project):
        return []
    path = _history_path(project)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    entries = []
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
            if limit and len(entries) >= limit:
                break
    return entries


def _age_days(recap):
    try:
        updated = datetime.fromisoformat(recap["updated"])
    except (KeyError, TypeError, ValueError):
        return None
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - updated).total_seconds() / 86400


def age_texte(age_days):
    """« il y a 3 h », pour le pied de la carte."""
    if age_days is None:
        return ""
    heures = age_days * 24
    if heures < 1:
        return "à l'instant"
    if heures < 24:
        return f"il y a {int(heures)} h"
    return f"il y a {int(age_days)} j"


def load_recaps(project=None):
    """Tous les récaps, le plus récemment mis à jour d'abord.

    `project` n'en garde qu'un, casse ignorée : on le tape sur un clavier de
    téléphone, dans la configuration d'un widget.
    """
    recaps = []
    for f in sorted(recaps_dir().glob("*.json")):
        recap = _read_json(f)
        if recap is None:
            continue
        age = _age_days(recap)
        recap["age_days"] = round(age, 1) if age is not None else None
        recap["stale"] = age is not None and age > STALE_AFTER_DAYS
        recap["age_texte"] = age_texte(age)
        recaps.append(recap)
    if project:
        recaps = [r for r in recaps if str(r.get("project", "")).lower() == project.lower()]
    recaps.sort(key=lambda r: r.get("updated") or "", reverse=True)
    return recaps


def _fit(text, width):
    """Tronque sur une frontière de mot : « sur le calend » se lit mal."""
    if len(text) <= width:
        return text
    cut = text[:width - 2]
    space = cut.rfind(" ")
    if space > width // 2:
        cut = cut[:space]
    return cut.rstrip(" ,;:-") + ".."


LARGEUR_MIN, LARGEUR_MAX = 20, 120
LIGNES_PAR_POINT = 3


def _plier(prefixe, texte, width):
    """Une tâche sur plusieurs lignes plutôt que coupée : « Mettre a jour le
    clone de.. » ne dit plus rien. Les suites s'alignent sous le texte ; au
    delà de trois lignes, la dernière est tronquée."""
    retrait = " " * len(prefixe)
    lignes = textwrap.wrap(texte, width=width, initial_indent=prefixe,
                           subsequent_indent=retrait, break_long_words=True)
    if len(lignes) > LIGNES_PAR_POINT:
        reste = " ".join(lignes[LIGNES_PAR_POINT - 1:]).strip()
        lignes = lignes[:LIGNES_PAR_POINT - 1] + [_fit(retrait + reste, width)]
    return lignes


def board_text(width=34, max_next=2, project=None):
    """Rendu texte compact, pour le widget Command de PhoneBox.

    Pré-formaté ici et pas côté téléphone : le widget ne sait qu'afficher la
    sortie d'une commande, et une seule requête HTTP coûte moins qu'un bout
    de logique à maintenir sur l'Android. Les tâches reviennent à la ligne ;
    `width` suit la largeur du widget (paramètre `largeur` de la route).

    `project` ne garde qu'un projet, pour un widget par projet : un seul
    bloc pour tous finit coupé en bas sur le téléphone. Casse ignorée, on
    tape « keychain_manon » sur un clavier de téléphone.
    """
    width = max(LARGEUR_MIN, min(int(width), LARGEUR_MAX))
    recaps = load_recaps(project)
    if project and not recaps:
        return _fit(f"Pas de recap pour {project}.", width)
    if not recaps:
        return "Aucun recap. Session Claude Code pas encore terminee ?"

    lines = []
    for recap in recaps:
        head = recap.get("project", "?")
        if recap.get("branch"):
            head += f" · {recap['branch']}"
        if recap.get("dirty"):
            head += f" · {recap['dirty']} fich."
        if recap.get("stale"):
            head += " · perime"
        lines.append(_fit(head, width))

        for item in recap.get("next", [])[:max_next]:
            lines += _plier("  -> ", item, width)
        for item in recap.get("blockers", [])[:1]:
            lines += _plier("  !! ", item, width)
        if not recap.get("next") and not recap.get("blockers"):
            lines.append("  -> rien en cours")
        lines.append("")
    return "\n".join(lines).rstrip()


try:
    from zoneinfo import ZoneInfo
    _PARIS = ZoneInfo("Europe/Paris")
except Exception:  # image sans tzdata : l'heure du conteneur fera l'affaire
    _PARIS = None


def _local(iso):
    try:
        d = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(_PARIS) if _PARIS else d.astimezone()


def _dater(entry):
    """Ajoute `quand` (datetime locale) et `jour` (« Lundi 7 décembre ») à
    une entrée du fil, pour que les gabarits n'aient rien à calculer."""
    from .job_watch import date_fr
    quand = _local(entry.get("updated"))
    return dict(entry, quand=quand, jour=date_fr(quand).rsplit(" ", 1)[0] if quand else "")


def projets(history_limit=5):
    """Les projets pour la page Projets : l'état courant de chacun et le fil
    de ses dernières avancées, chaque entrée datée à l'heure de Paris.

    Le plus récemment travaillé d'abord : c'est celui dont on veut des
    nouvelles en ouvrant la page.
    """
    out = []
    for recap in load_recaps():
        recap["fil"] = [_dater(e) for e in read_history(recap.get("project"), limit=history_limit)]
        recap["quand"] = _local(recap.get("updated"))
        out.append(recap)
    return out


def projet(nom):
    """Un projet et tout son fil, ou None. Casse ignorée, comme `?projet=`."""
    recaps = load_recaps(nom)
    if not recaps:
        return None
    recap = recaps[0]
    recap["quand"] = _local(recap.get("updated"))
    recap["fil"] = [_dater(e) for e in read_history(recap.get("project"))]
    return recap
