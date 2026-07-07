#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")"
exec python3 ./server_control.py generate-certs "$@"
