#!/usr/bin/env bash
# Installe le tri de midi des offres d'emploi (à lancer une seule fois, sur
# le serveur).
#
#   ./scripts/install-tri-offres.sh
#
# Chaque jour à midi, le timer lance dans le conteneur
# `flask --app run tri-offres` : la collecte des offres (alertes mail,
# listes Welcome to the Jungle), puis leur jugement par Claude avec le skill
# job-matcher. Les bonnes offres remontent sur la page Jobs, onglet
# Sélection. Voir app/services/job_matcher.py.
#
# Prochain passage : systemctl list-timers awen-tri-offres.timer
# Dernier passage  : journalctl -u awen-tri-offres.service -n 30
# À la main        : sudo systemctl start awen-tri-offres.service
set -euo pipefail

RUN_AS="$(id -un)"

sudo tee /etc/systemd/system/awen-tri-offres.service > /dev/null <<EOF
[Unit]
Description=Tri de midi des offres d'emploi (Awen, skill job-matcher)
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
User=$RUN_AS
# Claude met une à deux minutes par lot de six offres : soixante offres
# au plus par passage, donc vingt minutes au pire.
TimeoutStartSec=40min
ExecStart=/usr/bin/docker exec awen flask --app run tri-offres
EOF

sudo tee /etc/systemd/system/awen-tri-offres.timer > /dev/null <<'EOF'
[Unit]
Description=Tri des offres d'emploi, chaque jour à midi

[Timer]
OnCalendar=*-*-* 12:00:00
# Serveur éteint à midi : le tri se fait au démarrage suivant plutôt que
# de sauter le jour.
Persistent=true

[Install]
WantedBy=timers.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now awen-tri-offres.timer

echo
echo "Tri de midi active."
echo "  Prochain passage : systemctl list-timers awen-tri-offres.timer"
echo "  Lancer a la main : sudo systemctl start awen-tri-offres.service"
