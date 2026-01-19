# Monitoring Guide - Standalone Monitoring Without Claude Code

This guide shows you how to monitor the automated agent orchestration system **without needing Claude Code running**.

## Quick Start

### One-Time Status Check
```bash
python orchestrator/status_dashboard.py
```

### Continuous Monitoring (Updates every 10 seconds)
```bash
python orchestrator/status_dashboard.py --watch
```

### Get JSON Output (for scripting)
```bash
python orchestrator/status_dashboard.py --json
```

---

## Monitoring Tools

### 1. Status Dashboard (Primary Tool)

**Location:** `orchestrator/status_dashboard.py`

**Features:**
- Task completion progress
- Active agent count
- GitHub PR status
- Recent commits
- Tasks in review
- Next steps recommendations

**Usage:**
```bash
# One-time check
python orchestrator/status_dashboard.py

# Continuous monitoring (refresh every 10s)
python orchestrator/status_dashboard.py --watch

# Custom refresh interval (30s)
python orchestrator/status_dashboard.py --watch --interval 30

# JSON output for parsing
python orchestrator/status_dashboard.py --json
```

**Example Output:**
```
================================================================================
📊 PDR AGENTIC PROJECT STATUS - 2026-01-17 23:15:42
================================================================================

📈 Overall Progress: 4.6%
   Total Tasks: 87
   ✅ Completed: 4
   👀 In Review: 1
   🔄 In Progress: 0
   📋 Ready: 82

🤖 Active Agents: 5
   5 agent(s) currently working in background

📋 Pull Requests:
   Open: 1
   Merged: 3
   Total: 4

💡 Next Steps:
   → Review and merge 1 open PR(s)
   → Wait for 5 active agent(s) to complete
```

### 2. Auto-Merge Script

**Location:** `orchestrator/auto_merge.sh`

**What it does:**
- Finds all open PRs
- Checks if mergeable
- Merges with squash strategy
- Deletes merged branches
- Updates task statuses to "complete"

**Usage:**
```bash
# Dry run (see what would be merged)
./orchestrator/auto_merge.sh --dry-run

# Actually merge PRs
./orchestrator/auto_merge.sh
```

**When to use:**
- After agents create PRs
- When you see PRs in "in_review" status
- To unblock dependent tasks

### 3. Orchestrator Status

**Location:** `orchestrator/auto_orchestrator.py`

**What it shows:**
- Ready tasks to spawn
- Recommended batch
- Task dependencies

**Usage:**
```bash
python orchestrator/auto_orchestrator.py
```

### 4. GitHub Verification

**Location:** `orchestrator/verify_github.py`

**What it checks:**
- Remote branches pushed
- PRs created
- Recent commits on GitHub
- Task status alignment

**Usage:**
```bash
python orchestrator/verify_github.py
```

---

## Monitoring Workflows

### Workflow 1: Check Status Every Few Hours

```bash
# Check current status
python orchestrator/status_dashboard.py

# If PRs are open, merge them
./orchestrator/auto_merge.sh

# Check what's ready to spawn next
python orchestrator/auto_orchestrator.py
```

### Workflow 2: Continuous Monitoring

```bash
# Terminal 1: Watch status
python orchestrator/status_dashboard.py --watch

# Terminal 2: Watch agent output (optional)
watch -n 10 'ls -lh /tmp/claude/-home-adham-pdr-agentic/tasks/*.output 2>/dev/null | wc -l'

# Terminal 3: Watch PRs
watch -n 30 'gh pr list'
```

### Workflow 3: Automated Merge Loop

Create a script to auto-merge every 15 minutes:

```bash
#!/bin/bash
# save as: orchestrator/auto_merge_loop.sh

while true; do
    echo "$(date): Checking for PRs to merge..."
    ./orchestrator/auto_merge.sh
    echo "$(date): Sleeping 15 minutes..."
    sleep 900
done
```

Run in background:
```bash
nohup ./orchestrator/auto_merge_loop.sh > logs/auto_merge.log 2>&1 &
```

### Workflow 4: Cron Job for Periodic Checks

Add to crontab:
```bash
# Edit crontab
crontab -e

# Add these lines:
# Check status every 30 minutes and log
*/30 * * * * cd /home/adham/pdr-agentic && python orchestrator/status_dashboard.py --json >> logs/status.log 2>&1

# Auto-merge PRs every hour
0 * * * * cd /home/adham/pdr-agentic && ./orchestrator/auto_merge.sh >> logs/merge.log 2>&1
```

---

## Monitoring with Native Tools

### 1. Using `watch` command

**Monitor task count:**
```bash
watch -n 10 'python3 -c "import json; tasks=json.load(open(\"orchestrator/state/tasks.json\")); print(f\"Completed: {sum(1 for t in tasks if t.get('\"'\"'status'\"'\"')==='\"'\"'complete'\"'\"')}/87\")"'
```

**Monitor active agents:**
```bash
watch -n 5 'ls /tmp/claude/-home-adham-pdr-agentic/tasks/*.output 2>/dev/null | wc -l'
```

**Monitor PRs:**
```bash
watch -n 30 'gh pr list'
```

### 2. Using GitHub CLI

**List all PRs:**
```bash
gh pr list --state all
```

**View specific PR:**
```bash
gh pr view 4
```

**Check PR status:**
```bash
gh pr status
```

**Auto-merge specific PR:**
```bash
gh pr merge 4 --squash --delete-branch
```

### 3. Using Git Commands

**Check recent activity:**
```bash
git log --oneline --graph --decorate -10
```

**Check remote branches:**
```bash
git fetch origin
git branch -r
```

**Check for new commits:**
```bash
git fetch origin develop
git log develop..origin/develop
```

### 4. Direct File Monitoring

**Watch tasks.json:**
```bash
watch -n 10 'jq ".[] | select(.status==\"in_review\") | .task_number" orchestrator/state/tasks.json'
```

**Count by status:**
```bash
jq 'group_by(.status) | map({status: .[0].status, count: length})' orchestrator/state/tasks.json
```

**Find ready tasks:**
```bash
python3 << 'EOF'
import json
tasks = json.load(open("orchestrator/state/tasks.json"))
completed_ids = {t["id"] for t in tasks if t.get("status") == "complete"}
ready = [t for t in tasks if t.get("status") in ["created", "assigned"]
         and all(dep in completed_ids for dep in t.get("dependencies", []))]
print(f"Ready tasks: {len(ready)}")
for t in ready[:5]:
    print(f"  - {t['task_number']}: {t['title']}")
EOF
```

---

## Web-Based Monitoring (Optional)

### Simple HTML Dashboard

Create `orchestrator/dashboard.html`:

```html
<!DOCTYPE html>
<html>
<head>
    <title>PDR Agentic Status</title>
    <meta http-equiv="refresh" content="30">
    <style>
        body { font-family: monospace; margin: 20px; background: #1e1e1e; color: #d4d4d4; }
        .status { padding: 10px; margin: 10px 0; border: 1px solid #444; }
        .complete { background: #1e4620; }
        .review { background: #4a3c1e; }
        .progress { background: #1e3a4a; }
    </style>
</head>
<body>
    <h1>🤖 PDR Agentic Project Status</h1>
    <div id="status"></div>
    <script>
        fetch('status.json')
            .then(r => r.json())
            .then(data => {
                document.getElementById('status').innerHTML = `
                    <div class="status complete">✅ Completed: ${data.tasks.completed}/${data.tasks.total}</div>
                    <div class="status review">👀 In Review: ${data.tasks.in_review}</div>
                    <div class="status progress">🔄 Active Agents: ${data.active_agents}</div>
                    <div class="status">📊 Progress: ${data.tasks.completion_pct}%</div>
                `;
            });
    </script>
</body>
</html>
```

**Generate status.json periodically:**
```bash
# Add to cron:
*/5 * * * * cd /home/adham/pdr-agentic && python orchestrator/status_dashboard.py --json > orchestrator/status.json
```

**Serve with simple HTTP server:**
```bash
cd orchestrator
python3 -m http.server 8080
# Open: http://localhost:8080/dashboard.html
```

---

## Notifications (Optional)

### Desktop Notifications

**On PR created:**
```bash
#!/bin/bash
# Save as: orchestrator/notify_pr.sh

while true; do
    PR_COUNT=$(gh pr list --state open | wc -l)
    if [ $PR_COUNT -gt 0 ]; then
        notify-send "PDR Agentic" "$PR_COUNT open PR(s) ready for review"
    fi
    sleep 300  # Check every 5 minutes
done
```

### Slack/Discord Webhooks

```python
import requests
import json

def notify_slack(webhook_url, message):
    """Send notification to Slack."""
    payload = {"text": message}
    requests.post(webhook_url, json=payload)

# Example usage:
status = get_task_status()
if status['in_review'] > 0:
    notify_slack(
        "https://hooks.slack.com/services/YOUR/WEBHOOK/URL",
        f"🤖 {status['in_review']} PRs ready for review!"
    )
```

---

## Troubleshooting Monitoring

### Dashboard shows no data
```bash
# Check if tasks.json exists
ls -lh orchestrator/state/tasks.json

# Check if readable
cat orchestrator/state/tasks.json | head -20
```

### No active agents showing
```bash
# Check if agent output directory exists
ls -la /tmp/claude/-home-adham-pdr-agentic/tasks/

# Agents may have completed - check task statuses
python orchestrator/status_dashboard.py
```

### GitHub commands not working
```bash
# Check gh CLI authentication
gh auth status

# Re-authenticate if needed
gh auth login
```

### Can't see PRs
```bash
# Check git remote
git remote -v

# Fetch latest
git fetch origin

# Check if PRs exist on GitHub
gh pr list --state all
```

---

## Best Practices

1. **Check status every 1-2 hours** during active development
2. **Auto-merge PRs** to keep pipeline flowing
3. **Monitor agent count** - if 0, check for blockers
4. **Watch completion percentage** - should steadily increase
5. **Review PRs periodically** before auto-merging (optional)
6. **Keep logs** of auto-merge operations
7. **Set up notifications** for important events

---

## Summary Commands

```bash
# Essential monitoring commands
python orchestrator/status_dashboard.py        # Quick status
python orchestrator/status_dashboard.py --watch # Live monitoring
./orchestrator/auto_merge.sh                   # Merge open PRs
gh pr list                                     # View PRs
gh pr merge <num> --squash                     # Merge specific PR
python orchestrator/auto_orchestrator.py       # Check ready tasks

# Advanced monitoring
watch -n 10 python orchestrator/status_dashboard.py
watch -n 30 gh pr list
tail -f logs/auto_merge.log
```

---

## Automation Scripts Location

All monitoring tools are in `orchestrator/`:
- `status_dashboard.py` - Main monitoring dashboard
- `auto_merge.sh` - Auto-merge PRs
- `auto_orchestrator.py` - Task scheduler
- `verify_github.py` - GitHub integration check
- `monitor_agents.py` - Agent activity monitor

**No Claude Code needed for any of these!** 🎉
