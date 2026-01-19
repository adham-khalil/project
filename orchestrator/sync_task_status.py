#!/usr/bin/env python3
"""
GitHub Task Status Synchronization Utility

Syncs task status in tasks.json with actual GitHub PR state to prevent
agents from wasting cycles on tasks with already-merged or closed PRs.
"""

import json
import re
import subprocess
import sys
from pathlib import Path
from datetime import datetime

# Add orchestrator to path
sys.path.insert(0, str(Path(__file__).parent))
from coordinator import TaskCoordinator


def sync_task_status_with_github(repo: str = "adham-khalil/pdr-agentic") -> list[str]:
    """Sync task status based on actual GitHub PR state.

    Args:
        repo: GitHub repository in format "owner/repo"

    Returns:
        List of update messages describing what was synced
    """

    updates = []

    try:
        # 1. Get all PRs from GitHub
        result = subprocess.run(
            ["gh", "pr", "list", "--repo", repo,
             "--state", "all", "--limit", "200",
             "--json", "number,title,state,url"],
            capture_output=True, text=True, timeout=30
        )

        if result.returncode != 0:
            return [f"❌ Failed to fetch PRs: {result.stderr}"]

        prs = json.loads(result.stdout)

        # 2. Build PR lookup by task number (extract from title)
        pr_lookup = {}
        for pr in prs:
            # Match pattern like "ARCH-005:" or "BE-001:" at start of title
            match = re.match(r'^([A-Z]+-\d+):', pr['title'])
            if match:
                task_num = match.group(1)
                pr_lookup[task_num] = pr

        # 3. Load tasks
        coord = TaskCoordinator()

        # 4. Sync each task
        for task in coord.tasks:
            task_num = task['task_number']
            current_status = task.get('status', '').lower()

            # Skip if already complete
            if current_status == 'complete':
                continue

            # Check if PR exists on GitHub
            if task_num in pr_lookup:
                pr = pr_lookup[task_num]
                pr_state = pr['state']
                pr_url = pr['url']

                # Update based on PR state
                if pr_state == 'MERGED':
                    if current_status != 'complete':
                        coord.update_task(task_num, {
                            'status': 'complete',
                            'pr_url': pr_url
                        })
                        updates.append(f"✅ {task_num}: {current_status} → complete (PR merged)")

                elif pr_state == 'CLOSED':
                    if current_status != 'failed':
                        coord.update_task(task_num, {
                            'status': 'failed',
                            'pr_url': pr_url,
                            'error_message': 'PR closed without merge'
                        })
                        updates.append(f"❌ {task_num}: {current_status} → failed (PR closed)")

                elif pr_state == 'OPEN':
                    # Ensure pr_url is set for open PRs
                    if not task.get('pr_url'):
                        coord.update_task(task_num, {'pr_url': pr_url})
                        updates.append(f"🔗 {task_num}: Added PR URL {pr_url}")

        if not updates:
            updates.append("✨ All tasks in sync with GitHub")

        return updates

    except subprocess.TimeoutExpired:
        return ["❌ GitHub API timeout - sync aborted"]
    except json.JSONDecodeError as e:
        return [f"❌ Failed to parse GitHub response: {e}"]
    except Exception as e:
        return [f"❌ Sync failed: {e}"]


def main():
    """CLI entry point for manual testing."""
    print(f"🔄 Syncing task status with GitHub PRs...")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("-" * 70)

    updates = sync_task_status_with_github()

    for update in updates:
        print(f"  {update}")

    print("-" * 70)
    print(f"✅ Sync complete - {len(updates)} update(s)")


if __name__ == "__main__":
    main()
