#!/bin/bash
# Resolve All PR Conflicts
# Closes conflicting PRs and allows agents to recreate them fresh

set -e

cd /home/adham/pdr-agentic

echo "========================================================================"
echo "🔧 PR Conflict Resolution"
echo "========================================================================"
echo ""

# Get conflicting PRs
CONFLICTING_PRS=$(gh pr list --state open --json number,title,mergeable --jq '.[] | select(.mergeable == "CONFLICTING") | @json')

if [ -z "$CONFLICTING_PRS" ]; then
    echo "✅ No conflicting PRs found!"
    exit 0
fi

echo "Found conflicting PRs:"
echo "$CONFLICTING_PRS" | jq -r '"  PR #\(.number): \(.title)"'
echo ""

# Count PRs
PR_COUNT=$(echo "$CONFLICTING_PRS" | wc -l)
echo "Total conflicting PRs: $PR_COUNT"
echo ""

echo "Options:"
echo "  1. Close all conflicting PRs (agents will recreate them)"
echo "  2. Try to auto-rebase all PRs"
echo "  3. Cancel"
echo ""

read -p "Choose option [1-3]: " OPTION

case $OPTION in
    1)
        echo ""
        echo "🗑️  Closing conflicting PRs..."
        echo ""

        # Close each PR and reset task to created
        echo "$CONFLICTING_PRS" | while IFS= read -r pr_json; do
            PR_NUM=$(echo "$pr_json" | jq -r '.number')
            PR_TITLE=$(echo "$pr_json" | jq -r '.title')

            echo "Closing PR #$PR_NUM: $PR_TITLE"

            # Close PR
            gh pr close "$PR_NUM" --comment "Closing due to conflicts. Will be recreated automatically." || echo "  ⚠️  Failed to close"

            # Extract task number from title (e.g., "BE-002: Title" -> "BE-002")
            TASK_NUM=$(echo "$PR_TITLE" | grep -oE '^[A-Z]+-[0-9]+' || echo "")

            if [ -n "$TASK_NUM" ]; then
                echo "  Resetting task $TASK_NUM to created status"
                python3 << EOF
import sys
sys.path.insert(0, 'orchestrator')
from coordinator import TaskCoordinator
try:
    coord = TaskCoordinator()
    coord.update_task('$TASK_NUM', {'status': 'created', 'error_message': 'PR had conflicts - recreating'})
    print('    ✅ Task reset')
except Exception as e:
    print(f'    ⚠️  Failed to reset task: {e}')
EOF
            fi
            echo ""
        done

        echo "✅ Conflicting PRs closed and tasks reset"
        echo ""
        echo "Next: Agents will automatically recreate PRs from fresh branches"
        ;;

    2)
        echo ""
        echo "🔄 Attempting to rebase PRs..."
        echo ""

        # Save current branch
        ORIGINAL_BRANCH=$(git branch --show-current)

        # Fetch latest
        git fetch origin

        # Try to rebase each PR
        echo "$CONFLICTING_PRS" | while IFS= read -r pr_json; do
            PR_NUM=$(echo "$pr_json" | jq -r '.number')
            PR_TITLE=$(echo "$pr_json" | jq -r '.title')

            echo "Rebasing PR #$PR_NUM: $PR_TITLE"

            # Get PR branch
            BRANCH=$(gh pr view "$PR_NUM" --json headRefName --jq '.headRefName')

            if [ -z "$BRANCH" ]; then
                echo "  ⚠️  Could not get branch name"
                continue
            fi

            # Checkout branch
            if ! git checkout "$BRANCH" 2>/dev/null; then
                echo "  ⚠️  Could not checkout branch $BRANCH"
                continue
            fi

            # Try to rebase
            if git rebase origin/develop; then
                echo "  ✅ Rebase successful"

                # Push rebased branch
                if git push --force-with-lease origin "$BRANCH"; then
                    echo "  ✅ Branch updated"
                else
                    echo "  ⚠️  Failed to push"
                fi
            else
                echo "  ❌ Rebase failed - conflicts require manual resolution"
                git rebase --abort
            fi

            # Return to original branch
            git checkout "$ORIGINAL_BRANCH" 2>/dev/null || git checkout develop

            echo ""
        done

        # Return to original branch
        git checkout "$ORIGINAL_BRANCH" 2>/dev/null || git checkout develop

        echo "✅ Rebase attempts complete"
        echo ""
        echo "Check PRs to see which ones were successfully rebased"
        ;;

    3)
        echo "❌ Cancelled"
        exit 0
        ;;

    *)
        echo "❌ Invalid option"
        exit 1
        ;;
esac

echo ""
echo "========================================================================"
echo "For monitoring:"
echo "  gh pr list"
echo "  ./orchestrator/quick_health.sh"
echo "========================================================================"
