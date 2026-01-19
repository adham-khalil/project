#!/bin/bash
# Auto-merge daemon - continuously merges PRs as they're created
# This runs in the background and checks for PRs every 5 minutes

set -e

LOG_DIR="/home/adham/pdr-agentic/logs"
LOG_FILE="$LOG_DIR/auto_merge_daemon.log"

# Create logs directory if it doesn't exist
mkdir -p "$LOG_DIR"

# Function to log with timestamp
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

log "🚀 Auto-merge daemon starting..."
log "   Check interval: 5 minutes"
log "   Log file: $LOG_FILE"

# Main loop
while true; do
    log "🔍 Checking for PRs to merge..."

    cd /home/adham/pdr-agentic

    # Get open PRs
    OPEN_PRS=$(gh pr list --state open --json number,title,mergeable 2>/dev/null || echo "[]")
    PR_COUNT=$(echo "$OPEN_PRS" | jq 'length' 2>/dev/null || echo 0)

    if [ "$PR_COUNT" -gt 0 ]; then
        log "   Found $PR_COUNT open PR(s)"

        # Merge each mergeable PR
        echo "$OPEN_PRS" | jq -c '.[]' | while IFS= read -r pr; do
            PR_NUM=$(echo "$pr" | jq -r '.number')
            PR_TITLE=$(echo "$pr" | jq -r '.title')
            MERGEABLE=$(echo "$pr" | jq -r '.mergeable')

            if [ "$MERGEABLE" == "MERGEABLE" ]; then
                log "   ✅ Merging PR #$PR_NUM: $PR_TITLE"

                if gh pr merge "$PR_NUM" --squash --delete-branch 2>&1 | tee -a "$LOG_FILE"; then
                    log "      Successfully merged PR #$PR_NUM"

                    # Update task status
                    python3 << 'EOF' 2>&1 | tee -a "$LOG_FILE"
import json
try:
    tasks = json.load(open("orchestrator/state/tasks.json"))
    for task in tasks:
        if task.get("status") == "in_review":
            task["status"] = "complete"
    with open("orchestrator/state/tasks.json", "w") as f:
        json.dump(tasks, f, indent=2, default=str)
    print("      Task statuses updated")
except Exception as e:
    print(f"      Error updating tasks: {e}")
EOF
                else
                    log "      ⚠️  Failed to merge PR #$PR_NUM"
                fi
            else
                log "   ⏸️  PR #$PR_NUM not mergeable yet (status: $MERGEABLE)"
            fi
        done
    else
        log "   No open PRs found"
    fi

    log "   Sleeping 5 minutes..."
    sleep 300  # 5 minutes
done
