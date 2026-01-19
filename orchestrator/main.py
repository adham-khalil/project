"""Main orchestrator entry point.

This script coordinates the agentic team workflow when run from Claude Code.
"""

import sys
from pathlib import Path

# Configure paths
PROJECT_ROOT = Path(__file__).parent.parent.resolve()

# Add orchestrator to path
sys.path.insert(0, str(Path(__file__).parent))

from coordinator import TaskCoordinator
from agent_prompts import get_agent_prompt


def print_header():
    """Print header."""
    print("\n" + "=" * 70)
    print("🤖 AGENTIC SOFTWARE ENGINEERING TEAM ORCHESTRATOR")
    print("=" * 70)
    print("\nUsing Claude Code Task tool for agent spawning")
    print()


def check_initial_setup():
    """Check if initial setup is complete."""
    tasks_file = PROJECT_ROOT / "orchestrator" / "state" / "tasks.json"
    prd_file = PROJECT_ROOT / "PRD-Agentic.docx"

    if not prd_file.exists():
        print("❌ ERROR: PRD-Agentic.docx not found!")
        return False

    print("✅ PRD file found")
    return True


def main():
    """Main orchestrator workflow."""
    print_header()

    if not check_initial_setup():
        return

    coordinator = TaskCoordinator()

    # Check if PM has run
    if len(coordinator.tasks) == 0:
        print("📋 STEP 1: Initialize Project - Run PM Agent")
        print("-" * 70)
        print("\nNo tasks found. You need to run the PM agent first.")
        print("\n🔧 TO RUN PM AGENT IN CLAUDE CODE:")
        print("\nSpawn the PM agent using Task tool by telling Claude Code:")
        print()
        print('  "Spawn a PM agent using the Task tool (general-purpose) with the')
        print('   prompt from orchestrator/agent_prompts.py PM_AGENT_TASK_PROMPT"')
        print()
        print("Or simply say:")
        print('  "Run the PM agent to parse the PRD and create tasks"')
        print()
        print("The PM agent will:")
        print("  1. Read PRD-Agentic.docx")
        print("  2. Break down into ~50-100 tasks")
        print("  3. Save to orchestrator/state/tasks.json")
        print("  4. Assign tasks to agents")
        print()
        print("After PM completes, run this script again.")
        print()
        return

    # Show status
    print("📊 CURRENT PROJECT STATUS")
    print("-" * 70)
    coordinator.print_status()

    # Check completion
    summary = coordinator.get_status_summary()
    if summary["completion_percentage"] >= 100:
        print("\n🎉 PROJECT COMPLETE!")
        print("\nAll tasks have been completed by the agentic team.")
        return

    # Suggest next agents
    print("\n🚀 NEXT STEPS: Spawn Agents")
    print("-" * 70)

    suggestions = coordinator.suggest_next_agents()

    if not suggestions:
        print("\n⚠️  No ready tasks found.")
        print("\nPossible reasons:")
        print("  - All tasks are complete")
        print("  - Tasks are waiting on dependencies")
        print("  - Tasks are currently in progress")
        print("\nCheck task statuses and dependencies.")
        return

    print("\n🎯 RECOMMENDED AGENTS TO SPAWN (in order):\n")

    for i, sug in enumerate(suggestions[:5], 1):  # Top 5 recommendations
        agent_type = sug["agent_type"]
        task_number = sug["task_number"]
        title = sug["task_title"]
        priority = sug["priority"]

        print(f"{i}. {agent_type} Agent - {task_number}")
        print(f"   Task: {title}")
        print(f"   Priority: {priority.upper()}")
        print(f"   Complexity: {sug['complexity']}/10")
        print()

    print("\n📝 TO SPAWN AN AGENT IN CLAUDE CODE:")
    print("-" * 70)
    print()
    print("Tell Claude Code to spawn an agent. For example:")
    print()

    # Show example for first suggestion
    if suggestions:
        first = suggestions[0]
        agent_type = first["agent_type"]
        task_number = first["task_number"]

        print(f'  "Spawn a {agent_type} agent using the Task tool to work on {task_number}"')
        print()
        print("Or more specifically:")
        print()
        print(f'  "Use the Task tool with subagent_type=general-purpose and the prompt')
        print(f'   for {agent_type} agent from orchestrator/agent_prompts.py to complete')
        print(f'   task {task_number}"')

    print()
    print("\n💡 WORKFLOW:")
    print("-" * 70)
    print("1. Spawn agent via Claude Code Task tool")
    print("2. Agent reads its task from tasks.json")
    print("3. Agent creates feature branch")
    print("4. Agent implements the feature")
    print("5. Agent commits and pushes")
    print("6. Agent updates task status")
    print("7. Run this script again to see progress and next steps")
    print()
    print("\n📍 CURRENT WORKING DIRECTORY:")
    print(f"   {Path.cwd()}")
    print()
    print("=" * 70)
    print()


def show_agent_prompt(agent_type: str):
    """Show the prompt for an agent type.

    Args:
        agent_type: Agent type (PM, ARCH, BE, FE, QA, OPS)
    """
    prompt = get_agent_prompt(agent_type)
    print(f"\n{'=' * 70}")
    print(f"{agent_type} AGENT PROMPT")
    print('=' * 70)
    print()
    print(prompt)
    print()


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "--show-prompt":
        if len(sys.argv) > 2:
            show_agent_prompt(sys.argv[2].upper())
        else:
            print("Usage: python main.py --show-prompt <AGENT_TYPE>")
            print("Example: python main.py --show-prompt PM")
    else:
        main()
