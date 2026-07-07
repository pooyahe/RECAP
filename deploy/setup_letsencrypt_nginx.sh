#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 ]]; then
    echo "Usage: sudo $0 <domain> <email>"
    exit 1
fi

DOMAIN="$1"
EMAIL="$2"
# Derive the application root from this script's location (no hardcoded path).
APP_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Identify the unprivileged user/group that should own the service.
APP_USER="${SUDO_USER:-$(id -un)}"
APP_GROUP="$(id -gn "$APP_USER")"

# Detect the Python interpreter to run the service with. Prefer a venv that has
# the dependencies (uvicorn) installed so we never pick an empty virtualenv.
VENV_PY=""
for cand in "$APP_ROOT/.venv/bin/python" "$APP_ROOT/meeting_memo_realtime/venv/bin/python"; do
    if [[ -x "$cand" ]] && "$cand" -c "import uvicorn" >/dev/null 2>&1; then
        VENV_PY="$cand"; break
    fi
done
if [[ -z "$VENV_PY" ]]; then
    for cand in "$APP_ROOT/.venv/bin/python" "$APP_ROOT/meeting_memo_realtime/venv/bin/python"; do
        if [[ -x "$cand" ]]; then VENV_PY="$cand"; break; fi
    done
fi
if [[ -z "$VENV_PY" ]]; then
    VENV_PY="$(command -v python3 || command -v python)"
fi

# Substitute the deploy placeholders in a template file and print to stdout.
render() {
    sed \
        -e "s|__APP_ROOT__|$APP_ROOT|g" \
        -e "s|__APP_USER__|$APP_USER|g" \
        -e "s|__APP_GROUP__|$APP_GROUP|g" \
        -e "s|__VENV_PY__|$VENV_PY|g" \
        "$1"
}

NGINX_BOOTSTRAP_TEMPLATE="$APP_ROOT/nginx/templates/meetingmemo.bootstrap.conf"
NGINX_TLS_TEMPLATE="$APP_ROOT/nginx/templates/meetingmemo.letsencrypt.conf"
NGINX_SITE_DST="/etc/nginx/conf.d/meetingmemo.conf"
NGINX_OVERRIDE_SRC="$APP_ROOT/systemd/nginx.service.d/override.conf"
NGINX_OVERRIDE_DST_DIR="/etc/systemd/system/nginx.service.d"
SERVICE_SRC="$APP_ROOT/systemd/meetingmemo.service"
SERVICE_DST="/etc/systemd/system/meetingmemo.service"
ENV_EXAMPLE_SRC="$APP_ROOT/deploy/meetingmemo.env.example"
ENV_DIR="/etc/meetingmemo"
ENV_FILE="$ENV_DIR/meetingmemo.env"
WEBROOT="/var/www/certbot"

if [[ "${EUID}" -ne 0 ]]; then
    echo "Run this script as root: sudo $0 $DOMAIN $EMAIL"
    exit 1
fi

for cmd in nginx systemctl certbot; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "Missing required command: $cmd"
        echo "Install prerequisites, e.g. apt-get update && apt-get install -y nginx certbot python3-certbot-nginx"
        exit 1
    fi
done

install -d -m 0755 "$WEBROOT" "$ENV_DIR" "$NGINX_OVERRIDE_DST_DIR"

if [[ ! -f "$ENV_FILE" ]]; then
    install -m 0600 "$ENV_EXAMPLE_SRC" "$ENV_FILE"
    echo "Created $ENV_FILE from example. Edit it if you need local model/CUDA settings."
fi

render "$SERVICE_SRC" > "$SERVICE_DST"
chmod 0644 "$SERVICE_DST"
install -m 0644 "$NGINX_OVERRIDE_SRC" "$NGINX_OVERRIDE_DST_DIR/override.conf"

sed "s/__SERVER_NAME__/$DOMAIN/g" "$NGINX_BOOTSTRAP_TEMPLATE" > "$NGINX_SITE_DST"
nginx -t
systemctl daemon-reload
systemctl enable --now meetingmemo.service
systemctl restart nginx

certbot certonly \
    --webroot \
    -w "$WEBROOT" \
    -d "$DOMAIN" \
    --email "$EMAIL" \
    --agree-tos \
    --non-interactive \
    --keep-until-expiring

sed "s/__SERVER_NAME__/$DOMAIN/g" "$NGINX_TLS_TEMPLATE" > "$NGINX_SITE_DST"
nginx -t
systemctl restart nginx

cat <<EOF
Let's Encrypt deployment complete.

Checks:
  systemctl status meetingmemo.service --no-pager
  systemctl status nginx --no-pager
  certbot certificates
  curl -I http://$DOMAIN
  curl -I https://$DOMAIN

Renewal is normally handled by certbot.timer if installed by your package manager.
EOF
