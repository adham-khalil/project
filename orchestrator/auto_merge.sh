#!/bin/bash
# Auto-merge PRs that are ready
# Usage: ./orchestrator/auto_merge.sh [--dry-run]

set -e

cd /home/adham/pdr-agentic

DRY_RUN=false
if [[ "$1" == "--dry-run" ]]; then
    DRY_RUN=true
    echo "🔍 DRY RUN MODE - No PRs will be merged"
fi

echo "=================================="
echo "🔄 AUTO-MERGE OPEN PRS"
echo "=================================="
echo ""

# Get open PRs
OPEN_PRS=$(gh pr list --state open --json number,title,state --jq '.[] | @json')

if [[ -z "$OPEN_PRS" ]]; then
    echo "✅ No open PRs to merge"
    exit 0
fi

echo "Found open PRs:"
echo "$OPEN_PRS" | jq -r '"  PR #\(.number): \(.title)"'
echo ""

# Merge each PR
echo "$OPEN_PRS" | while IFS= read -r pr_json; do
    PR_NUM=$(echo "$pr_json" | jq -r '.number')
    PR_TITLE=$(echo "$pr_json" | jq -r '.title')

    echo "Processing PR #$PR_NUM: $PR_TITLE"

    # Check if PR is mergeable
    MERGEABLE=$(gh pr view "$PR_NUM" --json mergeable --jq '.mergeable')

    if [[ "$MERGEABLE" == "MERGEABLE" ]]; then
        if [[ "$DRY_RUN" == true ]]; then
            echo "   [DRY RUN] Would merge PR #$PR_NUM"
        else
            echo "   ✅ Merging PR #$PR_NUM..."
            gh pr merge "$PR_NUM" --squash --delete-branch || echo "   ⚠️  Failed to merge PR #$PR_NUM"
        fi
    else
        echo "   ⚠️  PR #$PR_NUM is not mergeable (status: $MERGEABLE)"
    fi
    echo ""
done

# Update task statuses
if [[ "$DRY_RUN" == false ]]; then
    echo "📝 Updating task statuses..."
    python3 << 'EOF'
import json
tasks = json.load(open("orchestrator/state/tasks.json"))
for task in tasks:
    if task.get("status") == "in_review":
        task["status"] = "complete"
with open("orchestrator/state/tasks.json", "w") as f:
    json.dump(tasks, f, indent=2, default=str)
print("   ✅ Task statuses updated")
EOF
fi

echo ""
echo "=================================="
echo "✅ Auto-merge complete"
echo "=================================="
echo ""
echo "Next: python orchestrator/status_dashboard.py"
