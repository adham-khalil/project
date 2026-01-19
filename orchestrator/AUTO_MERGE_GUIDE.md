# Auto-Merge Setup Guide

## ✅ Auto-Merge is Now Running!

The auto-merge daemon is a background service that automatically merges PRs as agents complete their work.

## How It Works

1. **Checks for PRs every 5 minutes**
2. **Merges mergeable PRs automatically** (squash merge)
3. **Deletes merged branches**
4. **Updates task statuses** from "in_review" to "complete"
5. **Logs all activity** to `logs/auto_merge_daemon.log`

## Control Commands

### Start Auto-Merge
```bash
./orchestrator/start_auto_merge.sh
```

### Stop Auto-Merge
```bash
./orchestrator/stop_auto_merge.sh
```

### Check Status
```bash
# Check if running
pgrep -f "auto_merge_daemon.sh"

# View live log
tail -f logs/auto_merge_daemon.log

# View recent activity
tail -50 logs/auto_merge_daemon.log
```

### Restart (if needed)
```bash
./orchestrator/stop_auto_merge.sh
./orchestrator/start_auto_merge.sh
```

## What Happens Automatically

### Every 5 Minutes:
1. Daemon checks for open PRs
2. For each mergeable PR:
   - ✅ Merges to develop branch
   - ✅ Deletes feature branch
   - ✅ Updates tasks.json
   - ✅ Logs the action
3. Dependent tasks become ready
4. System can spawn next wave of agents

### Example Log Output:
```
[2026-01-17 23:15:00] 🚀 Auto-merge daemon starting...
[2026-01-17 23:15:00]    Check interval: 5 minutes
[2026-01-17 23:15:00] 🔍 Checking for PRs to merge...
[2026-01-17 23:15:01]    Found 3 open PR(s)
[2026-01-17 23:15:01]    ✅ Merging PR #4: feat(arch): Forecast engine design
[2026-01-17 23:15:05]       Successfully merged PR #4
[2026-01-17 23:15:05]       Task statuses updated
[2026-01-17 23:15:05]    ✅ Merging PR #5: feat(frontend): Next.js setup
[2026-01-17 23:15:08]       Successfully merged PR #5
[2026-01-17 23:15:08]       Task statuses updated
```

## Configuration

### Change Check Interval

Edit `orchestrator/auto_merge_daemon.sh`:
```bash
# Change this line:
sleep 300  # 5 minutes

# To (for example, 10 minutes):
sleep 600  # 10 minutes
```

Then restart:
```bash
./orchestrator/stop_auto_merge.sh
./orchestrator/start_auto_merge.sh
```

## Monitoring

### Watch Live Activity
```bash
# Terminal 1: Watch auto-merge log
tail -f logs/auto_merge_daemon.log

# Terminal 2: Watch overall status
watch -n 10 python orchestrator/status_dashboard.py

# Terminal 3: Watch GitHub PRs
watch -n 30 gh pr list
```

### Check Daemon Health
```bash
# Is it running?
ps aux | grep auto_merge_daemon

# View process details
pgrep -fa auto_merge_daemon
```

## Troubleshooting

### Daemon not starting?
```bash
# Check if already running
pgrep -f auto_merge_daemon

# Check logs for errors
tail -f logs/auto_merge_daemon.log

# Try manual merge to test GitHub access
gh pr list
gh pr merge <number> --squash
```

### PRs not merging?
```bash
# Check PR status
gh pr view <number>

# PRs might not be mergeable yet (conflicts, CI checks)
gh pr checks <number>

# Manually merge if needed
gh pr merge <number> --squash --admin
```

### Daemon crashed?
```bash
# Check if running
pgrep -f auto_merge_daemon

# View last errors
tail -100 logs/auto_merge_daemon.log

# Restart
./orchestrator/stop_auto_merge.sh
./orchestrator/start_auto_merge.sh
```

## Manual Override

If you need to merge PRs immediately (don't wait 5 minutes):
```bash
# One-time merge all PRs
./orchestrator/auto_merge.sh

# Or merge specific PR
gh pr merge <number> --squash --delete-branch

# Then update tasks
python3 << 'EOF'
import json
tasks = json.load(open("orchestrator/state/tasks.json"))
for task in tasks:
    if task.get("status") == "in_review":
        task["status"] = "complete"
with open("orchestrator/state/tasks.json", "w") as f:
    json.dump(tasks, f, indent=2, default=str)
EOF
```

## Integration with System Startup (Optional)

### Option 1: Systemd Service (Linux)

Create `/etc/systemd/system/pdr-auto-merge.service`:
```ini
[Unit]
Description=PDR Agentic Auto-Merge Daemon
After=network.target

[Service]
Type=simple
User=adham
WorkingDirectory=/home/adham/pdr-agentic
ExecStart=/home/adham/pdr-agentic/orchestrator/auto_merge_daemon.sh
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable pdr-auto-merge
sudo systemctl start pdr-auto-merge
sudo systemctl status pdr-auto-merge
```

### Option 2: Cron Job

Add to crontab (`crontab -e`):
```bash
@reboot cd /home/adham/pdr-agentic && ./orchestrator/start_auto_merge.sh
```

### Option 3: Screen/Tmux Session

Run in persistent terminal:
```bash
# Using screen
screen -S auto-merge
./orchestrator/auto_merge_daemon.sh
# Press Ctrl+A then D to detach

# Reattach later
screen -r auto-merge

# Using tmux
tmux new -s auto-merge
./orchestrator/auto_merge_daemon.sh
# Press Ctrl+B then D to detach

# Reattach later
tmux attach -t auto-merge
```

## Best Practices

1. **Keep it running** - The daemon should run 24/7 during development
2. **Monitor the log** - Check `tail -f logs/auto_merge_daemon.log` periodically
3. **Use status dashboard** - Run `python orchestrator/status_dashboard.py --watch` in another terminal
4. **Review before auto-merge** (optional) - You can still review PRs manually before they auto-merge
5. **Set up notifications** (optional) - Get notified when PRs are merged

## Safety Features

- ✅ Only merges **MERGEABLE** PRs (no conflicts, checks passed)
- ✅ Uses **squash merge** for clean history
- ✅ Logs all actions with timestamps
- ✅ Handles errors gracefully
- ✅ Can be stopped anytime

## Current Status

Run to check:
```bash
# Is auto-merge running?
pgrep -f auto_merge_daemon && echo "✅ Running" || echo "❌ Stopped"

# View recent activity
tail -20 logs/auto_merge_daemon.log

# Check overall progress
python orchestrator/status_dashboard.py
```

## Summary

**Auto-merge is now handling PR merges automatically!**

The system will:
1. ✅ Check for PRs every 5 minutes
2. ✅ Merge them automatically
3. ✅ Update task statuses
4. ✅ Unblock dependent tasks
5. ✅ Allow next wave of agents to spawn

**You can now walk away and let it run!** 🚀

Just check back occasionally:
```bash
python orchestrator/status_dashboard.py
```

Or monitor live:
```bash
tail -f logs/auto_merge_daemon.log
```
