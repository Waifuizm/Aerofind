#!/usr/bin/env bash
# Usage (on the Ubuntu EC2, from the project folder):
#   sudo bash deployment/setup_frontend.sh <BACKEND_PRIVATE_IP>
set -euo pipefail
BACKEND_IP="${1:?Usage: setup_frontend.sh <BACKEND_PRIVATE_IP>}"
DIR="$(cd "$(dirname "$0")/.." && pwd)"

apt-get update
apt-get install -y nginx
mkdir -p /var/www/aerofind
cp -r "$DIR/frontend/." /var/www/aerofind/
sed "s/BACKEND_IP/$BACKEND_IP/" "$DIR/deployment/nginx.conf" > /etc/nginx/sites-available/aerofind
ln -sf /etc/nginx/sites-available/aerofind /etc/nginx/sites-enabled/aerofind
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable nginx
systemctl restart nginx
echo "Done. Open http://<FRONTEND_PUBLIC_IP>"
