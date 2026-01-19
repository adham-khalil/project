#!/bin/bash
# File: orchestrator/cleanup_stuck_tasks.sh
# Purpose: Clean up stuck tasks for fresh restart

echo "🧹 Cleaning up stuck tasks for fresh restart..."

# Stop all running containers
echo "Stopping all agent containers..."
docker ps -q -f "name=pdr-agent-" | xargs -r docker stop

# Reset all in_progress tasks to created
python3 << 'EOF'
import json
from datetime import datetime

with open('orchestrator/state/tasks.json') as f:
    tasks = json.load(f)

reset_count = 0
for task in tasks:
    if task['status'] == 'in_progress':
        task['status'] = 'created'
        task['error_message'] = 'Reset for fresh restart'
        task['updated_at'] = datetime.now().isoformat()
        reset_count += 1
        print(f"Reset {task['task_number']}")

with open('orchestrator/state/tasks.json', 'w') as f:
    json.dump(tasks, f, indent=2, default=str)

print(f"\n✅ Reset {reset_count} tasks")
EOF

# Verify container cleanup
echo ""
echo "Remaining containers:"
docker ps -f "name=pdr-agent-"

echo ""
echo "✅ Cleanup complete. System ready for restart."
