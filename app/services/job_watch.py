"""Lecture de la veille quotidienne du pipeline Claude cowork.

Le pipeline écrit chaque matin `Veille quotidienne/<YYYY-MM-DD>/Compte
rendu.md` dans JOB_SEARCH_DIR. On en extrait, sans toucher aux fichiers :
les offres retenues (champs, grille, liens typés), les missions de bénévolat,
les offres écartées, les notes d'en-tête et la conclusion.

Le format a changé plusieurs fois depuis juillet 2026 : « Salaire affiché »
puis « Salaire », un titre coupé par un tiret, puis par une virgule, puis
par un tiret long. Les anciens intitulés restent reconnus, pour que
l'historique reste lisible. Ce qui n'est pas reconnu n'est jamais perdu : il
s'affiche tel quel.
"""
import re
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from flask import current_app

MONTHS_FR = [None, "janvier", "février", "mars", "avril", "mai", "juin",
             "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
DAYS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

# Les familles de rôles des instructions de la tâche (version du
# 30 novembre 2026, qui ajoute F). Libellés courts : ils vivent dans des pastilles.
FAMILIES = {
    "A": "Cadrage produit",
    "B": "Avant-vente",
    "C": "IA appliquée",
    "D": "Qualité des données",
    "E": "Relations développeurs",
    "F": "Builder IA",
}
# Les trois volets de la recherche, depuis le 10 décembre 2026 : ils
# remplacent les familles. Les anciens comptes rendus restent lisibles :
# A y devient le volet PO, F le volet Builder IA ; B à E n'ont pas de volet.
VOLETS = {
    "ppo": "PPO / AMOA",
    "po": "PO",
    "ia": "Builder IA",
}
_LEGACY_VOLETS = {"A": "po", "F": "ia"}
CRITERIA = ["métier", "environnement", "apprentissage", "sens", "faisabilité"]
_LEVELS = {"fort": 3, "forte": 3, "moyen": 2, "moyenne": 2, "faible": 1}

# Un titre de niveau 2, pas de niveau 3 : « ### » commence aussi par « ## ».
_H2_SPLIT_RE = re.compile(r"^##(?!#)[ \t]*(.+?)[ \t]*$", re.M)
_LINK_RE = re.compile(r"https?://[^\s)>\]]+")
# « - **Clé** : valeur », avec les deux-points tantôt dans le gras, tantôt
# après ; à la mi-septembre, un point dans le gras (« **Entreprise.** »).
# Exiger l'un des deux évite de prendre pour une rubrique une phrase qui
# commence simplement en gras. Une rubrique peut aussi être une ligne
# entière en gras, suivie d'une liste.
_FIELD_RE = re.compile(r"^\s*[-*]\s+\*\*([^*]+?)\s*(?:[:.]\s*\*\*|\*\*\s*:)\s*(.*)$")
_RUBRIC_RE = re.compile(r"^\*\*([^*]+?)\s*(?:[:.]\s*\*\*|\*\*\s*:|\*\*\s*$)\s*(.*)$")
_RANK_RE = re.compile(r"^(\d+)\.\s*")
_BEST_RE = re.compile(r"\s*\(meilleur fit[^)]*\)\s*$", re.I)
_GRID_RE = re.compile(r"(m[ée]tier|environnement|apprentissage|sens|faisabilit[ée])"
                      r"\s*:?\s*(forte?|moyen(?:ne)?|faible)", re.I)
_SPLIT_RE = re.compile(r"«?\s*Vues\s*:\s*([^.»\n]*)\.?\s*"
                       r"Retenues\s*:\s*([^.»\n]*)\.?\s*»?", re.I)
_DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")

_FIELDS = {
    "volet": "volet",
    "famille": "family", "verdict": "verdict", "grille": "grid",
    "publiee le": "published", "publiee": "published",
    "publication": "published", "date de publication": "published",
    "salaire": "salary", "salaire affiche": "salary",
    "experience": "experience", "experience demandee": "experience",
    "cv": "cv", "cv a joindre": "cv", "cv recommande": "cv",
    "entreprise": "company", "lieu": "location", "localisation": "location",
    "contrat et lieu": "location", "lieu et contrat": "location",
    "lieu / contrat": "location",
}
_RUBRICS = {
    "fit": "fit", "fit honnete": "fit",
    "ce que j'ai trouve sur eux": "research",
    "l'angle": "angle",
    "la question a poser": "question",
    "verifier que l'offre est toujours active": "links",
    "candidature": "links",
}


# Missions de bénévolat : les mêmes blocs que les offres, d'autres intitulés.
_VOL_FIELDS = {
    "organisation": "org", "association": "org", "theme": "theme",
    "format": "place", "lieu": "place", "engagement": "commitment",
    "places": "places", "places restantes": "places",
}
_VOL_RUBRICS = {
    "pourquoi toi": "why", "la reserve": "caveat",
    "lien": "links", "s'inscrire": "links",
}


# Missions freelance : comme le bénévolat, avec un client et un tarif.
_FREE_FIELDS = {
    "client": "org", "entreprise": "org", "intermediaire": "via",
    "plateforme": "via", "volet": "volet", "tjm": "rate", "tarif": "rate",
    "duree": "duration", "demarrage": "start", "debut": "start",
    "lieu": "place", "format": "place", "experience demandee": "experience",
    "experience": "experience",
}


def _key(text):
    """« Ce que j’ai trouvé sur eux : » -> « ce que j'ai trouve sur eux »."""
    text = text.replace("’", "'").strip().rstrip(":").strip().lower()
    return "".join(c for c in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(c))


def cap(text):
    """Majuscule initiale : la rubrique suit « **Fit** : », d'où « un PO qui ».

    Seulement si le texte commence par une lettre : « 2 à 4 ans » ne doit
    pas devenir « 2 À 4 ans ».
    """
    # Une rubrique qui commence par une adresse (« **Lien** : https://... »)
    # reste intacte : « Https:// » n'est plus reconnu comme un lien.
    if text.lstrip().lower().startswith("http"):
        return text
    for i, c in enumerate(text):
        if c.isalnum():
            return text[:i] + c.upper() + text[i + 1:] if c.isalpha() else text
    return text


def _links_note(text):
    """La rubrique des liens, si elle dit autre chose que « Plateforme : URL ».

    Les anciens comptes rendus y glissaient des remarques qui comptent
    (« tu as déjà candidaté chez eux en mai ») : les boutons ne les montrent
    pas, on les garde donc à lire.
    """
    for line in text.splitlines():
        rest = _LINK_RE.sub("", line)
        rest = re.sub(r"^\s*[-*]?\s*[^:]{0,40}:", "", rest, count=1)
        if len(re.sub(r"[\W_]+", "", rest)) > 20:
            return text
    return ""


def date_fr(d):
    label = f"{DAYS_FR[d.weekday()]} {d.day} {MONTHS_FR[d.month]} {d.year}"
    return label[0].upper() + label[1:]


def _split_title(title):
    """Sépare intitulé et entreprise.

    Le tiret long gagne quand il est là. Sinon la première virgule : dans
    « Poste, Entreprise, service », ce qui la suit est l'entreprise puis son
    service. Le tiret court ne vient qu'en dernier, parce qu'il apparaît
    aussi dans les intitulés (« CDI - AI Product Manager »).
    """
    if " — " in title:
        role, company = title.rsplit(" — ", 1)
    elif ", " in title:
        role, company = title.split(", ", 1)
    elif " - " in title:
        role, company = title.rsplit(" - ", 1)
    else:
        role, company = title, ""
    return role.strip(), company.strip()


def _published(raw, ref):
    """Date de publication lue dans « 30/09 », « 30/09/2026 », « hier »...

    `ref` est le jour du compte rendu : c'est à lui que « hier » se rapporte.
    """
    if not raw:
        return None
    m = _DATE_RE.search(raw)
    if m:
        day, month = int(m.group(1)), int(m.group(2))
        year = int(m.group(3)) if m.group(3) else ref.year
        year += 2000 if year < 100 else 0
        try:
            found = date(year, month, day)
            # « 28/12 » lu dans le compte rendu du 2 janvier
            if not m.group(3) and found > ref + timedelta(days=1):
                found = found.replace(year=year - 1)
        except ValueError:
            return None
        return found
    low = _key(raw)
    if "aujourd'hui" in low or "ce matin" in low or re.search(r"\d+\s*h(eure)?", low):
        return ref
    if "hier" in low or "la veille" in low:
        return ref - timedelta(days=1)
    m = re.search(r"il y a (\d+)\s*j", low)
    return ref - timedelta(days=int(m.group(1))) if m else None


def _host(url):
    host = urlparse(url).netloc.lower()
    host = host[4:] if host.startswith("www.") else host
    # « noveocare.taleez.com » -> « taleez.com » : c'est la plateforme qui
    # dit où l'on va postuler, l'entreprise est déjà dans le titre. Sous un
    # suffixe à deux étages, il faut un segment de plus : « gouv.fr » seul
    # ne nomme aucun site.
    parts = host.split(".")
    keep = 3 if ".".join(parts[-2:]) in ("gouv.fr", "asso.fr", "co.uk") else 2
    return ".".join(parts[-keep:])


# Les sites d'emploi reconnus, chacun avec sa pastille de couleur sur la
# carte de l'offre (14/12/2026) : on voit d'un coup d'œil d'où elle vient.
SITES = {
    "welcometothejungle.com": ("wttj", "Welcome to the Jungle"),
    "hellowork.com": ("hellowork", "HelloWork"),
    "apec.fr": ("apec", "APEC"),
    "francetravail.fr": ("francetravail", "France Travail"),
    "linkedin.com": ("linkedin", "LinkedIn"),
    "indeed.com": ("indeed", "Indeed"),
    "lesjeudis.com": ("jeudis", "Les Jeudis"),
    "licornesociety.com": ("licorne", "Licorne Society"),
    "free-work.com": ("freework", "Free-Work"),
}
# Les outils de candidature des entreprises : l'offre vient de leur propre
# page carrière, pas d'un site d'emploi.
_ATS = ("lever.co", "ashbyhq.com", "workable.com", "greenhouse.io", "taleez.com",
        "welcomekit.co", "teamtailor.com", "smartrecruiters.com", "recruitee.com",
        "personio.de", "personio.com", "jobteaser.com")


def _site(actions):
    """Le site d'où vient l'offre : celui du lien « Voir l'offre », sinon du
    premier lien. Un site inconnu garde son nom de domaine."""
    if not actions:
        return None
    a = next((a for a in actions if a["kind"] == "offer"), actions[0])
    host = a["host"]
    if host in SITES:
        code, label = SITES[host]
    elif host in _ATS:
        code, label = "carriere", "Site carrière"
    else:
        code, label = "autre", host
    return {"code": code, "label": label}


def site_de(url):
    """La pastille du site d'une offre, d'après son seul lien."""
    if not url:
        return None
    return _site([{"kind": "offer", "url": url, "host": _host(url)}])


def _actions(links_text, body):
    """Liens typés : « offer » pour lire l'annonce, « apply » pour postuler.

    La rubrique « Vérifier que l'offre est toujours active » les nomme
    (« Plateforme : », « Candidature directe : »). Sans elle, on retombe sur
    toutes les URL du texte, comme avant.
    """
    actions, seen = [], set()

    def add(kind, url):
        url = url.rstrip(".,;:!?*»\"'")
        # Un bouton par plateforme et par usage : deux « Voir l'offre »
        # vers le même site ne disent rien de plus que le premier.
        if (kind, _host(url)) in seen or len(actions) >= 4:
            return
        seen.add((kind, _host(url)))
        actions.append({"kind": kind, "url": url, "host": _host(url)})

    for line in (links_text or "").splitlines():
        low = _key(line)
        kind = "apply" if ("candidature" in low or "postuler" in low) else "offer"
        for url in _LINK_RE.findall(line):
            add(kind, url)
    if not actions:
        for url in _LINK_RE.findall(body):
            add("apply" if ("apply" in url or "ats." in url) else "offer", url)
    return actions


def _read_block(lines, known):
    """Sépare les champs, les rubriques et le texte libre d'un bloc « ### ».

    Les puces « - **Clé** : valeur » du haut sont des champs ; ensuite,
    chaque « **Rubrique** : » ouvre une rubrique qui court jusqu'à la
    suivante, listes comprises. `known` dit quels intitulés sont des champs
    attendus ; les autres puces sont gardées telles quelles.
    """
    fields, other_fields, rubrics, intro = {}, [], [], []
    current = None
    for line in lines:
        r = _RUBRIC_RE.match(line)
        if r:
            key = _key(r.group(1))
            if key in known and known[key] not in fields:
                fields[known[key]] = r.group(2).strip()
                current = None
                continue
            current = {"key": key, "label": r.group(1).strip(), "lines": [r.group(2)]}
            rubrics.append(current)
            continue
        f = _FIELD_RE.match(line)
        if f and current is None:
            kind = known.get(_key(f.group(1)))
            if kind and kind not in fields:
                fields[kind] = f.group(2).strip()
            else:
                other_fields.append({"label": f.group(1).strip(),
                                     "value": f.group(2).strip()})
            continue
        (intro if current is None else current["lines"]).append(line)
    return fields, other_fields, rubrics, intro


def _sections(rubrics, intro, known):
    """Range les rubriques reconnues par nature ; les autres gardent leur titre."""
    sections, others = {}, []
    for r in rubrics:
        text = cap("\n".join(r["lines"]).strip())
        kind = known.get(r["key"])
        if kind and kind not in sections:
            sections[kind] = text
        elif text:
            others.append({"label": r["label"], "text": text})
    intro_text = "\n".join(intro).strip()
    if intro_text:
        others.insert(0, {"label": "", "text": intro_text})
    return sections, others


def _parse_mission(block):
    """Une mission de bénévolat de la section « Missions de bénévolat »."""
    lines = block.strip().splitlines()
    if not lines:
        return None
    head = lines[0].strip()
    rank = _RANK_RE.match(head)
    title = _RANK_RE.sub("", head).strip()
    body = "\n".join(lines[1:]).strip()
    fields, other_fields, rubrics, intro = _read_block(lines[1:], _VOL_FIELDS)
    sections, other_sections = _sections(rubrics, intro, _VOL_RUBRICS)

    # « Latitudes, qui sensibilise au numérique » : le nom seul sert
    # d'étiquette, la suite dit ce que fait l'association.
    org = fields.get("org", "")
    name, _, about = org.partition(",")
    if title.endswith(", " + name.strip()):
        title = title[:-len(", " + name.strip())].strip()
    urls = _LINK_RE.findall(sections.get("links") or body)
    url = urls[0].rstrip(".,;:!?*»\"'") if urls else ""
    place = fields.get("place", "")
    return {
        "title": title,
        "rank": int(rank.group(1)) if rank else None,
        "org": name.strip(),
        "org_about": cap(about.strip()),
        "theme": fields.get("theme", ""),
        "place": place,
        "remote": "distance" in _key(place),
        "commitment": fields.get("commitment", ""),
        "places": fields.get("places", ""),
        "other_fields": other_fields,
        "sections": sections,
        "other_sections": other_sections,
        "url": url,
        "host": _host(url) if url else "",
    }


def _volet(raw, family=None):
    """Le volet d'une offre : lu dans « Volet », sinon déduit de la famille.

    « PPO / AMOA », « PO » ou « Builder IA », tels que la veille les écrit ;
    l'ordre des tests compte, « ppo » contient « po ».
    """
    k = _key(raw or "")
    code = None
    if k:
        if "ppo" in k or "amoa" in k or "proxy" in k:
            code = "ppo"
        elif "builder" in k or re.match(r"ia\b", k):
            code = "ia"
        elif re.match(r"po\b", k) or "product owner" in k:
            code = "po"
    elif family:
        code = _LEGACY_VOLETS.get(family["letter"])
    return {"code": code, "label": VOLETS[code]} if code else None


def _parse_freelance(block):
    """Une mission de la section « Missions freelance »."""
    lines = block.strip().splitlines()
    if not lines:
        return None
    head = lines[0].strip()
    rank = _RANK_RE.match(head)
    title = _RANK_RE.sub("", head).strip()
    body = "\n".join(lines[1:]).strip()
    fields, other_fields, rubrics, intro = _read_block(lines[1:], _FREE_FIELDS)
    sections, other_sections = _sections(rubrics, intro, _VOL_RUBRICS)
    org = fields.get("org", "")
    for sep in (", ", " - "):
        if org and title.endswith(sep + org):
            title = title[:-len(sep + org)].strip()
            break
    urls = _LINK_RE.findall(sections.get("links") or body)
    url = urls[0].rstrip(".,;:!?*»\"'") if urls else ""
    place = fields.get("place", "")
    return {
        "title": title,
        "rank": int(rank.group(1)) if rank else None,
        "org": org,
        "via": fields.get("via", ""),
        "volet": _volet(fields.get("volet")),
        "rate": fields.get("rate", ""),
        "duration": fields.get("duration", ""),
        "start": fields.get("start", ""),
        "experience": fields.get("experience", ""),
        "place": place,
        "remote": "distance" in _key(place) or "remote" in _key(place),
        "other_fields": other_fields,
        "sections": sections,
        "other_sections": other_sections,
        "url": url,
        "host": _host(url) if url else "",
    }


def _parse_offer(block, ref, today):
    lines = block.strip().splitlines()
    if not lines:
        return None
    head = lines[0].strip()
    rank = _RANK_RE.match(head)
    title = _RANK_RE.sub("", head).strip()
    body = "\n".join(lines[1:]).strip()

    fields, other_fields, rubrics, intro = _read_block(lines[1:], _FIELDS)
    sections, other_sections = _sections(rubrics, intro, _RUBRICS)

    best = bool(_BEST_RE.search(title))
    role, company = _split_title(_BEST_RE.sub("", title).strip())
    named = fields.get("company")
    if named:
        # Le champ « Entreprise » tranche quand l'intitulé contient lui-même
        # une virgule (« Finance, Content et Business, CANAL+ Group »).
        for sep in (", ", " — ", " - "):
            if title.endswith(sep + named):
                role, company = title[:-len(sep + named)].strip(), named
                break
        else:
            company = company or named

    family = None
    m = re.match(r"\s*([A-F])\b", fields.get("family", ""))
    if m:
        family = {"letter": m.group(1), "label": FAMILIES[m.group(1)]}
    volet = _volet(fields.get("volet"), family)

    verdict = None
    if fields.get("verdict"):
        v = _key(fields["verdict"])
        verdict = {"label": fields["verdict"].strip().rstrip("."),
                   "kind": "go" if v.startswith("postuler")
                   else "maybe" if "considerer" in v else ""}

    found = {_key(name): word.lower()
             for name, word in _GRID_RE.findall(fields.get("grid", ""))}
    grid = [{"name": c.capitalize(), "word": found[_key(c)],
             "level": _LEVELS[found[_key(c)]]}
            for c in CRITERIA if _key(c) in found]

    published = _published(fields.get("published"), ref)
    age = (today - published).days if published else None
    actions = _actions(sections.get("links"), body)

    return {
        # Clés historiques, lues telles quelles par Jarvis.
        "title": title,
        "body": body,
        "links": _LINK_RE.findall(body),
        "rank": int(rank.group(1)) if rank else None,
        "role": role,
        "company": company,
        "best": best,
        "family": family,
        "volet": volet,
        "verdict": verdict,
        "grid": grid,
        "published": published,
        "published_raw": fields.get("published", ""),
        "age_days": age,
        "salary": fields.get("salary", ""),
        "experience": fields.get("experience", ""),
        "cv": fields.get("cv", ""),
        "location": fields.get("location", ""),
        "other_fields": other_fields,
        "sections": sections,
        "other_sections": other_sections,
        "actions": actions,
        "site": _site(actions),
        "links_note": _links_note(sections.get("links", "")),
    }


def _preamble(text):
    """En-tête du compte rendu : alertes (citations), sources, notes."""
    alerts, kept, quote = [], [], []
    for line in text.splitlines():
        if re.match(r"^#\s", line):          # le titre « # Veille du ... »
            continue
        if line.lstrip().startswith(">"):
            quote.append(line.lstrip()[1:].strip())
            continue
        if quote:
            alerts.append(" ".join(q for q in quote if q))
            quote = []
        kept.append(line)
    if quote:
        alerts.append(" ".join(q for q in quote if q))
    notes = re.sub(r"^\s*-{3,}\s*$", "", "\n".join(kept), flags=re.M).strip()

    sources = ""
    m = re.search(r"^(?:\*\*)?Sources?\s+(?:utilisées?|principale)\s*"
                  r"(?::\s*\*\*|\*\*\s*:|:)\s*(.+)$", notes, re.M | re.I)
    # Une valeur qui garde un « ** » orphelin vient d'une phrase entière
    # mise en gras : on la laisse dans les notes plutôt que de l'abîmer.
    if m and m.group(1).count("**") % 2 == 0:
        sources = m.group(1).strip()
        notes = (notes[:m.start()] + notes[m.end():]).strip()
    return sources, [a for a in alerts if a], notes


def _conclusion(text):
    """Conclusion sans la répartition par famille, qui devient un graphique."""
    split = None
    m = _SPLIT_RE.search(text)
    if m:
        def counts(s):
            # « PPO 4, PO 6, IA 3 » depuis le 10/12/2026, « A 12, F 5 » avant.
            return {k: int(v) for k, v in
                    re.findall(r"\b(PPO|PO|IA|[A-F])\s*:?\s*(\d+)", s)}
        split = {"seen": counts(m.group(1)), "kept": counts(m.group(2))}
        text = text[:m.start()] + text[m.end():]
    text = re.sub(r"«?\s*Les lettres de motivation se demandent à la carte\.?\s*»?",
                  "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip(), split


def parse_report(text, day, dirname):
    today = date.today()
    ref = day or today
    parts = _H2_SPLIT_RE.split(text)
    preamble, pairs = parts[0], list(zip(parts[1::2], parts[2::2]))

    offers, missions, freelance, rejected, extras = [], [], [], [], []
    conclusion = ""
    for title, body in pairs:
        key = _key(title)
        if key.startswith("offres retenues"):
            for block in re.split(r"^###\s+", body, flags=re.M)[1:]:
                offer = _parse_offer(block, ref, today)
                if offer:
                    offers.append(offer)
        elif "benevolat" in key:
            # À part des offres : Jarvis compte des emplois, et
            # la page leur donne un bloc qu'on ne peut pas confondre.
            for block in re.split(r"^###\s+", body, flags=re.M)[1:]:
                mission = _parse_mission(block)
                if mission:
                    missions.append(mission)
        elif "freelance" in key:
            for block in re.split(r"^###\s+", body, flags=re.M)[1:]:
                mission = _parse_freelance(block)
                if mission:
                    freelance.append(mission)
        elif key == "conclusion":
            conclusion = body.strip()
        elif "ecart" in key:
            rejected.append(body.strip())
        elif key.startswith("source"):
            preamble += "\n\n**Source utilisée** : " + body.strip()
        elif body.strip():
            extras.append({"title": title.strip(), "text": body.strip()})

    sources, alerts, notes = _preamble(preamble)
    conclusion, split = _conclusion(conclusion)
    rejected_text = "\n\n".join(r for r in rejected if r)
    return {
        "date": day,
        "dirname": dirname,
        "date_fr": date_fr(day) if day else dirname,
        "day_short": f"{DAYS_FR[day.weekday()][:3]}. {day.day}" if day else dirname,
        "is_today": day == today if day else False,
        "offers": offers,
        "missions": missions,
        "freelance": freelance,
        "sources": sources,
        "alerts": alerts,
        "notes": notes,
        "rejected": rejected_text,
        "rejected_count": len(re.findall(r"^[-*]\s+", rejected_text, re.M)),
        "extras": extras,
        "conclusion": conclusion,
        "split": split,
        "raw": text,
    }


def letters_dir():
    root = current_app.config.get("JOB_SEARCH_DIR") or ""
    base = Path(root) / "Lettres de motivation"
    return base if root and base.is_dir() else None


def get_cover_letters():
    """Lettres de motivation générées par le pipeline, plus récentes d'abord.

    Renvoie None si le dossier n'est pas configuré/trouvé. Les fichiers
    préfixés par « _ » (templates) sont ignorés.
    """
    base = letters_dir()
    if base is None:
        return None
    letters = []
    for f in base.iterdir():
        if not f.is_file() or f.name.startswith("_"):
            continue
        stat = f.stat()
        letters.append({
            "filename": f.name,
            "title": f.stem,
            "ext": f.suffix.lstrip(".").lower(),
            "readable": f.suffix.lower() in (".md", ".txt"),
            "mtime": datetime.fromtimestamp(stat.st_mtime),
            "size_kb": max(1, stat.st_size // 1024),
        })
    letters.sort(key=lambda x: x["mtime"], reverse=True)
    return letters


def read_cover_letter(filename):
    """Contenu d'une lettre .md/.txt, ou None si introuvable/interdit."""
    base = letters_dir()
    if base is None:
        return None
    target = (base / filename).resolve()
    if (not target.is_file() or target.suffix.lower() not in (".md", ".txt")
            or not target.is_relative_to(base.resolve())):
        return None
    return target.read_text(encoding="utf-8")


def _reports_dir():
    root = current_app.config.get("JOB_SEARCH_DIR") or ""
    base = Path(root) / "Veille quotidienne"
    return base if root and base.is_dir() else None


def _read(d):
    f = d / "Compte rendu.md"
    if not f.is_file():
        return None
    try:
        day = datetime.strptime(d.name, "%Y-%m-%d").date()
    except ValueError:
        day = None
    try:
        text = f.read_text(encoding="utf-8")
    except OSError:
        return None
    return parse_report(text, day, d.name)


def get_daily_reports(limit=14):
    """Comptes rendus des derniers jours, du plus récent au plus ancien.

    Renvoie None si JOB_SEARCH_DIR n'est pas configuré ou introuvable.
    """
    base = _reports_dir()
    if base is None:
        return None
    reports = []
    for d in sorted(base.iterdir(), key=lambda p: p.name, reverse=True):
        if not d.is_dir():
            continue
        report = _read(d)
        if report:
            reports.append(report)
        if len(reports) >= limit:
            break
    return reports


def get_report(dirname):
    """Un compte rendu précis, par son dossier AAAA-MM-JJ ; None sinon."""
    base = _reports_dir()
    if base is None or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", dirname or ""):
        return None
    d = base / dirname
    return _read(d) if d.is_dir() else None


def freshness(reports, now=None):
    """Bandeau à afficher quand la veille du jour manque, sinon None.

    La tâche part à 9h et finit entre 9h05 et 13h environ ; la
    synchronisation la pousse ici dans la demi-heure. Avant 13h, un jour
    sans compte rendu est donc normal. Après, c'est qu'elle n'a pas tourné :
    si le PC ou l'app Claude étaient éteints à 9h, l'app suspend la tâche
    jusqu'à ce qu'on la réactive.
    """
    now = now or datetime.now()
    if not reports or reports[0]["date"] is None:
        return None
    last = reports[0]["date"]
    gap = (now.date() - last).days
    if gap <= 0:
        return None
    if gap == 1 and now.hour < 13:
        return {"kind": "info", "gap": gap, "last": reports[0]}
    return {"kind": "warn", "gap": gap, "last": reports[0]}


def split_rows(split):
    """Les lignes « retenues / vues » d'une répartition, par volet ou famille.

    Un compte rendu d'avant le 10/12/2026 compte par famille (A à F) ; un
    compte rendu récent, par volet. On montre ce qu'il dit, sans convertir.
    """
    if not split:
        return []
    seen, kept = split["seen"], split["kept"]
    if any(k in seen or k in kept for k in ("PPO", "PO", "IA")):
        rows = [(code.upper(), code, label) for code, label in VOLETS.items()]
    else:
        rows = [(k, k.lower(), label) for k, label in FAMILIES.items()]
    return [{"letter": key, "cls": cls, "label": label,
             "seen": seen.get(key, 0), "kept": kept.get(key, 0)}
            for key, cls, label in rows]


def family_totals(reports):
    """Vues et retenues par volet, cumulées sur les comptes rendus donnés.

    Les comptes rendus par volet passent seuls dès qu'il y en a un : mêler
    volets et anciennes familles ne dirait rien. Sans eux, les familles.
    None tant qu'aucun compte rendu ne porte de répartition.
    """
    split = [r["split"] for r in reports if r["split"]]
    by_volet = [sp for sp in split if split_rows(sp)
                and split_rows(sp)[0]["cls"] in VOLETS]
    split = by_volet or split
    if not split:
        return None
    total = {"seen": {}, "kept": {}}
    for sp in split:
        for side in ("seen", "kept"):
            for k, v in sp[side].items():
                total[side][k] = total[side].get(k, 0) + v
    rows = split_rows(total)
    top = max((r["seen"] for r in rows), default=0) or 1
    for r in rows:
        r["seen_pct"] = round(100 * r["seen"] / top)
        r["kept_pct"] = round(100 * r["kept"] / top)
    return {"days": len(split), "by_volet": bool(by_volet), "rows": rows}
