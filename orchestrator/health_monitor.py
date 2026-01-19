#!/usr/bin/env python3
"""
Health Monitor Daemon
Continuously monitors PDR Agentic system health and logs issues.
"""

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime, timedelta


# Configure paths
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
TASKS_FILE = PROJECT_ROOT / "orchestrator" / "state" / "tasks.json"
CHECK_INTERVAL = 60  # seconds

# Grace periods (in seconds)
GHOST_TASK_GRACE_PERIOD = 5 * 60  # 5 minutes
ZERO_CONTAINERS_GRACE_PERIOD = 10 * 60  # 10 minutes
PROGRESS_STALL_GRACE_PERIOD = 2 * 60 * 60  # 2 hours


def log(message: str):
    """Log message with timestamp."""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{timestamp}] {message}")
    sys.stdout.flush()


class HealthState:
    """Track health state across checks."""

    def __init__(self):
        self.ghost_tasks_first_seen: Optional[datetime] = None
        self.zero_containers_first_seen: Optional[datetime] = None
        self.last_completion_count: Optional[int] = None
        self.last_progress_time: datetime = datetime.now()


def check_daemon_running() -> Dict:
    """Check if docker spawn daemon is running."""
    try:
        result = subprocess.run(
            ["systemctl", "--user", "is-active", "pdr-docker-spawn"],
            capture_output=True,
            text=True,
            timeout=5
        )
        is_active = result.stdout.strip() == "active"

        return {
            "status": "healthy" if is_active else "critical",
            "message": "Docker spawn daemon active" if is_active else "Docker spawn daemon NOT RUNNING",
            "level": "info" if is_active else "critical"
        }
    except Exception as e:
        return {
            "status": "critical",
            "message": f"Failed to check daemon status: {e}",
            "level": "critical"
        }


def check_ghost_tasks(state: HealthState) -> Dict:
    """Check for ghost tasks (in_progress with no container)."""
    try:
        # Load tasks
        with open(TASKS_FILE, 'r') as f:
            tasks = json.load(f)

        # Get active containers
        result = subprocess.run(
            ["docker", "ps", "-f", "name=pdr-agent-", "--format", "{{.Names}}"],
            capture_output=True,
            text=True,
            timeout=5
        )
        active_containers = [c for c in result.stdout.strip().split('\n') if c]
        active_patterns = set()

        for container in active_containers:
            parts = container.split('-')
            if len(parts) >= 3:
                task_pattern = '-'.join(parts[2:4]).upper()
                active_patterns.add(task_pattern)

        # Count ghost tasks
        ghost_tasks = []
        for task in tasks:
            if task.get("status", "").lower() == "in_progress":
                task_number = task["task_number"]
                if task_number not in active_patterns:
                    ghost_tasks.append(task_number)

        ghost_count = len(ghost_tasks)

        # Update state tracking
        if ghost_count > 0:
            if state.ghost_tasks_first_seen is None:
                state.ghost_tasks_first_seen = datetime.now()

            # Check if grace period exceeded
            time_since_first_seen = (datetime.now() - state.ghost_tasks_first_seen).total_seconds()

            if time_since_first_seen > GHOST_TASK_GRACE_PERIOD:
                return {
                    "status": "critical",
                    "message": f"{ghost_count} ghost task(s) detected for {time_since_first_seen/60:.1f} minutes: {', '.join(ghost_tasks)}",
                    "level": "critical",
                    "count": ghost_count
                }
            else:
                return {
                    "status": "warning",
                    "message": f"{ghost_count} ghost task(s) detected (grace period: {(GHOST_TASK_GRACE_PERIOD - time_since_first_seen)/60:.1f}m remaining)",
                    "level": "warning",
                    "count": ghost_count
                }
        else:
            # Reset tracking if no ghosts
            state.ghost_tasks_first_seen = None
            return {
                "status": "healthy",
                "message": "No ghost tasks detected",
                "level": "info",
                "count": 0
            }

    except Exception as e:
        return {
            "status": "warning",
            "message": f"Error checking ghost tasks: {e}",
            "level": "warning"
        }


def check_container_spawn(state: HealthState) -> Dict:
    """Check if containers are spawning when tasks are ready."""
    try:
        # Count active containers
        result = subprocess.run(
            ["docker", "ps", "-q", "-f", "name=pdr-agent-"],
            capture_output=True,
            text=True,
            timeout=5
        )
        container_count = len([c for c in result.stdout.strip().split('\n') if c])

        # Load tasks
        with open(TASKS_FILE, 'r') as f:
            tasks = json.load(f)

        # Count ready tasks (created or assigned status)
        ready_count = sum(1 for t in tasks if t.get("status", "").lower() in ["created", "assigned"])

        # Check if zero containers but tasks are ready
        if container_count == 0 and ready_count > 0:
            if state.zero_containers_first_seen is None:
                state.zero_containers_first_seen = datetime.now()

            time_since_first_seen = (datetime.now() - state.zero_containers_first_seen).total_seconds()

            if time_since_first_seen > ZERO_CONTAINERS_GRACE_PERIOD:
                return {
                    "status": "warning",
                    "message": f"No containers spawning for {time_since_first_seen/60:.1f} minutes ({ready_count} tasks ready)",
                    "level": "warning",
                    "container_count": container_count,
                    "ready_count": ready_count
                }
            else:
                return {
                    "status": "healthy",
                    "message": f"{container_count} containers active, {ready_count} tasks ready (grace period: {(ZERO_CONTAINERS_GRACE_PERIOD - time_since_first_seen)/60:.1f}m)",
                    "level": "info",
                    "container_count": container_count,
                    "ready_count": ready_count
                }
        else:
            # Reset tracking
            state.zero_containers_first_seen = None
            return {
                "status": "healthy",
                "message": f"{container_count} containers active, {ready_count} tasks ready",
                "level": "info",
                "container_count": container_count,
                "ready_count": ready_count
            }

    except Exception as e:
        return {
            "status": "warning",
            "message": f"Error checking container spawn: {e}",
            "level": "warning"
        }


def check_pr_bottleneck() -> Dict:
    """Check for PR bottleneck."""
    try:
        result = subprocess.run(
            ["gh", "pr", "list", "--state", "open", "--json", "number"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=PROJECT_ROOT
        )

        prs = json.loads(result.stdout)
        pr_count = len(prs)

        if pr_count > 5:
            return {
                "status": "warning",
                "message": f"{pr_count} open PRs (bottleneck threshold: 5)",
                "level": "warning",
                "count": pr_count
            }
        else:
            return {
                "status": "healthy",
                "message": f"{pr_count} open PRs",
                "level": "info",
                "count": pr_count
            }

    except Exception as e:
        return {
            "status": "healthy",
            "message": f"Could not check PRs: {e}",
            "level": "info"
        }


def check_progress_stall(state: HealthState) -> Dict:
    """Check if progress has stalled."""
    try:
        # Load tasks
        with open(TASKS_FILE, 'r') as f:
            tasks = json.load(f)

        # Count completed tasks
        completed_count = sum(1 for t in tasks if t.get("status", "").lower() in ["complete", "completed"])
        total_count = len(tasks)

        # Check if progress has been made
        if state.last_completion_count is None:
            state.last_completion_count = completed_count
            state.last_progress_time = datetime.now()
        elif completed_count > state.last_completion_count:
            # Progress made, update tracking
            state.last_completion_count = completed_count
            state.last_progress_time = datetime.now()
        else:
            # No progress, check if stalled too long
            time_since_progress = (datetime.now() - state.last_progress_time).total_seconds()

            if time_since_progress > PROGRESS_STALL_GRACE_PERIOD:
                return {
                    "status": "warning",
                    "message": f"No progress for {time_since_progress/3600:.1f} hours ({completed_count}/{total_count} tasks)",
                    "level": "warning",
                    "progress": f"{completed_count}/{total_count}",
                    "percentage": f"{completed_count/total_count*100:.1f}%"
                }

        return {
            "status": "healthy",
            "message": f"Progress: {completed_count}/{total_count} ({completed_count/total_count*100:.1f}%)",
            "level": "info",
            "progress": f"{completed_count}/{total_count}",
            "percentage": f"{completed_count/total_count*100:.1f}%"
        }

    except Exception as e:
        return {
            "status": "healthy",
            "message": f"Could not check progress: {e}",
            "level": "info"
        }


def run_health_check(state: HealthState) -> Dict:
    """Run all health checks and return results."""
    health = {
        "timestamp": datetime.now().isoformat(),
        "status": "healthy",
        "checks": {}
    }

    # Run all checks
    health["checks"]["daemon"] = check_daemon_running()
    health["checks"]["ghost_tasks"] = check_ghost_tasks(state)
    health["checks"]["container_spawn"] = check_container_spawn(state)
    health["checks"]["pr_bottleneck"] = check_pr_bottleneck()
    health["checks"]["progress"] = check_progress_stall(state)

    # Determine overall status
    critical_checks = [c for c in health["checks"].values() if c.get("status") == "critical"]
    warning_checks = [c for c in health["checks"].values() if c.get("status") == "warning"]

    if critical_checks:
        health["status"] = "critical"
    elif warning_checks:
        health["status"] = "degraded"
    else:
        health["status"] = "healthy"

    return health


def format_health_log(health: Dict):
    """Format and log health check results."""
    status = health["status"].upper()

    # Status indicator
    if status == "HEALTHY":
        log(f"[INFO] ✅ Status: {status}")
    elif status == "DEGRADED":
        log(f"[WARN] ⚠️  Status: {status}")
    else:
        log(f"[CRIT] ❌ Status: {status}")

    # Log each check
    for check_name, check_result in health["checks"].items():
        level = check_result.get("level", "info")
        message = check_result.get("message", "")

        if level == "critical":
            log(f"[CRIT]    ❌ {check_name}: {message}")
        elif level == "warning":
            log(f"[WARN]    ⚠️  {check_name}: {message}")
        else:
            log(f"[INFO]    ℹ️  {check_name}: {message}")


def main():
    """Main daemon loop."""
    log("======================================================================")
    log("🏥 HEALTH MONITOR DAEMON - Starting")
    log("======================================================================")
    log(f"   Check interval: {CHECK_INTERVAL}s")
    log(f"   Ghost task grace period: {GHOST_TASK_GRACE_PERIOD/60:.0f}m")
    log(f"   Zero containers grace period: {ZERO_CONTAINERS_GRACE_PERIOD/60:.0f}m")
    log(f"   Progress stall grace period: {PROGRESS_STALL_GRACE_PERIOD/3600:.0f}h")
    log("")

    state = HealthState()

    while True:
        try:
            # Run health check
            health = run_health_check(state)

            # Log results
            format_health_log(health)
            log("")

            # Sleep until next check
            time.sleep(CHECK_INTERVAL)

        except KeyboardInterrupt:
            log("\n⏹️  Health monitor stopped by user")
            break
        except Exception as e:
            log(f"[ERROR] ❌ Error in health check: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    main()
