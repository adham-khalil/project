"""Monitor running agents and their progress."""

import json
import time
from pathlib import Path
from datetime import datetime
import subprocess


def get_agent_outputs():
    """Get list of agent output files."""
    output_dir = Path("/tmp/claude/-home-adham-pdr-agentic/tasks")
    if not output_dir.exists():
        return []
    return list(output_dir.glob("*.output"))


def tail_file(filepath: Path, lines: int = 10) -> str:
    """Tail last N lines of a file."""
    try:
        result = subprocess.run(
            ["tail", "-n", str(lines), str(filepath)],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.stdout
    except Exception as e:
        return f"Error reading {filepath}: {e}"


def check_task_status():
    """Check current task status from tasks.json."""
    tasks_file = Path(__file__).parent.parent.resolve() / "orchestrator" / "state" / "tasks.json"
    if not tasks_file.exists():
        return {}

    with open(tasks_file) as f:
        tasks = json.load(f)

    status_counts = {}
    for task in tasks:
        status = task.get("status", "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1

    return status_counts


def check_recent_branches():
    """Check for recently created branches."""
    try:
        result = subprocess.run(
            ["git", "branch", "-a", "--sort=-committerdate"],
            capture_output=True,
            text=True,
            timeout=5,
            cwd=str(Path(__file__).parent.parent.resolve())
        )
        branches = result.stdout.strip().split("\n")[:10]
        return branches
    except Exception as e:
        return [f"Error: {e}"]


def check_recent_commits():
    """Check recent commits."""
    try:
        result = subprocess.run(
            ["git", "log", "--oneline", "--decorate", "-10"],
            capture_output=True,
            text=True,
            timeout=5,
            cwd=str(Path(__file__).parent.parent.resolve())
        )
        return result.stdout.strip().split("\n")
    except Exception as e:
        return [f"Error: {e}"]


def main():
    """Monitor agent activity."""
    print("\n" + "=" * 80)
    print("🔍 AGENT MONITORING DASHBOARD")
    print("=" * 80)
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Check running agents
    output_files = get_agent_outputs()
    print(f"\n📊 Running Agents: {len(output_files)}")

    if output_files:
        print("\n🤖 Agent Activity:")
        for output_file in output_files:
            agent_id = output_file.stem
            print(f"\n   Agent: {agent_id}")
            print(f"   Output: {output_file}")
            print("   Last 5 lines:")
            tail = tail_file(output_file, 5)
            for line in tail.strip().split("\n"):
                if line.strip():
                    print(f"      {line}")

    # Check task status
    print("\n📋 Task Status:")
    status_counts = check_task_status()
    for status, count in sorted(status_counts.items()):
        print(f"   {status}: {count}")

    # Check recent branches
    print("\n🌿 Recent Branches:")
    branches = check_recent_branches()
    for branch in branches[:5]:
        print(f"   {branch}")

    # Check recent commits
    print("\n📝 Recent Commits:")
    commits = check_recent_commits()
    for commit in commits[:5]:
        print(f"   {commit}")

    print("\n" + "=" * 80)
    print("\n💡 To see live updates, run: watch -n 5 python orchestrator/monitor_agents.py")
    print()


if __name__ == "__main__":
    main()
