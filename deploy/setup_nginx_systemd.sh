#!/usr/bin/env bash
set -euo pipefail

# Derive the application root from this script's location so deployment never
# depends on a hardcoded path that can drift from the actual checkout.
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

SERVICE_SRC="$APP_ROOT/systemd/meetingmemo.service"
NGINX_SRC="$APP_ROOT/nginx/meetingmemo.conf"
NGINX_OVERRIDE_SRC="$APP_ROOT/systemd/nginx.service.d/override.conf"
ENV_EXAMPLE_SRC="$APP_ROOT/deploy/meetingmemo.env.example"
ENV_DIR="/etc/meetingmemo"
ENV_FILE="$ENV_DIR/meetingmemo.env"
SERVICE_DST="/etc/systemd/system/meetingmemo.service"
NGINX_DST="/etc/nginx/conf.d/meetingmemo.conf"
NGINX_OVERRIDE_DST_DIR="/etc/systemd/system/nginx.service.d"

if [[ "${EUID}" -ne 0 ]]; then
    echo "Run this script as root: sudo $0"
    exit 1
fi

if [[ ! -f "$SERVICE_SRC" ]]; then
    echo "Missing service file: $SERVICE_SRC"
    exit 1
fi

if [[ ! -f "$NGINX_SRC" ]]; then
    echo "Missing nginx config: $NGINX_SRC"
    exit 1
fi

if [[ ! -f "$APP_ROOT/certs/cert.pem" || ! -f "$APP_ROOT/certs/key.pem" ]]; then
  echo "TLS certificate files not found. Generating self-signed certificates for internal use..."
  bash "$APP_ROOT/generate_ssl_cert.sh"
fi

if ! command -v nginx >/dev/null 2>&1; then
    echo "nginx is not installed. Install it first, e.g. apt-get update && apt-get install -y nginx"
    exit 1
fi

install -d -m 0755 "$ENV_DIR" "$NGINX_OVERRIDE_DST_DIR"
if [[ ! -f "$ENV_FILE" ]]; then
    install -m 0600 "$ENV_EXAMPLE_SRC" "$ENV_FILE"
    echo "Created $ENV_FILE from example. Edit it before first start if you need local model/CUDA settings."
fi

render "$SERVICE_SRC" > "$SERVICE_DST"
chmod 0644 "$SERVICE_DST"
render "$NGINX_SRC" > "$NGINX_DST"
chmod 0644 "$NGINX_DST"
if [[ -f "$NGINX_OVERRIDE_SRC" ]]; then
  install -m 0644 "$NGINX_OVERRIDE_SRC" "$NGINX_OVERRIDE_DST_DIR/override.conf"
fi

nginx -t
systemctl daemon-reload
systemctl enable --now meetingmemo.service
systemctl enable --now nginx
systemctl restart nginx

cat <<EOF
Deployment complete.

Next checks:
  systemctl status meetingmemo.service --no-pager
  systemctl status nginx --no-pager
  curl -I http://127.0.0.1
  curl -k https://127.0.0.1/api/health

If needed, edit:
  $ENV_FILE
Then restart:
  systemctl restart meetingmemo.service

This setup is intended for internal/BMW-network use without a public domain.
It uses the local certificate in $APP_ROOT/certs. For production trust without browser warnings,
replace it with a certificate issued by your corporate/internal CA.
EOF
