#!/usr/bin/env bash
# Installe le tri automatique des offres d'emploi (à lancer une seule fois,
# sur le serveur ; demande le mot de passe sudo).
#
#   ./scripts/install-tri-offres.sh
#
# Toutes les deux heures, de 8 h à 22 h, le timer lance dans le conteneur
# `flask --app run tri-offres --timer`. Si rien n'attend (ni collecte Welcome
# to the Jungle, ni mail d'alerte, ni offre à juger), le passage s'arrête là,
# sans appeler Claude. Sinon c'est le même tri que le bouton « Lancer
# l'analyse » : collecte, jugement par lots (Sonnet 5.6), choix des trois
# offres du jour. Voir app/services/job_matcher.py.
#
# Le timer de midi (jusqu'au 16/12/2026) portait le même nom : ce script le
# remplace s'il traîne encore.
#
# Prochains passages : systemctl list-timers awen-tri-offres.timer
# Derniers passages  : journalctl -u awen-tri-offres.service -n 30
# Tout de suite      : sudo systemctl start awen-tri-offres.service
# Retirer            : sudo systemctl disable --now awen-tri-offres.timer
set -euo pipefail

RUN_AS="$(id -un)"

sudo tee /etc/systemd/system/awen-tri-offres.service > /dev/null <<EOF
[Unit]
Description=Tri des offres d'emploi (Awen, skill job-matcher), s'il y a du nouveau
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
User=$RUN_AS
# Un lot de six offres prend une à deux minutes : soixante offres au plus
# par passage, vingt minutes au pire. Un passage qui tombe pendant un tri
# en cours s'arrête tout de suite.
TimeoutStartSec=40min
ExecStart=/usr/bin/docker exec awen flask --app run tri-offres --timer
EOF

sudo tee /etc/systemd/system/awen-tri-offres.timer > /dev/null <<'EOF'
[Unit]
Description=Tri des offres d'emploi, toutes les deux heures de 8 h à 22 h

[Timer]
# 8 h, 10 h, 12 h… 22 h. Toutes les demi-heures faisait trop de petits
# tris : chacun renvoie les consignes entières et refait le choix du jour.
OnCalendar=*-*-* 08/2:00:00
# Pas de Persistent : un passage manqué (serveur éteint) est rattrapé par
# le suivant, deux heures plus tard.

[Install]
WantedBy=timers.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now awen-tri-offres.timer

echo
echo "Tri automatique active (toutes les deux heures, 8 h - 22 h)."
echo "  Prochains passages : systemctl list-timers awen-tri-offres.timer"
echo "  Derniers passages  : journalctl -u awen-tri-offres.service -n 30"
