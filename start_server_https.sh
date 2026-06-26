#!/bin/bash
# Meeting Memo Realtime Server Startup Script (HTTPS)

# Set working directory
cd "$(dirname "$0")"

# Load optional local environment variables (for example HF_TOKEN)
if [ -f ".env" ]; then
    set -a
    . ./.env
    set +a
fi

if [ -f "deploy/meetingmemo.env" ]; then
    set -a
    . ./deploy/meetingmemo.env
    set +a
fi

# Detect a usable Python interpreter. Prefer a virtualenv that actually has the
# dependencies installed (uvicorn) so we never pick an empty/half-set-up venv.
# This keeps the path correct regardless of the checkout location.
VENV_PYTHON=""
for cand in "./.venv/bin/python" "./meeting_memo_realtime/venv/bin/python"; do
    if [ -x "$cand" ] && "$cand" -c "import uvicorn" >/dev/null 2>&1; then
        VENV_PYTHON="$cand"
        break
    fi
done
# Fall back to the first existing venv, then system python.
if [ -z "$VENV_PYTHON" ]; then
    for cand in "./.venv/bin/python" "./meeting_memo_realtime/venv/bin/python"; do
        if [ -x "$cand" ]; then VENV_PYTHON="$cand"; break; fi
    done
fi
if [ -z "$VENV_PYTHON" ]; then
    VENV_PYTHON="$(command -v python3 || command -v python)"
fi

if [ -z "$VENV_PYTHON" ]; then
    echo "No Python interpreter found. Create a virtualenv with the requirements installed first."
    exit 1
fi

# Check if certificates exist
if [ ! -f "certs/cert.pem" ] || [ ! -f "certs/key.pem" ]; then
    echo "SSL certificates not found. Generating them..."
    ./generate_ssl_cert.sh
fi

# Check if server is already running
if pgrep -f "uvicorn meeting_memo_realtime.server:app" > /dev/null; then
    echo "Server is already running!"
    echo "Use ./stop_server.sh to stop it first."
    exit 1
fi

# Start the server in background with HTTPS
# Single worker on purpose: the GPU models (Whisper/pyannote/LLM) are loaded per
# process, so multiple workers multiply VRAM usage and contend on one GPU,
# adding latency instead of throughput for realtime transcription.
echo "Starting RECAP server with HTTPS (1 worker)..."
nohup "$VENV_PYTHON" -m uvicorn meeting_memo_realtime.server:app \
    --host 0.0.0.0 \
    --port 8443 \
    --workers 1 \
    --ssl-keyfile=certs/key.pem \
    --ssl-certfile=certs/cert.pem \
    > server_https.log 2>&1 &

# Wait a moment for startup
sleep 2

# Check if server started successfully
started=0
for _ in $(seq 1 10); do
    if curl -k -s https://localhost:8443/api/health > /dev/null; then
        started=1
        break
    fi
    sleep 1
done

if [ "$started" -eq 1 ]; then
    echo "✓ HTTPS Server started successfully!"
    echo "  - Web UI: https://localhost:8443/"
    echo "  - API docs: https://localhost:8443/docs"
    echo "  - Logs: server_https.log"
    echo "  - Stop with: ./stop_server.sh"
    echo ""
    echo "⚠️  Your browser will show a security warning (self-signed certificate)."
    echo "   Click 'Advanced' and proceed to access the application."
else
    echo "✗ Server failed to start. Check server_https.log for errors."
    exit 1
fi
