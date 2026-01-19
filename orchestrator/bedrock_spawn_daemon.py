#!/usr/bin/env python3
"""
Bedrock Spawn Daemon - Uses boto3 directly instead of Claude Code CLI
Spawns agents that bypass the CLI's Bedrock incompatibility
"""

import json
import subprocess
import time
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict
import os

# Configure paths
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
LOG_FILE = PROJECT_ROOT / "logs" / "bedrock_spawn_daemon.log"
STATE_FILE = PROJECT_ROOT / "orchestrator" / "state" / "spawn_state.json"
TASKS_FILE = PROJECT_ROOT / "orchestrator" / "state" / "tasks.json"
VENV_PYTHON = PROJECT_ROOT / "orchestrator" / "venv" / "bin" / "python3"
AGENT_RUNNER = PROJECT_ROOT / "orchestrator" / "bedrock_agent_runner.py"

# Ensure log directory exists
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
STATE_FILE.parent.mkdir(parents=True, exist_ok=True)

# Configuration
MAX_CONCURRENT_AGENTS = 10  # Reduced from 15 to be conservative with Bedrock
CHECK_INTERVAL = 30  # Check every 30 seconds
TASK_TIMEOUT_HOURS = 4  # Revert tasks stuck in progress > 4 hours


def log(message: str):
    """Log message to file and stdout."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"[{timestamp}] {message}"
    print(log_line)
    with open(LOG_FILE, "a") as f:
        f.write(log_line + "\n")


def load_tasks() -> List[Dict]:
    """Load tasks from tasks.json."""
    try:
        with open(TASKS_FILE, "r") as f:
            return json.load(f)
    except Exception as e:
        log(f"❌ Error loading tasks.json: {e}")
        return []


def save_state(state: Dict):
    """Save spawn state."""
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(state, f, indent=2)
    except Exception as e:
        log(f"❌ Error saving state: {e}")


def load_state() -> Dict:
    """Load spawn state."""
    try:
        if STATE_FILE.exists():
            with open(STATE_FILE, "r") as f:
                return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        log(f"   ⚠️  Could not load state file: {e}")
    return {"spawned_tasks": [], "last_check": None, "last_stats": {}, "file_locks": {}}


def get_ready_tasks(tasks: List[Dict]) -> List[Dict]:
    """Get tasks that are ready to start."""
    task_map = {t["id"]: t for t in tasks}
    ready = []

    for task in tasks:
        status = task.get("status", "").lower()
        if status in ["assigned", "created"]:
            deps = task.get("dependencies", [])
            all_deps_met = all(
                task_map.get(dep, {}).get("status", "").lower() in ["completed", "complete"]
                for dep in deps
            )
            if all_deps_met:
                ready.append(task)

    # Sort by priority then complexity
    priority_map = {"high": 3, "medium": 2, "low": 1}
    ready.sort(
        key=lambda t: (
            priority_map.get(t.get("priority", "medium"), 2),
            -t.get("estimated_complexity", 5)
        ),
        reverse=True
    )

    return ready


def count_active_agents(tasks: List[Dict]) -> int:
    """Count agents currently working by checking actual running processes."""
    # Get actual running processes
    try:
        result = subprocess.run(['ps', 'aux'], capture_output=True, text=True, timeout=5)
        ps_output = result.stdout

        # Count actual bedrock agent processes (excluding defunct)
        count = 0
        for line in ps_output.split('\n'):
            if 'bedrock_agent_runner.py' in line and 'grep' not in line and 'defunct' not in line:
                count += 1

        return count
    except Exception as e:
        # Fallback to old method if ps fails
        log(f"   ⚠️  Could not count processes: {e}, falling back to status count")
        return sum(
            1 for t in tasks
            if t.get("status", "").lower() == "in_progress"
        )


def check_stalled_tasks(tasks: List[Dict]) -> List[Dict]:
    """Check for tasks stuck in progress and revert them."""
    reverted = []
    try:
        sys.path.insert(0, str(PROJECT_ROOT / "orchestrator"))
        from coordinator import TaskCoordinator
        coord = TaskCoordinator()

        for task in tasks:
            if task.get("status", "").lower() != "in_progress":
                continue

            started_at = task.get("started_at")
            if not started_at:
                continue

            try:
                started_time = datetime.fromisoformat(started_at.replace('Z', '+00:00'))
                hours_elapsed = (datetime.now() - started_time).total_seconds() / 3600

                if hours_elapsed > TASK_TIMEOUT_HOURS:
                    log(f"   ⏰ Task {task['task_number']} stalled ({hours_elapsed:.1f}h) - reverting")
                    coord.update_task(task["task_number"], {
                        "status": "created",
                        "error_message": f"Timeout - no progress in {hours_elapsed:.1f} hours"
                    })
                    reverted.append(task)
            except Exception as e:
                log(f"   ⚠️  Error checking timeout for {task.get('task_number')}: {e}")
    except Exception as e:
        log(f"   ⚠️  Error in stalled task check: {e}")

    return reverted


def check_file_conflicts(task: Dict, active_tasks: List[Dict]) -> bool:
    """Check if task will conflict with active tasks based on file overlap."""
    task_files = set(task.get("metadata", {}).get("files", []))

    if not task_files:
        return False

    for active in active_tasks:
        if active["id"] == task["id"]:
            continue

        if active.get("status", "").lower() not in ["in_progress", "in_review"]:
            continue

        active_files = set(active.get("metadata", {}).get("files", []))
        overlap = task_files & active_files
        if overlap:
            log(f"   🔒 File conflict: {task['task_number']} overlaps with {active['task_number']}")
            return True

    return False


def acquire_file_locks(task: Dict, state: Dict) -> bool:
    """Acquire locks on files this task will modify."""
    task_files = task.get("metadata", {}).get("files", [])
    if not task_files:
        return True

    file_locks = state.get("file_locks", {})
    task_number = task["task_number"]

    for file in task_files:
        if file not in file_locks:
            file_locks[file] = []
        file_locks[file].append(task_number)

    state["file_locks"] = file_locks
    return True


def release_file_locks(task_number: str, state: Dict):
    """Release file locks for a completed task."""
    file_locks = state.get("file_locks", {})

    for file, tasks in list(file_locks.items()):
        if task_number in tasks:
            tasks.remove(task_number)
        if not tasks:
            del file_locks[file]

    state["file_locks"] = file_locks


def spawn_bedrock_agent(task: Dict) -> bool:
    """Spawn a Bedrock agent for a task."""
    try:
        task_number = task["task_number"]
        task_title = task["title"]
        agent_type = task["assigned_to"]

        # Update task status to in_progress immediately
        sys.path.insert(0, str(PROJECT_ROOT / "orchestrator"))
        from coordinator import TaskCoordinator
        coord = TaskCoordinator()
        coord.update_task(task_number, {"status": "in_progress"})

        # Spawn agent process in background
        log_file = PROJECT_ROOT / "logs" / f"bedrock_spawn_{task_number}.log"

        # Open log file and pass to subprocess, then close parent's handle
        log_handle = open(log_file, "w")
        try:
            process = subprocess.Popen(
                [str(VENV_PYTHON), str(AGENT_RUNNER), task_number],
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                cwd=str(PROJECT_ROOT),
                start_new_session=True
            )
        finally:
            # Close parent's handle; subprocess keeps its own
            log_handle.close()

        log(f"   ✅ Bedrock agent spawned: {agent_type} for {task_number}")
        log(f"      PID: {process.pid}")
        log(f"      Log: logs/bedrock_spawn_{task_number}.log")

        return True

    except Exception as e:
        log(f"   ❌ Error spawning agent: {e}")
        try:
            coord = TaskCoordinator()
            coord.update_task(task_number, {"status": "created"})
        except Exception as update_error:
            log(f"   ⚠️  Could not revert task status: {update_error}")
        return False


def run_spawn_cycle():
    """Run one cycle of the spawn daemon."""
    log("=" * 70)
    log(f"🔄 SPAWN CYCLE - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    log("=" * 70)

    # Load tasks
    tasks = load_tasks()
    if not tasks:
        log("⚠️  No tasks found in tasks.json")
        return

    log(f"📋 Total tasks: {len(tasks)}")

    # Check for stalled tasks
    reverted = check_stalled_tasks(tasks)
    if reverted:
        log(f"   ⏰ Reverted {len(reverted)} stalled task(s)")
        tasks = load_tasks()

    # Clean up file locks from completed tasks
    state = load_state()
    file_locks = state.get("file_locks", {})
    if file_locks:
        completed_statuses = ["completed", "complete"]
        for task in tasks:
            if task.get("status", "").lower() in completed_statuses:
                release_file_locks(task["task_number"], state)
        save_state(state)

    # Get statistics
    completed_count = sum(1 for t in tasks if t.get("status", "").lower() in ["completed", "complete"])
    active_count = count_active_agents(tasks)
    ready_tasks = get_ready_tasks(tasks)

    completion_pct = (completed_count / len(tasks) * 100) if tasks else 0

    log(f"   ✅ Completed: {completed_count}")
    log(f"   🔧 Active: {active_count}")
    log(f"   🎯 Ready: {len(ready_tasks)}")
    log(f"   📊 Progress: {completion_pct:.1f}%")

    # Calculate available slots
    available_slots = MAX_CONCURRENT_AGENTS - active_count

    log(f"\n   🤖 SLOTS: {active_count}/{MAX_CONCURRENT_AGENTS} used, {available_slots} available")

    if available_slots <= 0:
        log(f"   ⏸️  Max concurrent agents reached")
    elif not ready_tasks:
        log("   ✅ No ready tasks (all blocked by dependencies or completed)")
    else:
        # Get active tasks for conflict detection
        active_tasks = [t for t in tasks if t.get("status", "").lower() in ["in_progress", "in_review"]]

        # Filter ready tasks by file conflicts
        conflict_free_tasks = []
        for task in ready_tasks:
            if check_file_conflicts(task, active_tasks):
                continue
            conflict_free_tasks.append(task)

        if not conflict_free_tasks:
            log("   ⏸️  All ready tasks have file conflicts")
        else:
            # Spawn agents for available slots
            to_spawn = conflict_free_tasks[:available_slots]

            log(f"\n   🚀 SPAWNING {len(to_spawn)} BEDROCK AGENT(S):")
            log("   " + "-" * 66)

            state = load_state()
            spawned_count = 0

            for task in to_spawn:
                task_number = task["task_number"]
                task_title = task["title"]
                agent_type = task["assigned_to"]

                log(f"   📝 {agent_type} for {task_number}: {task_title}")

                # Acquire file locks
                acquire_file_locks(task, state)

                if spawn_bedrock_agent(task):
                    state["spawned_tasks"].append({
                        "task_id": task_number,
                        "spawned_at": datetime.now().isoformat()
                    })
                    spawned_count += 1
                else:
                    release_file_locks(task_number, state)

            if spawned_count > 0:
                log(f"   ✅ Successfully spawned {spawned_count} agent(s)")

            # Update state
            state["last_check"] = datetime.now().isoformat()
            state["last_stats"] = {
                "completed": completed_count,
                "running": active_count,
                "ready": len(ready_tasks),
                "conflict_free": len(conflict_free_tasks),
                "completion_pct": completion_pct
            }
            save_state(state)

    log("   " + "-" * 66)
    log(f"\n   ⏰ Next check in {CHECK_INTERVAL} seconds...")
    log("=" * 70)
    log("")


def main():
    """Main daemon loop."""
    log("\n" + "=" * 70)
    log("🚀 BEDROCK SPAWN DAEMON STARTING")
    log("=" * 70)
    log(f"   Tasks file: {TASKS_FILE}")
    log(f"   Check interval: {CHECK_INTERVAL}s")
    log(f"   Max concurrent: {MAX_CONCURRENT_AGENTS}")
    log(f"   Agent runner: {AGENT_RUNNER}")
    log(f"   Log file: {LOG_FILE}")
    log("=" * 70)
    log("")

    try:
        while True:
            run_spawn_cycle()
            time.sleep(CHECK_INTERVAL)
    except KeyboardInterrupt:
        log("\n🛑 Daemon stopped by user")
        log("=" * 70)
    except Exception as e:
        log(f"\n❌ Daemon error: {e}")
        raise


if __name__ == "__main__":
    main()
