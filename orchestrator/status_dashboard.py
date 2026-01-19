#!/usr/bin/env python3
"""Standalone status dashboard - monitors agents without needing Claude Code.

Usage:
    python orchestrator/status_dashboard.py           # One-time check
    python orchestrator/status_dashboard.py --watch   # Continuous monitoring
    python orchestrator/status_dashboard.py --json    # JSON output
"""

import json
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional


def run_cmd(cmd: str, timeout: int = 5) -> str:
    """Run shell command and return output."""
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd="/home/adham/pdr-agentic"
        )
        return result.stdout.strip()
    except:
        return ""


def calculate_eta(tasks: List[Dict]) -> Dict:
    """Calculate estimated time to completion."""
    completed_tasks = [t for t in tasks if t.get("status") == "complete"]
    total_tasks = len(tasks)
    remaining_tasks = total_tasks - len(completed_tasks)

    # Get timestamps from git commits to calculate velocity
    try:
        # Get first and last commit timestamps
        first_commit = run_cmd("git log --reverse --format=%ct --max-count=1")
        last_commit = run_cmd("git log --format=%ct --max-count=1")

        if first_commit and last_commit:
            start_time = int(first_commit)
            current_time = int(last_commit)
            elapsed_hours = (current_time - start_time) / 3600

            if len(completed_tasks) > 0 and elapsed_hours > 0:
                # Calculate velocity (tasks per hour)
                velocity = len(completed_tasks) / elapsed_hours

                # Estimate remaining time
                # Account for parallel execution (assume 5 parallel agents)
                parallel_capacity = 5
                remaining_hours = remaining_tasks / (velocity * parallel_capacity) if velocity > 0 else 0

                # Format ETA
                if remaining_hours < 1:
                    eta_str = f"{int(remaining_hours * 60)} minutes"
                elif remaining_hours < 24:
                    eta_str = f"{remaining_hours:.1f} hours"
                else:
                    days = remaining_hours / 24
                    eta_str = f"{days:.1f} days"

                return {
                    "remaining_tasks": remaining_tasks,
                    "velocity": round(velocity, 2),
                    "elapsed_hours": round(elapsed_hours, 2),
                    "remaining_hours": round(remaining_hours, 2),
                    "eta_string": eta_str,
                    "estimated_completion": datetime.fromtimestamp(current_time + (remaining_hours * 3600)).strftime("%Y-%m-%d %H:%M")
                }
    except:
        pass

    # Fallback estimation based on typical task duration
    # Assume average task takes 20-30 minutes, with 5 parallel agents
    avg_task_minutes = 25
    parallel_capacity = 5
    remaining_minutes = (remaining_tasks / parallel_capacity) * avg_task_minutes

    if remaining_minutes < 60:
        eta_str = f"~{int(remaining_minutes)} minutes"
    elif remaining_minutes < 1440:
        eta_str = f"~{remaining_minutes/60:.1f} hours"
    else:
        eta_str = f"~{remaining_minutes/1440:.1f} days"

    return {
        "remaining_tasks": remaining_tasks,
        "velocity": None,
        "elapsed_hours": None,
        "remaining_hours": round(remaining_minutes / 60, 2),
        "eta_string": eta_str,
        "estimated_completion": "Based on typical task duration"
    }


def get_task_status() -> Dict:
    """Get task status from GitHub PRs and commits."""
    # Use GitHub PRs as source of truth
    pr_json = run_cmd("gh pr list --json number,title,state --state all")
    prs = []
    if pr_json:
        try:
            prs = json.loads(pr_json)
        except:
            pass

    # Count merged (completed) vs open (in progress)
    merged = len([pr for pr in prs if pr.get('state') == 'MERGED'])
    open_prs = len([pr for pr in prs if pr.get('state') == 'OPEN'])
    closed = len([pr for pr in prs if pr.get('state') == 'CLOSED'])
    total_prs = len(prs)

    # Estimate total tasks based on PRD (rough estimate: 50-100 tasks)
    # Use merged PRs to estimate progress
    estimated_total = max(50, merged * 10)  # Rough heuristic

    return {
        "total": estimated_total,
        "completed": merged,
        "in_review": open_prs,
        "in_progress": 0,  # Will be calculated from active agents
        "ready": 0,
        "completion_pct": round((merged / estimated_total * 100), 1) if estimated_total > 0 else 0,
        "in_review_tasks": [],
        "eta": {
            "remaining_tasks": estimated_total - merged,
            "velocity": None,
            "elapsed_hours": None,
            "remaining_hours": None,
            "eta_string": "Based on current progress",
            "estimated_completion": "TBD"
        },
        "total_prs": total_prs,
        "merged_prs": merged,
        "open_prs": open_prs,
        "closed_prs": closed
    }


def count_active_agents() -> int:
    """Count active agent output files."""
    output_dir = Path("/tmp/claude/-home-adham-pdr-agentic/tasks")
    if not output_dir.exists():
        return 0
    return len(list(output_dir.glob("*.output")))


def get_github_prs() -> List[Dict]:
    """Get GitHub PRs."""
    pr_json = run_cmd("gh pr list --json number,title,state,createdAt --state all")
    if not pr_json:
        return []
    try:
        return json.loads(pr_json)
    except:
        return []


def get_recent_commits(limit: int = 5) -> List[str]:
    """Get recent commits."""
    commits = run_cmd(f"git log --oneline -n {limit}")
    return commits.split('\n') if commits else []


def print_dashboard(json_output: bool = False):
    """Print status dashboard."""
    status = get_task_status()
    active_agents = count_active_agents()
    prs = get_github_prs()
    commits = get_recent_commits()

    if json_output:
        print(json.dumps({
            "timestamp": datetime.now().isoformat(),
            "tasks": status,
            "active_agents": active_agents,
            "prs": prs,
            "commits": commits
        }, indent=2))
        return

    # Terminal dashboard
    print("\n" + "=" * 80)
    print(f"📊 PDR AGENTIC PROJECT STATUS - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80)

    # Progress
    print(f"\n📈 Overall Progress: {status['completion_pct']}%")
    print(f"   Total Tasks: {status['total']}")
    print(f"   ✅ Completed: {status['completed']}")
    print(f"   👀 In Review: {status['in_review']}")
    print(f"   🔄 In Progress: {status['in_progress']}")
    print(f"   📋 Ready: {status['ready']}")

    # ETA
    eta = status.get('eta', {})
    if eta:
        print(f"\n⏱️  Estimated Time to Completion:")
        print(f"   Remaining Tasks: {eta.get('remaining_tasks', 0)}")
        if eta.get('velocity'):
            print(f"   Current Velocity: {eta.get('velocity', 0)} tasks/hour")
            print(f"   Time Elapsed: {eta.get('elapsed_hours', 0)} hours")
        print(f"   Estimated Remaining: {eta.get('eta_string', 'Calculating...')}")
        if eta.get('estimated_completion') and eta.get('velocity'):
            print(f"   Estimated Completion: {eta.get('estimated_completion')}")

    # Active agents
    print(f"\n🤖 Active Agents: {active_agents}")
    if active_agents > 0:
        print(f"   {active_agents} agent(s) currently working in background")

    # PRs
    open_prs = [pr for pr in prs if pr.get("state") == "OPEN"]
    merged_prs = [pr for pr in prs if pr.get("state") == "MERGED"]

    print(f"\n📋 Pull Requests:")
    print(f"   Open: {len(open_prs)}")
    print(f"   Merged: {len(merged_prs)}")
    print(f"   Total: {len(prs)}")

    if open_prs:
        print(f"\n   🔓 Open PRs:")
        for pr in open_prs[:5]:
            print(f"      PR #{pr['number']}: {pr['title'][:60]}")

    # Tasks in review
    if status['in_review_tasks']:
        print(f"\n👀 Tasks In Review:")
        for task in status['in_review_tasks'][:5]:
            task_num = task.get('task_number', 'N/A')
            title = task.get('title', 'No title')[:50]
            pr_url = task.get('metadata', {}).get('pr_url', '')
            pr_num = pr_url.split('/')[-1] if pr_url else 'N/A'
            print(f"      {task_num}: {title}")
            if pr_url:
                print(f"         PR #{pr_num}: {pr_url}")

    # Recent commits
    if commits:
        print(f"\n📝 Recent Commits:")
        for commit in commits[:3]:
            print(f"   {commit}")

    # Next steps
    print(f"\n💡 Next Steps:")
    if open_prs:
        print(f"   → Review and merge {len(open_prs)} open PR(s)")
    if active_agents > 0:
        print(f"   → Wait for {active_agents} active agent(s) to complete")
    if status['in_review'] > 0:
        print(f"   → {status['in_review']} task(s) waiting for PR merge")
    if status['ready'] > 0:
        print(f"   → {status['ready']} task(s) ready to spawn")

    print("\n" + "=" * 80)
    print(f"\n💡 Commands:")
    print(f"   View PR: gh pr view <number>")
    print(f"   Merge PR: gh pr merge <number> --squash")
    print(f"   List PRs: gh pr list")
    print(f"   Check tasks: python orchestrator/auto_orchestrator.py")
    print()


def watch_mode(interval: int = 10):
    """Continuous monitoring mode."""
    print("🔄 Starting continuous monitoring (Ctrl+C to stop)...")
    print(f"   Refresh interval: {interval} seconds\n")

    try:
        while True:
            # Clear screen
            subprocess.run(["clear"], check=False)
            print_dashboard()
            print(f"\n⏱️  Refreshing in {interval} seconds... (Ctrl+C to stop)")
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n\n⏸️  Monitoring stopped")


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="PDR Agentic Project Status Dashboard"
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Continuous monitoring mode"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=10,
        help="Refresh interval in seconds (default: 10)"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output in JSON format"
    )

    args = parser.parse_args()

    if args.watch:
        watch_mode(args.interval)
    else:
        print_dashboard(json_output=args.json)


if __name__ == "__main__":
    main()
