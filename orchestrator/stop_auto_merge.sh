#!/bin/bash
# Stop the auto-merge daemon

PIDS=$(pgrep -f "auto_merge_daemon.sh")

if [ -z "$PIDS" ]; then
    echo "⚠️  Auto-merge daemon is not running"
    exit 0
fi

echo "🛑 Stopping auto-merge daemon..."
echo "   PIDs: $PIDS"

kill $PIDS 2>/dev/null

sleep 1

if pgrep -f "auto_merge_daemon.sh" > /dev/null; then
    echo "⚠️  Daemon still running, force killing..."
    pkill -9 -f "auto_merge_daemon.sh"
fi

echo "✅ Auto-merge daemon stopped"
