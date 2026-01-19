#!/bin/bash
set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
USER_SYSTEMD_DIR="$HOME/.config/systemd/user"

echo "========================================================================"
echo "🔧 Installing PDR Agentic systemd services"
echo "========================================================================"
echo ""

# Create user systemd directory if it doesn't exist
mkdir -p "$USER_SYSTEMD_DIR"

# Copy service files
echo "📋 Copying service files..."
cp "$SCRIPT_DIR/systemd/pdr-docker-spawn.service" "$USER_SYSTEMD_DIR/"
cp "$SCRIPT_DIR/systemd/pdr-health-monitor.service" "$USER_SYSTEMD_DIR/"
cp "$SCRIPT_DIR/systemd/pdr-auto-merge.service" "$USER_SYSTEMD_DIR/"
cp "$SCRIPT_DIR/systemd/pdr-state-backup.service" "$USER_SYSTEMD_DIR/"
echo "   ✅ Service files copied"
echo ""

# Reload systemd daemon
echo "🔄 Reloading systemd daemon..."
systemctl --user daemon-reload
echo "   ✅ Daemon reloaded"
echo ""

# Enable services
echo "⚙️  Enabling services..."
systemctl --user enable pdr-docker-spawn.service
systemctl --user enable pdr-health-monitor.service
systemctl --user enable pdr-auto-merge.service
systemctl --user enable pdr-state-backup.service
echo "   ✅ Services enabled (will auto-start on login)"
echo ""

echo "========================================================================"
echo "✅ Installation complete!"
echo "========================================================================"
echo ""
echo "Usage:"
echo "  Start services:"
echo "    systemctl --user start pdr-docker-spawn"
echo "    systemctl --user start pdr-health-monitor"
echo "    systemctl --user start pdr-auto-merge"
echo "    systemctl --user start pdr-state-backup"
echo ""
echo "  Check status:"
echo "    systemctl --user status pdr-docker-spawn"
echo "    systemctl --user status pdr-health-monitor"
echo "    systemctl --user status pdr-auto-merge"
echo ""
echo "  View logs:"
echo "    journalctl --user -u pdr-docker-spawn -f"
echo "    journalctl --user -u pdr-health-monitor -f"
echo "    journalctl --user -u pdr-auto-merge -f"
echo ""
echo "  Stop services:"
echo "    systemctl --user stop pdr-docker-spawn"
echo "    systemctl --user stop pdr-health-monitor"
echo "    systemctl --user stop pdr-auto-merge"
echo ""
echo "  Disable auto-start:"
echo "    systemctl --user disable pdr-docker-spawn"
echo "    systemctl --user disable pdr-health-monitor"
echo "    systemctl --user disable pdr-auto-merge"
echo ""
