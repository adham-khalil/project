#!/bin/bash
# Start the auto-merge daemon in the background

cd /home/adham/pdr-agentic

# Check if already running
if pgrep -f "auto_merge_daemon.sh" > /dev/null; then
    echo "❌ Auto-merge daemon is already running"
    echo "   PID: $(pgrep -f 'auto_merge_daemon.sh')"
    echo ""
    echo "To stop: ./orchestrator/stop_auto_merge.sh"
    exit 1
fi

# Start daemon in background
nohup ./orchestrator/auto_merge_daemon.sh > /dev/null 2>&1 &
PID=$!

echo "✅ Auto-merge daemon started"
echo "   PID: $PID"
echo "   Log: logs/auto_merge_daemon.log"
echo ""
echo "To monitor: tail -f logs/auto_merge_daemon.log"
echo "To stop: ./orchestrator/stop_auto_merge.sh"
echo ""
echo "The daemon will automatically merge PRs every 5 minutes"
