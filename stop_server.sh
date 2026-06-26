#!/bin/bash
# Meeting Memo Realtime Server Stop Script

echo "Stopping Meeting Memo Realtime server..."

# Find and kill the uvicorn process
pkill -f "uvicorn meeting_memo_realtime.server:app"

if [ $? -eq 0 ]; then
    echo "✓ Server stopped successfully."
else
    echo "No server process found."
fi
