#!/usr/bin/env python3
"""
State Backup Daemon
Periodically backs up state files and pushes to GitHub
"""

import json
import subprocess
import sys
import time
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional

# Configure paths
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
STATE_DIR = PROJECT_ROOT / "orchestrator" / "state"
BACKUP_DIR = STATE_DIR / "backups"
TASKS_FILE = STATE_DIR / "tasks.json"

# Backup interval (5 minutes)
BACKUP_INTERVAL = 300
# Push interval (10 minutes)
PUSH_INTERVAL = 600

last_push_time = 0


def log(message: str):
    """Log message with timestamp."""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{timestamp}] {message}")
    sys.stdout.flush()


def run_cmd(cmd: list, cwd: Optional[Path] = None) -> tuple[bool, str]:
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


def validate_tasks_json() -> bool:
    """Validate tasks.json has valid structure."""
    try:
        with open(TASKS_FILE) as f:
            tasks = json.load(f)

        # Must be a list
        if not isinstance(tasks, list):
            log(f"   ⚠️  tasks.json is not a list (type: {type(tasks)})")
            return False

        # Must have at least 50 tasks (sanity check)
        if len(tasks) < 50:
            log(f"   ⚠️  tasks.json has only {len(tasks)} tasks (expected ~87)")
            return False

        # Each task must have id or task_number
        for i, task in enumerate(tasks):
            if not task.get('task_number') and not task.get('id'):
                log(f"   ⚠️  Task #{i} missing id/task_number")
                return False

        return True
    except Exception as e:
        log(f"   ⚠️  Error validating tasks.json: {e}")
        return False


def backup_state_files():
    """Create timestamped backup of state files."""
    try:
        # Ensure backup directory exists
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)

        # Validate before backup
        if not validate_tasks_json():
            log("   ❌ Validation failed, skipping backup")
            return False

        # Create timestamped backup
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_file = BACKUP_DIR / f"tasks_{timestamp}.json"

        shutil.copy2(TASKS_FILE, backup_file)

        # Keep only last 100 backups
        backups = sorted(BACKUP_DIR.glob("tasks_*.json"))
        if len(backups) > 100:
            for old_backup in backups[:-100]:
                old_backup.unlink()

        log(f"   ✅ Backup created: {backup_file.name}")
        return True
    except Exception as e:
        log(f"   ❌ Backup failed: {e}")
        return False


def push_to_github():
    """Push state changes to GitHub."""
    global last_push_time

    try:
        # Check if there are changes
        success, output = run_cmd(["git", "status", "--porcelain", "orchestrator/state/"])
        if not success:
            log(f"   ⚠️  Could not check git status")
            return False

        if not output.strip():
            log("   ℹ️  No changes to push")
            return True

        # Add state files
        success, _ = run_cmd(["git", "add", "orchestrator/state/backups/*.json"])

        # Commit
        commit_msg = f"chore(state): Backup state files {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        success, output = run_cmd(["git", "commit", "-m", commit_msg])

        if not success and "nothing to commit" not in output:
            log(f"   ⚠️  Commit failed: {output[:100]}")
            return False

        # Push
        success, output = run_cmd(["git", "push", "origin", "develop"])
        if success:
            log(f"   ✅ Pushed to GitHub")
            last_push_time = time.time()
            return True
        else:
            log(f"   ⚠️  Push failed: {output[:100]}")
            return False

    except Exception as e:
        log(f"   ❌ Push failed: {e}")
        return False


def main():
    """Main daemon loop."""
    global last_push_time

    log("======================================================================")
    log("💾 STATE BACKUP DAEMON - Starting")
    log("======================================================================")
    log(f"   Backup interval: {BACKUP_INTERVAL}s ({BACKUP_INTERVAL/60:.0f} minutes)")
    log(f"   Push interval: {PUSH_INTERVAL}s ({PUSH_INTERVAL/60:.0f} minutes)")
    log(f"   Tasks file: {TASKS_FILE}")
    log(f"   Backup dir: {BACKUP_DIR}")
    log("")

    # Create backup directory
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    # Initial backup
    log("📦 Creating initial backup...")
    backup_state_files()

    last_push_time = time.time()

    while True:
        try:
            time.sleep(BACKUP_INTERVAL)

            log("======================================================================")
            log(f"💾 BACKUP CYCLE - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            log("======================================================================")

            # Create backup
            backup_state_files()

            # Push to GitHub if interval elapsed
            time_since_push = time.time() - last_push_time
            if time_since_push >= PUSH_INTERVAL:
                log("📤 Pushing to GitHub...")
                push_to_github()
            else:
                remaining = (PUSH_INTERVAL - time_since_push) / 60
                log(f"   ℹ️  Next push in {remaining:.1f} minutes")

            log("")

        except KeyboardInterrupt:
            log("\n⏹️  Backup daemon stopped by user")
            break
        except Exception as e:
            log(f"❌ Error in backup cycle: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()
