"""Configuration de l'application Awen."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Charger le .env AVANT la définition de Config : ses attributs lisent
# os.getenv au moment de l'import du module.
load_dotenv(BASE_DIR / ".env")


class Config:
    BASE_DIR = BASE_DIR
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'awen.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SAMSUNG_CALENDAR_ICS_URL = os.getenv("SAMSUNG_CALENDAR_ICS_URL", "")
    # Dossier du pipeline Claude cowork de recherche d'emploi
    JOB_SEARCH_DIR = os.getenv("JOB_SEARCH_DIR", "")
    # Récaps de fin de session Claude Code, poussés par le PC
    # (scripts/dev-recap.ps1) et relus par PhoneBox. Sans clé, les routes
    # /api/dev restent fermées.
    DEV_API_KEY = os.getenv("DEV_API_KEY", "")
    # Les widgets Android (routes/widget.py, dossier android/). Sans clé,
    # les routes /api/widget restent fermées.
    WIDGET_API_KEY = os.getenv("WIDGET_API_KEY", "")
    DEV_RECAP_DIR = os.getenv("DEV_RECAP_DIR", str(BASE_DIR / "data" / "dev-recaps"))
    # Jarvis. Ollama tourne sur l'hote, pas dans le conteneur : lui
    # passer le GPU demanderait nvidia-container-toolkit pour un gain
    # nul, puisqu'il expose deja une API HTTP.
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://host.docker.internal:11434")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:8b")
    # "30m" garde le modele chaud entre deux questions ; "0" le decharge
    # aussitot. Sur 7,7 Go de RAM partages avec deux conteneurs, c'est le
    # reglage a mesurer en premier si la machine se met a ramer.
    OLLAMA_KEEP_ALIVE = os.getenv("OLLAMA_KEEP_ALIVE", "30m")
    # Nombre de couches confiees au GPU. "0" force le processeur.
    # Le serveur redemarre spontanement des que la carte calcule — sept
    # coupures le 16/09, pstore vide a chaque fois, donc electrique et non
    # logiciel. Tant que ce n'est pas regle, mieux vaut un assistant lent
    # qu'une machine qui tombe. Vide = laisser Ollama decider.
    OLLAMA_NUM_GPU = os.getenv("OLLAMA_NUM_GPU", "")
    # Voix Piper (.onnx). Vide : le navigateur parle a sa place.
    PIPER_MODEL = os.getenv("PIPER_MODEL", "")
    # Lettres de motivation, écrites par Claude via l'API Anthropic. La clé
    # se crée dans la Claude Console (platform.claude.com) ; l'usage est facturé à part de
    # l'abonnement Claude. Vide : le bouton explique ce qui manque.
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    LETTRE_MODEL = os.getenv("LETTRE_MODEL", "claude-opus-5-6")
    # low, medium, high, xhigh ou max : plus haut, plus soigné et plus cher.
    LETTRE_EFFORT = os.getenv("LETTRE_EFFORT", "high")
    # Ou, sans frais en plus : Claude Code avec l'abonnement Claude. Le jeton
    # se crée sur le PC par `claude setup-token`. S'il est là, il passe avant
    # la clé d'API ; LETTRE_MOTEUR (auto, abonnement ou api) force l'un ou
    # l'autre. LETTRE_MODEL_ABONNEMENT choisit le modèle (« opus »,
    # « sonnet »…) ; vide, c'est celui de l'abonnement.
    CLAUDE_CODE_OAUTH_TOKEN = os.getenv("CLAUDE_CODE_OAUTH_TOKEN", "")
    LETTRE_MOTEUR = os.getenv("LETTRE_MOTEUR", "auto")
    LETTRE_MODEL_ABONNEMENT = os.getenv("LETTRE_MODEL_ABONNEMENT", "")
    # La réflexion est ce qui consomme le plus l'abonnement : plafonnée.
    LETTRE_EFFORT_ABONNEMENT = os.getenv("LETTRE_EFFORT_ABONNEMENT", "medium")
    CLAUDE_BIN = os.getenv("CLAUDE_BIN", "claude")
    # Rappel du soir quand une séance commencée dans la journée n'est pas
    # terminée (heure locale, « HH:MM »), publié dans /calendar/rappels.ics.
    RAPPEL_SEANCE_HEURE = os.getenv("RAPPEL_SEANCE_HEURE", "20:00")
    # Le bilan du dimanche pose un rappel « lis le bilan du coach » dans le
    # même agenda, le lundi à cette heure (services/coach_hebdo.py). AWEN_URL
    # sert au lien de l'évènement, écrit hors de toute requête web.
    COACH_RAPPEL_HEURE = os.getenv("COACH_RAPPEL_HEURE", "09:00")
    AWEN_URL = os.getenv("AWEN_URL", "http://192.168.1.32:5000")
    # Ce rappel est écrit par le serveur dans un agenda Google « Awen », que
    # le téléphone synchronise sans Tailscale (services/agenda_google.py).
    # L'identifiant se lit dans Google Agenda (paramètres de l'agenda,
    # « Intégrer l'agenda ») ; la clé du compte de service est un fichier
    # JSON posé dans data/, ignoré par git. Vide : pas de rappel Google.
    # Le tri de midi (services/job_matcher.py). Les alertes des sites
    # d'emploi arrivent dans une boîte réservée à la recherche, lue en IMAP
    # et en lecture seule. Pour Gmail : un mot de passe d'application
    # (compte Google > Sécurité > Mots de passe des applications), jamais
    # le mot de passe du compte. Vide : seule la collecte Welcome to the
    # Jungle alimente le tri.
    OFFRES_IMAP_HOST = os.getenv("OFFRES_IMAP_HOST", "imap.gmail.com")
    OFFRES_IMAP_USER = os.getenv("OFFRES_IMAP_USER", "")
    OFFRES_IMAP_PASSWORD = os.getenv("OFFRES_IMAP_PASSWORD", "")
    OFFRES_IMAP_DOSSIER = os.getenv("OFFRES_IMAP_DOSSIER", "INBOX")
    # Au plus tant d'offres jugées par passage (par lots de six) : le reste
    # attend le suivant. La réflexion reste plafonnée par
    # LETTRE_EFFORT_ABONNEMENT.
    TRI_OFFRES_MAX = int(os.getenv("TRI_OFFRES_MAX", "60") or 60)
    TRI_OFFRES_EFFORT = os.getenv("TRI_OFFRES_EFFORT", "medium")
    # Le jugement des offres, lot par lot, est le travail en volume d'Awen :
    # Sonnet 5.6 le fait bien, plus vite, et entame moins l'abonnement.
    # Le choix des trois offres du jour et la discussion d'une offre restent
    # sur le modèle des lettres. Vide : le modèle des lettres partout.
    TRI_OFFRES_MODEL = os.getenv("TRI_OFFRES_MODEL", "claude-sonnet-5-6")
    GOOGLE_CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID", "")
    GOOGLE_SERVICE_ACCOUNT_FILE = os.getenv(
        "GOOGLE_SERVICE_ACCOUNT_FILE", str(BASE_DIR / "data" / "google-agenda.json"))
