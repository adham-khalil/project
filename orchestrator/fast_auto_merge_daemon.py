#!/usr/bin/env python3
"""
Fast Auto-Merge Daemon
Merges PRs every 30 seconds to prevent conflict accumulation.
Includes automatic conflict resolution via rebase.
"""

import json
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional

# Configure paths
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
CHECK_INTERVAL = 30  # seconds (much faster than old 5-minute interval)


def log(message: str):
    """Log message with timestamp."""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{timestamp}] {message}")
    sys.stdout.flush()


def run_cmd(cmd: List[str], cwd: Optional[Path] = None) -> tuple[bool, str]:
    """Run command and return success status and output."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=cwd or PROJECT_ROOT
        )
        return result.returncode == 0, result.stdout + result.stderr
    except Exception as e:
        return False, str(e)


def get_open_prs() -> List[Dict]:
    """Get list of open PRs."""
    success, output = run_cmd([
        "gh", "pr", "list",
        "--state", "open",
        "--json", "number,title,mergeable,headRefName"
    ])

    if not success:
        log(f"   ⚠️  Failed to fetch PRs: {output}")
        return []

    try:
        return json.loads(output)
    except json.JSONDecodeError:
        return []


def try_rebase_pr(pr_number: int, branch: str) -> bool:
    """Attempt to rebase PR branch to resolve conflicts."""
    log(f"   🔄 Attempting to rebase PR #{pr_number} (branch: {branch})")

    # Fetch latest
    success, _ = run_cmd(["git", "fetch", "origin"])
    if not success:
        log(f"      ❌ Failed to fetch")
        return False

    # Checkout PR branch
    success, _ = run_cmd(["git", "checkout", branch])
    if not success:
        log(f"      ❌ Failed to checkout {branch}")
        run_cmd(["git", "checkout", "develop"])  # Return to develop
        return False

    # Rebase onto develop
    success, output = run_cmd(["git", "rebase", "origin/develop"])
    if not success:
        log(f"      ❌ Rebase failed - conflicts cannot be auto-resolved")
        # Abort rebase
        run_cmd(["git", "rebase", "--abort"])
        run_cmd(["git", "checkout", "develop"])
        return False

    # Push rebased branch
    success, _ = run_cmd(["git", "push", "--force-with-lease", "origin", branch])
    if not success:
        log(f"      ❌ Failed to push rebased branch")
        run_cmd(["git", "checkout", "develop"])
        return False

    # Return to develop
    run_cmd(["git", "checkout", "develop"])

    log(f"      ✅ Successfully rebased PR #{pr_number}")
    return True


def merge_pr(pr_number: int) -> bool:
    """Merge a PR."""
    log(f"   ✅ Merging PR #{pr_number}")

    success, output = run_cmd([
        "gh", "pr", "merge", str(pr_number),
        "--squash", "--delete-branch"
    ])

    if success:
        log(f"      ✅ Successfully merged PR #{pr_number}")
        return True
    else:
        log(f"      ❌ Failed to merge: {output.strip()[:100]}")
        return False


def update_task_statuses():
    """Update tasks from in_review to complete."""
    try:
        sys.path.insert(0, str(PROJECT_ROOT / "orchestrator"))
        from coordinator import TaskCoordinator

        coord = TaskCoordinator()
        updated = 0

        for task in coord.tasks:
            if task.get("status") == "in_review":
                coord.update_task(task["task_number"], {"status": "complete"})
                updated += 1

        if updated > 0:
            log(f"   📝 Updated {updated} task(s) to complete")
    except Exception as e:
        log(f"   ⚠️  Failed to update tasks: {e}")


def main():
    """Main daemon loop."""
    log("======================================================================")
    log("🚀 FAST AUTO-MERGE DAEMON - Starting")
    log("======================================================================")
    log(f"   Check interval: {CHECK_INTERVAL}s")
    log(f"   Features: Auto-rebase, conflict resolution")
    log("")

    while True:
        try:
            log("======================================================================")
            log(f"🔍 MERGE CHECK - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            log("======================================================================")

            # Get open PRs
            prs = get_open_prs()

            if not prs:
                log("   ✅ No open PRs")
            else:
                log(f"   Found {len(prs)} open PR(s)")

                merged_count = 0
                rebased_count = 0
                conflict_count = 0

                for pr in prs:
                    pr_num = pr["number"]
                    pr_title = pr["title"]
                    mergeable = pr.get("mergeable", "UNKNOWN")
                    branch = pr.get("headRefName", "")

                    log(f"   📝 PR #{pr_num}: {pr_title}")
                    log(f"      Status: {mergeable}")

                    if mergeable == "MERGEABLE":
                        # PR is ready to merge
                        if merge_pr(pr_num):
                            merged_count += 1

                    elif mergeable == "CONFLICTING":
                        # Try to rebase to resolve conflicts
                        log(f"      ⚠️  Conflicts detected")
                        if try_rebase_pr(pr_num, branch):
                            rebased_count += 1
                            # Wait a moment for GitHub to update mergeable status
                            time.sleep(5)
                            # Try to merge again
                            if merge_pr(pr_num):
                                merged_count += 1
                        else:
                            conflict_count += 1

                    else:
                        log(f"      ℹ️  Status: {mergeable} (waiting)")

                # Summary
                log("")
                log(f"   📊 Summary:")
                log(f"      ✅ Merged: {merged_count}")
                log(f"      🔄 Rebased: {rebased_count}")
                log(f"      ⚠️  Conflicts remaining: {conflict_count}")

                # Update task statuses if any PRs were merged
                if merged_count > 0:
                    update_task_statuses()

            log("")
            log(f"   ⏰ Next check in {CHECK_INTERVAL} seconds")
            log("======================================================================")
            log("")

            time.sleep(CHECK_INTERVAL)

        except KeyboardInterrupt:
            log("\n⏹️  Daemon stopped by user")
            break
        except Exception as e:
            log(f"❌ Error in merge cycle: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    main()
