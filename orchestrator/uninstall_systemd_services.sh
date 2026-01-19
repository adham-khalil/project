#!/bin/bash
set -e

USER_SYSTEMD_DIR="$HOME/.config/systemd/user"

echo "========================================================================"
echo "🗑️  Uninstalling PDR Agentic systemd services"
echo "========================================================================"
echo ""

# Stop services if running
echo "⏹️  Stopping services..."
systemctl --user stop pdr-docker-spawn.service 2>/dev/null || true
systemctl --user stop pdr-health-monitor.service 2>/dev/null || true
systemctl --user stop pdr-auto-merge.service 2>/dev/null || true
systemctl --user stop pdr-state-backup.service 2>/dev/null || true
echo "   ✅ Services stopped"
echo ""

# Disable services
echo "⚙️  Disabling services..."
systemctl --user disable pdr-docker-spawn.service 2>/dev/null || true
systemctl --user disable pdr-health-monitor.service 2>/dev/null || true
systemctl --user disable pdr-auto-merge.service 2>/dev/null || true
systemctl --user disable pdr-state-backup.service 2>/dev/null || true
echo "   ✅ Services disabled"
echo ""

# Remove service files
echo "🗑️  Removing service files..."
rm -f "$USER_SYSTEMD_DIR/pdr-docker-spawn.service"
rm -f "$USER_SYSTEMD_DIR/pdr-health-monitor.service"
rm -f "$USER_SYSTEMD_DIR/pdr-auto-merge.service"
rm -f "$USER_SYSTEMD_DIR/pdr-state-backup.service"
echo "   ✅ Service files removed"
echo ""

# Reload systemd daemon
echo "🔄 Reloading systemd daemon..."
systemctl --user daemon-reload
echo "   ✅ Daemon reloaded"
echo ""

echo "========================================================================"
echo "✅ Uninstallation complete!"
echo "========================================================================"
echo ""
echo "To revert to manual daemon management:"
echo "  nohup python3 orchestrator/docker_spawn_daemon.py > logs/docker_spawn_daemon.log 2>&1 &"
echo ""
