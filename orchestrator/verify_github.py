"""Verify agents are actively using GitHub.

This script checks:
1. Remote branches pushed by agents
2. Pull requests created
3. Recent commits on GitHub
4. Agent progress in completing GitHub workflow
"""

import subprocess
import json
from datetime import datetime
from pathlib import Path


def run_command(cmd: list) -> tuple[bool, str]:
    """Run a command and return success status and output."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=10,
            cwd=str(Path(__file__).parent.parent.resolve())
        )
        return result.returncode == 0, result.stdout.strip()
    except Exception as e:
        return False, str(e)


def check_remote_branches():
    """Check branches on GitHub."""
    print("\n🌿 Remote Branches on GitHub:")
    print("-" * 60)

    success, output = run_command(["git", "fetch", "origin"])
    if not success:
        print(f"   ❌ Error fetching: {output}")
        return

    success, output = run_command(["git", "branch", "-r"])
    if success:
        branches = [b.strip() for b in output.split("\n") if b.strip()]
        for branch in branches:
            print(f"   ✅ {branch}")
    else:
        print(f"   ❌ Error: {output}")


def check_pull_requests():
    """Check PRs on GitHub."""
    print("\n📋 Pull Requests on GitHub:")
    print("-" * 60)

    success, output = run_command(["gh", "pr", "list", "--state", "all", "--json", "number,title,state,author,createdAt"])
    if success and output:
        try:
            prs = json.loads(output)
            if prs:
                for pr in prs:
                    state_emoji = "✅" if pr["state"] == "MERGED" else "🔄" if pr["state"] == "OPEN" else "❌"
                    print(f"   {state_emoji} PR #{pr['number']}: {pr['title']}")
                    print(f"      Author: {pr['author']['login']}, State: {pr['state']}")
            else:
                print("   ⚠️  No pull requests found")
        except json.JSONDecodeError:
            print(f"   ⚠️  No PRs or error parsing: {output}")
    else:
        print("   ⚠️  No pull requests found or gh CLI not working")


def check_recent_commits():
    """Check recent commits on GitHub."""
    print("\n📝 Recent Commits on GitHub:")
    print("-" * 60)

    success, output = run_command([
        "gh", "api", "repos/adham-khalil/pdr-agentic/commits",
        "--jq", '.[] | "\\(.sha[:7]) \\(.commit.message | split(\"\\n\")[0]) - \\(.commit.author.date)"'
    ])

    if success and output:
        commits = output.split("\n")[:5]
        for commit in commits:
            if commit.strip():
                print(f"   ✅ {commit}")
    else:
        print(f"   ⚠️  Could not fetch commits")


def check_local_branches():
    """Check local feature branches."""
    print("\n🔧 Local Feature Branches:")
    print("-" * 60)

    success, output = run_command(["git", "branch", "--list", "feature/*"])
    if success and output:
        branches = [b.strip().replace("* ", "") for b in output.split("\n") if b.strip()]
        for branch in branches:
            # Check if branch has remote
            success2, output2 = run_command(["git", "config", f"branch.{branch}.remote"])
            has_remote = success2 and output2

            # Check if pushed
            if has_remote:
                success3, output3 = run_command([
                    "git", "rev-list", f"{branch}...origin/{branch}", "--count"
                ])
                unpushed = "0"
                if success3 and output3:
                    unpushed = output3.split("\n")[0] if output3 else "0"

                status = "✅ Pushed" if unpushed == "0" else f"⚠️  {unpushed} commits not pushed"
            else:
                status = "❌ Not pushed (no remote tracking)"

            print(f"   {branch}: {status}")
    else:
        print("   No local feature branches")


def check_task_status():
    """Check task completion status."""
    print("\n📊 Task Completion Status:")
    print("-" * 60)

    tasks_file = Path(__file__).parent.parent.resolve() / "orchestrator" / "state" / "tasks.json"
    if tasks_file.exists():
        with open(tasks_file) as f:
            tasks = json.load(f)

        in_progress = [t for t in tasks if t.get("status") == "in_progress"]
        in_review = [t for t in tasks if t.get("status") == "in_review"]

        print(f"   🔄 In Progress: {len(in_progress)}")
        for task in in_progress[:5]:
            print(f"      - {task['task_number']}: {task['title'][:50]}")

        print(f"   👀 In Review: {len(in_review)}")
        for task in in_review[:5]:
            print(f"      - {task['task_number']}: {task['title'][:50]}")
            if "pr_url" in task.get("metadata", {}):
                print(f"        PR: {task['metadata']['pr_url']}")


def main():
    """Run all checks."""
    print("\n" + "=" * 80)
    print("🔍 GITHUB INTEGRATION VERIFICATION")
    print("=" * 80)
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    check_task_status()
    check_local_branches()
    check_remote_branches()
    check_pull_requests()
    check_recent_commits()

    print("\n" + "=" * 80)
    print("\n💡 Tips:")
    print("   - Local branches should be pushed to remote")
    print("   - Each feature branch should have a PR")
    print("   - Check agent output files for push/PR errors")
    print("   - Agents may still be working - check again in a few minutes")
    print()


if __name__ == "__main__":
    main()
