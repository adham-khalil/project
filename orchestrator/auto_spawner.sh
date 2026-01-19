#!/bin/bash
# Automated agent spawner - continuously spawns agents until all work is done
# This script runs indefinitely and spawns agents based on what needs to be built

set -e

LOG_DIR="/home/adham/pdr-agentic/logs"
LOG_FILE="$LOG_DIR/auto_spawner.log"
WORK_DIR="/home/adham/pdr-agentic"
CHECK_INTERVAL=180  # 3 minutes between checks

# Create logs directory
mkdir -p "$LOG_DIR"

# Function to log with timestamp
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# Function to count active agents
count_agents() {
    ls -1 /tmp/claude/-home-adham-pdr-agentic/tasks/*.output 2>/dev/null | wc -l || echo "0"
}

# Function to check if there's work to be done
has_pending_work() {
    # Check if there are open PRs that need review
    OPEN_PRS=$(gh pr list --state open --json number 2>/dev/null | jq 'length' 2>/dev/null || echo "0")

    # Check merged PR count - if less than estimated total, there's more work
    MERGED_PRS=$(gh pr list --state merged --json number 2>/dev/null | jq 'length' 2>/dev/null || echo "0")

    # Heuristic: if we have less than 50 merged PRs, there's likely more work
    if [ "$MERGED_PRS" -lt 50 ]; then
        return 0  # Has work
    fi

    return 1  # No work
}

log "🚀 Auto-spawner starting..."
log "   Check interval: $CHECK_INTERVAL seconds"
log "   Working directory: $WORK_DIR"
log "   Log file: $LOG_FILE"

cd "$WORK_DIR"

# Main loop
while true; do
    log "🔍 Checking system status..."

    # Count active agents
    ACTIVE_AGENTS=$(count_agents)
    log "   Active agents: $ACTIVE_AGENTS"

    # Check for pending work
    if has_pending_work; then
        log "   ✅ Pending work detected"

        # Max concurrent agents
        MAX_AGENTS=5

        if [ "$ACTIVE_AGENTS" -lt "$MAX_AGENTS" ]; then
            SLOTS_AVAILABLE=$((MAX_AGENTS - ACTIVE_AGENTS))
            log "   📊 Agent slots available: $SLOTS_AVAILABLE"

            # Check merged PRs to determine next tasks
            MERGED_COUNT=$(gh pr list --state merged --json number 2>/dev/null | jq 'length' 2>/dev/null || echo "0")

            log "   💡 Current progress: $MERGED_COUNT PRs merged"
            log "   🎯 Next phase: Spawning implementation agents"

            # Spawn new agents based on current phase
            # This would call Claude Code with specific task prompts
            # For now, just log that we would spawn
            log "   ⚠️  Auto-spawning requires Claude Code CLI integration"
            log "   💡 To enable: run 'python orchestrator/spawn_next_agents.py'"

        else
            log "   ⏸️  Max agents ($MAX_AGENTS) already running"
        fi
    else
        log "   ✅ No pending work detected - system may be complete"
    fi

    # Check if all PRs merged and no agents running
    OPEN_PRS=$(gh pr list --state open --json number 2>/dev/null | jq 'length' 2>/dev/null || echo "0")
    if [ "$OPEN_PRS" -eq 0 ] && [ "$ACTIVE_AGENTS" -eq 0 ]; then
        MERGED=$(gh pr list --state merged --json number 2>/dev/null | jq 'length' 2>/dev/null || echo "0")
        if [ "$MERGED" -ge 20 ]; then
            log "   🎉 System appears complete! $MERGED PRs merged, no open PRs, no active agents"
            log "   💡 Run status check: python orchestrator/status_dashboard.py"
        fi
    fi

    log "   😴 Sleeping $CHECK_INTERVAL seconds..."
    sleep $CHECK_INTERVAL
done
