#!/bin/bash
# Health check script for PDR Agentic Orchestrator
# This script runs startup validation and provides system health status

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

echo ""
echo "═══════════════════════════════════════════════════════════════════"
echo "🏥 PDR AGENTIC ORCHESTRATOR - HEALTH CHECK"
echo "═══════════════════════════════════════════════════════════════════"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if venv exists and activate it
VENV_PATH="$PROJECT_ROOT/orchestrator/venv"
if [ -d "$VENV_PATH" ]; then
    source "$VENV_PATH/bin/activate"
    echo "✅ Virtual environment activated"
else
    echo -e "${RED}❌ Virtual environment not found at $VENV_PATH${NC}"
    echo "   Run: python3 -m venv $VENV_PATH"
    exit 1
fi

# Load .env if it exists
ENV_FILE="$PROJECT_ROOT/.env"
if [ -f "$ENV_FILE" ]; then
    export $(grep -v '^#' "$ENV_FILE" | xargs)
    echo "✅ Environment variables loaded from .env"
else
    echo -e "${YELLOW}⚠️  .env file not found${NC}"
fi

echo ""

# Run startup validation
cd "$PROJECT_ROOT"
python3 "$SCRIPT_DIR/startup_validation.py"

VALIDATION_EXIT=$?

echo ""
echo "═══════════════════════════════════════════════════════════════════"
echo "📊 SYSTEM STATISTICS"
echo "═══════════════════════════════════════════════════════════════════"
echo ""

# Count active agents
ACTIVE_AGENTS=$(pgrep -f "bedrock_agent_runner.py" 2>/dev/null | wc -l || echo "0")
echo "🤖 Active Agents: $ACTIVE_AGENTS"

# Count tasks in different states
if [ -f "$PROJECT_ROOT/orchestrator/state/tasks.json" ]; then
    TOTAL_TASKS=$(python3 -c "import json; print(len(json.load(open('$PROJECT_ROOT/orchestrator/state/tasks.json'))))" 2>/dev/null || echo "0")
    IN_PROGRESS=$(python3 -c "import json; tasks=json.load(open('$PROJECT_ROOT/orchestrator/state/tasks.json')); print(sum(1 for t in tasks if t.get('status')=='in_progress'))" 2>/dev/null || echo "0")
    COMPLETED=$(python3 -c "import json; tasks=json.load(open('$PROJECT_ROOT/orchestrator/state/tasks.json')); print(sum(1 for t in tasks if t.get('status') in ['complete','completed']))" 2>/dev/null || echo "0")

    echo "📋 Total Tasks: $TOTAL_TASKS"
    echo "   ⏳ In Progress: $IN_PROGRESS"
    echo "   ✅ Completed: $COMPLETED"
else
    echo -e "${RED}❌ tasks.json not found${NC}"
fi

echo ""

# Check disk space
DISK_USAGE=$(df -h "$PROJECT_ROOT" | awk 'NR==2 {print $5}')
echo "💾 Disk Usage: $DISK_USAGE"

# Check log directory size
LOGS_DIR="$PROJECT_ROOT/logs"
if [ -d "$LOGS_DIR" ]; then
    LOG_SIZE=$(du -sh "$LOGS_DIR" 2>/dev/null | awk '{print $1}')
    LOG_COUNT=$(find "$LOGS_DIR" -type f | wc -l)
    echo "📝 Log Files: $LOG_COUNT files ($LOG_SIZE)"
else
    echo "📝 Log Files: 0 files (logs directory not found)"
fi

echo ""
echo "═══════════════════════════════════════════════════════════════════"

# Exit with validation status
if [ $VALIDATION_EXIT -eq 0 ]; then
    echo -e "${GREEN}✅ SYSTEM HEALTHY - All checks passed${NC}"
    exit 0
else
    echo -e "${RED}❌ SYSTEM UNHEALTHY - Critical checks failed${NC}"
    exit 1
fi
