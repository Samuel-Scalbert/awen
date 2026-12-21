"""Collecter les offres : les alertes mail, et la collecte Welcome to the Jungle.

Avant le 14/12/2026, la veille parcourait elle-même les sites d'emploi depuis
le PC, et se heurtait tous les deux jours à un site illisible. Désormais :

- **Les alertes mail.** Chaque site d'emploi qui sait le faire (LinkedIn,
  APEC, HelloWork, France Travail, Les Jeudis, Free-Work, Indeed…) envoie ses
  alertes à une boîte réservée à la recherche. Awen la lit en IMAP, en
  lecture seule : il ne marque rien comme lu, ne déplace ni n'efface rien.
  Un mail déjà lu est noté (MailOffres) et ne se relit pas.
- **La collecte Welcome to the Jungle.** Ce site n'envoie plus d'alertes
  (« Alertes indisponibles pour le moment », vérifié le 14/12/2026) : Samuel
  lance depuis son PC une tâche Claude qui relève ses matchs et dépose la
  liste dans « Recherche de CDI/Offres collectees/ », que sync-jobs.ps1
  pousse vers le serveur.

Dans un mail, tout n'est pas une offre : liens de désinscription, réseaux
sociaux, « voir toutes les offres ». Un lien est gardé s'il a la forme d'une
annonce d'un site connu, ou si la page où il mène contient une annonce
(le bloc JSON-LD JobPosting que lit Google Jobs). Le lien gardé est nettoyé
de ses paramètres de suivi : c'est lui qui dit qu'une offre est déjà connue.

Ensuite chaque annonce est lue sur sa page, et un premier tri, sans Claude,
écarte ce qui ne peut pas convenir : intitulé senior, stage, hors
Île-de-France, offre trop ancienne ou déjà vue.
"""
import csv
import email
import hashlib
import html
import imaplib
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from email import policy
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

import requests
from flask import current_app

from ..models import CollecteLue, MailOffres, OffreCollectee, db
from . import rattrapage
from .rattrapage import REGISTRE, TEXTE_MAX, UA, _norm

DOSSIER_COLLECTES = "Offres collectees"
JOURS_MAILS = 7           # la boîte est relue sur ce recul
JOURS_COLLECTES = 14      # les fichiers de collecte plus vieux sont ignorés
LIENS_PAR_MAIL = 150      # l'APEC met quatre ou cinq liens par offre
FRAICHEUR_MAX = 30        # jours ; au-delà, l'offre est écartée sans Claude
LECTEURS = 4              # pages lues en parallèle
TIMEOUT = 15

# Les sites qui bloquent un robot trop pressé (Welcome to the Jungle : après
# une vingtaine de pages lues d'affilée, sa protection CloudFront ne répond
# plus qu'un « 202 challenge » vide, vu le 14/12/2026). Leurs pages se lisent
# une à une, à ECART secondes d'intervalle ; au premier blocage, le site n'est
# plus sollicité jusqu'au passage suivant. Seules les pages des sites
# comptent : leurs serveurs de liens de suivi (emails.hellowork.com,
# neomarket.diffusion.apec.fr) ne font que rediriger. LinkedIn répond « 429,
# trop de demandes » à une lecture pressée (15/12/2026 : 3 annonces lues sur
# 12) : un 429 se retente une fois, après une pause.
LENTS = ("www.welcometothejungle.com", "www.apec.fr", "fr.indeed.com",
         "www.hellowork.com", "www.linkedin.com")
ECART = 2.0
PAUSE_429 = 3 * ECART

# --------------------------------------------------------------------------
# Les liens


# Les annonces dont on connaît la forme du lien, et leur forme canonique :
# un même poste reçu deux fois, avec deux traceurs différents, n'en fait qu'un.
_ANNONCES = [
    (re.compile(r"welcometothejungle\.com/(?:fr|en)/companies/([^/?#\s]+)/jobs/([^/?#\s]+)"),
     "https://www.welcometothejungle.com/fr/companies/{0}/jobs/{1}"),
    (re.compile(r"linkedin\.com/(?:comm/)?jobs/view/(?:[^/?#\s]*-)?(\d{6,})"),
     "https://www.linkedin.com/jobs/view/{0}/"),
    (re.compile(r"linkedin\.com/\S*[?&]currentJobId=(\d{6,})"),
     "https://www.linkedin.com/jobs/view/{0}/"),
    (re.compile(r"indeed\.[a-z.]+/\S*[?&](?:jk|vjk)=([0-9a-f]{8,})"),
     "https://fr.indeed.com/viewjob?jk={0}"),
    (re.compile(r"hellowork\.com/fr-fr/emplois/(\d+)\.html"),
     "https://www.hellowork.com/fr-fr/emplois/{0}.html"),
    (re.compile(r"apec\.fr/candidat/recherche-emploi\.html/emploi/detail-offre/([0-9A-Za-z]+)"),
     "https://www.apec.fr/candidat/recherche-emploi.html/emploi/detail-offre/{0}"),
    (re.compile(r"(?:francetravail|pole-emploi)\.fr/offres/recherche/detail/([0-9A-Za-z]+)"),
     "https://candidat.francetravail.fr/offres/recherche/detail/{0}"),
    (re.compile(r"free-work\.com/(fr|en)/tech-it/([^/?#\s]+)/job-mission/([^/?#\s]+)"),
     "https://www.free-work.com/{0}/tech-it/{1}/job-mission/{2}"),
    (re.compile(r"lesjeudis\.com/offers/([0-9a-f]{8}-[0-9a-f-]{27})"),
     "https://lesjeudis.com/offers/{0}"),
]

# Ce qui n'est jamais une annonce : pied de mail, réseaux, réglages, images.
_PAS_ANNONCE = re.compile(
    r"^(mailto|tel):|unsubscribe|d[ée]sinscri|d[ée]sabonn|pr[ée]f[ée]rences|"
    r"/settings|/parametres|/privacy|/confidentialit|/cgu|/mentions|/legal|"
    r"/aide\b|/help|/faq|/support|apps\.apple\.com|play\.google\.com|"
    r"facebook\.com|twitter\.com|//x\.com|instagram\.com|youtube\.com|"
    r"tiktok\.com|linkedin\.com/(?:comm/)?(?:in|company|feed|mynetwork|"
    r"messaging|notifications|psettings|help)\b|\.(?:png|jpe?g|gif|svg)(?:\?|$)",
    re.I)
_PAS_ANNONCE_TEXTE = re.compile(
    r"voir (toutes|plus|les autres)|see (all|more)|toutes les offres|"
    r"g[ée]rer (mes|vos|les) alertes|modifier (mon|votre|l')alerte|"
    r"se d[ée]sinscrire|d[ée]sabonner|unsubscribe", re.I)

# Les paramètres de suivi, retirés du lien gardé. Les autres restent : sur
# certains sites, c'est le paramètre qui désigne l'annonce.
_SUIVI = re.compile(r"^(utm_|trk|tracking|ref$|refid|origin|source$|src$|mc_|"
                    r"fbclid|gclid|_hs|at_|xtor|campaign|cmp|lipi|midtoken|"
                    r"midsig|eid|otptoken|trkemail|ebp|recommendedflavor)", re.I)


def canonique(url):
    """La forme canonique d'un lien d'annonce connu ; None sinon."""
    for motif, forme in _ANNONCES:
        m = motif.search(url or "")
        if m:
            return forme.format(*m.groups())
    return None


def sans_suivi(url):
    p = urlparse(url)
    garde = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not _SUIVI.match(k)]
    return urlunparse((p.scheme, p.netloc.lower(), p.path, "",
                       urlencode(garde), ""))


def _texte(fragment):
    # Un extrait coupé net peut finir au milieu d'une balise ou d'un
    # commentaire : on retire ce reste avant les balises entières.
    t = re.sub(r"<!--.*?(?:-->|$)", " ", fragment or "", flags=re.S)
    t = re.sub(r"<[^>]*$", " ", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return " ".join(t.split())


_A = re.compile(r"<a\b[^>]*?\bhref\s*=\s*([\"'])(.*?)\1[^>]*>(.*?)</a>", re.I | re.S)
_URL = re.compile(r"https?://[^\s<>\"'()\[\]]+")


def liens_du_mail(msg):
    """Les liens d'un mail : [(lien, texte du lien, texte qui le suit)].

    Le texte qui suit un lien donne souvent l'entreprise et le lieu : on le
    garde comme indice, pour une annonce qui ne se lirait pas.
    """
    out = []
    partie = msg.get_body(preferencelist=("html",))
    if partie is not None:
        page = partie.get_content()
        for m in _A.finditer(page):
            suite = _texte(page[m.end():m.end() + 1500])[:200]
            out.append((html.unescape(m.group(2)).strip(), _texte(m.group(3)), suite))
    else:
        partie = msg.get_body(preferencelist=("plain",))
        texte = partie.get_content() if partie is not None else ""
        for ligne in texte.splitlines():
            for url in _URL.findall(ligne):
                out.append((url, _texte(ligne.replace(url, " ")), ""))
    return out


def candidats(liens, limite=LIENS_PAR_MAIL):
    """Les liens qui peuvent mener à une annonce, regroupés.

    Renvoie [{"url", "connu", "indice", "textes"}] : `connu` si le lien a
    déjà la forme d'une annonce (url est alors sa forme canonique). Le titre
    d'un même poste revient souvent deux fois (le titre, puis « Voir
    l'offre ») : on garde le texte le plus parlant. `textes` garde le texte
    de chaque lien, dans l'ordre, pour `regrouper`.
    """
    par_url = {}
    for url, texte, suite in liens:
        if not url.lower().startswith("http") or _PAS_ANNONCE.search(url) \
                or _PAS_ANNONCE_TEXTE.search(texte):
            continue
        canon = canonique(url)
        cle = canon or url
        indice = " — ".join(x for x in (texte, suite) if x)
        deja = par_url.get(cle)
        if deja is None:
            if len(par_url) >= limite:
                continue
            par_url[cle] = deja = {"url": cle, "connu": bool(canon), "indice": indice,
                                   "textes": []}
        elif len(texte) > len(deja["indice"].split(" — ")[0]):
            deja["indice"] = indice
        deja["textes"].append(texte)
    return list(par_url.values())


# Les textes de lien qui ne disent rien du poste.
_BOUTON = re.compile(r"^(voir|postuler|je postule|d[ée]couvrir|en savoir|lire|"
                     r"view|apply|see|consulter)\b", re.I)


def regrouper(gardes):
    """Les liens d'un mail qui mènent à la même annonce n'en font qu'une.

    L'APEC met cinq liens de suivi différents par offre (logo, intitulé,
    entreprise, contrat, lieu) : une fois suivis, ils mènent tous à la même
    annonce, et leurs textes mis bout à bout la décrivent, « Product Owner
    F/H | WINSIDE TECHNOLOGY | CDI | Paris 09 - 75 ».

    Seuls se mettent bout à bout les textes de liens distincts : les liens
    d'un même lien connu (LinkedIn) gardent leur indice, plus parlant.
    """
    par_url, liens = {}, {}
    for c in gardes:
        deja = par_url.get(c["url"])
        textes = [t for t in (c.get("textes") or []) if t][:1]
        if deja is None:
            par_url[c["url"]] = dict(c)
            liens[c["url"]] = textes
        else:
            liens[c["url"]] += textes
            if len(c["indice"]) > len(deja["indice"]):
                deja["indice"] = c["indice"]
    for url, c in par_url.items():
        c.pop("textes", None)
        vus, textes = set(), []
        for t in liens[url]:
            t = t.strip(" •·|")
            if t and not _BOUTON.match(t) and t.lower() not in vus:
                vus.add(t.lower())
                textes.append(t)
        if len(textes) >= 2:
            c["indice"] = " | ".join(textes)
    return list(par_url.values())


# --------------------------------------------------------------------------
# Les pages


class Bloque(requests.RequestException):
    """Le site a reconnu un robot et ne sert plus ses pages."""


_verrou_lents = threading.Lock()
_derniere = {}                  # site lent -> heure de la dernière demande
_bloques = set()                # sites lents qui ont bloqué pendant ce passage


def _site_lent(url):
    hote = urlparse(url).netloc.lower()
    return hote if hote in LENTS else None


def _get(url, suivre=True):
    lent = _site_lent(url)
    if lent:
        # Le verrou est tenu pendant l'attente : les lecteurs d'un site lent
        # passent ainsi un par un.
        with _verrou_lents:
            if lent in _bloques:
                raise Bloque(lent)
            attente = _derniere.get(lent, 0) + ECART - time.monotonic()
            if attente > 0:
                time.sleep(attente)
            _derniere[lent] = time.monotonic()
    entetes = {"User-Agent": UA, "Accept-Language": "fr-FR,fr;q=0.9"}
    r = requests.get(url, timeout=TIMEOUT, allow_redirects=suivre, headers=entetes)
    if r.status_code == 429 and lent:
        with _verrou_lents:
            time.sleep(PAUSE_429)
            _derniere[lent] = time.monotonic()
        r = requests.get(url, timeout=TIMEOUT, allow_redirects=suivre, headers=entetes)
    if _barrage(r):
        if lent:
            _bloques.add(lent)
        raise Bloque(lent or urlparse(url).netloc)
    return r


def _barrage(r):
    """Vrai si la page est le défi d'une protection anti-robots : AWS WAF
    (Welcome to the Jungle) ou DataDome (APEC), qui ne rendent pas l'annonce."""
    if r.headers.get("x-amzn-waf-action") or (r.status_code == 202 and not r.text):
        return True
    return r.status_code == 403 and (
        "x-datadome" in {k.lower() for k in (r.headers or {})}
        or "captcha-delivery.com" in (r.text or "")[:3000])


_REFRESH = re.compile(r"http-equiv=[\"']?refresh[\"']?[^>]*content=[\"'][^\"']*?url=([^\"'>]+)", re.I)


def resoudre(url):
    """Suit un lien de mail (souvent un traceur) jusqu'à l'annonce.

    Les redirections se suivent une à une : dès que l'adresse est celle d'une
    annonce connue, on s'arrête sans charger la page, que lira `lire`.
    Renvoie (lien de l'annonce, page ou None) si c'est une annonce,
    (None, None) sinon.
    """
    for _ in range(8):                      # redirections, et balise meta
        canon = canonique(url)
        if canon:
            return canon, None
        if _site_lent(url):
            # On connaît la forme des annonces de ces sites : une autre page
            # (article, recherche, compte) ne vaut pas d'être chargée.
            return None, None
        try:
            r = _get(url, suivre=False)
        except requests.RequestException:   # Bloque compris
            return None, None
        cible = (getattr(r, "headers", None) or {}).get("location")
        if 300 <= r.status_code < 400 and cible:
            url = urljoin(r.url, cible)
            continue
        page = r.text if r.ok else ""
        if canonique(r.url):
            return canonique(r.url), page or None
        if page and rattrapage._jobposting(page):
            return sans_suivi(r.url), page
        m = _REFRESH.search(page[:5000])
        if not m:
            return None, None
        url = html.unescape(m.group(1)).strip()
    return None, None


_LI_TITRE = re.compile(r"top-card-layout__title[^>]*>(.*?)</h", re.S)
_LI_ENTREPRISE = re.compile(r"topcard__org-name-link[^>]*>(.*?)</a>", re.S)
_LI_LIEU = re.compile(r"topcard__flavor--bullet[^>]*>(.*?)</span>", re.S)
_LI_DESCRIPTION = re.compile(r"show-more-less-html__markup[^>]*>(.*?)</div>", re.S)


def _lire_linkedin(url):
    """LinkedIn sert l'annonce aux visiteurs déconnectés par sa page invitée."""
    ident = re.search(r"/jobs/view/(\d+)", url).group(1)
    r = _get("https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/" + ident)
    r.raise_for_status()
    page = r.text
    trouve = {k: _texte(m.group(1)) if m else "" for k, m in (
        ("intitule", _LI_TITRE.search(page)),
        ("entreprise", _LI_ENTREPRISE.search(page)),
        ("lieu", _LI_LIEU.search(page)))}
    d = _LI_DESCRIPTION.search(page)
    corps = rattrapage._propre(d.group(1) if d else page)[:TEXTE_MAX]
    entete = [k.capitalize() + " : " + v for k, v in (
        ("Intitulé", trouve["intitule"]), ("Entreprise", trouve["entreprise"]),
        ("Lieu", trouve["lieu"])) if v]
    texte = "\n".join(entete + ["Lien : " + url, "", corps]).strip()
    return dict(trouve, texte=texte, lue=len(corps) >= 300)


def _lieu_ld(ld):
    lieux = ld.get("jobLocation") or []
    lieux = lieux if isinstance(lieux, list) else [lieux]
    out = []
    for l in lieux:
        a = (l or {}).get("address") if isinstance(l, dict) else None
        if isinstance(a, dict):
            ville = a.get("addressLocality") or a.get("addressRegion") or ""
            cp = str(a.get("postalCode") or "")
            out.append("{}{}".format(ville, " ({})".format(cp) if cp else "").strip())
    if ld.get("jobLocationType") == "TELECOMMUTE":
        out.append("télétravail")
    return ", ".join(x for x in out if x)[:120]


def _date_ld(valeur):
    try:
        return date.fromisoformat(str(valeur or "")[:10])
    except ValueError:
        return None


def lire(url, page=None):
    """Ce que dit l'annonce : texte, intitulé, entreprise, lieu, date.

    `lue` est faux quand la page ne donne pas l'annonce (site qui refuse les
    robots, page construite en JavaScript) : Claude jugera alors sur
    l'intitulé et l'indice du mail, sans jamais conseiller de postuler.
    """
    if "linkedin.com/jobs/view/" in url:
        return _lire_linkedin(url)
    if page is None:
        r = _get(url)
        r.raise_for_status()
        page = r.text
    ld = rattrapage._jobposting(page)
    texte = rattrapage.extraire(page, url)
    org = ld.get("hiringOrganization") or {}
    contrat = ld.get("employmentType") or ""
    return {
        "texte": texte,
        "lue": bool(ld) or len(texte) >= 1500,
        "intitule": _texte(ld.get("title", ""))[:200],
        "entreprise": (org.get("name", "") if isinstance(org, dict) else "")[:120],
        "lieu": _lieu_ld(ld),
        "publiee_le": _date_ld(ld.get("datePosted")),
        "contrat": " ".join(contrat) if isinstance(contrat, list) else str(contrat),
    }


# --------------------------------------------------------------------------
# Les deux entrées


_MOIS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct",
         "Nov", "Dec"]


def boite_reliee():
    cfg = current_app.config
    return bool(cfg.get("OFFRES_IMAP_USER") and cfg.get("OFFRES_IMAP_PASSWORD"))


def _ident(msg):
    mid = (msg.get("Message-ID") or "").strip()
    if mid:
        return mid[:300]
    brut = "{}|{}|{}".format(msg.get("Date"), msg.get("From"), msg.get("Subject"))
    return "sans-id-" + hashlib.sha1(brut.encode("utf-8", "replace")).hexdigest()


def _ouvrir_boite(timeout=30):
    """La boîte des offres, ouverte en lecture seule (EXAMINE)."""
    cfg = current_app.config
    imap = imaplib.IMAP4_SSL(cfg.get("OFFRES_IMAP_HOST") or "imap.gmail.com",
                             timeout=timeout)
    try:
        imap.login(cfg["OFFRES_IMAP_USER"], cfg["OFFRES_IMAP_PASSWORD"])
        typ, _ = imap.select(cfg.get("OFFRES_IMAP_DOSSIER") or "INBOX", readonly=True)
        if typ != "OK":
            raise RuntimeError("dossier {} introuvable".format(
                cfg.get("OFFRES_IMAP_DOSSIER") or "INBOX"))
    except Exception:
        _fermer(imap)
        raise
    return imap


def _fermer(imap):
    try:
        imap.logout()
    except Exception:
        pass


def _connus():
    return {m for (m,) in db.session.query(MailOffres.message_id)}


def _non_lus(imap, jours, connus):
    """Les numéros des mails des `jours` derniers jours qu'Awen n'a pas lus.
    Seuls les en-têtes sont demandés, en BODY.PEEK : rien n'est marqué lu."""
    depuis = date.today() - timedelta(days=jours)
    critere = "{:02d}-{}-{}".format(depuis.day, _MOIS[depuis.month - 1], depuis.year)
    typ, data = imap.search(None, "SINCE", critere)
    numeros = (data[0] or b"").split() if typ == "OK" else []
    if not numeros:
        return []
    typ, entetes = imap.fetch(b",".join(numeros),
                              "(BODY.PEEK[HEADER.FIELDS (MESSAGE-ID DATE FROM SUBJECT)])")
    nouveaux = []
    for x in entetes:
        if not isinstance(x, tuple):
            continue
        h = email.message_from_bytes(x[1], policy=policy.default)
        if _ident(h) not in connus:
            nouveaux.append(x[0].split()[0])
    return nouveaux


def releve_mails(jours=JOURS_MAILS):
    """Les mails de la boîte pas encore lus par Awen : [email.message].

    La boîte s'ouvre en lecture seule (EXAMINE) et les messages se lisent
    avec BODY.PEEK : rien n'y change, Samuel garde ses mails tels quels.
    """
    imap = _ouvrir_boite()
    try:
        mails = []
        for num in _non_lus(imap, jours, _connus()):
            typ, data = imap.fetch(num, "(BODY.PEEK[])")
            brut = next((x[1] for x in data if isinstance(x, tuple)), None)
            if brut:
                mails.append(email.message_from_bytes(brut, policy=policy.default))
        return mails
    finally:
        _fermer(imap)


# Le compte de l'encadré, gardé quelques minutes : la page se recharge
# toutes les 20 s pendant une analyse, et une connexion IMAP prend une
# seconde ou deux. Il se refait dès qu'un tri a lu des mails (le nombre de
# mails connus change).
COMPTE_MAILS_DUREE = 300   # secondes
COMPTE_MAILS_TIMEOUT = 8   # la page n'attend pas la boîte plus longtemps
_compte_mails = {"cle": None, "quand": 0.0, "n": None}


def mails_en_attente(jours=JOURS_MAILS):
    """Le nombre de mails de la boîte qu'Awen n'a pas encore lus, ou None si
    la boîte n'est pas reliée ou ne répond pas. Seuls les en-têtes sont lus,
    rien n'est marqué : le tri lira ces mails au clic."""
    if not boite_reliee():
        return None
    connus = _connus()
    cle = (len(connus), date.today())
    c = _compte_mails
    if c["cle"] == cle and time.monotonic() - c["quand"] < COMPTE_MAILS_DUREE:
        return c["n"]
    try:
        imap = _ouvrir_boite(timeout=COMPTE_MAILS_TIMEOUT)
        try:
            n = len(_non_lus(imap, jours, connus))
        finally:
            _fermer(imap)
    except Exception as e:                      # réseau, mot de passe
        current_app.logger.warning("compte des mails d'offres : %s", e)
        n = None
    c.update(cle=cle, quand=time.monotonic(), n=n)
    return n


def _recu(msg):
    try:
        d = parsedate_to_datetime(msg.get("Date"))
        return d.astimezone().replace(tzinfo=None) if d.tzinfo else d
    except (TypeError, ValueError):
        return None


def _racine():
    root = current_app.config.get("JOB_SEARCH_DIR") or ""
    p = Path(root)
    return p if root and p.is_dir() else None


_PROBLEME = re.compile(r"^\W*probl[eè]me\s*:\s*(.+)$", re.I)
_CITATION = re.compile(r"^\s*>\s?(.*)$")
TEXTE_MIN = 300           # caractères : en dessous, ce n'est pas une annonce


def releve_collectes(jours=JOURS_COLLECTES):
    """Les listes déposées par la collecte Welcome to the Jungle, pas encore lues.

    Le format est souple, pour ne pas dépendre de la mise en forme de la
    tâche : chaque ligne qui porte un lien est une offre, le reste de la
    ligne en est l'indice (« Intitulé | Entreprise | Lieu | Publiée »). Les
    lignes citées (« > … ») qui la suivent sont le texte de l'annonce, que la
    tâche copie depuis la session Chrome de Samuel : Awen n'a alors pas à la
    lire sur le site, qui bloque les robots. Une ligne « Problème : … »
    (session expirée, préférences du profil) remonte telle quelle sur la
    page Jobs.

    Un fichier déjà lu (CollecteLue) ne se relit pas : ses problèmes ne
    remontent qu'une fois.

    Renvoie (candidats, problèmes, fichiers lus [(nom, modifié le, nb)]).
    """
    base = _racine()
    dossier = base / DOSSIER_COLLECTES if base else None
    if dossier is None or not dossier.is_dir():
        return [], [], []
    limite = datetime.now() - timedelta(days=jours)
    deja = {(c.nom, c.modifie_le) for c in CollecteLue.query.filter(
        CollecteLue.modifie_le >= limite)}
    vus, out, problemes, fichiers = set(), [], [], []
    for f in sorted(dossier.iterdir()):
        if f.suffix.lower() not in (".md", ".txt", ".csv", ".json") or f.name.startswith("_"):
            continue
        try:
            modifie = datetime.fromtimestamp(int(f.stat().st_mtime))
            if modifie < limite or (f.name[:200], modifie) in deja:
                continue
            lignes = f.read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        avant = len(out)
        courante = None                     # l'offre dont on lit le texte
        for ligne in lignes:
            m = _PROBLEME.match(ligne)
            if m:
                problemes.append("{} : {}".format(f.stem, m.group(1).strip()))
                courante = None
                continue
            m = _CITATION.match(ligne)
            if m:
                if courante is not None:
                    courante["corps"].append(m.group(1).rstrip())
                continue
            if ligne.strip():
                courante = None             # un titre, une offre, autre chose
            for url in _URL.findall(ligne):
                url = url.rstrip(".,;>*_")
                canon = canonique(url)
                # La page des matchs, un lien d'aide : pas des annonces.
                if not canon and ("welcometothejungle.com" in url
                                  or _PAS_ANNONCE.search(url)):
                    continue
                cle = canon or sans_suivi(url)
                if cle in vus:
                    continue
                vus.add(cle)
                reste = ligne.replace(url, " ").strip(" -*|\t<>[]()")
                courante = {"url": cle, "connu": True, "indice": " ".join(reste.split()),
                            "origine": f.name, "corps": []}
                out.append(courante)
        for c in out[avant:]:
            corps = "\n".join(c.pop("corps")).strip()
            c["texte"] = re.sub(r"\n{3,}", "\n\n", corps)[:TEXTE_MAX]
        fichiers.append((f.name[:200], modifie, len(out) - avant))
    return out, problemes, fichiers


# --------------------------------------------------------------------------
# Le premier tri, sans Claude


_SENIOR = re.compile(
    r"\b(senior|s[ée]nior|sr\.?|lead|principal|staff|head of|directeur|directrice|"
    r"director|vp|vice[- ]president|chief|cto|cpo|confirm[ée]e?s?)\b", re.I)
_STAGE = re.compile(r"(?<!early )(?<!early-)\b(stage|stagiaire|internship|intern|alternance|"
                    r"alternant|alternante|apprenti|apprentie|apprentissage|cdd|"
                    r"work[- ]study)\b", re.I)
_HORS_IDF = re.compile(
    r"\b(lyon|marseille|toulouse|bordeaux|lille|nantes|rennes|nice|strasbourg|"
    r"montpellier|grenoble|sophia|aix-en-provence|rouen|tours|dijon|brest|"
    r"clermont|orl[ée]ans|reims|metz|nancy|angers|le mans|caen|limoges|pau|"
    r"londres|london|berlin|madrid|barcelon|bruxelles|brussels|amsterdam|"
    r"gen[eè]ve|lausanne|luxembourg|munich|milan|lisbon|lisbonne|"
    r"united kingdom|royaume-uni|germany|allemagne|spain|espagne|"
    r"united states|[ée]tats-unis|canada|montr[ée]al)\b", re.I)
_IDF = re.compile(r"\b(paris|[iîée]le[- ]de[- ]france|la d[ée]fense|"
                  r"t[ée]l[ée]travail|remote|full remote|hybride)\b", re.I)
_CP_IDF = ("75", "77", "78", "91", "92", "93", "94", "95")


def premier_tri(o, aujourd_hui=None):
    """Le motif d'écart d'une offre qui ne peut pas convenir, ou ""."""
    aujourd_hui = aujourd_hui or date.today()
    titre = o.intitule or ""
    if _SENIOR.search(titre):
        return "Intitulé de séniorité : « {} ».".format(titre)
    if _STAGE.search(titre):
        return "Pas un CDI : « {} ».".format(titre)
    lieu = o.lieu or ""
    codes = re.findall(r"\((\d{2})\d{3}\)|\s-\s(\d{2}|2[AB])$", lieu)
    codes = [a or b for a, b in codes]
    if codes and not any(c in _CP_IDF for c in codes) and not _IDF.search(lieu):
        return "Hors Île-de-France : {}.".format(lieu)
    if not codes and _HORS_IDF.search(lieu) and not _IDF.search(lieu):
        return "Hors Île-de-France : {}.".format(lieu)
    if o.publiee_le and (aujourd_hui - o.publiee_le).days > FRAICHEUR_MAX:
        return "Publiée il y a {} jours.".format((aujourd_hui - o.publiee_le).days)
    return ""


def _registre():
    """L'ancien registre de la veille : {entreprise normalisée: [(intitulé, décision, vue_le)]}."""
    base = _racine()
    chemin = base / REGISTRE if base else None
    out = {}
    if chemin is None or not chemin.is_file():
        return out
    try:
        with open(chemin, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f, delimiter=";"):
                out.setdefault(_norm(r.get("entreprise")), []).append(
                    (_norm(r.get("intitule")), r.get("decision") or "",
                     r.get("vue_le") or ""))
    except (OSError, UnicodeDecodeError, csv.Error):
        return {}
    return out


def _semblable(a, b, seuil=0.85):
    return SequenceMatcher(None, a, b).ratio() >= seuil


def deja_vue(o, registre):
    """Le motif si l'offre a déjà été vue, par l'ancienne veille ou par un
    autre lien ; "" sinon. Même entreprise et intitulé presque identique :
    « H/F » ou la plateforme changent, pas le poste."""
    e, i = _norm(o.entreprise), _norm(o.intitule)
    if not e or not i:
        return ""
    for intitule, decision, vue_le in registre.get(e, []):
        if _semblable(intitule, i):
            return "Déjà vue par la veille le {} ({}).".format(
                vue_le, "retenue" if decision.startswith("ret") else "écartée")
    depuis = datetime.now() - timedelta(days=60)
    for autre in (OffreCollectee.query
                  .filter(OffreCollectee.id != o.id,
                          OffreCollectee.created_at >= depuis,
                          OffreCollectee.etat.in_(("a_juger", "jugee", "ecartee")))):
        if _norm(autre.entreprise) == e and _semblable(_norm(autre.intitule), i, 0.9):
            return "Déjà reçue le {:%d/%m} par un autre lien ({}).".format(
                autre.created_at, autre.source)
    return ""


# --------------------------------------------------------------------------
# Le passage


_CONTRAT = re.compile(r"^(CDI|CDD|Int[ée]rim|Stage|Alternance|Apprentissage|"
                      r"Freelance|Ind[ée]pendant|Mission)\b", re.I)
_CONTRAT_FIN = re.compile(r"^(.+?)\s+(CDI|CDD|Int[ée]rim|Stage|Alternance|Freelance)$", re.I)
_PAS_CDI = re.compile(r"^(CDD|Int[ée]rim|Stage|Alternance|Apprentissage)", re.I)
_LIEU = re.compile(r"\s-\s(?:\d{2}|2[AB])$|\(\d{5}\)|\((?:hybrid|on-site|remote|"
                   r"hybride|sur site|t[ée]l[ée]travail)\)", re.I)
_PUBLIEE = re.compile(r"publi[ée]e?\s+le\s+(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", re.I)


def _coupe_lieu(morceau):
    """Le lieu au début d'un morceau d'indice, sans ce qui le suit ; "" si
    le morceau ne commence pas par un lieu."""
    m = _LIEU.search(morceau)
    if m:
        return morceau[:m.end()].strip()
    villes = [v for r in (_IDF, _HORS_IDF) for v in r.finditer(morceau)]
    villes.sort(key=lambda v: v.start())
    if not villes or villes[0].start() > 0:
        return ""
    fin = villes[0].end()
    for v in villes[1:]:                    # « Paris, Île-de-France »
        if v.start() - fin > 3:
            break
        fin = max(fin, v.end())
    return morceau[:fin].strip()


def _date_liste(texte, aujourd_hui=None):
    """« Publiée le 14/12 » : l'année est celle du dernier 14/12 passé."""
    m = _PUBLIEE.search(texte or "")
    if not m:
        return None
    aujourd_hui = aujourd_hui or date.today()
    jour, mois = int(m.group(1)), int(m.group(2))
    annee = int(m.group(3)) if m.group(3) else aujourd_hui.year
    try:
        d = date(annee, mois, jour)
    except ValueError:
        return None
    if not m.group(3) and d > aujourd_hui:
        d = d.replace(year=annee - 1)
    return d


def _indice_liste(o):
    """De quoi nommer une offre que la page n'a pas décrite.

    - Liste WTTJ : « Intitulé | Entreprise | Lieu | Publiée le JJ/MM ».
    - Mail de l'APEC, une fois ses liens regroupés : « Intitulé | Entreprise
      | CDI | Paris 09 - 75 ».
    - Mail de LinkedIn : « Intitulé — Entreprise · Lieu (Hybrid) ».

    Ne remplit que les champs vides : ce que dit la page l'emporte.
    Renvoie le contrat lu dans l'indice (« CDI », « CDD »…), ou "".
    """
    morceaux = [x.strip(" •") for x in re.split(r"\s+[|—–·•]\s+", o.indice or "")
                if x.strip(" •")]
    if not morceaux:
        return ""
    if not o.intitule:
        o.intitule = morceaux[0][:200]
    hote = urlparse(o.url or "").netloc
    if o.source == "wttj":
        if not o.entreprise and len(morceaux) > 1:
            o.entreprise = morceaux[1][:120]
        if not o.lieu and len(morceaux) > 2 and not _PUBLIEE.search(morceaux[2]):
            o.lieu = morceaux[2][:120]
        if not o.publiee_le:
            o.publiee_le = _date_liste(o.indice)
        return ""
    if not ("apec.fr" in hote or "linkedin.com" in hote):
        return ""
    contrat, reste = "", []
    for m in morceaux[1:]:
        fin = _CONTRAT_FIN.match(m)         # « Free-Work CDI »
        if not contrat and _CONTRAT.match(m):
            contrat = _CONTRAT.match(m).group(1)
        elif not contrat and fin:
            contrat = fin.group(2)
            reste.append(fin.group(1))
        else:
            reste.append(m)
    # L'entreprise vient d'abord, puis le lieu. Le texte qui suit un lien
    # peut déborder sur l'offre suivante : le lieu s'arrête où finit ce qui
    # en a la forme (« Paris 09 - 75 », « Paris (Hybrid) », « Paris,
    # Île-de-France »).
    if len(reste) == 1 and _LIEU.search(reste[0]):
        reste = ["", reste[0]]
    lieu = next((_coupe_lieu(m) for m in reste[1:] if _coupe_lieu(m)), "")
    if not o.lieu and lieu:
        o.lieu = lieu[:120]
    if not o.entreprise and reste and reste[0]:
        o.entreprise = reste[0][:120]
    return contrat


def _lire_sans_planter(url, page):
    try:
        return lire(url, page)
    except Exception as e:                     # site fermé, robot refusé…
        return {"erreur": str(e)[:200]}


def collecter(avec_mails=True):
    """Relève les deux entrées, lit les annonces nouvelles, fait le premier
    tri. Renvoie {"mails", "nouvelles", "problemes"}."""
    log = current_app.logger
    problemes, pages = [], {}
    _bloques.clear()
    a_creer = []                                # (candidat, source, origine)

    nb_mails = 0
    mails_lus = []
    if avec_mails and boite_reliee():
        try:
            mails = releve_mails()
        except Exception as e:                  # mot de passe, réseau
            log.warning("boîte des offres : %s", e)
            problemes.append("Boîte mail : {}".format(str(e)[:200]))
            mails = []
        for msg in mails:
            cands = candidats(liens_du_mail(msg))
            inconnus = [c for c in cands if not c["connu"]]
            with ThreadPoolExecutor(LECTEURS) as ex:
                resolus = list(ex.map(lambda c: resoudre(c["url"]), inconnus))
            gardes = [c for c in cands if c["connu"]]
            for c, (url, page) in zip(inconnus, resolus):
                if url:
                    c["url"] = url
                    gardes.append(c)
                    if page:
                        pages[url] = page
            gardes = regrouper(gardes)
            sujet = str(msg.get("Subject") or "")[:300]
            for c in gardes:
                a_creer.append((c, "mail", sujet))
            mails_lus.append((msg, len(gardes)))
            nb_mails += 1

    collectes, probs, fichiers = releve_collectes()
    problemes += probs
    for c in collectes:
        a_creer.append((c, "wttj", c.get("origine", "")))

    connues = {u for (u,) in db.session.query(OffreCollectee.url)}
    nouvelles = []
    for c, source, origine in a_creer:
        url = c["url"][:500]
        if url in connues:
            continue
        connues.add(url)
        o = OffreCollectee(source=source, origine=origine[:200], url=url,
                           indice=c.get("indice", "")[:1000], etat="nouvelle")
        if len(c.get("texte") or "") >= TEXTE_MIN:
            # Le texte copié par la collecte WTTJ : l'annonce est déjà lue.
            o.texte, o.lue = c["texte"], True
        db.session.add(o)
        nouvelles.append(o)
    for nom, modifie, n in fichiers:
        db.session.add(CollecteLue(nom=nom, modifie_le=modifie, nb_offres=n))
    for msg, n in mails_lus:
        db.session.add(MailOffres(message_id=_ident(msg), recu_le=_recu(msg),
                                  expediteur=str(msg.get("From") or "")[:200],
                                  sujet=str(msg.get("Subject") or "")[:300],
                                  nb_offres=n))
    db.session.commit()

    # Les offres restées « nouvelle » d'un passage interrompu se relisent aussi.
    # Les fils ne touchent qu'à des chaînes : la session de la base reste à
    # ce fil-ci.
    a_lire = OffreCollectee.query.filter_by(etat="nouvelle").all()
    urls = [o.url for o in a_lire if not o.lue]
    with ThreadPoolExecutor(LECTEURS) as ex:
        lus_ = dict(zip(urls, ex.map(lambda u: _lire_sans_planter(u, pages.get(u)), urls)))
    lus = [lus_.get(o.url, {}) if not o.lue else {} for o in a_lire]
    for site in sorted(_bloques):
        n = sum(1 for u in urls if "erreur" in lus_[u] and _site_lent(u) == site)
        problemes.append(
            "{} a bloqué la lecture (protection anti-robots) : {} annonce(s) "
            "jugée(s) sur leur seul intitulé.".format(site, n))
    registre = _registre()
    for o, d in zip(a_lire, lus):
        if "erreur" in d:
            log.info("annonce illisible %s : %s", o.url, d["erreur"])
        elif d:
            o.texte = (d.get("texte") or "")[:TEXTE_MAX]
            o.lue = bool(d.get("lue"))
            o.intitule = (d.get("intitule") or o.intitule or "")[:200]
            o.entreprise = (d.get("entreprise") or o.entreprise or "")[:120]
            o.lieu = (d.get("lieu") or o.lieu or "")[:120]
            o.publiee_le = d.get("publiee_le") or o.publiee_le
        contrat = _indice_liste(o)
        motif = premier_tri(o)
        if not motif and re.search(r"\b(INTERN|TEMPORARY)\b", (d.get("contrat") or "")):
            motif = "Pas un CDI ({}).".format(d["contrat"].lower())
        if not motif and _PAS_CDI.match(contrat):
            motif = "Pas un CDI ({}).".format(contrat)
        if motif:
            o.etat, o.motif = "ecartee", motif
        else:
            vue = deja_vue(o, registre)
            o.etat, o.motif = ("deja_vue", vue) if vue else ("a_juger", "")
        db.session.commit()
    return {"mails": nb_mails, "nouvelles": len(nouvelles), "problemes": problemes}
