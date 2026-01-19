#!/bin/bash
# Quick Health Check Script for PDR Agentic System

echo "========================================================================"
echo "🏥 PDR Agentic System Health"
echo "========================================================================"
echo ""

# Check if running in project directory
if [ ! -f "orchestrator/state/tasks.json" ]; then
    echo "❌ Error: Must run from project root directory"
    echo "   Current directory: $(pwd)"
    echo "   Expected file: orchestrator/state/tasks.json"
    exit 1
fi

# Daemon status
echo "🤖 Daemon Status:"
if systemctl --user is-active pdr-docker-spawn >/dev/null 2>&1; then
    echo "   ✅ Docker spawn daemon: RUNNING"

    # Get daemon uptime
    UPTIME=$(systemctl --user show pdr-docker-spawn -p ActiveEnterTimestamp --value)
    if [ -n "$UPTIME" ]; then
        echo "      Started: $UPTIME"
    fi
else
    echo "   ❌ Docker spawn daemon: STOPPED"
    echo "      Start with: systemctl --user start pdr-docker-spawn"
fi

# Health monitor status
if systemctl --user is-active pdr-health-monitor >/dev/null 2>&1; then
    echo "   ✅ Health monitor: RUNNING"
else
    echo "   ⚠️  Health monitor: STOPPED"
    echo "      Start with: systemctl --user start pdr-health-monitor"
fi
echo ""

# Container count
echo "🐳 Containers:"
CONTAINERS=$(docker ps -q -f "name=pdr-agent-" 2>/dev/null | wc -l)
MAX_CONTAINERS=10
AVAILABLE=$((MAX_CONTAINERS - CONTAINERS))

if [ "$CONTAINERS" -gt 0 ]; then
    echo "   Active: $CONTAINERS/$MAX_CONTAINERS ($AVAILABLE slots available)"
else
    echo "   Active: 0/$MAX_CONTAINERS (no containers running)"
fi

# List running containers
if [ "$CONTAINERS" -gt 0 ]; then
    echo "   Running tasks:"
    docker ps -f "name=pdr-agent-" --format "      - {{.Names}} ({{.Status}})" 2>/dev/null
fi
echo ""

# Ghost tasks (tasks in progress with no container)
echo "👻 Ghost Tasks:"
if command -v jq >/dev/null 2>&1; then
    GHOSTS=$(jq '[.[] | select(.status=="in_progress")] | length' orchestrator/state/tasks.json 2>/dev/null)

    if [ "$GHOSTS" = "0" ]; then
        echo "   ✅ No ghost tasks detected"
    else
        echo "   ⚠️  $GHOSTS task(s) in progress with no container"
        echo "      Run: python3 orchestrator/manual_ghost_cleanup.py"
    fi
else
    echo "   ⚠️  jq not installed, cannot check ghost tasks"
fi
echo ""

# Open PRs
echo "📋 Pull Requests:"
if command -v gh >/dev/null 2>&1; then
    if gh auth status >/dev/null 2>&1; then
        PRS=$(gh pr list --state open --json number 2>/dev/null | jq 'length' 2>/dev/null)

        if [ -n "$PRS" ]; then
            if [ "$PRS" -gt 5 ]; then
                echo "   ⚠️  $PRS open PRs (bottleneck threshold: 5)"
            else
                echo "   ✅ $PRS open PRs"
            fi
        else
            echo "   ⚠️  Could not fetch PR count"
        fi
    else
        echo "   ⚠️  GitHub CLI not authenticated"
        echo "      Run: gh auth login"
    fi
else
    echo "   ⚠️  GitHub CLI (gh) not installed"
fi
echo ""

# Progress
echo "📊 Progress:"
if command -v jq >/dev/null 2>&1; then
    COMPLETE=$(jq '[.[] | select(.status=="complete" or .status=="completed")] | length' orchestrator/state/tasks.json 2>/dev/null)
    IN_PROGRESS=$(jq '[.[] | select(.status=="in_progress")] | length' orchestrator/state/tasks.json 2>/dev/null)
    READY=$(jq '[.[] | select(.status=="created" or .status=="assigned")] | length' orchestrator/state/tasks.json 2>/dev/null)
    TOTAL=$(jq 'length' orchestrator/state/tasks.json 2>/dev/null)

    if [ -n "$TOTAL" ] && [ "$TOTAL" -gt 0 ]; then
        PCT=$(echo "scale=1; $COMPLETE * 100 / $TOTAL" | bc 2>/dev/null)

        echo "   Completed: $COMPLETE/$TOTAL ($PCT%)"
        echo "   In Progress: $IN_PROGRESS"
        echo "   Ready: $READY"

        # Progress bar
        FILLED=$(echo "scale=0; $COMPLETE * 30 / $TOTAL" | bc 2>/dev/null)
        EMPTY=$((30 - FILLED))
        BAR=$(printf '█%.0s' $(seq 1 $FILLED))$(printf '░%.0s' $(seq 1 $EMPTY))
        echo "   [$BAR] $PCT%"
    else
        echo "   ⚠️  Could not calculate progress"
    fi
else
    echo "   ⚠️  jq not installed, cannot check progress"
fi
echo ""

# Recent logs
echo "📜 Recent Activity:"
if [ -f "logs/docker_spawn_daemon.log" ]; then
    echo "   Last 3 spawn daemon log entries:"
    tail -3 logs/docker_spawn_daemon.log 2>/dev/null | sed 's/^/      /'
else
    echo "   ⚠️  No spawn daemon logs found"
fi
echo ""

echo "========================================================================"
echo "For detailed monitoring:"
echo "  journalctl --user -u pdr-docker-spawn -f"
echo "  journalctl --user -u pdr-health-monitor -f"
echo "========================================================================"
