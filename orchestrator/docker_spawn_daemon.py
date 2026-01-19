#!/usr/bin/env python3
"""
Docker-based Spawn Daemon
Spawns agents in Docker containers for isolation
"""

import json
import os
import subprocess
import sys
import time
import logging
from pathlib import Path
from typing import Dict, List
from datetime import datetime

# Import GitHub sync utility
sys.path.insert(0, str(Path(__file__).parent))
from sync_task_status import sync_task_status_with_github

# Configure paths
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
DOCKER_IMAGE = "pdr-agent:latest"
GIT_REPO_URL = "https://github.com/adham-khalil/pdr-agentic.git"
MAX_CONCURRENT_AGENTS = 10
SPAWN_INTERVAL = 30  # seconds

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

def log(message: str):
    """Log message with timestamp."""
    print(message)
    sys.stdout.flush()


def get_ready_tasks(tasks: List[Dict]) -> List[Dict]:
    """Get tasks that are ready to start."""
    task_map = {t["id"]: t for t in tasks}
    ready = []

    for task in tasks:
        status = task.get("status", "").lower()
        if status in ["assigned", "created"]:
            deps = task.get("dependencies", [])
            all_deps_met = all(
                task_map.get(dep, {}).get("status", "").lower() in ["completed", "complete", "in_review"]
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


def count_active_containers() -> int:
    """Count currently running agent containers."""
    try:
        result = subprocess.run(
            ["docker", "ps", "-q", "-f", "name=pdr-agent-"],
            capture_output=True,
            text=True,
            timeout=5
        )
        container_ids = [cid for cid in result.stdout.strip().split('\n') if cid]
        return len(container_ids)
    except Exception as e:
        log(f"   ⚠️  Could not count containers: {e}")
        return 0


def list_active_containers() -> List[str]:
    """List active container names."""
    try:
        result = subprocess.run(
            ["docker", "ps", "-f", "name=pdr-agent-", "--format", "{{.Names}}"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return [c for c in result.stdout.strip().split('\n') if c]
    except Exception:
        return []


def check_ghost_tasks(tasks: List[Dict]) -> List[Dict]:
    """
    Detect and reset tasks stuck in progress with no container.

    Returns list of reset tasks.
    """
    reverted = []
    try:
        sys.path.insert(0, str(PROJECT_ROOT / "orchestrator"))
        from coordinator import TaskCoordinator
        coord = TaskCoordinator()

        # Get actual running containers
        active_containers = list_active_containers()
        active_patterns = set()

        for container in active_containers:
            # Extract task number from: pdr-agent-be-002-1234567890
            parts = container.split('-')
            if len(parts) >= 3:
                # Rejoin: be-002 -> BE-002
                task_pattern = '-'.join(parts[2:4]).upper()
                active_patterns.add(task_pattern)

        # Check each in_progress task
        for task in tasks:
            if task.get("status", "").lower() != "in_progress":
                continue

            # Handle both "task_number" and "id" fields
            task_number = task.get("task_number") or task.get("id")
            if not task_number:
                continue

            # Skip tasks recently updated (within 60 seconds)
            # This prevents race condition where agent completes but container exits before status persists
            updated_at = task.get("updated_at")
            if updated_at:
                try:
                    from datetime import datetime
                    # Handle both timezone-aware and naive datetimes
                    updated_time = datetime.fromisoformat(updated_at.replace('Z', '+00:00'))
                    # Use timezone-naive comparison for simplicity
                    if updated_time.tzinfo:
                        updated_time = updated_time.replace(tzinfo=None)
                    age_seconds = (datetime.now() - updated_time).total_seconds()
                    if age_seconds < 60:
                        # Task was updated recently, give it time
                        log(f"   ⏳ Task {task_number} updated {age_seconds:.0f}s ago, skipping ghost check")
                        continue
                except Exception as e:
                    # If timestamp parsing fails, proceed with ghost check
                    log(f"   ⚠️  Timestamp parse error for {task_number}: {e}")
                    pass

            # No matching container = ghost
            if task_number not in active_patterns:
                log(f"   👻 Ghost task detected: {task_number}")
                coord.update_task(task_number, {
                    "status": "created",
                    "error_message": "Container crashed - auto-reset"
                })
                reverted.append(task)

        return reverted
    except Exception as e:
        log(f"   ⚠️  Error in ghost check: {e}")
        return []


def build_docker_image():
    """Build the Docker image if it doesn't exist."""
    try:
        result = subprocess.run(
            ["docker", "images", "-q", DOCKER_IMAGE],
            capture_output=True,
            text=True
        )

        if not result.stdout.strip():
            log(f"   🔨 Building Docker image {DOCKER_IMAGE}...")
            subprocess.run(
                ["docker", "build", "-f", "orchestrator/Dockerfile.agent", "-t", DOCKER_IMAGE, "."],
                cwd=PROJECT_ROOT,
                check=True
            )
            log(f"   ✅ Image built successfully")
        return True
    except Exception as e:
        log(f"   ❌ Failed to build image: {e}")
        return False


def spawn_container(task: Dict) -> bool:
    """Spawn an agent in a Docker container."""
    task_number = task['task_number']
    container_name = f"pdr-agent-{task_number.lower()}-{int(time.time())}"

    try:
        cmd = [
            "docker", "run",
            "--name", container_name,
            "--rm",  # Auto-remove when done
            "-d",    # Detached

            # Mount AWS credentials (read-only)
            "-v", f"{Path.home()}/.aws:/root/.aws:ro",

            # Mount GitHub CLI credentials (read-only)
            "-v", f"{Path.home()}/.config/gh:/root/.config/gh:ro",

            # Mount orchestrator code (read-only)
            "-v", f"{PROJECT_ROOT}/orchestrator:/workspace/orchestrator:ro",

            # Override: Mount shared state directory (read-write)
            "-v", f"{PROJECT_ROOT}/orchestrator/state:/workspace/orchestrator/state:rw",

            # Mount logs directory (read-write)
            "-v", f"{PROJECT_ROOT}/logs:/workspace/logs:rw",

            # Environment variables
            "-e", "AWS_REGION=us-east-1",
            "-e", "AWS_DEFAULT_REGION=us-east-1",
            "-e", "AWS_PROFILE=default",
            "-e", "AWS_SHARED_CREDENTIALS_FILE=/root/.aws/credentials",
            "-e", "AWS_CONFIG_FILE=/root/.aws/config",
            "-e", f"GITHUB_TOKEN={os.getenv('GITHUB_TOKEN', '')}",

            # Image and command
            DOCKER_IMAGE,
            task_number
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        container_id = result.stdout.strip()

        log(f"   ✅ Container spawned: {container_name}")
        log(f"      ID: {container_id[:12]}")

        return True

    except Exception as e:
        log(f"   ❌ Failed to spawn container: {e}")
        return False


def cleanup_finished_containers():
    """Remove stopped agent containers."""
    try:
        result = subprocess.run(
            ["docker", "ps", "-a", "-q", "-f", "name=pdr-agent-", "-f", "status=exited"],
            capture_output=True,
            text=True
        )

        container_ids = result.stdout.strip().split('\n')
        container_ids = [cid for cid in container_ids if cid]

        if container_ids:
            subprocess.run(["docker", "rm", "-f"] + container_ids, check=False, capture_output=True)
            log(f"   🧹 Cleaned up {len(container_ids)} finished containers")
    except Exception:
        pass


def main():
    """Main daemon loop."""
    log("======================================================================")
    log("🐳 DOCKER SPAWN DAEMON - Starting")
    log("======================================================================")
    log(f"   Max concurrent agents: {MAX_CONCURRENT_AGENTS}")
    log(f"   Spawn interval: {SPAWN_INTERVAL}s")
    log(f"   Docker image: {DOCKER_IMAGE}")
    log("")

    # Build image on startup
    if not build_docker_image():
        log("❌ Failed to build Docker image. Exiting.")
        sys.exit(1)

    # Add coordinator to path
    sys.path.insert(0, str(PROJECT_ROOT / "orchestrator"))
    from coordinator import TaskCoordinator

    while True:
        try:
            log("======================================================================")
            log(f"🔄 SPAWN CYCLE - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            log("======================================================================")

            # Load tasks
            coord = TaskCoordinator()
            tasks = coord.tasks
            log(f"📋 Total tasks: {len(tasks)}")

            # SYNC TASK STATUS WITH GITHUB FIRST
            try:
                updates = sync_task_status_with_github()
                if updates and updates[0] != "✨ All tasks in sync with GitHub":
                    log("📊 GitHub sync updates:")
                    for update in updates:
                        log(f"   {update}")
                    # Reload tasks after sync
                    coord = TaskCoordinator()
                    tasks = coord.tasks
            except Exception as e:
                log(f"⚠️  GitHub sync failed: {e}")

            # Cleanup finished containers
            cleanup_finished_containers()

            # Check for ghost tasks
            ghost_tasks = check_ghost_tasks(tasks)
            if ghost_tasks:
                log(f"   👻 Reset {len(ghost_tasks)} ghost task(s)")
                # Reload tasks after reset
                coord = TaskCoordinator()
                tasks = coord.tasks

            # Count active containers
            active_count = count_active_containers()

            # Get task statistics
            completed = sum(1 for t in tasks if t.get("status", "").lower() in ["complete", "completed"])
            ready_tasks = get_ready_tasks(tasks)

            log(f"   ✅ Completed: {completed}")
            log(f"   🔧 Active: {active_count}")
            log(f"   🎯 Ready: {len(ready_tasks)}")
            log(f"   📊 Progress: {completed/len(tasks)*100:.1f}%")
            log("")
            log(f"   🤖 SLOTS: {active_count}/{MAX_CONCURRENT_AGENTS} used, {MAX_CONCURRENT_AGENTS - active_count} available")

            # Spawn new agents if slots available
            slots_available = MAX_CONCURRENT_AGENTS - active_count
            to_spawn = ready_tasks[:slots_available]

            if not to_spawn:
                log("   ✅ No ready tasks (all blocked by dependencies or completed)")
            else:
                log("")
                log(f"   🚀 SPAWNING {len(to_spawn)} DOCKER CONTAINER(S):")
                log("   ------------------------------------------------------------------")

                for task in to_spawn:
                    task_num = task['task_number']
                    assigned_to = task.get('assigned_to', 'Agent')
                    title = task.get('title', 'No title')

                    log(f"   📝 {assigned_to} for {task_num}: {title}")

                    # Update task status to in_progress
                    coord.update_task(task_num, {"status": "in_progress"})

                    # Spawn container
                    if spawn_container(task):
                        pass
                    else:
                        # Revert status on failure
                        coord.update_task(task_num, {"status": "created"})

                log(f"   ✅ Successfully spawned {len(to_spawn)} container(s)")

            log("   ------------------------------------------------------------------")
            log("")
            log(f"   ⏰ Next check in {SPAWN_INTERVAL} seconds...")
            log("======================================================================")
            log("")

            time.sleep(SPAWN_INTERVAL)

        except KeyboardInterrupt:
            log("\n⏹️  Daemon stopped by user")
            break
        except Exception as e:
            log(f"❌ Error in spawn cycle: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(SPAWN_INTERVAL)


if __name__ == "__main__":
    main()
